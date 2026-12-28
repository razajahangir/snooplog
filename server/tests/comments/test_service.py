"""Blockers move cards between In progress and Blocked."""

from collections.abc import Callable

import pytest

from app.boards import service as boards
from app.cards import agent_cards, claims
from app.cards import service as cards
from app.comments import service as comments
from app.db import Database
from app.keys.models import ApiKey
from tests.conftest import World

pytestmark = pytest.mark.anyio

MakeKey = Callable[..., tuple[str, ApiKey]]


def test_blocker_on_an_in_progress_card_moves_it_to_blocked(
    db: Database, world: World, make_key: MakeKey
) -> None:
    _, agent = make_key()
    card_id = world.card_ids[0]
    with db.transaction() as tx:
        cards.move_card(tx, card_id, "in_progress", world.actor_id)
        claims.claim_card(tx, card_id, agent.actor_id)
        comments.add_comment(tx, card_id, agent.actor_id, "Which database?", "blocker", None)

    with db.transaction() as tx:
        assert cards.get_card(tx, card_id).lane_id == "blocked"


def test_resolving_the_last_blocker_moves_the_card_back_to_in_progress(
    db: Database, world: World, make_key: MakeKey
) -> None:
    _, agent = make_key()
    card_id = world.card_ids[0]
    with db.transaction() as tx:
        cards.move_card(tx, card_id, "in_progress", world.actor_id)
        claims.claim_card(tx, card_id, agent.actor_id)
        blocker = comments.add_comment(tx, card_id, agent.actor_id, "Which database?", "blocker", None)

    with db.transaction() as tx:
        comments.resolve_comment(tx, blocker.id, agent.actor_id)

    with db.transaction() as tx:
        card = cards.get_card(tx, card_id)
        events = boards.list_events(tx, world.board_id)
    assert card.lane_id == "in_progress"
    assert events[0].type == "card_moved"
    assert events[0].reason == "Blocker resolved"
    assert "blocker_resolved" in [event.type for event in events]


def test_card_stays_blocked_while_another_blocker_is_open(
    db: Database, world: World, make_key: MakeKey
) -> None:
    _, agent = make_key()
    card_id = world.card_ids[0]
    with db.transaction() as tx:
        cards.move_card(tx, card_id, "in_progress", world.actor_id)
        claims.claim_card(tx, card_id, agent.actor_id)
        first = comments.add_comment(tx, card_id, agent.actor_id, "Question one", "blocker", None)
        comments.add_comment(tx, card_id, agent.actor_id, "Question two", "blocker", None)

    with db.transaction() as tx:
        comments.resolve_comment(tx, first.id, agent.actor_id)

    with db.transaction() as tx:
        assert cards.get_card(tx, card_id).lane_id == "blocked"


def test_claiming_agent_can_unblock_via_set_status(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    with db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "in_progress", world.actor_id)
        agent_cards.claim_card_for_agent(tx, agent, "SM-1")
        comments.add_comment(tx, world.card_ids[0], agent.actor_id, "Need a decision", "blocker", None)

    with db.transaction() as tx:
        result = agent_cards.set_status_for_agent(tx, agent, "SM-1", "in_progress", "Unblocking")
    assert result.moved is True
    assert result.card.lane_id == "in_progress"


def test_other_agent_cannot_unblock_a_claimed_card(db: Database, world: World, make_key: MakeKey) -> None:
    _, owner = make_key("Owner")
    _, other = make_key("Other")
    with db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "in_progress", world.actor_id)
        agent_cards.claim_card_for_agent(tx, owner, "SM-1")
        comments.add_comment(tx, world.card_ids[0], owner.actor_id, "Need a decision", "blocker", None)

    with db.transaction() as tx:
        result = agent_cards.set_status_for_agent(tx, other, "SM-1", "in_progress", "Trying to steal")
        still = cards.get_card(tx, world.card_ids[0])
    assert result.moved is False
    assert "claimed" in result.message.lower() or "blocked" in result.message.lower()
    assert still.lane_id == "blocked"


def test_unclaimed_blocker_stays_in_progress_and_agent_cannot_mark_done(
    db: Database, world: World, make_key: MakeKey
) -> None:
    _, agent = make_key()
    with db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "in_progress", world.actor_id)
        comments.add_comment(tx, world.card_ids[0], world.actor_id, "Need a decision", "blocker", None)

    with db.transaction() as tx:
        result = agent_cards.set_status_for_agent(tx, agent, "SM-1", "done", "Skip blockers")
        still = cards.get_card(tx, world.card_ids[0])
    assert result.moved is False
    assert still.lane_id == "in_progress"
