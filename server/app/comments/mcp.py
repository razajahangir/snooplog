"""MCP tools for comments."""

from typing import Annotated, Any

from pydantic import AfterValidator, Field

from app.cards.agent_cards import find_card_for_agent
from app.cards.models import CommentResult
from app.cards.service import get_card
from app.comments.models import CommentKind
from app.comments.service import add_comment as store_comment
from app.comments.service import recent_comments
from app.db import Tx
from app.keys.models import ApiKey
from app.keys.service import mark_comments_read
from app.limits import COMMENT_BODY_MAX
from app.mcp.tools import tool
from app.safe_input import check_safe_text

CommentBody = Annotated[str, Field(min_length=1, max_length=COMMENT_BODY_MAX), AfterValidator(check_safe_text)]
OptionalSafeReason = Annotated[
    str | None,
    AfterValidator(lambda value: check_safe_text(value) if value is not None else value),
]


@tool
def add_comment(
    tx: Tx,
    agent: ApiKey,
    key: str,
    body: CommentBody,
    kind: CommentKind = "message",
    reason: OptionalSafeReason = None,
) -> Any:
    """Comment on a card. Use kind 'blocker' for a question (it moves an In progress card to Blocked) or
    'decision' with a one-line `reason`."""
    card = find_card_for_agent(tx, agent, key)
    store_comment(tx, card.id, agent.actor_id, body, kind, reason)
    updated = get_card(tx, card.id)
    return CommentResult(key=updated.key, kind=kind, status=updated.lane_id)


@tool
def get_recent_comments(tx: Tx, agent: ApiKey, key: str, n: int = 2) -> Any:
    """The last `n` comments on a card, oldest first. Reading them marks them as read."""
    card = find_card_for_agent(tx, agent, key)
    recent = recent_comments(tx, card.id, max(1, min(n, 50)))
    if recent:
        mark_comments_read(tx, agent.id, card.id, recent[-1].id)
    return recent
