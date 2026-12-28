"""SQL for board events an agent has not read yet."""

from app.cards.queries import IN_KEY_SCOPE
from app.db import Row, Tx


def updates_after(
    tx: Tx,
    board_id: str,
    after_at: str | None,
    after_id: str | None,
    since: str,
    limit: int,
    all_labels: int,
    key_id: str,
    exclude_actor_id: str | None = None,
) -> list[Row]:
    """Board events an agent has not read: new cards, moves, comments, and deletes.

    The label filter is in SQL so LIMIT applies after scope. Out-of-scope rows do not
    fill the page or stall the cursor. Scoped keys skip deletes (the card row is gone).
    """
    return tx.all(
        f"""SELECT events.id, events.at, events.type, events.summary, cards.key AS card_key
           FROM events LEFT JOIN cards ON cards.id = events.card_id
           WHERE events.board_id = :board_id
             AND events.type IN ('card_created', 'card_moved', 'comment', 'blocker', 'decision',
                                 'blocker_resolved', 'card_deleted')
             AND events.at >= :since
             AND (:exclude_actor_id IS NULL OR events.actor_id <> :exclude_actor_id)
             AND (
               :after_at IS NULL
               OR events.at > :after_at
               OR (events.at = :after_at AND events.id > :after_id)
             )
             AND (
               :all_labels = 1
               OR (cards.id IS NOT NULL AND {IN_KEY_SCOPE})
             )
           ORDER BY events.at, events.id LIMIT :limit""",
        board_id=board_id,
        after_at=after_at,
        after_id=after_id or "",
        since=since,
        limit=limit,
        exclude_actor_id=exclude_actor_id,
        all_labels=all_labels,
        key_id=key_id,
    )
