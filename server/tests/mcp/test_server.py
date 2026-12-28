"""The MCP server, tested through the official client over the real /mcp endpoint."""

import json
from collections.abc import Callable

import httpx
import pytest
from fastapi import FastAPI

from app.comments import service as comments
from app.db import Database
from app.keys import service as keys
from app.keys.models import ApiKey
from app.plans import service as plans
from app.rule_sets import service as rule_sets
from tests.conftest import World
from tests.mcp.helpers import MakeKey, call, connect

pytestmark = pytest.mark.anyio


async def test_server_offers_the_agent_tools(running_app: FastAPI, world: World, make_key: MakeKey) -> None:
    raw, _ = make_key()

    async with connect(running_app, raw) as session:
        tools = await session.list_tools()

    expected = """get_rule_set get_plan save_plan add_stack get_plan_changes create_cards list_cards get_card
                  claim_card release_card tick_acceptance get_card_events set_status update_card
                  finish_card get_updates delete_card add_comment get_recent_comments"""
    assert sorted(tool.name for tool in tools.tools) == sorted(expected.split())


async def test_tools_do_not_ask_for_a_board_id_or_key(running_app: FastAPI, world: World, make_key: MakeKey) -> None:
    raw, _ = make_key()

    async with connect(running_app, raw) as session:
        tools = {tool.name: tool for tool in (await session.list_tools()).tools}

    assert list(tools["claim_card"].inputSchema["properties"]) == ["key"]
    assert "board_id" not in json.dumps(tools["list_cards"].inputSchema)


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


async def test_human_comment_on_a_claimed_card_notifies_the_agent(
    running_app: FastAPI, db: Database, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key()
    async with connect(running_app, raw) as session:
        await call(session, "get_plan")
        await call(session, "set_status", key="SM-1", status="in_progress", reason="Start")
        await call(session, "claim_card", key="SM-1")
        with db.transaction() as tx:
            comments.add_comment(tx, world.card_ids[0], world.actor_id, "Use SQLite.", "message", None)
        reply = await call(session, "list_cards")

    assert [comment["body"] for comment in reply["notifications"]["comments"]] == ["Use SQLite."]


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


async def test_rule_set_edit_pings_once_on_the_next_mcp_call(
    running_app: FastAPI, db: Database, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key()
    async with connect(running_app, raw) as session:
        await call(session, "get_plan")
        await call(session, "get_rule_set")
        with db.transaction() as tx:
            rule_sets.set_board(tx, world.board_id, "# Rules v2\n- Be kind.\n")
        first = await call(session, "list_cards")
        second = await call(session, "list_cards")
    assert first["changes"]["rule_set"] == "updated"
    assert first["changes"]["since_version"] == 2
    assert first["changes"]["rule_set_version"] == 2
    assert first["changes"]["rule_set_hint"]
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


async def test_ask_first_keeps_the_plan_pending(
    running_app: FastAPI, db: Database, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key()
    async with connect(running_app, raw) as session:
        await call(session, "get_plan")
        await call(session, "get_rule_set")
        with db.transaction() as tx:
            tx.run("UPDATE boards SET agent_auto_pull = 0 WHERE id = :board_id", board_id=world.board_id)
            plans.save_plan(tx, world.board_id, world.actor_id, "# Plan v2\n\n## Work\nDo it.\n", "Rewrite", [])
        first = await call(session, "list_cards")
        second = await call(session, "list_cards")
        await call(session, "get_plan")
        third = await call(session, "list_cards")
    assert first["notifications"]["plan_updated"] is True
    assert second["notifications"]["plan_updated"] is True
    assert "notifications" not in third


async def test_ask_first_does_not_mark_comments_read(
    running_app: FastAPI, db: Database, world: World, make_key: MakeKey
) -> None:
    from app.db import new_id, now

    raw, key = make_key()
    comment_id = new_id()
    async with connect(running_app, raw) as session:
        await call(session, "get_plan")
        await call(session, "get_rule_set")
        await call(session, "set_status", key="SM-1", status="in_progress")
        await call(session, "claim_card", key="SM-1")
        with db.transaction() as tx:
            tx.run("UPDATE boards SET agent_auto_pull = 0 WHERE id = :board_id", board_id=world.board_id)
            tx.run(
                """INSERT INTO comments (id, card_id, actor_id, body, kind, created_at)
                   VALUES (:id, :card, :actor, :body, 'message', :at)""",
                id=comment_id, card=world.card_ids[0], actor=world.actor_id, body="Please read this", at=now(),
            )
        first = await call(session, "list_cards")
        second = await call(session, "list_cards")
        await call(session, "get_recent_comments", key="SM-1", n=5)
        third = await call(session, "list_cards")
    assert [comment["body"] for comment in first["notifications"]["comments"]] == ["Please read this"]
    assert [comment["body"] for comment in second["notifications"]["comments"]] == ["Please read this"]
    assert "notifications" not in third
    assert key.id


async def test_agents_cannot_use_an_archived_board(
    running_app: FastAPI, db: Database, world: World, make_key: Callable[..., tuple[str, ApiKey]]
) -> None:
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    raw, _ = make_key()
    with db.transaction() as tx:
        tx.run("UPDATE boards SET archived_at = '2026-01-01T00:00:00Z' WHERE id = :board_id", board_id=world.board_id)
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
