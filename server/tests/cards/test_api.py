"""REST routes for cards."""

from collections.abc import Callable

import httpx
import pytest

from app.cards import agent_cards, claims
from app.cards import service as cards
from app.comments import service as comments
from app.db import Database
from app.keys.models import ApiKey
from tests.conftest import World

pytestmark = pytest.mark.anyio

MakeKey = Callable[..., tuple[str, ApiKey]]


async def test_human_can_unblock_a_claimed_card(
    client: httpx.AsyncClient, db: Database, world: World, make_key: MakeKey
) -> None:
    _, agent = make_key()
    with db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "in_progress", world.actor_id)
        agent_cards.claim_card_for_agent(tx, agent, "SM-1")
        comments.add_comment(tx, world.card_ids[0], agent.actor_id, "Need a decision", "blocker", None)

    response = await client.post(
        f"/api/cards/{world.card_ids[0]}/move",
        json={"laneId": "in_progress", "reason": "UI unblock"},
    )
    assert response.status_code == 200
    assert response.json()["laneId"] == "in_progress"
    assert response.json()["claimedBy"] == agent.actor_id


async def test_rest_move_card_returns_the_updated_card(client: httpx.AsyncClient, world: World) -> None:
    response = await client.post(f"/api/cards/{world.card_ids[0]}/move", json={"laneId": "review", "index": 0})

    assert response.status_code == 200
    assert response.json()["laneId"] == "review"


async def test_rest_deletes_a_todo_card(client: httpx.AsyncClient, world: World) -> None:
    response = await client.delete(f"/api/cards/{world.card_ids[1]}")
    assert response.status_code == 204
    missing = await client.get(f"/api/cards/{world.card_ids[1]}")
    assert missing.status_code == 404


async def test_rest_validation_errors_use_code_and_message(client: httpx.AsyncClient, world: World) -> None:
    response = await client.post(f"/api/cards/{world.card_ids[0]}/move", json={"index": 1})

    assert response.status_code == 422
    assert response.json() == {"code": "validation_error", "message": "laneId: Field required"}


async def test_card_links_must_be_web_links(client: httpx.AsyncClient, world: World) -> None:
    bad = await client.patch(
        f"/api/cards/{world.card_ids[0]}", json={"links": [{"label": "x", "url": "javascript:alert(1)"}]}
    )
    assert bad.status_code == 422
    good = await client.patch(
        f"/api/cards/{world.card_ids[0]}", json={"links": [{"label": "x", "url": "https://example.com"}]}
    )
    assert good.status_code == 200


async def test_you_cannot_claim_a_card_for_someone_elses_actor(client: httpx.AsyncClient, world: World) -> None:
    response = await client.post(
        f"/api/cards/{world.card_ids[0]}/claim", json={"actorId": "not-an-actor-on-this-board"}
    )
    assert response.status_code == 403
    mine = await client.post(f"/api/cards/{world.card_ids[0]}/claim", json={"actorId": world.actor_id})
    assert mine.status_code == 200


async def test_human_can_change_a_claimed_card(
    client: httpx.AsyncClient, db: Database, world: World, make_key: MakeKey
) -> None:
    _, key = make_key()
    card_id = world.card_ids[0]
    with db.transaction() as tx:
        cards.move_card(tx, card_id, "in_progress", world.actor_id)
        claims.claim_card(tx, card_id, key.actor_id)
    comment = await client.post(
        f"/api/cards/{card_id}/comments", json={"body": "Stop", "kind": "blocker"}
    )
    edited = await client.patch(f"/api/cards/{card_id}", json={"title": "Renamed"})
    moved = await client.post(f"/api/cards/{card_id}/move", json={"laneId": "review"})
    assert comment.status_code == 201
    assert edited.status_code == 200
    assert edited.json()["title"] == "Renamed"
    assert moved.status_code == 200
    assert moved.json()["laneId"] == "review"


async def test_human_can_reassign_a_claimed_card(
    client: httpx.AsyncClient, db: Database, world: World, make_key: MakeKey
) -> None:
    _, first = make_key("First")
    _, second = make_key("Second")
    card_id = world.card_ids[0]
    with db.transaction() as tx:
        cards.move_card(tx, card_id, "in_progress", world.actor_id)
        claims.claim_card(tx, card_id, first.actor_id)
    response = await client.post(f"/api/cards/{card_id}/claim", json={"actorId": second.actor_id})
    assert response.status_code == 200
    assert response.json()["claimedBy"] == second.actor_id


def test_human_can_unblock_a_claimed_card_without_releasing(
    db: Database, world: World, make_key: MakeKey
) -> None:
    _, agent = make_key()
    with db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "in_progress", world.actor_id)
        agent_cards.claim_card_for_agent(tx, agent, "SM-1")
        comments.add_comment(tx, world.card_ids[0], agent.actor_id, "Need a decision", "blocker", None)

    with db.transaction() as tx:
        card = cards.move_card(tx, world.card_ids[0], "in_progress", world.actor_id, reason="Human unblocked")
    assert card.lane_id == "in_progress"
    assert card.claimed_by == agent.actor_id
