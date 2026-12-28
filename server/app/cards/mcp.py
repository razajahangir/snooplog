"""MCP tools for cards."""

from typing import Annotated, Any

from pydantic import AfterValidator, Field

from app.cards import agent_cards, agent_create, agent_finish, agent_updates
from app.cards.models import CardLink, FinishTick, NewAgentCard, Status
from app.db import Tx
from app.keys.models import ApiKey
from app.limits import CARD_DESCRIPTION_MAX, CHECK_NOTE_MAX, REVIEW_NOTE_MAX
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
OptionalNote = Annotated[
    str | None,
    Field(default=None, max_length=CHECK_NOTE_MAX),
    AfterValidator(lambda value: check_safe_text(value) if value is not None else value),
]
OptionalReviewNote = Annotated[
    str | None,
    Field(default=None, max_length=REVIEW_NOTE_MAX),
    AfterValidator(lambda value: check_safe_text(value) if value is not None else value),
]


@tool
def create_cards(tx: Tx, agent: ApiKey, cards: list[NewAgentCard]) -> Any:
    """Create up to 25 cards in Backlog from plan sections. Repeating a call never makes duplicates
    (same plan_section_id + title). `module` and `labels` are names. A bad card is skipped with a warning."""
    section_ids = latest_section_ids(tx, agent.board_id)
    return agent_create.create_cards_for_agent(tx, agent, cards, section_ids)


@tool
def list_cards(
    tx: Tx, agent: ApiKey, status: Status | None = None, limit: int = 25, include_marked: bool = False
) -> Any:
    """Short card rows: key, title, status, and check progress. Skip Later and Owner's task cards
    unless include_marked is true. Skip cards with blocked_by_dependencies = true."""
    return agent_cards.list_cards_for_agent(tx, agent, status, limit, include_marked)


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
def tick_acceptance(
    tx: Tx,
    agent: ApiKey,
    key: str,
    item_id: str | None = None,
    check: int | None = None,
    done: bool = True,
    note: OptionalNote = None,
) -> Any:
    """Tick or untick one check by `check` number (1, 2, 3…) or by `item_id`. Optional `note` stays on the check.
    In progress (the claimer) or Review."""
    return agent_cards.tick_acceptance_for_agent(tx, agent, key, item_id, check, done, note)


@tool
def get_card_events(tx: Tx, agent: ApiKey, key: str, n: int = 20) -> Any:
    """Trail rows for one card, oldest first. heading is the summary; detail is the reason text. n is capped at 50."""
    return agent_cards.card_events_for_agent(tx, agent, key, n)


@tool
def set_status(
    tx: Tx,
    agent: ApiKey,
    key: str,
    status: Status,
    reason: OptionalSafeReason = None,
    review_note: OptionalReviewNote = None,
    review_url: str | None = None,
) -> Any:
    """Move a card to a status and say why. Starting In progress also claims the card.
    Review needs review_note and review_url. Done, To do, Backlog, and Blocked are refused."""
    return agent_cards.set_status_for_agent(tx, agent, key, status, reason, review_note, review_url)


@tool
def update_card(
    tx: Tx,
    agent: ApiKey,
    key: str,
    description: OptionalCardDescription = None,
    branch: str | None = None,
    links: list[CardLink] | None = None,
    later: bool | None = None,
    owner_task: bool | None = None,
    reason: OptionalSafeReason = None,
    review_note: OptionalReviewNote = None,
    review_url: str | None = None,
) -> Any:  # fmt: skip
    """Change description, branch, links, Later / Owner's task marks, or the review line.
    A mark needs a one-line reason and releases the claim. Agents can set a mark, not clear it."""
    return agent_cards.update_card_for_agent(
        tx, agent, key, description, branch, links, later, owner_task, reason, review_note, review_url
    )


@tool
def finish_card(
    tx: Tx,
    agent: ApiKey,
    key: str,
    ticks: list[FinishTick] | None = None,
    comment: Annotated[
        str | None, AfterValidator(lambda value: check_safe_text(value) if value is not None else value)
    ] = None,
    review_note: OptionalReviewNote = None,
    review_url: str | None = None,
) -> Any:
    """Tick checks, optionally comment, and move the card to Review in one call.
    review_note and review_url are required."""
    return agent_finish.finish_card_for_agent(tx, agent, key, ticks or [], comment, review_note, review_url)


@tool
def get_updates(tx: Tx, agent: ApiKey) -> Any:
    """New cards, moves, comments, and deletes since this key last called this tool."""
    return agent_updates.updates_for_agent(tx, agent)


@tool
def delete_card(tx: Tx, agent: ApiKey, key: str) -> Any:
    """Delete a Backlog or To do card by key (e.g. SL-3). Other lanes are refused. Repeat is not_found."""
    return agent_cards.delete_card_for_agent(tx, agent, key)
