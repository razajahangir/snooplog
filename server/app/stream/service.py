"""Read the latest event id and the recent trail for one board."""

from app.boards.models import TrailEvent
from app.boards.service import row_to_event
from app.db import Database, Tx
from app.stream import queries

RECENT = 50


def latest_event_id(tx: Tx, board_id: str) -> str:
    row = queries.max_event_id(tx, board_id)
    return str(row["id"]) if row and row["id"] else ""


def newest_events(db: Database, board_id: str) -> list[TrailEvent]:
    with db.read_transaction() as tx:
        rows = queries.recent_events(tx, board_id, RECENT)
        return [row_to_event(row) for row in reversed(rows)]
