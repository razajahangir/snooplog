"""SQL for board events an agent has not read yet."""

from app.db import Row, Tx


def updates_after(
    tx: Tx,
    board_id: str,
    after_at: str | None,
    after_id: str | None,
    since: str,
    limit: int,
    exclude_actor_id: str | None = None,
) -> list[Row]:
    """Board events an agent has not read: new cards, moves, comments, and deletes."""
    return tx.all(
        """SELECT events.id, events.at, events.type, events.summary, cards.key AS card_key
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
           ORDER BY events.at, events.id LIMIT :limit""",
        board_id=board_id,
        after_at=after_at,
        after_id=after_id or "",
        since=since,
        limit=limit,
        exclude_actor_id=exclude_actor_id,
    )
