"""Deleting an account."""

from app.account import queries
from app.boards import service as boards
from app.db import Tx


def delete_account(tx: Tx, user_id: str) -> None:
    """Delete the user and everything they own. Cannot be undone.

    Boards go first: their comments and events point at the user's actor, which must outlive them.
    """
    for board in boards.list_boards(tx, user_id):
        boards.delete_board(tx, board.id, user_id)
    queries.delete_idempotency_keys(tx, user_id)
    queries.delete_human_actor(tx, user_id)
    queries.delete_user(tx, user_id)
