"""Rules that keep agents, links and request floods in check."""

from collections.abc import Callable

import httpx
import pytest
from fastapi import FastAPI

from app.db import Database
from app.models import ApiKey
from app.ratelimit import RateLimiter
from tests.conftest import World

pytestmark = pytest.mark.anyio


def test_rate_limiter_counts_only_the_window() -> None:
    limiter = RateLimiter()
    assert [limiter.hit("a", 60) for _ in range(3)] == [1, 2, 3]
    assert limiter.count("b", 60) == 0
    assert limiter.count("a", 0.0) == 0  # everything is older than a zero-second window


async def test_login_routes_are_rate_limited(client: httpx.AsyncClient) -> None:
    codes = [(await client.get("/api/auth/dev-login")).status_code for _ in range(32)]
    assert codes[-1] == 429
    assert 429 not in codes[:30]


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


async def test_agents_cannot_use_an_archived_board(
    running_app: FastAPI, db: Database, world: World, make_key: Callable[..., tuple[str, ApiKey]]
) -> None:
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    raw, _ = make_key()
    with db.transaction() as tx:
        tx.run("UPDATE boards SET archived_at = '2026-01-01T00:00:00Z' WHERE id = :b", b=world.board_id)
    http = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=running_app),
        headers={"Authorization": f"Bearer {raw}"},
        follow_redirects=True,
    )
    async with (
        http,
        streamable_http_client("http://test/mcp", http_client=http) as (read, write, _),
        ClientSession(read, write) as session,
    ):
        await session.initialize()
        result = await session.call_tool("list_cards", {})
    assert result.isError
    assert "archived" in str(result.content).lower()


def test_prune_removes_only_expired_rows(db: Database, world: World) -> None:
    session = "INSERT INTO sessions (id, user_id, created_at, expires_at) VALUES ('old', :u, 'x', :at)"
    key = "INSERT INTO idempotency_keys (user_id, key, resource_id, created_at) VALUES (:u, :k, 'r', :at)"
    with db.transaction() as tx:
        tx.run(session, u=world.user_id, at="2000-01-01T00:00:00Z")
        tx.run(key, u=world.user_id, k="old", at="2000-01-01T00:00:00Z")
        tx.run(key, u=world.user_id, k="new", at="2999-01-01T00:00:00Z")
    db.prune()
    with db.read_transaction() as tx:
        assert tx.one("SELECT 1 AS x FROM sessions WHERE id = 'old'") is None
        assert tx.one("SELECT 1 AS x FROM sessions WHERE user_id = :u", u=world.user_id) is not None  # the live one
        assert tx.one("SELECT 1 AS x FROM idempotency_keys WHERE key = 'old'") is None
        assert tx.one("SELECT 1 AS x FROM idempotency_keys WHERE key = 'new'") is not None
