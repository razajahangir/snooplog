"""Pruning old rows, and commits that fail."""

from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from app.db import Database
from app.turso_http import TursoTransaction
from tests.conftest import World


def test_prune_removes_only_expired_rows(db: Database, world: World) -> None:
    session = "INSERT INTO sessions (id, user_id, created_at, expires_at) VALUES ('old', :user_id, 'x', :at)"
    key = "INSERT INTO idempotency_keys (user_id, key, resource_id, created_at) VALUES (:user_id, :key, 'r', :at)"
    with db.transaction() as tx:
        tx.run(session, user_id=world.user_id, at="2000-01-01T00:00:00Z")
        tx.run(key, user_id=world.user_id, key="old", at="2000-01-01T00:00:00Z")
        tx.run(key, user_id=world.user_id, key="new", at="2999-01-01T00:00:00Z")
    db.prune()
    with db.read_transaction() as tx:
        assert tx.one("SELECT 1 AS present FROM sessions WHERE id = 'old'") is None
        live = tx.one("SELECT 1 AS present FROM sessions WHERE user_id = :user_id", user_id=world.user_id)
        assert live is not None  # the live one
        assert tx.one("SELECT 1 AS present FROM idempotency_keys WHERE key = 'old'") is None
        assert tx.one("SELECT 1 AS present FROM idempotency_keys WHERE key = 'new'") is not None


@pytest.mark.anyio
async def test_failed_commit_is_never_reported_as_saved(
    app: FastAPI, db: Database, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(*_failing_commit(db))
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://test", cookies={"sl_session": world.cookie}
    ) as client:
        response = await client.patch(f"/api/cards/{world.card_ids[0]}", json={"title": "Not saved"})
    assert response.status_code == 500
    with db.read_transaction() as tx:
        row = tx.one("SELECT title FROM cards WHERE id = :id", id=world.card_ids[0])
    assert row == {"title": "First card"}


def _failing_commit(db: Database) -> tuple[Any, str, Any]:
    """The object, attribute and replacement that make this database's next commits fail."""

    def fail(*_: Any) -> None:
        raise RuntimeError("commit failed")

    if db._conn is None:
        return TursoTransaction, "commit", fail

    class CommitFails:
        """The real connection, except that commit raises."""

        commit = fail

        def __init__(self, connection: Any) -> None:
            self._connection = connection

        def __getattr__(self, name: str) -> Any:
            return getattr(self._connection, name)

    return db, "_conn", CommitFails(db._conn)


def test_a_failing_migration_leaves_nothing_behind(
    db: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    migration = "CREATE TABLE half_done (id TEXT);\nINSERT INTO no_such_table VALUES ('a; b');\n"
    (tmp_path / "999_broken.sql").write_text(migration)
    monkeypatch.setattr("app.db.MIGRATIONS_DIR", tmp_path)
    with pytest.raises(Exception, match="no_such_table"):
        db._migrate()
    with db.read_transaction() as tx:
        assert tx.one("SELECT 1 AS present FROM sqlite_master WHERE name = 'half_done'") is None
        assert tx.one("SELECT 1 AS present FROM schema_migrations WHERE name = '999_broken.sql'") is None
