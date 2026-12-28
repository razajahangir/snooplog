"""Claim and release a card. The claim is one UPDATE guarded by `claimed_by IS NULL`."""

from app.cards import queries
from app.cards.models import Card
from app.cards.service import get_card
from app.db import Tx, now
from app.events import record_event


def may_claim_as(tx: Tx, card_id: str, me_actor_id: str, claim_for: str) -> bool:
    """You may claim for yourself, or for an agent that holds a key on the card's board. Nobody else."""
    if claim_for == me_actor_id:
        return True
    return queries.agent_holds_key_on_card_board(tx, card_id, claim_for) is not None


def claim_card(tx: Tx, card_id: str, actor_id: str) -> bool:
    """Try to claim a card. Returns False when someone else holds it.

    The claim is one UPDATE guarded by `claimed_by IS NULL`: when two agents race, the database lets
    exactly one of them change the row, and the other sees zero rows changed.
    """
    changed = queries.try_claim(tx, card_id, actor_id, now())
    card = get_card(tx, card_id)
    if changed == 1:
        record_event(
            tx, card.board_id, actor_id, "claimed", f"claimed {card.key}", card_id=card_id, detail="claim_card"
        )
        return True
    return card.claimed_by == actor_id  # claiming a card you already hold is fine


def release_card(tx: Tx, card_id: str, actor_id: str) -> Card:
    """Let go of a card."""
    card = get_card(tx, card_id)
    queries.clear_claim(tx, card_id)
    record_event(tx, card.board_id, actor_id, "unclaimed", f"released {card.key}", card_id=card_id)
    return get_card(tx, card_id)
