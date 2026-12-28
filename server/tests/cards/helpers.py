"""Shared helpers for card tests."""

from app.boards import service as boards
from app.db import Database


def event_types(db: Database, board_id: str) -> list[str]:
    with db.transaction() as tx:
        return [event.type for event in reversed(boards.list_events(tx, board_id))]
