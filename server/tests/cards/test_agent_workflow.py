"""Compact agent workflow: finish, updates, marks, and review notes."""

import pytest
from fastapi import FastAPI

from app.boards.models import Label
from app.cards import agent_cards, agent_create, agent_finish, agent_updates
from app.cards import service as cards
from app.cards.dependencies import add_dependency
from app.cards.models import CardCreate, CardPatch, NewAgentCard
from app.db import Database
from app.errors import AppError
from tests.conftest import World
from tests.mcp.helpers import MakeKey, call, connect

pytestmark = pytest.mark.anyio


def test_start_claims_the_card(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    with db.transaction() as tx:
        result = agent_cards.set_status_for_agent(tx, agent, "SM-1", "in_progress", "Start")
        card = cards.get_card(tx, world.card_ids[0])
    assert result.moved is True
    assert result.claimed is True
    assert card.claimed_by == agent.actor_id


def test_finish_card_ticks_notes_and_moves_to_review(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    with db.transaction() as tx:
        cards.update_card(
            tx, world.card_ids[0], world.actor_id,
            CardPatch(acceptance=[{"text": "Shown", "done": False}]),
        )
        agent_cards.set_status_for_agent(tx, agent, "SM-1", "in_progress", "Start")
        finished = agent_finish.finish_card_for_agent(
            tx, agent, "SM-1",
            ticks=[],
            comment="Ready for a look",
            review_note="Open the board",
            review_url="https://example.com/board",
        )
        card = cards.get_card(tx, world.card_ids[0])
    assert finished.status == "review"
    assert card.lane_id == "review"
    assert card.claimed_by is None
    assert card.review_note == "Open the board"
    assert card.review_url == "https://example.com/board"


def test_tick_by_number_stores_a_note(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    with db.transaction() as tx:
        cards.update_card(
            tx, world.card_ids[0], world.actor_id,
            CardPatch(acceptance=[{"text": "One"}, {"text": "Two"}]),
        )
        agent_cards.set_status_for_agent(tx, agent, "SM-1", "in_progress", "Start")
        ticked = agent_cards.tick_acceptance_for_agent(
            tx, agent, "SM-1", None, 2, True, "Checked with a keyboard only",
        )
        card = cards.get_card(tx, world.card_ids[0])
    assert ticked.check == 2
    assert ticked.checks == "1 of 2"
    assert card.acceptance[1].done is True
    assert card.acceptance[1].note == "Checked with a keyboard only"
    assert card.acceptance[1].n == 2


def test_later_mark_releases_the_claim_and_hides_the_card(
    db: Database, world: World, make_key: MakeKey
) -> None:
    _, agent = make_key()
    with db.transaction() as tx:
        agent_cards.set_status_for_agent(tx, agent, "SM-1", "in_progress", "Start")
        marked = agent_cards.update_card_for_agent(
            tx, agent, "SM-1", None, None, None, later=True, reason="Waiting on the copy",
        )
        hidden = agent_cards.list_cards_for_agent(tx, agent, None, 25)
        shown = agent_cards.list_cards_for_agent(tx, agent, None, 25, include_marked=True)
        card = cards.get_card(tx, world.card_ids[0])
    assert "later" in marked.changed
    assert card.later is True
    assert card.claimed_by is None
    assert "SM-1" not in [row.key for row in hidden]
    assert "SM-1" in [row.key for row in shown]


def test_owner_task_needs_a_reason(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    with db.transaction() as tx:
        agent_cards.set_status_for_agent(tx, agent, "SM-1", "in_progress", "Start")
        with pytest.raises(AppError) as error:
            agent_cards.update_card_for_agent(tx, agent, "SM-1", None, None, None, owner_task=True)
    assert error.value.code == "invalid_field"


def test_agent_cannot_clear_later_or_owner_task(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    with db.transaction() as tx:
        cards.update_card(tx, world.card_ids[0], world.actor_id, CardPatch(later=True, owner_task=True))
        with pytest.raises(AppError) as later_error:
            agent_cards.update_card_for_agent(tx, agent, "SM-1", None, None, None, later=False)
        with pytest.raises(AppError) as owner_error:
            agent_cards.update_card_for_agent(tx, agent, "SM-1", None, None, None, owner_task=False)
        marked = cards.get_card(tx, world.card_ids[0])
        cleared = cards.update_card(tx, world.card_ids[0], world.actor_id, CardPatch(later=False, owner_task=False))
    assert later_error.value.code == "forbidden"
    assert owner_error.value.code == "forbidden"
    assert marked.later is True
    assert marked.owner_task is True
    assert cleared.later is False
    assert cleared.owner_task is False


def test_scoped_updates_skip_other_labels_and_deletes(db: Database, world: World, make_key: MakeKey) -> None:
    design = Label(id=world.labels["design"], name="design", color="purple")
    dev = Label(id=world.labels["dev"], name="dev", color="blue")
    _, scoped = make_key("Design", label_names=["design"])
    _, full = make_key("Full")
    with db.transaction() as tx:
        cards.create_card(tx, world.board_id, world.actor_id, CardCreate(title="Design card", labels=[design]))
        secret = cards.create_card(tx, world.board_id, world.actor_id, CardCreate(title="Secret card", labels=[dev]))
        cards.delete_card(tx, secret.id, world.actor_id)
        cards.create_card(tx, world.board_id, world.actor_id, CardCreate(title="Later design", labels=[design]))
    with db.transaction() as tx:
        scoped_updates = agent_updates.updates_for_agent(tx, scoped)
        scoped_again = agent_updates.updates_for_agent(tx, scoped)
        full_updates = agent_updates.updates_for_agent(tx, full)
        unread_after_hidden = agent_updates.has_unread_updates(tx, scoped)
    scoped_text = " ".join(item.heading for item in scoped_updates)
    full_text = " ".join(item.heading for item in full_updates)
    assert "Design card" in scoped_text
    assert "Later design" in scoped_text
    assert "Secret card" not in scoped_text
    assert "deleted" not in scoped_text
    assert scoped_again == []
    assert unread_after_hidden is False
    assert "Secret card" in full_text
    assert any(item.type == "card_deleted" for item in full_updates)


def test_scoped_key_hides_out_of_scope_dependency_titles(db: Database, world: World, make_key: MakeKey) -> None:
    design = Label(id=world.labels["design"], name="design", color="purple")
    dev = Label(id=world.labels["dev"], name="dev", color="blue")
    _, scoped = make_key("Design", label_names=["design"])
    _, full = make_key("Full")
    with db.transaction() as tx:
        cards.update_card(tx, world.card_ids[0], world.actor_id, CardPatch(labels=[design]))
        cards.update_card(
            tx, world.card_ids[1], world.actor_id, CardPatch(labels=[dev], title="Secret dependency")
        )
        add_dependency(tx, world.card_ids[0], world.card_ids[1], world.actor_id)
        hidden = agent_cards.get_card_for_agent(tx, scoped, "SM-1")
        visible = agent_cards.get_card_for_agent(tx, full, "SM-1")
    assert hidden.blocked_by_dependencies is True
    assert hidden.dependencies == []
    assert visible.dependencies[0].title == "Secret dependency"


def test_get_updates_sees_a_human_card_and_then_clears(
    db: Database, world: World, make_key: MakeKey
) -> None:
    _, agent = make_key()
    with db.transaction() as tx:
        cards.create_card(tx, world.board_id, world.actor_id, CardCreate(title="Human card"))
    with db.transaction() as tx:
        first = agent_updates.updates_for_agent(tx, agent)
        second = agent_updates.updates_for_agent(tx, agent)
        unread = agent_updates.has_unread_updates(tx, agent)
    assert any(item.heading.startswith("created") for item in first)
    assert second == []
    assert unread is False


def test_partial_create_keeps_valid_module_names(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    new = [
        NewAgentCard(plan_section_id=world.section_ids[0], title="Bad module", description="", module="nope"),
        NewAgentCard(plan_section_id=world.section_ids[0], title="Good card", description=""),
    ]
    with db.transaction() as tx:
        result = agent_create.create_cards_for_agent(tx, agent, new, set(world.section_ids))
    assert result.cards[0].created is False
    assert result.cards[0].warning is not None
    assert "Modules:" in result.cards[0].warning
    assert result.cards[1].created is True


async def test_mcp_get_updates_and_finish_card(
    running_app: FastAPI, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key()
    async with connect(running_app, raw) as session:
        await call(session, "get_plan")
        await call(session, "set_status", key="SM-1", status="in_progress")
        finished = await call(
            session, "finish_card", key="SM-1",
            review_note="Look at the list", review_url="https://example.com/list",
        )
        updates = await call(session, "get_updates")
    assert finished["data"]["status"] == "review"
    assert isinstance(updates["data"], list)
