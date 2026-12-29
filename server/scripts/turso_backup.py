"""Copies a Turso database to a compressed SQLite file, and copies such a file into an empty database.

    uv run python -m scripts.turso_backup backup ~/snooplog-backups
    uv run python -m scripts.turso_backup restore ~/snooplog-backups/snooplog-20270101T030000Z.db.gz

The database comes from BACKUP_DATABASE_URL and BACKUP_AUTH_TOKEN, or RESTORE_DATABASE_URL and
RESTORE_AUTH_TOKEN. They have their own names so that a restore can never hit the live database by accident.
A backup holds email addresses, so only its owner may read it. Keep it out of Git and out of CI.
"""

import argparse
import gzip
import os
import shutil
import sqlite3
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.turso_http import TursoClient, TursoTransaction

FILE_PREFIX = "snooplog-"
FILE_SUFFIX = ".db.gz"
MAX_PAGE_BYTES = 4_000_000  # Turso refuses answers and requests above roughly 10 MB
SCHEMA = """SELECT type, name, sql FROM sqlite_master WHERE sql IS NOT NULL
            AND name NOT LIKE 'sqlite_%' AND name NOT LIKE 'libsql_%'
            ORDER BY CASE type WHEN 'table' THEN 0 ELSE 1 END, rowid"""


class BackupFailed(Exception):
    pass


def back_up(client: TursoClient, folder: Path, keep_days: int) -> Path:
    """Write one checked backup, then delete backups older than `keep_days`."""
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    name = f"{FILE_PREFIX}{datetime.now(UTC):%Y%m%dT%H%M%SZ}{FILE_SUFFIX}"
    with tempfile.TemporaryDirectory(dir=folder, prefix=".unfinished-") as work:  # readable by the owner only
        plain, packed = Path(work) / "copy.db", Path(work) / name
        _copy_to_file(client, plain)
        with plain.open("rb") as source, gzip.open(packed, "wb") as target:
            shutil.copyfileobj(source, target)
        packed.chmod(0o600)
        packed.replace(folder / name)
    _delete_old_backups(folder, keep_days)
    return folder / name


def restore(client: TursoClient, backup: Path) -> dict[str, int]:
    """Fill an empty database from a backup. Returns the number of rows per table."""
    with tempfile.TemporaryDirectory() as work:
        plain = Path(work) / "copy.db"
        with gzip.open(backup, "rb") as source, plain.open("wb") as target:
            shutil.copyfileobj(source, target)
        with sqlite3.connect(plain) as file:
            _check_file(file)
            _copy_from_file(file, client)
            expected = _counts(file)
        file.close()
    restored = _remote_counts(client, list(expected))
    if restored != expected:
        raise BackupFailed(f"Row counts differ. Backup: {expected}. Restored: {restored}.")
    return expected


def _copy_to_file(client: TursoClient, path: Path) -> None:
    transaction = client.begin(read_only=True)  # one transaction, so every table is from the same moment
    try:
        schema = transaction.execute(SCHEMA, []).rows
        with sqlite3.connect(path) as file:
            for kind, name, sql in schema:
                file.execute(sql)
                if kind == "table":
                    _copy_table_to_file(transaction, file, name)
            _check_file(file)
            copied = _counts(file)
        file.close()
        for table, count in copied.items():
            found = transaction.execute(f'SELECT COUNT(*) FROM "{table}"', []).rows[0][0]
            if found != count:
                raise BackupFailed(f"{table} has {found} rows, but {count} were copied.")
    finally:
        transaction.rollback()


def _copy_table_to_file(transaction: TursoTransaction, file: sqlite3.Connection, table: str) -> None:
    columns = [row[1] for row in file.execute(f'PRAGMA table_info("{table}")')]
    size = " + ".join(f'COALESCE(LENGTH(CAST("{column}" AS BLOB)), 0)' for column in columns)
    last_rowid = -(2**63)
    while True:
        # Take rows until they add up to a full page, and always at least one.
        page = transaction.execute(
            f"""SELECT * FROM (
                    SELECT rowid AS copied_rowid, *, SUM({size}) OVER (ORDER BY rowid) - ({size}) AS bytes_before
                    FROM (SELECT rowid, * FROM "{table}" WHERE rowid > ?1 ORDER BY rowid LIMIT 500)
                ) WHERE bytes_before < ?2""",
            [last_rowid, MAX_PAGE_BYTES],
        ).rows
        if not page:
            return
        marks = ", ".join("?" * (len(columns) + 1))
        names = ", ".join(f'"{column}"' for column in columns)
        # Column 0 is our rowid, 1 is the inner query's copy of it, and the last is the running size.
        file.executemany(
            f'INSERT INTO "{table}" (rowid, {names}) VALUES ({marks})', [(row[0], *row[2:-1]) for row in page]
        )
        last_rowid = page[-1][0]


def _copy_from_file(file: sqlite3.Connection, client: TursoClient) -> None:
    transaction = client.begin()
    if transaction.execute(SCHEMA, []).rows:
        transaction.rollback()
        raise BackupFailed("The database is not empty. Restore into a new one.")
    transaction.rollback()
    schema = file.execute(SCHEMA).fetchall()
    for tables_first in (True, False):
        transaction = client.begin()
        for kind, _name, sql in schema:
            if (kind == "table") == tables_first:
                transaction.defer(sql, [])
        transaction.commit()
        if tables_first:
            for table in _tables_parents_first(file):
                _copy_table_from_file(file, client, table)


def _copy_table_from_file(file: sqlite3.Connection, client: TursoClient, table: str) -> None:
    columns = [row[1] for row in file.execute(f'PRAGMA table_info("{table}")')]
    names = ", ".join(f'"{column}"' for column in columns)
    marks = ", ".join(f"?{number}" for number in range(1, len(columns) + 2))
    transaction, size = client.begin(), 0
    for row in file.execute(f'SELECT rowid, * FROM "{table}" ORDER BY rowid'):
        transaction.defer(f'INSERT INTO "{table}" (rowid, {names}) VALUES ({marks})', list(row))
        size += 200 + sum(_stored_size(value) for value in row)
        if size >= MAX_PAGE_BYTES:
            transaction.commit()
            transaction, size = client.begin(), 0
    transaction.commit()


def _tables_parents_first(file: sqlite3.Connection) -> list[str]:
    """Foreign keys are checked while restoring, so a table comes after the ones it points at."""
    waiting = {
        table: {row[2] for row in file.execute(f'PRAGMA foreign_key_list("{table}")')} - {table}
        for table in _counts(file)
    }
    ordered: list[str] = []
    while waiting:
        ready = [table for table, parents in waiting.items() if parents <= set(ordered)]
        if not ready:
            raise BackupFailed(f"These tables point at each other: {sorted(waiting)}")
        ordered += ready
        for table in ready:
            del waiting[table]
    return ordered


def _check_file(file: sqlite3.Connection) -> None:
    if file.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise BackupFailed("The copy is damaged.")
    counts = _counts(file)
    if not counts.get("schema_migrations") or "boards" not in counts:
        raise BackupFailed("This is not a Snooplog database, or it is empty.")


def _counts(file: sqlite3.Connection) -> dict[str, int]:
    tables = [name for kind, name, _sql in file.execute(SCHEMA).fetchall() if kind == "table"]
    return {table: file.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0] for table in tables}


def _remote_counts(client: TursoClient, tables: list[str]) -> dict[str, int]:
    transaction = client.begin(read_only=True)
    try:
        return {table: transaction.execute(f'SELECT COUNT(*) FROM "{table}"', []).rows[0][0] for table in tables}
    finally:
        transaction.rollback()


def _stored_size(value: Any) -> int:
    return len(value.encode()) if isinstance(value, str) else len(value) if isinstance(value, bytes) else 8


def _delete_old_backups(folder: Path, keep_days: int) -> None:
    for old in folder.glob(f"{FILE_PREFIX}*{FILE_SUFFIX}"):
        if old.stat().st_mtime < time.time() - keep_days * 86400:
            old.unlink()


def _client(prefix: str) -> TursoClient:
    url = os.environ.get(f"{prefix}_DATABASE_URL", "")
    if not url:
        raise BackupFailed(f"Set {prefix}_DATABASE_URL and {prefix}_AUTH_TOKEN.")
    return TursoClient(url, os.environ.get(f"{prefix}_AUTH_TOKEN", ""))


def main() -> int:
    parser = argparse.ArgumentParser(description="Back up or restore the Turso database.")
    commands = parser.add_subparsers(dest="command", required=True)
    backup_command = commands.add_parser("backup")
    backup_command.add_argument("folder", type=Path)
    backup_command.add_argument("--keep-days", type=int, default=30, help="delete older backups (default: 30)")
    commands.add_parser("restore").add_argument("file", type=Path)
    arguments = parser.parse_args()
    try:
        if arguments.command == "backup":
            path = back_up(_client("BACKUP"), arguments.folder, arguments.keep_days)
            print(f"Saved {path} ({path.stat().st_size:,} bytes)")
        else:
            counts = restore(_client("RESTORE"), arguments.file)
            print(f"Restored {sum(counts.values()):,} rows in {len(counts)} tables. Every table matches the backup.")
    except Exception as error:
        print(f"FAILED: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
