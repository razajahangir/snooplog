"""The MCP server, tested through the official client over the real /mcp endpoint."""

import json
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from app.db import Database
from app.models import ApiKey
from app.services import comments, keys, plans, rule_sets
from tests.conftest import World

pytestmark = pytest.mark.anyio

MakeKey = Callable[..., tuple[str, ApiKey]]


@asynccontextmanager
async def connect(app: FastAPI, raw_key: str) -> AsyncIterator[ClientSession]:
    """An MCP client talking to the app in-process, authenticated with a key."""
    http = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), headers={"Authorization": f"Bearer {raw_key}"}, follow_redirects=True
    )
    async with (
        http,
        streamable_http_client("http://test/mcp", http_client=http) as (read, write, _),
        ClientSession(read, write) as session,
    ):
        await session.initialize()
        yield session


async def call(session: ClientSession, tool: str, **arguments: Any) -> dict[str, Any]:
    """Call a tool and return its `{ data, notifications? }` reply."""
    result = await session.call_tool(tool, arguments)
    assert not result.isError, result.content
    text = result.content[0].text  # type: ignore[union-attr]
    reply: dict[str, Any] = json.loads(text)
    return reply


async def test_server_offers_the_thirteen_tools(running_app: FastAPI, world: World, make_key: MakeKey) -> None:
    raw, _ = make_key()

    async with connect(running_app, raw) as session:
        tools = await session.list_tools()

    expected = """get_rule_set get_plan save_plan get_plan_changes create_cards list_cards get_card
                  claim_card set_status update_card delete_card add_comment get_recent_comments"""
    assert sorted(t.name for t in tools.tools) == sorted(expected.split())


async def test_tools_do_not_ask_for_a_board_id_or_key(running_app: FastAPI, world: World, make_key: MakeKey) -> None:
    raw, _ = make_key()

    async with connect(running_app, raw) as session:
        tools = {t.name: t for t in (await session.list_tools()).tools}

    assert list(tools["claim_card"].inputSchema["properties"]) == ["key"]
    assert "board_id" not in json.dumps(tools["list_cards"].inputSchema)


async def test_agent_round_trip_from_plan_to_blocked_card(
    running_app: FastAPI, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key()
    async with connect(running_app, raw) as session:
        plan = (await call(session, "get_plan"))["data"]
        section_id = plan["sections"][0]["id"]
        created = (await call(session, "create_cards", cards=[{"plan_section_id": section_id, "title": "Login"}]))[
            "data"
        ]
        key = created[0]["card"]["key"]
        await call(session, "set_status", key=key, status="in_progress", reason="Starting")
        await call(session, "claim_card", key=key)

        await call(session, "add_comment", key=key, body="Which provider?", kind="blocker")

        card = (await call(session, "get_card", key=key))["data"]
    assert card["laneId"] == "blocked"
    assert card["claimedBy"] is not None
    assert card["recentComments"][-1]["kind"] == "blocker"


async def test_save_plan_creates_a_version_with_section_ids(
    running_app: FastAPI, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key()
    stack = [{"name": "FastAPI", "category": "Backend", "catalog_id": "fastapi"}]

    async with connect(running_app, raw) as session:
        saved = (
            await call(session, "save_plan", markdown="# New plan\n\n## Part\ntext\n", stack=stack, hint="Rewrite")
        )["data"]

    assert saved["version"] == 2
    assert [s["title"] for s in saved["sections"]] == ["New plan", "Part"]
    assert saved["stack"][0]["name"] == "FastAPI"


async def test_reply_has_no_notifications_when_there_is_nothing_new(
    running_app: FastAPI, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key()
    async with connect(running_app, raw) as session:
        await call(session, "get_plan")  # reading the plan clears plan_updated

        reply = await call(session, "list_cards")

    assert "notifications" not in reply
    assert "changes" not in reply


async def test_plan_updated_is_announced_once_then_cleared(
    running_app: FastAPI, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key()
    async with connect(running_app, raw) as session:
        first = await call(session, "list_cards")
        second = await call(session, "list_cards")

    assert first["notifications"]["plan_updated"] is True
    assert first["changes"]["plan"] == "updated"
    assert "changes" not in second
    assert "notifications" not in second


async def test_a_new_comment_on_the_claimed_card_is_announced_once(
    running_app: FastAPI, db: Database, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key()
    async with connect(running_app, raw) as session:
        await call(session, "get_plan")
        await call(session, "set_status", key="SM-1", status="in_progress", reason="Start")
        await call(session, "claim_card", key="SM-1")
        with db.transaction() as tx:
            comments.add_comment(tx, world.card_ids[0], world.actor_id, "Use SQLite.", "message", None)

        first = await call(session, "list_cards")
        second = await call(session, "list_cards")

    assert [c["body"] for c in first["notifications"]["comments"]] == ["Use SQLite."]
    assert "notifications" not in second


async def test_an_agents_own_comments_are_not_announced_back_to_it(
    running_app: FastAPI, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key()
    async with connect(running_app, raw) as session:
        await call(session, "get_plan")
        await call(session, "set_status", key="SM-1", status="in_progress", reason="Start")
        await call(session, "claim_card", key="SM-1")

        reply = await call(session, "add_comment", key="SM-1", body="Working on it")

    assert "notifications" not in reply


async def test_key_scope_hides_other_labels_over_mcp(
    running_app: FastAPI, db: Database, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key("Design only", label_names=["design"])  # no card has a label yet
    async with connect(running_app, raw) as session:
        listed = await call(session, "list_cards")

    assert listed["data"] == []


async def test_a_revoked_key_is_refused(running_app: FastAPI, db: Database, world: World, make_key: MakeKey) -> None:
    raw, key = make_key()
    with db.transaction() as tx:
        keys.revoke_key(tx, key, world.actor_id)

    async with connect(running_app, raw) as session:
        result = await session.call_tool("list_cards", {})

    assert result.isError is True
    assert "revoked" in result.content[0].text  # type: ignore[union-attr]


async def test_using_a_key_updates_last_used_at(
    running_app: FastAPI, db: Database, world: World, make_key: MakeKey
) -> None:
    raw, key = make_key()
    assert key.last_used_at is None

    async with connect(running_app, raw) as session:
        await call(session, "get_rule_set")

    with db.transaction() as tx:
        assert keys.get_key(tx, key.id).last_used_at is not None


async def test_the_raw_key_is_never_stored(db: Database, world: World, make_key: MakeKey) -> None:
    raw, key = make_key()

    with db.transaction() as tx:
        row = tx.one("SELECT key_hash, last4 FROM api_keys WHERE id = :id", id=key.id)

    assert row is not None
    assert raw not in row["key_hash"]
    assert row["last4"] == raw[-4:]
    assert raw.startswith("sl_live_") and len(raw) == len("sl_live_") + 32


async def test_claim_card_refuses_backlog(running_app: FastAPI, world: World, make_key: MakeKey) -> None:
    raw, _ = make_key()
    async with connect(running_app, raw) as session:
        plan = (await call(session, "get_plan"))["data"]
        section_id = plan["sections"][0]["id"]
        created = (await call(session, "create_cards", cards=[{"plan_section_id": section_id, "title": "Claim me"}]))[
            "data"
        ]
        key = created[0]["card"]["key"]
        refused = await call(session, "claim_card", key=key)
        await call(session, "set_status", key=key, status="in_progress", reason="Start")
        claimed = await call(session, "claim_card", key=key)
    assert refused["data"]["claimed"] is False
    assert claimed["data"]["claimed"] is True


async def test_delete_card_removes_a_backlog_card(running_app: FastAPI, world: World, make_key: MakeKey) -> None:
    raw, _ = make_key()
    async with connect(running_app, raw) as session:
        plan = (await call(session, "get_plan"))["data"]
        section_id = plan["sections"][0]["id"]
        created = (await call(session, "create_cards", cards=[{"plan_section_id": section_id, "title": "Throw away"}]))[
            "data"
        ]
        key = created[0]["card"]["key"]
        deleted = await call(session, "delete_card", key=key)
        missing = await session.call_tool("get_card", {"key": key})
    assert deleted["data"]["deleted"] is True
    assert missing.isError is True


async def test_rule_set_edit_pings_once_on_the_next_mcp_call(
    running_app: FastAPI, db: Database, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key()
    async with connect(running_app, raw) as session:
        await call(session, "get_plan")
        await call(session, "get_rule_set")
        with db.transaction() as tx:
            rule_sets.set_default(tx, world.user_id, "# Rules v2\n- Be kind.\n")
        first = await call(session, "list_cards")
        second = await call(session, "list_cards")
    assert first["changes"] == {"rule_set": "updated", "since_version": 2}
    assert "changes" not in second
    assert "notifications" not in first


async def test_plan_edit_pings_once_on_the_next_mcp_call(
    running_app: FastAPI, db: Database, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key()
    async with connect(running_app, raw) as session:
        await call(session, "get_plan")
        await call(session, "get_rule_set")
        with db.transaction() as tx:
            plans.save_plan(tx, world.board_id, world.actor_id, "# Plan v2\n\n## Work\nDo it.\n", "Rewrite", [])
        first = await call(session, "list_cards")
        second = await call(session, "list_cards")
    assert first["changes"]["plan"] == "updated"
    assert first["changes"]["since_version"] == 2
    assert first["notifications"]["plan_updated"] is True
    assert "changes" not in second
    assert "notifications" not in second
