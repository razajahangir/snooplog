"""SQL the live stream uses to find the latest event id and the recent trail."""

from app.db import Row, Tx


def max_event_id(tx: Tx, board_id: str) -> Row | None:
    return tx.one("SELECT MAX(id) AS id FROM events WHERE board_id = :board_id", board_id=board_id)


def recent_events(tx: Tx, board_id: str, limit: int) -> list[Row]:
    return tx.all(
        "SELECT * FROM events WHERE board_id = :board_id ORDER BY id DESC LIMIT :limit",
        board_id=board_id,
        limit=limit,
    )
