"""Card rules: claiming, idempotent creation, dependencies, locked moves, blockers, scopes and ownership."""

import asyncio
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from fastapi import FastAPI

from app import events
from app.db import Database
from app.models import ApiKey, AppError, BoardPatch, CardCreate, CardPatch, Label, NewAgentCard
from app.services import boards, cards, comments
from tests.conftest import World

pytestmark = pytest.mark.anyio

MakeKey = Callable[..., tuple[str, ApiKey]]


def event_types(db: Database, board_id: str) -> list[str]:
    with db.transaction() as tx:
        return [e.type for e in reversed(boards.list_events(tx, board_id))]


# ---- claim_card ----------------------------------------------------------------------------------


def test_second_claim_on_same_card_fails(db: Database, world: World, make_key: MakeKey) -> None:
    _, first = make_key("First")
    _, second = make_key("Second")
    with db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "in_progress", world.actor_id)
        cards.claim_card_for_agent(tx, first, "SM-1")

    with db.transaction() as tx:
        result = cards.claim_card_for_agent(tx, second, "SM-1")

    assert result.claimed is False
    assert "already claimed" in result.message


def test_two_concurrent_claims_one_wins(db: Database, world: World, make_key: MakeKey) -> None:
    _, first = make_key("First")
    _, second = make_key("Second")
    with db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "in_progress", world.actor_id)

    def claim(key: ApiKey) -> bool:
        with db.transaction() as tx:
            return cards.claim_card_for_agent(tx, key, "SM-1").claimed

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(claim, [first, second]))

    assert sorted(results) == [False, True]


def test_claim_is_refused_while_a_dependency_is_not_done(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    first, second = world.card_ids
    with db.transaction() as tx:
        cards.add_dependency(tx, second, first, world.actor_id)
        cards.move_card(tx, second, "in_progress", world.actor_id)

    with db.transaction() as tx:
        result = cards.claim_card_for_agent(tx, agent, "SM-2")

    assert result.claimed is False
    assert "not Done" in result.message


# ---- create_cards --------------------------------------------------------------------------------


def test_create_cards_twice_makes_one_card(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    new = [NewAgentCard(plan_section_id=world.section_ids[0], title="Build login")]
    with db.transaction() as tx:
        first = cards.create_cards_for_agent(tx, agent, new, set(world.section_ids))

    with db.transaction() as tx:
        second = cards.create_cards_for_agent(tx, agent, new, set(world.section_ids))

    assert first[0].created is True
    assert second[0].created is False
    assert second[0].card.id == first[0].card.id


def test_same_section_with_another_title_makes_a_second_card(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    section = world.section_ids[0]
    new = [
        NewAgentCard(plan_section_id=section, title="Login form"),
        NewAgentCard(plan_section_id=section, title="Logout"),
    ]

    with db.transaction() as tx:
        results = cards.create_cards_for_agent(tx, agent, new, set(world.section_ids))

    assert [r.created for r in results] == [True, True]


def test_create_cards_rejects_an_unknown_section(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    new = [NewAgentCard(plan_section_id="zzzz", title="Ghost")]

    with pytest.raises(AppError) as error, db.transaction() as tx:
        cards.create_cards_for_agent(tx, agent, new, set(world.section_ids))

    assert error.value.code == "unknown_section"


def test_create_cards_accepts_at_most_25(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    new = [NewAgentCard(plan_section_id=world.section_ids[0], title=f"Card {n}") for n in range(26)]

    with pytest.raises(AppError) as error, db.transaction() as tx:
        cards.create_cards_for_agent(tx, agent, new, set(world.section_ids))

    assert error.value.code == "too_many_cards"


def test_new_cards_get_the_keys_label_scope_when_no_labels_are_given(
    db: Database, world: World, make_key: MakeKey
) -> None:
    _, agent = make_key("Dev only", label_names=["dev"])
    new = [NewAgentCard(plan_section_id=world.section_ids[0], title="Scoped")]

    with db.transaction() as tx:
        created = cards.create_cards_for_agent(tx, agent, new, set(world.section_ids))[0].card

    assert [label.name for label in created.labels] == ["dev"]


# ---- dependencies ----------------------------------------------------------------------------------


def test_a_card_cannot_wait_on_itself(db: Database, world: World) -> None:
    with pytest.raises(AppError) as error, db.transaction() as tx:
        cards.add_dependency(tx, world.card_ids[0], world.card_ids[0], world.actor_id)

    assert error.value.code == "self_dependency"


def test_dependency_cycle_is_rejected(db: Database, world: World) -> None:
    first, second = world.card_ids
    with db.transaction() as tx:
        third = cards.create_card(tx, world.board_id, world.actor_id, CardCreate(title="Third")).id
        cards.add_dependency(tx, first, second, world.actor_id)  # first waits on second
        cards.add_dependency(tx, second, third, world.actor_id)  # second waits on third

    with pytest.raises(AppError) as error, db.transaction() as tx:
        cards.add_dependency(tx, third, first, world.actor_id)  # third waiting on first closes the loop

    assert error.value.code == "dependency_cycle"


def test_dependency_across_boards_is_rejected(db: Database, world: World) -> None:
    with db.transaction() as tx:
        other_board = boards.create_board(tx, world.user_id, world.actor_id, "Other", "mint")
        other_card = cards.create_card(tx, other_board.id, world.actor_id, CardCreate(title="Elsewhere")).id

    with pytest.raises(AppError) as error, db.transaction() as tx:
        cards.add_dependency(tx, world.card_ids[0], other_card, world.actor_id)

    assert error.value.code == "cross_board_dependency"


# ---- Backlog -> To do ----------------------------------------------------------------------------


def make_backlog_card(db: Database, world: World) -> str:
    with db.transaction() as tx:
        return cards.create_card(tx, world.board_id, world.actor_id, CardCreate(title="Idea", lane_id="backlog")).key


def test_agent_cannot_move_backlog_to_todo_by_default(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    key = make_backlog_card(db, world)

    with db.transaction() as tx:
        result = cards.set_status_for_agent(tx, agent, key, "todo", "ready")

    assert result.moved is False
    assert result.card.lane_id == "backlog"
    assert "cannot move" in result.message
    assert "To do" in result.message


def test_refused_move_is_logged_as_locked_move(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    key = make_backlog_card(db, world)
    with db.transaction() as tx:
        cards.set_status_for_agent(tx, agent, key, "todo", "ready")

    assert "locked_move" in event_types(db, world.board_id)


def test_agent_cannot_move_backlog_to_todo_even_when_the_board_allows_it(
    db: Database, world: World, make_key: MakeKey
) -> None:
    _, agent = make_key()
    key = make_backlog_card(db, world)
    with db.transaction() as tx:
        tx.run("UPDATE boards SET allow_backlog_to_todo = 1 WHERE id = :b", b=world.board_id)

    with db.transaction() as tx:
        result = cards.set_status_for_agent(tx, agent, key, "todo", "ready")

    assert result.moved is False
    assert result.card.lane_id == "backlog"


# ---- blockers --------------------------------------------------------------------------------------


def test_blocker_on_an_in_progress_card_moves_it_to_blocked(
    db: Database, world: World, make_key: MakeKey
) -> None:
    _, agent = make_key()
    card_id = world.card_ids[0]
    with db.transaction() as tx:
        cards.move_card(tx, card_id, "in_progress", world.actor_id)
        cards.claim_card(tx, card_id, agent.actor_id)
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
        cards.claim_card(tx, card_id, agent.actor_id)
        blocker = comments.add_comment(tx, card_id, agent.actor_id, "Which database?", "blocker", None)

    with db.transaction() as tx:
        comments.resolve_comment(tx, blocker.id, agent.actor_id)

    with db.transaction() as tx:
        card = cards.get_card(tx, card_id)
        events = boards.list_events(tx, world.board_id)
    assert card.lane_id == "in_progress"
    assert events[0].type == "card_moved"
    assert events[0].reason == "Blocker resolved"
    assert "blocker_resolved" in [e.type for e in events]


def test_card_stays_blocked_while_another_blocker_is_open(
    db: Database, world: World, make_key: MakeKey
) -> None:
    _, agent = make_key()
    card_id = world.card_ids[0]
    with db.transaction() as tx:
        cards.move_card(tx, card_id, "in_progress", world.actor_id)
        cards.claim_card(tx, card_id, agent.actor_id)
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
        cards.claim_card_for_agent(tx, agent, "SM-1")
        comments.add_comment(tx, world.card_ids[0], agent.actor_id, "Need a decision", "blocker", None)

    with db.transaction() as tx:
        result = cards.set_status_for_agent(tx, agent, "SM-1", "in_progress", "Unblocking")
    assert result.moved is True
    assert result.card.lane_id == "in_progress"


def test_other_agent_cannot_unblock_a_claimed_card(db: Database, world: World, make_key: MakeKey) -> None:
    _, owner = make_key("Owner")
    _, other = make_key("Other")
    with db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "in_progress", world.actor_id)
        cards.claim_card_for_agent(tx, owner, "SM-1")
        comments.add_comment(tx, world.card_ids[0], owner.actor_id, "Need a decision", "blocker", None)

    with db.transaction() as tx:
        result = cards.set_status_for_agent(tx, other, "SM-1", "in_progress", "Trying to steal")
        still = cards.get_card(tx, world.card_ids[0])
    assert result.moved is False
    assert "claimed" in result.message.lower() or "blocked" in result.message.lower()
    assert still.lane_id == "blocked"


def test_human_cannot_unblock_a_claimed_card_until_it_is_released(
    db: Database, world: World, make_key: MakeKey
) -> None:
    _, agent = make_key()
    with db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "in_progress", world.actor_id)
        cards.claim_card_for_agent(tx, agent, "SM-1")
        comments.add_comment(tx, world.card_ids[0], agent.actor_id, "Need a decision", "blocker", None)

    with pytest.raises(AppError) as error, db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "in_progress", world.actor_id, reason="Human unblocked")
    assert error.value.code == "claim_locked"

    with db.transaction() as tx:
        cards.release_card(tx, world.card_ids[0], agent.actor_id)
        card = cards.move_card(tx, world.card_ids[0], "in_progress", world.actor_id, reason="Human unblocked")
    assert card.lane_id == "in_progress"


def test_unclaimed_blocker_stays_in_progress_and_agent_cannot_mark_done(
    db: Database, world: World, make_key: MakeKey
) -> None:
    _, agent = make_key()
    with db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "in_progress", world.actor_id)
        comments.add_comment(tx, world.card_ids[0], world.actor_id, "Need a decision", "blocker", None)

    with db.transaction() as tx:
        result = cards.set_status_for_agent(tx, agent, "SM-1", "done", "Skip blockers")
        still = cards.get_card(tx, world.card_ids[0])
    assert result.moved is False
    assert still.lane_id == "in_progress"


async def test_rest_move_of_a_claimed_card_is_refused(
    client: httpx.AsyncClient, db: Database, world: World, make_key: MakeKey
) -> None:
    _, agent = make_key()
    with db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "in_progress", world.actor_id)
        cards.claim_card_for_agent(tx, agent, "SM-1")
        comments.add_comment(tx, world.card_ids[0], agent.actor_id, "Need a decision", "blocker", None)

    response = await client.post(
        f"/api/cards/{world.card_ids[0]}/move",
        json={"laneId": "in_progress", "reason": "UI unblock"},
    )
    assert response.status_code == 403


# ---- scopes, labels, modules ----------------------------------------------------------------------


def test_list_cards_only_returns_cards_in_the_keys_label_scope(db: Database, world: World, make_key: MakeKey) -> None:
    _, dev_key = make_key("Dev", label_names=["dev"])
    design = Label(id=world.labels["design"], name="design", color="purple")
    dev = Label(id=world.labels["dev"], name="dev", color="blue")
    with db.transaction() as tx:
        cards.update_card(tx, world.card_ids[0], world.actor_id, CardPatch(labels=[dev]))
        cards.update_card(tx, world.card_ids[1], world.actor_id, CardPatch(labels=[design]))

    with db.transaction() as tx:
        visible = cards.list_cards_for_agent(tx, dev_key, None, 25)

    assert [c.key for c in visible] == ["SM-1"]


def test_agent_cannot_open_a_card_outside_its_scope(db: Database, world: World, make_key: MakeKey) -> None:
    _, dev_key = make_key("Dev", label_names=["dev"])  # the cards have no labels, so nothing is in scope

    with pytest.raises(AppError) as error, db.transaction() as tx:
        cards.get_card_for_agent(tx, dev_key, "SM-1")

    assert error.value.code == "not_found"


def test_removing_a_label_removes_it_from_cards_and_key_scopes(db: Database, world: World, make_key: MakeKey) -> None:
    _, key = make_key("Dev", label_names=["dev"])
    dev = Label(id=world.labels["dev"], name="dev", color="blue")
    design = Label(id=world.labels["design"], name="design", color="purple")
    with db.transaction() as tx:
        cards.update_card(tx, world.card_ids[0], world.actor_id, CardPatch(labels=[dev]))

    with db.transaction() as tx:
        boards.update_board(tx, world.board_id, world.user_id, world.actor_id, BoardPatch(labels=[design]))

    with db.transaction() as tx:
        assert cards.get_card(tx, world.card_ids[0]).labels == []
        assert tx.all("SELECT * FROM api_key_labels WHERE api_key_id = :k", k=key.id) == []


def test_deleting_a_module_leaves_its_cards_without_a_module(db: Database, world: World) -> None:
    with db.transaction() as tx:
        module = boards.create_module(tx, world.board_id, world.actor_id, "Auth", "brand")
        cards.update_card(tx, world.card_ids[0], world.actor_id, CardPatch(module_id=module.id))

    with db.transaction() as tx:
        boards.delete_module(tx, module.id, world.user_id, world.actor_id)

    with db.transaction() as tx:
        assert cards.get_card(tx, world.card_ids[0]).module_id is None


# ---- events and the REST layer --------------------------------------------------------------------------


def test_every_card_write_leaves_an_event(db: Database, world: World) -> None:
    with db.transaction() as tx:
        cards.update_card(tx, world.card_ids[0], world.actor_id, CardPatch(title="Renamed"))
        cards.move_card(tx, world.card_ids[0], "review", world.actor_id, 0, "Done coding")

    types = event_types(db, world.board_id)
    assert types[-2:] == ["card_updated", "card_moved"]


async def test_rest_move_card_returns_the_updated_card(client: httpx.AsyncClient, world: World) -> None:
    response = await client.post(f"/api/cards/{world.card_ids[0]}/move", json={"laneId": "review", "index": 0})

    assert response.status_code == 200
    assert response.json()["laneId"] == "review"


async def test_rest_hides_boards_owned_by_someone_else(client: httpx.AsyncClient, db: Database, world: World) -> None:
    with db.transaction() as tx:
        tx.run("INSERT INTO users (id, email, name) VALUES ('u2', 'other@example.com', 'Other')")
        tx.run("UPDATE boards SET owner_id = 'u2' WHERE id = :b", b=world.board_id)

    response = await client.get(f"/api/boards/{world.board_id}")

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


async def test_rest_requires_a_session(app: FastAPI, world: World) -> None:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as anonymous:
        response = await anonymous.get("/api/boards")

    assert response.status_code == 401
    assert response.json()["code"] == "unauthorized"


async def test_rest_deletes_a_todo_card(client: httpx.AsyncClient, world: World) -> None:
    response = await client.delete(f"/api/cards/{world.card_ids[1]}")
    assert response.status_code == 204
    missing = await client.get(f"/api/cards/{world.card_ids[1]}")
    assert missing.status_code == 404


async def test_rest_validation_errors_use_code_and_message(client: httpx.AsyncClient, world: World) -> None:
    response = await client.post(f"/api/cards/{world.card_ids[0]}/move", json={"index": 1})

    assert response.status_code == 422
    assert response.json() == {"code": "validation_error", "message": "laneId: Field required"}


async def test_an_event_is_published_to_the_stream_only_after_the_commit(db: Database, world: World) -> None:
    queue = events.subscribe(world.board_id)

    with pytest.raises(RuntimeError), db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "review", world.actor_id)
        raise RuntimeError("something failed after the move")
    assert queue.empty()  # rolled back, so nothing was announced

    with db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "review", world.actor_id)
    event = await asyncio.wait_for(queue.get(), timeout=1)
    events.unsubscribe(world.board_id, queue)

    assert event.type == "card_moved"


def test_claim_is_refused_when_the_card_is_not_in_progress(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    with db.transaction() as tx:
        result = cards.claim_card_for_agent(tx, agent, "SM-1")
    assert result.claimed is False
    assert "not In progress" in result.message


def test_agent_can_delete_a_backlog_card(db: Database, world: World, make_key: MakeKey) -> None:
    _, agent = make_key()
    with db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "backlog", world.actor_id)
        deleted = cards.delete_card_for_agent(tx, agent, "SM-1")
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
            cards.delete_card_for_agent(tx, agent, "SM-1")
    assert error.value.code == "locked_delete"


def test_invalid_branch_name_is_refused(db: Database, world: World) -> None:
    with db.transaction() as tx, pytest.raises(AppError) as error:
        cards.update_card(tx, world.card_ids[0], world.actor_id, CardPatch(branch="not a branch"))
    assert error.value.code == "invalid_branch"


def test_valid_branch_is_stored_without_a_git_remote(db: Database, world: World) -> None:
    with db.transaction() as tx:
        card = cards.update_card(tx, world.card_ids[0], world.actor_id, CardPatch(branch="feat/sl-38-branch-link"))
    assert card.branch == "feat/sl-38-branch-link"
    assert "branch_pushed" in event_types(db, world.board_id)


def test_branch_is_stored_even_when_a_git_remote_is_set(
    db: Database, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Branches are monitoring labels only — existence on the remote is never checked."""
    from app import git_branch

    def public_dns(host: str, *args: object, **kwargs: object) -> list:
        del host, args, kwargs
        import socket

        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]

    monkeypatch.setattr(git_branch.socket, "getaddrinfo", public_dns)
    with db.transaction() as tx:
        boards.update_board(
            tx, world.board_id, world.user_id, world.actor_id, BoardPatch(git_remote="https://example.com/repo.git")
        )
        card = cards.update_card(
            tx, world.card_ids[0], world.actor_id, CardPatch(branch="feat/does-not-exist-on-remote")
        )
    assert card.branch == "feat/does-not-exist-on-remote"
    assert "branch_pushed" in event_types(db, world.board_id)
