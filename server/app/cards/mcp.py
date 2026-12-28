"""MCP tools for cards."""

from typing import Annotated, Any

from pydantic import AfterValidator, Field

from app.cards import agent_cards
from app.cards.models import CardLink, NewAgentCard, Status
from app.db import Tx
from app.keys.models import ApiKey
from app.limits import CARD_DESCRIPTION_MAX
from app.mcp.tools import tool
from app.plans.service import latest_section_ids
from app.safe_input import check_safe_text

OptionalCardDescription = Annotated[
    str | None,
    Field(default=None, max_length=CARD_DESCRIPTION_MAX),
    AfterValidator(lambda value: check_safe_text(value) if value is not None else value),
]
OptionalSafeReason = Annotated[
    str | None, AfterValidator(lambda value: check_safe_text(value) if value is not None else value)
]


@tool
def create_cards(tx: Tx, agent: ApiKey, cards: list[NewAgentCard]) -> Any:
    """Create up to 25 cards in Backlog from plan sections. Repeating a call never makes duplicates
    (same plan_section_id + title). `module` and `labels` are names."""
    section_ids = latest_section_ids(tx, agent.board_id)
    return agent_cards.create_cards_for_agent(tx, agent, cards, section_ids)


@tool
def list_cards(tx: Tx, agent: ApiKey, status: Status | None = None, limit: int = 25) -> Any:
    """Cards this key may see, optionally in one status. Skip cards with blocked_by_dependencies = true."""
    return agent_cards.list_cards_for_agent(tx, agent, status, limit)


@tool
def get_card(tx: Tx, agent: ApiKey, key: str) -> Any:
    """One card by key (e.g. SL-3): brief, acceptance, links, dependencies with status, and the last 2 comments."""
    return agent_cards.get_card_for_agent(tx, agent, key)


@tool
def claim_card(tx: Tx, agent: ApiKey, key: str) -> Any:
    """Claim a card. Only In progress. claimed=false if the card is in another lane, held, or waiting."""
    return agent_cards.claim_card_for_agent(tx, agent, key)


@tool
def release_card(tx: Tx, agent: ApiKey, key: str) -> Any:
    """Release a card you claimed. released=false if you do not hold it."""
    return agent_cards.release_card_for_agent(tx, agent, key)


@tool
def tick_acceptance(tx: Tx, agent: ApiKey, key: str, item_id: str, done: bool = True) -> Any:
    """Tick or untick one acceptance item by id. In progress (the claimer) or Review."""
    return agent_cards.tick_acceptance_for_agent(tx, agent, key, item_id, done)


@tool
def get_card_events(tx: Tx, agent: ApiKey, key: str, n: int = 20) -> Any:
    """Trail rows for one card, oldest first, plus the full card. heading is the summary;
    detail is the reason text. n is capped at 50."""
    return agent_cards.card_events_for_agent(tx, agent, key, n)


@tool
def set_status(tx: Tx, agent: ApiKey, key: str, status: Status, reason: OptionalSafeReason = None) -> Any:
    """Move a card to a status and say why. From In progress the only status move is Review.
    Done, To do, Backlog, and any move out of Review are refused."""
    return agent_cards.set_status_for_agent(tx, agent, key, status, reason)


@tool
def update_card(
    tx: Tx,
    agent: ApiKey,
    key: str,
    description: OptionalCardDescription = None,
    branch: str | None = None,
    links: list[CardLink] | None = None,
) -> Any:  # fmt: skip
    """Change description, branch, or links (http/https). Branch must be a git ref (recorded for monitoring only)."""
    return agent_cards.update_card_for_agent(tx, agent, key, description, branch, links)


@tool
def delete_card(tx: Tx, agent: ApiKey, key: str) -> Any:
    """Delete a Backlog or To do card by key (e.g. SL-3). Other lanes are refused. Repeat is not_found."""
    return agent_cards.delete_card_for_agent(tx, agent, key)
