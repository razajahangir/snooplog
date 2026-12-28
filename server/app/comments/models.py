"""Comment shapes for REST and MCP."""

from typing import Annotated, Literal

from pydantic import AfterValidator, Field

from app.limits import COMMENT_BODY_MAX, COMMENT_REASON_MAX
from app.safe_input import check_safe_text
from app.wire import Api

CommentKind = Literal["message", "blocker", "decision"]


class Comment(Api):
    id: str
    card_id: str
    actor_id: str
    body: str
    created_at: str
    kind: CommentKind
    pinned: bool  # a decision is "pinned"; this is derived, never stored
    reason: str | None
    resolved_at: str | None
    resolved_by: str | None


class CommentCreate(Api):
    body: Annotated[str, Field(min_length=1, max_length=COMMENT_BODY_MAX), AfterValidator(check_safe_text)]
    kind: CommentKind = "message"
    reason: Annotated[
        str | None,
        Field(default=None, max_length=COMMENT_REASON_MAX),
        AfterValidator(lambda value: check_safe_text(value) if value is not None else value),
    ] = None
