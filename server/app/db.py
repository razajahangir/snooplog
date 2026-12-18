"""Database connection, transactions and the migration runner.

The libSQL client is synchronous and only takes positional parameters. This file hides both:
SQL elsewhere is written with plain `:named` parameters and run through `Tx`. One lock means one
transaction at a time, which matches SQLite's single writer and keeps `claim_card` simple.
"""

import logging
import re
import secrets
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import libsql

from app.config import Settings

log = logging.getLogger("snooplog.db")
Row = dict[str, Any]

MIGRATIONS_DIR = Path(__file__).parent.parent / "migrations"
NAMED_PARAM = re.compile(r"(?<![:\w]):([a-z_][a-z0-9_]*)")


def new_id() -> str:
    """A UUIDv7: a millisecond timestamp then random bits, so ids sort by creation time."""
    value = (int(time.time() * 1000) << 80) | secrets.randbits(80)
    value = (value & ~(0xF << 76)) | (0x7 << 76)  # version 7
    value = (value & ~(0x3 << 62)) | (0x2 << 62)  # RFC 4122 variant
    h = f"{value:032x}"
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:]}"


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

    def one(self, sql: str, **params: Any) -> Row | None:
        """Run a SELECT and return the first row, or None."""
        rows = self.all(sql, **params)
        return rows[0] if rows else None

    def run(self, sql: str, **params: Any) -> int:
        """Run an INSERT/UPDATE/DELETE and return how many rows it changed."""
        if self._read_only:
            raise RuntimeError("This transaction is read-only.")
        text, values = _to_positional(sql, params)
        return int(self._conn.execute(text, values).rowcount)

    def after_commit(self, action: Callable[[], None]) -> None:
        """Run `action` only once the transaction has committed (used to publish SSE events)."""
        self._after_commit.append(action)


class Database:
    """Owns the one connection and hands out transactions."""

    def __init__(self, settings: Settings) -> None:
        self._lock = threading.Lock()
        self._conn = _connect(settings)
        self._remote = _is_remote(settings)
        self._migrate()
        self._push_now = threading.Event()
        self._closing = threading.Event()
        self._sync_thread: threading.Thread | None = None
        if self._remote:
            self._conn.sync()  # push the migrations
            self._sync_thread = threading.Thread(target=self._sync_loop, name="turso-sync", daemon=True)
            self._sync_thread.start()
        # Reads use their own connection to the local copy of the database, so they never wait for a write.
        # A write to Turso can take seconds (every statement is a network round trip) and holds `_lock`.
        self._read_lock = threading.Lock()
        self._read_conn = _connect_reader(settings)

    @contextmanager
    def transaction(self) -> Iterator[Tx]:
        """Commit when the block ends, roll back if it raises."""
        with self._lock:
            tx = Tx(self._conn)
            try:
                yield tx
                self._conn.commit()  # a local write: fast. The copy in Turso is updated in the background.
            except BaseException:
                self._conn.rollback()
                raise
        self._push_now.set()
        for action in tx._after_commit:
            action()

    def prune(self) -> None:
        """Delete what can never be used again: expired sessions and day-old idempotency keys."""
        with self.transaction() as tx:
            tx.run("DELETE FROM sessions WHERE expires_at < :n", n=now())
            tx.run("DELETE FROM idempotency_keys WHERE created_at < :c", c=now(plus_days=-1))

    def _sync_loop(self) -> None:
        """Push local writes to Turso shortly after they happen, and pull other changes once a minute."""
        while not self._closing.is_set():
            self._push_now.wait(timeout=60)
            if self._closing.is_set():
                break
            self._push_now.clear()
            time.sleep(0.3)  # let a burst of writes finish, then send them together
            try:
                with self._lock:
                    self._conn.sync()
            except Exception as error:  # the next write or the next minute tries again
                log.warning("Turso sync failed, will retry: %s", error)

    def close(self) -> None:
        """Send anything not yet in Turso before the process exits."""
        self._closing.set()
        self._push_now.set()
        if self._sync_thread:
            self._sync_thread.join(timeout=5)
        if self._remote:
            with self._lock:
                self._conn.sync()

    @contextmanager
    def read_transaction(self) -> Iterator[Tx]:
        """A read-only view for GET requests. Sees every write that has already committed."""
        if self._read_conn is None:  # an in-memory database cannot be opened twice
            with self.transaction() as tx:
                yield tx
            return
        with self._read_lock:
            try:
                yield Tx(self._read_conn, read_only=True)
            finally:
                self._read_conn.rollback()  # end the read snapshot so the next read sees new writes

    def _migrate(self) -> None:
        """Apply migrations/NNN_*.sql files that have not run yet, in order."""
        self._conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY, applied_at TEXT)")
        done = {row[0] for row in self._conn.execute("SELECT name FROM schema_migrations").fetchall()}
        for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
            if path.name in done:
                continue
            self._conn.executescript(path.read_text())
            self._conn.execute("INSERT INTO schema_migrations VALUES (?1, ?2)", [path.name, now()])
            self._conn.commit()
        self._seed_board_rules()

    def _seed_board_rules(self) -> None:
        """Boards with no rule set get the canned text. Custom text keeps a one-time prepend."""
        cols = {row[1] for row in self._conn.execute("PRAGMA table_info(boards)").fetchall()}
        if "rule_set" not in cols:
            return
        from app.rule_set import DEFAULT_RULE_SET, RULE_MARKER

        changed = False
        for row in self._conn.execute("SELECT id, rule_set FROM boards").fetchall():
            current = row[1] or ""
            if RULE_MARKER in current:
                continue
            new = DEFAULT_RULE_SET if not current.strip() else f"{DEFAULT_RULE_SET}\n\n{current}"
            self._conn.execute(
                "UPDATE boards SET rule_set = ?, rule_set_version = COALESCE(rule_set_version, 1) + 1 WHERE id = ?",
                [new, row[0]],
            )
            changed = True
        if changed:
            self._conn.commit()


def _is_remote(settings: Settings) -> bool:
    return settings.database_url.startswith(("libsql://", "https://", "wss://"))


def _connect_reader(settings: Settings) -> Any | None:
    """A second connection used only for reads: the Turso replica file, or the same SQLite file."""
    url = settings.database_url
    if url.startswith(("libsql://", "https://", "wss://")):
        return libsql.connect(settings.replica_path)
    path = url.removeprefix("file:")
    return None if path == ":memory:" else libsql.connect(path)


def _connect(settings: Settings) -> Any:
    """Open Turso as a local database that syncs with it, or a plain local SQLite file.

    `offline=True` makes writes land in the local file at once; `Database` pushes them to Turso in the
    background. Without it, every statement of a write is a network round trip, and the libSQL client holds
    Python's GIL while it waits, which freezes the whole server for seconds per write.
    """
    url = settings.database_url
    if url.startswith(("libsql://", "https://", "wss://")):
        conn = libsql.connect(
            settings.replica_path, sync_url=url, auth_token=settings.database_auth_token, offline=True
        )
        conn.sync()  # pull what is already in Turso
    else:
        path = url.removeprefix("file:")
        conn = libsql.connect(path)
        if path != ":memory:":
            conn.execute("PRAGMA journal_mode=WAL")  # readers never block the single writer
    conn.execute("PRAGMA foreign_keys=ON")
    return conn
