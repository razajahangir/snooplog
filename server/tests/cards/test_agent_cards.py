"""Agent card operations: create, list, move, delete, and label scope."""

from collections.abc import Callable

import pytest

from app.boards.models import Label
from app.cards import agent_cards, agent_create
from app.cards import service as cards
from app.cards.models import CardCreate, CardPatch, NewAgentCard
from app.db import Database
from app.errors import AppError
from app.keys.models import ApiKey
from tests.cards.helpers import event_types
from tests.conftest import World

pytestmark = pytest.mark.anyio

MakeKey = Callable[..., tuple[str, ApiKey]]


def test_create_cards_twice_makes_one_card(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    new = [NewAgentCard(plan_section_id=world.section_ids[0], title="Build login", description="")]
    with db.transaction() as tx:
        first = agent_create.create_cards_for_agent(tx, agent, new, set(world.section_ids))

    with db.transaction() as tx:
        second = agent_create.create_cards_for_agent(tx, agent, new, set(world.section_ids))

    assert first.cards[0].created is True
    assert second.cards[0].created is False
    assert second.cards[0].key == first.cards[0].key


def test_same_section_with_another_title_makes_a_second_card(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    section = world.section_ids[0]
    new = [
        NewAgentCard(plan_section_id=section, title="Login form", description=""),
        NewAgentCard(plan_section_id=section, title="Logout", description=""),
    ]

    with db.transaction() as tx:
        results = agent_create.create_cards_for_agent(tx, agent, new, set(world.section_ids))

    assert [result.created for result in results.cards] == [True, True]


def test_create_cards_warns_on_an_unknown_section_and_still_makes_the_rest(
    db: Database, world: World, make_key: MakeKey
) -> None:
    _, agent = make_key()
    new = [
        NewAgentCard(plan_section_id="zzzz", title="Ghost", description=""),
        NewAgentCard(plan_section_id=world.section_ids[0], title="Kept", description=""),
    ]

    with db.transaction() as tx:
        result = agent_create.create_cards_for_agent(tx, agent, new, set(world.section_ids))

    assert result.cards[0].created is False
    assert result.cards[0].warning is not None
    assert "Unknown plan section" in result.cards[0].warning
    assert result.cards[1].created is True
    assert result.warnings


def test_create_cards_accepts_at_most_25(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    new = [
        NewAgentCard(plan_section_id=world.section_ids[0], title=f"Card {number}", description="")
        for number in range(26)
    ]

    with pytest.raises(AppError) as error, db.transaction() as tx:
        agent_create.create_cards_for_agent(tx, agent, new, set(world.section_ids))

    assert error.value.code == "too_many_cards"


def test_new_cards_get_the_keys_label_scope_when_no_labels_are_given(
    db: Database, world: World, make_key: MakeKey
) -> None:
    _, agent = make_key("Dev only", label_names=["dev"])
    new = [NewAgentCard(plan_section_id=world.section_ids[0], title="Scoped", description="")]

    with db.transaction() as tx:
        created = agent_create.create_cards_for_agent(tx, agent, new, set(world.section_ids)).cards[0]
        card = agent_cards.find_card_for_agent(tx, agent, created.key)

    assert [label.name for label in card.labels] == ["dev"]


def make_backlog_card(db: Database, world: World) -> str:
    with db.transaction() as tx:
        return cards.create_card(tx, world.board_id, world.actor_id, CardCreate(title="Idea", lane_id="backlog")).key


def test_agent_cannot_move_backlog_to_todo_by_default(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    key = make_backlog_card(db, world)

    with db.transaction() as tx:
        result = agent_cards.set_status_for_agent(tx, agent, key, "todo", "ready")

    assert result.moved is False
    assert result.status == "backlog"
    assert "cannot move" in result.message
    assert "To do" in result.message


def test_refused_move_is_logged_as_locked_move(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    key = make_backlog_card(db, world)
    with db.transaction() as tx:
        agent_cards.set_status_for_agent(tx, agent, key, "todo", "ready")

    assert "locked_move" in event_types(db, world.board_id)


def test_list_cards_only_returns_cards_in_the_keys_label_scope(db: Database, world: World, make_key: MakeKey) -> None:
    _, dev_key = make_key("Dev", label_names=["dev"])
    design = Label(id=world.labels["design"], name="design", color="purple")
    dev = Label(id=world.labels["dev"], name="dev", color="blue")
    with db.transaction() as tx:
        cards.update_card(tx, world.card_ids[0], world.actor_id, CardPatch(labels=[dev]))
        cards.update_card(tx, world.card_ids[1], world.actor_id, CardPatch(labels=[design]))

    with db.transaction() as tx:
        visible = agent_cards.list_cards_for_agent(tx, dev_key, None, 25)

    assert [card.key for card in visible] == ["SM-1"]


def test_agent_cannot_open_a_card_outside_its_scope(db: Database, world: World, make_key: MakeKey) -> None:
    _, dev_key = make_key("Dev", label_names=["dev"])  # the cards have no labels, so nothing is in scope

    with pytest.raises(AppError) as error, db.transaction() as tx:
        agent_cards.get_card_for_agent(tx, dev_key, "SM-1")

    assert error.value.code == "not_found"


def test_agent_can_delete_a_backlog_card(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    with db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "backlog", world.actor_id)
        deleted = agent_cards.delete_card_for_agent(tx, agent, "SM-1")
    assert deleted.deleted is True
    assert deleted.key == "SM-1"
    with db.transaction() as tx, pytest.raises(AppError) as error:
        cards.get_card(tx, world.card_ids[0])
    assert error.value.status == 404
    assert "card_deleted" in event_types(db, world.board_id)


def test_agent_cannot_delete_an_in_progress_card(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    with db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "in_progress", world.actor_id)
        with pytest.raises(AppError) as error:
            agent_cards.delete_card_for_agent(tx, agent, "SM-1")
    assert error.value.code == "locked_delete"
