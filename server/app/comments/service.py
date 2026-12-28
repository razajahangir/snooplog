"""Comments on cards. Blockers move cards between In progress and Blocked; decisions carry a reason."""

from app.cards.service import assert_claim_allows_write, get_card, move_card
from app.comments import queries
from app.comments.errors import CommentNotFound, NotABlocker
from app.comments.models import Comment, CommentKind
from app.db import Row, Tx, new_id, now
from app.events import record_event
from app.limits import COMMENT_BODY_MAX, COMMENT_REASON_MAX, require_max_chars
from app.safe_input import require_safe_text


def row_to_comment(row: Row) -> Comment:
    return Comment(
        id=row["id"], card_id=row["card_id"], actor_id=row["actor_id"], body=row["body"],
        created_at=row["created_at"], kind=row["kind"], pinned=row["kind"] == "decision",
        reason=row["reason"], resolved_at=row["resolved_at"], resolved_by=row["resolved_by"],
    )  # fmt: skip


def list_comments(tx: Tx, card_id: str) -> list[Comment]:
    """Oldest first."""
    return [row_to_comment(row) for row in queries.comments_for_card(tx, card_id)]


def list_board_comments(tx: Tx, board_id: str) -> list[Comment]:
    """Every comment on a board in one query (the web app used to ask once per card)."""
    return [row_to_comment(row) for row in queries.comments_for_board(tx, board_id)]


def add_comment(tx: Tx, card_id: str, actor_id: str, body: str, kind: CommentKind, reason: str | None) -> Comment:
    """Store a comment and its trail event. A blocker on an In progress card moves it to Blocked."""
    require_max_chars(body, COMMENT_BODY_MAX, "Comment body")
    require_safe_text(body, "Comment body")
    if kind != "decision":
        reason = None
    elif reason:
        require_max_chars(reason, COMMENT_REASON_MAX, "Comment reason")
        require_safe_text(reason, "Comment reason")
    card = get_card(tx, card_id)
    assert_claim_allows_write(tx, card, actor_id)
    comment_id = new_id()
    queries.insert_comment(tx, comment_id, card_id, actor_id, body, kind, reason, now())
    summary = f"commented on {card.key}" if kind == "message" else body[:140]
    event_type = "comment" if kind == "message" else kind
    record_event(
        tx, card.board_id, actor_id, event_type, summary, card_id=card_id, comment_id=comment_id, reason=reason
    )
    # A blocker moves the lane only when the claiming agent posts it on In progress.
    # In Review it stays a thread item. Humans may still comment on a claimed card.
    if kind == "blocker" and card.lane_id == "in_progress" and card.claimed_by == actor_id:
        move_card(tx, card_id, "blocked", actor_id, reason="Blocker raised")
    return get_comment(tx, comment_id)


def resolve_comment(tx: Tx, comment_id: str, actor_id: str) -> Comment:
    """Mark a blocker resolved. When it was the last open blocker on a Blocked card, the card resumes."""
    comment = get_comment(tx, comment_id)
    if comment.kind != "blocker":
        raise NotABlocker()
    if comment.resolved_at is not None:
        return comment  # resolving twice keeps the first resolution
    queries.mark_resolved(tx, comment_id, now(), actor_id)
    card = get_card(tx, comment.card_id)
    record_event(
        tx, card.board_id, actor_id, "blocker_resolved", f"resolved a blocker on {card.key}",
        card_id=card.id, comment_id=comment_id,
    )  # fmt: skip
    still_open = queries.open_blocker_exists(tx, card.id)
    if card.lane_id == "blocked" and still_open is None:
        move_card(tx, card.id, "in_progress", actor_id, reason="Blocker resolved")
    return get_comment(tx, comment_id)


def get_comment(tx: Tx, comment_id: str) -> Comment:
    row = queries.comment_by_id(tx, comment_id)
    if row is None:
        raise CommentNotFound()
    return row_to_comment(row)


def require_owned_comment(tx: Tx, comment_id: str, user_id: str) -> None:
    """404 unless the comment is on a card of one of this user's boards."""
    if queries.comment_owned_by(tx, comment_id, user_id) is None:
        raise CommentNotFound()


def recent_comments(tx: Tx, card_id: str, count: int) -> list[Comment]:
    """The last `count` comments, oldest first."""
    rows = queries.recent_comments_for_card(tx, card_id, count)
    return [row_to_comment(row) for row in reversed(rows)]
