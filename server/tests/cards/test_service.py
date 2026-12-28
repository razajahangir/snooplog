"""Card writes: events, branch names, and the stream publish-after-commit rule."""

import asyncio
from collections.abc import Callable

import pytest

from app import events
from app.boards import service as boards
from app.boards.models import BoardPatch
from app.cards import claims
from app.cards import service as cards
from app.cards.models import CardCreate, CardPatch
from app.db import Database
from app.errors import AppError
from app.keys.models import ApiKey
from tests.cards.helpers import event_types
from tests.conftest import World

pytestmark = pytest.mark.anyio

MakeKey = Callable[..., tuple[str, ApiKey]]


def test_every_card_write_leaves_an_event(db: Database, world: World) -> None:
    with db.transaction() as tx:
        cards.update_card(tx, world.card_ids[0], world.actor_id, CardPatch(title="Renamed"))
        cards.move_card(tx, world.card_ids[0], "review", world.actor_id, 0, "Done coding")

    types = event_types(db, world.board_id)
    assert types[-2:] == ["card_updated", "card_moved"]


def test_moving_a_claimed_review_card_clears_the_claim(
    db: Database, world: World, make_key: MakeKey
) -> None:
    _, agent = make_key()
    with db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "review", world.actor_id)
        claims.claim_card(tx, world.card_ids[0], agent.actor_id)
        card = cards.move_card(tx, world.card_ids[0], "done", world.actor_id)
    assert card.lane_id == "done"
    assert card.claimed_by is None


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

    def public_dns(host: str, *args: object, **kwargs: object) -> list[tuple[object, ...]]:
        del host, args, kwargs
        import socket

        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]

    monkeypatch.setattr("socket.getaddrinfo", public_dns)
    with db.transaction() as tx:
        boards.update_board(
            tx, world.board_id, world.user_id, world.actor_id, BoardPatch(git_remote="https://example.com/repo.git")
        )
        card = cards.update_card(
            tx, world.card_ids[0], world.actor_id, CardPatch(branch="feat/does-not-exist-on-remote")
        )
    assert card.branch == "feat/does-not-exist-on-remote"
    assert "branch_pushed" in event_types(db, world.board_id)


def test_create_card_rejects_invalid_branch(db: Database, world: World) -> None:
    with pytest.raises(AppError) as error, db.transaction() as tx:
        cards.create_card(
            tx,
            world.board_id,
            world.actor_id,
            CardCreate(title="X", branch="not a branch"),
        )
    assert error.value.code == "invalid_branch"


def test_create_card_accepts_valid_branch(db: Database, world: World) -> None:
    with db.transaction() as tx:
        card = cards.create_card(
            tx,
            world.board_id,
            world.actor_id,
            CardCreate(title="Branched", branch="feat/sl-99"),
        )
    assert card.branch == "feat/sl-99"
