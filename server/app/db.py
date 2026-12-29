"""Database connection, transactions and the migration runner.

A local file uses the libSQL client. Turso is written to directly over HTTP (`turso_http.py`), so a save has
only worked once Turso has it. SQL elsewhere is written with plain `:named` parameters and run through `Tx`.
One lock means one write at a time, which matches SQLite's single writer and keeps `claim_card` simple.
"""

import re
import secrets
import sqlite3
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import libsql

from app import request_timings
from app.config import Settings
from app.turso_http import TursoClient, TursoTransaction

Row = dict[str, Any]

MIGRATIONS_DIR = Path(__file__).parent.parent / "migrations"
NAMED_PARAM = re.compile(r"(?<![:\w]):([a-z_][a-z0-9_]*)")


def new_id() -> str:
    """A UUIDv7: a millisecond timestamp then random bits, so ids sort by creation time."""
    return _uuid7(time.time(), secrets.randbits(80))


def lowest_id_at(unix_seconds: float) -> str:
    """Sorts before every id made at or after this time."""
    return _uuid7(unix_seconds, 0)


def _uuid7(unix_seconds: float, random_bits: int) -> str:
    value = (int(unix_seconds * 1000) << 80) | random_bits
    value = (value & ~(0xF << 76)) | (0x7 << 76)  # version 7
    value = (value & ~(0x3 << 62)) | (0x2 << 62)  # RFC 4122 variant
    hex_id = f"{value:032x}"
    return f"{hex_id[:8]}-{hex_id[8:12]}-{hex_id[12:16]}-{hex_id[16:20]}-{hex_id[20:]}"


def now(plus_days: int = 0) -> str:
    """The current time (optionally some days ahead) as ISO-8601 UTC text, so it sorts as text."""
    return (datetime.now(UTC) + timedelta(days=plus_days)).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _to_positional(sql: str, params: dict[str, Any]) -> tuple[str, list[Any]]:
    """Turn `:name` into `?1`, `?2`... because libSQL has no named parameters."""
    names: list[str] = []

    def number(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in names:
            names.append(name)
        return f"?{names.index(name) + 1}"

    return NAMED_PARAM.sub(number, sql), [params[name] for name in names]


class Tx:
    """One open transaction. Services receive this and run SQL through it."""

    def __init__(self, conn: Any, read_only: bool = False) -> None:
        self._conn = conn
        self._read_only = read_only
        self._after_commit: list[Callable[[], None]] = []

    def all(self, sql: str, **params: Any) -> list[Row]:
        """Run a SELECT and return every row as a dict."""
        text, values = _to_positional(sql, params)
        cursor = self._conn.execute(text, values)
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]

    def all_in_pages(self, page_size: int, sql: str, **params: Any) -> list[Row]:
        """Like `all`, for lists that can get big. Turso refuses to send more than 10 MB in one answer, so choose
        a page size whose largest possible rows stay below that. The query needs an ORDER BY without ties."""
        rows: list[Row] = []
        while True:
            page = self.all(f"{sql} LIMIT :page_size OFFSET :page_start", page_size=page_size,
                            page_start=len(rows), **params)
            rows += page
            if len(page) < page_size:
                return rows

    def one(self, sql: str, **params: Any) -> Row | None:
        """Run a SELECT and return the first row, or None."""
        rows = self.all(sql, **params)
        return rows[0] if rows else None

    def run(self, sql: str, **params: Any) -> int:
        """Run an INSERT/UPDATE/DELETE and return how many rows it changed."""
        self._require_writable()
        text, values = _to_positional(sql, params)
        return int(self._conn.execute(text, values).rowcount)

    def defer(self, sql: str, **params: Any) -> None:
        """Like `run`, for writes whose row count nobody needs. Turso gets them with the next read or the
        commit, which saves a network round trip each. A constraint error therefore also shows up then."""
        self._require_writable()
        text, values = _to_positional(sql, params)
        if isinstance(self._conn, TursoTransaction):
            self._conn.defer(text, values)
        else:
            self._conn.execute(text, values)

    def _require_writable(self) -> None:
        if self._read_only:
            raise RuntimeError("This transaction is read-only.")

    def after_commit(self, action: Callable[[], None]) -> None:
        """Run `action` only once the transaction has committed (used to publish SSE events)."""
        self._after_commit.append(action)


class Database:
    """Hands out transactions, on Turso or on a local SQLite file."""

    def __init__(self, settings: Settings) -> None:
        self._lock = threading.Lock()
        self._read_lock = threading.Lock()
        self._turso: TursoClient | None = None
        self._conn: Any = None
        self._read_conn: Any = None
        if _is_remote(settings):
            self._turso = TursoClient(settings.database_url, settings.database_auth_token)
        else:
            self._conn = _connect_file(settings.database_url)
        self._migrate()
        if self._turso is None:
            # Reads use their own connection, so they never wait for a write.
            self._read_conn = _connect_file_reader(settings.database_url)

    @contextmanager
    def transaction(self) -> Iterator[Tx]:
        """Commit when the block ends, roll back if it raises."""
        with request_timings.measure("save_queue_ms"):  # waiting for another save on this server
            self._lock.acquire()
        try:
            conn = self._turso.begin() if self._turso else self._conn
            tx = Tx(conn)
            try:
                yield tx
                conn.commit()
            except BaseException:
                conn.rollback()
                raise
        finally:
            self._lock.release()
        for action in tx._after_commit:
            action()

    @contextmanager
    def read_transaction(self) -> Iterator[Tx]:
        """A read-only view for GET requests. Sees every write that has already committed."""
        if self._turso is not None:  # each read has its own connection, so there is nothing to lock
            conn = self._turso.begin(read_only=True)
            try:
                yield Tx(conn, read_only=True)
            finally:
                conn.rollback()
            return
        if self._read_conn is None:  # an in-memory database cannot be opened twice
            with self.transaction() as tx:
                yield tx
            return
        with self._read_lock:
            try:
                yield Tx(self._read_conn, read_only=True)
            finally:
                self._read_conn.rollback()  # end the read snapshot so the next read sees new writes

    def prune(self) -> None:
        """Delete what can never be used again: expired sessions and day-old idempotency keys."""
        with self.transaction() as tx:
            tx.defer("DELETE FROM sessions WHERE expires_at < :n", n=now())
            tx.defer("DELETE FROM idempotency_keys WHERE created_at < :c", c=now(plus_days=-1))

    def close(self) -> None:
        """Every save is already committed, so this only closes connections."""
        if self._turso is not None:
            self._turso.close()

    def _migrate(self) -> None:
        """Apply migrations/NNN_*.sql files that have not run yet, in order. Each one applies fully or not at all."""
        with self.transaction() as tx:
            tx.run("CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY, applied_at TEXT)")
            done = {row["name"] for row in tx.all("SELECT name FROM schema_migrations")}
        for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
            if path.name not in done:
                self._apply_migration(path)
        self._seed_board_rules()

    def _seed_board_rules(self) -> None:
        with self.transaction() as tx:
            _refresh_board_rules(tx)

    def _apply_migration(self, path: Path) -> None:
        with self.transaction() as tx:
            if self._turso is None:
                self._conn.execute("BEGIN")  # the libSQL client would otherwise commit each CREATE on its own
            for statement in _split_statements(path.read_text(encoding="utf-8")):
                tx.defer(statement)
            tx.defer("INSERT INTO schema_migrations VALUES (:name, :applied_at)", name=path.name, applied_at=now())


def _split_statements(script: str) -> list[str]:
    """Split a migration at the semicolons that end a statement, not those inside comments or strings."""
    statements: list[str] = []
    pending = ""
    for piece in re.split(r"(?<=;)", script):
        pending += piece
        if sqlite3.complete_statement(pending):
            statements.append(pending.strip())
            pending = ""
    return statements


def _refresh_board_rules(tx: Tx) -> None:
    """Boards with no rule set get the canned text. Custom text keeps a one-time prepend."""
    from app.rule_sets.upgrade import upgraded_markdown

    for row in tx.all("SELECT id, rule_set FROM boards"):
        current = row["rule_set"] or ""
        new = upgraded_markdown(current)
        if new != current:
            tx.defer(
                """UPDATE boards SET rule_set = :new, rule_set_version = COALESCE(rule_set_version, 1) + 1
                   WHERE id = :id""",
                new=new,
                id=row["id"],
            )


def _is_remote(settings: Settings) -> bool:
    return settings.database_url.startswith(("libsql://", "https://", "http://", "wss://"))


def _connect_file(url: str) -> Any:
    path = url.removeprefix("file:")
    conn = libsql.connect(path)
    if path != ":memory:":
        conn.execute("PRAGMA journal_mode=WAL")  # readers never block the single writer
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _connect_file_reader(url: str) -> Any | None:
    path = url.removeprefix("file:")
    return None if path == ":memory:" else libsql.connect(path)
