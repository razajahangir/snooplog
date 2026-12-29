"""SQL the live stream uses to find the latest event id and the recent trail."""

from app.db import Row, Tx


def max_event_id(tx: Tx, board_id: str) -> Row | None:
    return tx.one("SELECT MAX(id) AS id FROM events WHERE board_id = :board_id", board_id=board_id)


def events_after(tx: Tx, board_id: str, after_id: str, limit: int) -> list[Row]:
    return tx.all(
        "SELECT * FROM events WHERE board_id = :board_id AND id > :after_id ORDER BY id DESC LIMIT :limit",
        board_id=board_id,
        after_id=after_id,
        limit=limit,
    )
