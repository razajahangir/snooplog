"""Comments on cards. Blockers move cards between In progress and Blocked; decisions carry a reason."""

from app.db import Tx, new_id, now
from app.events import record_event
from app.limits import COMMENT_BODY_MAX, require_max_chars
from app.models import AppError, Comment, CommentKind
from app.safe_input import require_safe_text
from app.services.cards import assert_claim_allows_write, get_card, move_card, row_to_comment


def list_comments(tx: Tx, card_id: str) -> list[Comment]:
    """Oldest first."""
    rows = tx.all("SELECT * FROM comments WHERE card_id = :c ORDER BY created_at, id", c=card_id)
    return [row_to_comment(row) for row in rows]


def list_board_comments(tx: Tx, board_id: str) -> list[Comment]:
    """Every comment on a board in one query (the web app used to ask once per card)."""
    rows = tx.all(
        """SELECT m.* FROM comments m JOIN cards c ON c.id = m.card_id
           WHERE c.board_id = :b ORDER BY m.created_at, m.id""",
        b=board_id,
    )  # fmt: skip
    return [row_to_comment(row) for row in rows]


def add_comment(tx: Tx, card_id: str, actor_id: str, body: str, kind: CommentKind, reason: str | None) -> Comment:
    """Store a comment and its trail event. A blocker on an In progress card moves it to Blocked."""
    require_max_chars(body, COMMENT_BODY_MAX, "Comment body")
    require_safe_text(body, "Comment body")
    if kind != "decision":
        reason = None
    elif reason:
        require_safe_text(reason, "Comment reason")
    card = get_card(tx, card_id)
    assert_claim_allows_write(tx, card, actor_id)
    comment_id = new_id()
    tx.run(
        """INSERT INTO comments (id, card_id, actor_id, body, kind, reason, created_at)
           VALUES (:id, :card, :actor, :body, :kind, :reason, :at)""",
        id=comment_id, card=card_id, actor=actor_id, body=body, kind=kind, reason=reason, at=now(),
    )  # fmt: skip
    summary = f"commented on {card.key}" if kind == "message" else body[:140]
    event_type = "comment" if kind == "message" else kind
    record_event(
        tx,
        card.board_id,
        actor_id,
        event_type,
        summary,
        card_id=card_id,
        comment_id=comment_id,
        reason=reason,
    )
    # A blocker moves the lane only when the claiming agent posts it on In progress.
    # In Review it stays a thread item. A human cannot post on a claimed card at all.
    if kind == "blocker" and card.lane_id == "in_progress" and card.claimed_by == actor_id:
        move_card(tx, card_id, "blocked", actor_id, reason="Blocker raised")
    return get_comment(tx, comment_id)


def resolve_comment(tx: Tx, comment_id: str, actor_id: str) -> Comment:
    """Mark a blocker resolved. When it was the last open blocker on a Blocked card, the card resumes."""
    comment = get_comment(tx, comment_id)
    if comment.kind != "blocker":
        raise AppError("not_a_blocker", "Only blockers can be resolved.", 400)
    if comment.resolved_at is not None:
        return comment  # resolving twice keeps the first resolution
    tx.run(
        "UPDATE comments SET resolved_at = :t, resolved_by = :a WHERE id = :id",
        t=now(),
        a=actor_id,
        id=comment_id,
    )
    card = get_card(tx, comment.card_id)
    record_event(
        tx, card.board_id, actor_id, "blocker_resolved", f"resolved a blocker on {card.key}",
        card_id=card.id, comment_id=comment_id,
    )  # fmt: skip
    still_open = tx.one(
        "SELECT 1 AS x FROM comments WHERE card_id = :c AND kind = 'blocker' AND resolved_at IS NULL",
        c=card.id,
    )
    if card.lane_id == "blocked" and still_open is None:
        move_card(tx, card.id, "in_progress", actor_id, reason="Blocker resolved")
    return get_comment(tx, comment_id)


def get_comment(tx: Tx, comment_id: str) -> Comment:
    row = tx.one("SELECT * FROM comments WHERE id = :id", id=comment_id)
    if row is None:
        raise AppError("not_found", "Comment not found.", 404)
    return row_to_comment(row)


def require_owned_comment(tx: Tx, comment_id: str, user_id: str) -> None:
    """404 unless the comment is on a card of one of this user's boards."""
    row = tx.one(
        """SELECT 1 AS x FROM comments m JOIN cards c ON c.id = m.card_id JOIN boards b ON b.id = c.board_id
           WHERE m.id = :id AND b.owner_id = :u""",
        id=comment_id, u=user_id,
    )  # fmt: skip
    if row is None:
        raise AppError("not_found", "Comment not found.", 404)
