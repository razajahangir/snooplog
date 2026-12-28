"""Claim lock and concurrent claims."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.cards import agent_cards
from app.cards import service as cards
from app.cards.dependencies import add_dependency
from app.cards.models import CardPatch
from app.db import Database
from app.errors import AppError
from app.keys.models import ApiKey
from tests.conftest import World

pytestmark = pytest.mark.anyio

MakeKey = Callable[..., tuple[str, ApiKey]]


def test_second_claim_on_same_card_fails(db: Database, world: World, make_key: MakeKey) -> None:
    _, first = make_key("First")
    _, second = make_key("Second")
    with db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "in_progress", world.actor_id)
        agent_cards.claim_card_for_agent(tx, first, "SM-1")

    with db.transaction() as tx:
        result = agent_cards.claim_card_for_agent(tx, second, "SM-1")

    assert result.claimed is False
    assert "already claimed" in result.message


def test_two_concurrent_claims_one_wins(db: Database, world: World, make_key: MakeKey) -> None:
    _, first = make_key("First")
    _, second = make_key("Second")
    with db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "in_progress", world.actor_id)

    def claim(key: ApiKey) -> bool:
        with db.transaction() as tx:
            return agent_cards.claim_card_for_agent(tx, key, "SM-1").claimed

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(claim, [first, second]))

    assert sorted(results) == [False, True]


def test_claim_is_refused_while_a_dependency_is_not_done(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    first, second = world.card_ids
    with db.transaction() as tx:
        add_dependency(tx, second, first, world.actor_id)
        cards.move_card(tx, second, "in_progress", world.actor_id)

    with db.transaction() as tx:
        result = agent_cards.claim_card_for_agent(tx, agent, "SM-2")

    assert result.claimed is False
    assert "not Done" in result.message


def test_claim_is_refused_when_the_card_is_not_in_progress(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    with db.transaction() as tx:
        result = agent_cards.claim_card_for_agent(tx, agent, "SM-1")
    assert result.claimed is False
    assert "not In progress" in result.message


def test_another_agent_cannot_edit_a_claimed_card(db: Database, world: World, make_key: MakeKey) -> None:
    _, owner = make_key("Owner")
    _, other = make_key("Other")
    with db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "in_progress", world.actor_id)
        agent_cards.claim_card_for_agent(tx, owner, "SM-1")

    with pytest.raises(AppError) as error, db.transaction() as tx:
        cards.update_card(tx, world.card_ids[0], other.actor_id, CardPatch(description="Stolen"))
    assert error.value.code == "claim_locked"
