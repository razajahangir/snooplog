"""SQL that removes one user. Sessions go with the user row (ON DELETE CASCADE)."""

from app.db import Tx


def delete_idempotency_keys(tx: Tx, user_id: str) -> None:
    tx.defer("DELETE FROM idempotency_keys WHERE user_id = :user_id", user_id=user_id)


def delete_human_actor(tx: Tx, user_id: str) -> None:
    tx.defer("DELETE FROM actors WHERE user_id = :user_id", user_id=user_id)


def delete_user(tx: Tx, user_id: str) -> None:
    tx.defer("DELETE FROM users WHERE id = :user_id", user_id=user_id)
