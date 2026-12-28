"""Finish a card in one call: tick checks, leave a note, and move it to Review."""

from app.cards import acceptance_queries, agent_cards
from app.cards.errors import ReviewRequired, WrongLane
from app.cards.models import FinishResult, FinishTick
from app.cards.service import LANE_NAMES, get_card
from app.comments.service import add_comment
from app.db import Tx
from app.keys.models import ApiKey


def finish_card_for_agent(
    tx: Tx,
    key: ApiKey,
    card_key: str,
    ticks: list[FinishTick],
    comment: str | None,
    review_note: str | None,
    review_url: str | None,
) -> FinishResult:
    """Tick the given checks, optionally comment, then move the card to Review."""
    card = agent_cards.find_card_for_agent(tx, key, card_key)
    if card.lane_id != "in_progress":
        raise WrongLane(f"Finish {card.key} from In progress, not {LANE_NAMES[card.lane_id]}.")
    for tick in ticks:
        agent_cards.tick_acceptance_for_agent(tx, key, card_key, None, tick.check, True, tick.note)
    if comment:
        add_comment(tx, card.id, key.actor_id, comment, "message", None)
    moved = agent_cards.set_status_for_agent(
        tx, key, card_key, "review", "Ready for review", review_note, review_url
    )
    if not moved.moved:
        raise ReviewRequired() if "review" in moved.message.lower() else WrongLane(moved.message)
    fresh = get_card(tx, card.id)
    return FinishResult(
        key=fresh.key,
        status=fresh.lane_id,
        checks=acceptance_queries.acceptance_progress(tx, fresh.id),
        message=f"{fresh.key} is in Review. {acceptance_queries.acceptance_progress(tx, fresh.id)} checks done.",
    )
