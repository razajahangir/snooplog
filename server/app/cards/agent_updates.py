"""Board changes an agent has not read yet: new cards, moves, and comments."""

from app.cards import update_queries
from app.cards.models import BoardUpdate
from app.db import Tx
from app.keys.models import ApiKey

MAX_UPDATES = 50
UPDATE_TYPES_NOTE = "new cards, moves, comments, and deletes"


def updates_for_agent(tx: Tx, key: ApiKey) -> list[BoardUpdate]:
    """Events since this key last called `get_updates`, oldest first. Caps at 50."""
    cursor = _cursor(tx, key.id)
    rows = update_queries.updates_after(
        tx, key.board_id, cursor[0], cursor[1], key.created_at, MAX_UPDATES,
        int(key.all_labels), key.id,
    )
    if rows:
        _save_cursor(tx, key.id, rows[-1]["at"], rows[-1]["id"])
    return [
        BoardUpdate(at=row["at"], type=row["type"], key=row["card_key"], heading=row["summary"])
        for row in rows
    ]


def has_unread_updates(tx: Tx, key: ApiKey) -> bool:
    """True when someone else changed the board since this key last called `get_updates`."""
    cursor = _cursor(tx, key.id)
    rows = update_queries.updates_after(
        tx, key.board_id, cursor[0], cursor[1], key.created_at, 1,
        int(key.all_labels), key.id, exclude_actor_id=key.actor_id,
    )
    return bool(rows)


def _cursor(tx: Tx, key_id: str) -> tuple[str | None, str | None]:
    row = tx.one(
        """SELECT last_event_at, last_event_id FROM read_cursors
           WHERE api_key_id = :key_id AND card_id IS NULL""",
        key_id=key_id,
    )
    if row is None:
        return None, None
    return row["last_event_at"], row["last_event_id"]


def _save_cursor(tx: Tx, key_id: str, at: str, event_id: str) -> None:
    tx.defer(
        """INSERT INTO read_cursors (api_key_id, card_id, last_event_at, last_event_id)
           VALUES (:key_id, NULL, :at, :event_id)
           ON CONFLICT (api_key_id, ifnull(card_id, '')) DO UPDATE
           SET last_event_at = :at, last_event_id = :event_id""",
        key_id=key_id,
        at=at,
        event_id=event_id,
    )
