"""SQL for comments."""

from app.db import Row, Tx


def comments_for_card(tx: Tx, card_id: str) -> list[Row]:
    return tx.all_in_pages(
        200,
        "SELECT * FROM comments WHERE card_id = :card_id ORDER BY created_at, id",
        card_id=card_id,
    )


def recent_comments_for_card(tx: Tx, card_id: str, count: int) -> list[Row]:
    return tx.all(
        """SELECT * FROM comments WHERE card_id = :card_id
           ORDER BY created_at DESC, id DESC LIMIT :count""",
        card_id=card_id,
        count=count,
    )


def comments_for_board(tx: Tx, board_id: str) -> list[Row]:
    return tx.all_in_pages(
        200,
        """SELECT comments.* FROM comments JOIN cards ON cards.id = comments.card_id
           WHERE cards.board_id = :board_id ORDER BY comments.created_at, comments.id""",
        board_id=board_id,
    )


def insert_comment(
    tx: Tx,
    comment_id: str,
    card_id: str,
    actor_id: str,
    body: str,
    kind: str,
    reason: str | None,
    created_at: str,
) -> None:
    tx.defer(
        """INSERT INTO comments (id, card_id, actor_id, body, kind, reason, created_at)
           VALUES (:id, :card_id, :actor_id, :body, :kind, :reason, :created_at)""",
        id=comment_id,
        card_id=card_id,
        actor_id=actor_id,
        body=body,
        kind=kind,
        reason=reason,
        created_at=created_at,
    )


def mark_resolved(tx: Tx, comment_id: str, resolved_at: str, actor_id: str) -> None:
    tx.defer(
        "UPDATE comments SET resolved_at = :resolved_at, resolved_by = :actor_id WHERE id = :id",
        resolved_at=resolved_at,
        actor_id=actor_id,
        id=comment_id,
    )


def open_blocker_exists(tx: Tx, card_id: str) -> Row | None:
    return tx.one(
        "SELECT 1 AS present FROM comments WHERE card_id = :card_id AND kind = 'blocker' AND resolved_at IS NULL",
        card_id=card_id,
    )


def comment_by_id(tx: Tx, comment_id: str) -> Row | None:
    return tx.one("SELECT * FROM comments WHERE id = :id", id=comment_id)


def comment_owned_by(tx: Tx, comment_id: str, user_id: str) -> Row | None:
    return tx.one(
        """SELECT 1 AS present FROM comments
           JOIN cards ON cards.id = comments.card_id
           JOIN boards ON boards.id = cards.board_id
           WHERE comments.id = :id AND boards.owner_id = :user_id""",
        id=comment_id,
        user_id=user_id,
    )
