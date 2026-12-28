"""Prune removes only expired sessions and day-old idempotency keys."""

from app.db import Database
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
