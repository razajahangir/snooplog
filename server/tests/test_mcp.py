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


async def test_server_offers_the_agent_tools(running_app: FastAPI, world: World, make_key: MakeKey) -> None:
    raw, _ = make_key()

    async with connect(running_app, raw) as session:
        tools = await session.list_tools()

    expected = """get_rule_set get_plan save_plan add_stack get_plan_changes create_cards list_cards get_card
                  claim_card release_card tick_acceptance get_card_events set_status update_card
                  delete_card add_comment get_recent_comments"""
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


async def test_human_comment_on_a_claimed_card_is_refused(
    running_app: FastAPI, db: Database, world: World, make_key: MakeKey
) -> None:
    from app.models import AppError

    raw, _ = make_key()
    async with connect(running_app, raw) as session:
        await call(session, "get_plan")
        await call(session, "set_status", key="SM-1", status="in_progress", reason="Start")
        await call(session, "claim_card", key="SM-1")
        with pytest.raises(AppError) as error, db.transaction() as tx:
            comments.add_comment(tx, world.card_ids[0], world.actor_id, "Use SQLite.", "message", None)
        reply = await call(session, "list_cards")

    assert error.value.code == "claim_locked"
    assert "notifications" not in reply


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
            rule_sets.set_board(tx, world.board_id, "# Rules v2\n- Be kind.\n")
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


async def test_agent_reviews_then_cannot_mark_done(
    running_app: FastAPI, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key()
    async with connect(running_app, raw) as session:
        plan = (await call(session, "get_plan"))["data"]
        created = (
            await call(
                session,
                "create_cards",
                cards=[{"plan_section_id": plan["sections"][0]["id"], "title": "Ship", "acceptance": ["Visible"]}],
            )
        )["data"]
        key = created[0]["card"]["key"]
        await call(session, "set_status", key=key, status="in_progress")
        await call(session, "claim_card", key=key)
        reviewed = await call(session, "set_status", key=key, status="review")
        item_id = reviewed["data"]["card"]["acceptance"][0]["id"]
        ticked = await call(session, "tick_acceptance", key=key, item_id=item_id, done=True)
        refused = await call(session, "set_status", key=key, status="done")
        note = await call(session, "add_comment", key=key, body="Looks fine", kind="decision", reason="Matches the plan")
        trail = await call(session, "get_card_events", key=key, n=20)
    assert reviewed["data"]["moved"] is True
    assert reviewed["data"]["card"]["laneId"] == "review"
    assert reviewed["data"]["card"]["claimedBy"] is None
    assert ticked["data"]["acceptance"][0]["done"] is True
    assert refused["data"]["moved"] is False
    assert "Refused" in refused["data"]["message"]
    assert note["data"]["kind"] == "decision"
    assert trail["data"]["card"]["key"] == key
    assert any(event["heading"] for event in trail["data"]["events"])
    assert "reasonType" not in trail["data"]["events"][0]


async def test_second_agent_cannot_claim_and_owner_can_release(
    running_app: FastAPI, world: World, make_key: MakeKey
) -> None:
    first_raw, _ = make_key("One")
    second_raw, _ = make_key("Two")
    async with connect(running_app, first_raw) as session:
        plan = (await call(session, "get_plan"))["data"]
        created = (
            await call(
                session, "create_cards", cards=[{"plan_section_id": plan["sections"][0]["id"], "title": "Hold"}]
            )
        )["data"]
        key = created[0]["card"]["key"]
        await call(session, "set_status", key=key, status="in_progress")
        await call(session, "claim_card", key=key)
    async with connect(running_app, second_raw) as session:
        stolen = await call(session, "claim_card", key=key)
    async with connect(running_app, first_raw) as session:
        released = await call(session, "release_card", key=key)
    assert stolen["data"]["claimed"] is False
    assert released["data"]["released"] is True
    assert released["data"]["card"]["claimedBy"] is None


async def test_ask_first_keeps_the_plan_pending(
    running_app: FastAPI, db: Database, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key()
    async with connect(running_app, raw) as session:
        await call(session, "get_plan")
        await call(session, "get_rule_set")
        with db.transaction() as tx:
            tx.run("UPDATE boards SET agent_auto_pull = 0 WHERE id = :b", b=world.board_id)
            plans.save_plan(tx, world.board_id, world.actor_id, "# Plan v2\n\n## Work\nDo it.\n", "Rewrite", [])
        first = await call(session, "list_cards")
        second = await call(session, "list_cards")
        await call(session, "get_plan")
        third = await call(session, "list_cards")
    assert first["notifications"]["plan_updated"] is True
    assert second["notifications"]["plan_updated"] is True
    assert "notifications" not in third


async def test_human_cannot_change_a_claimed_card(
    client: httpx.AsyncClient, db: Database, world: World, make_key: MakeKey
) -> None:
    from app.services import cards as cards_service

    _, key = make_key()
    card_id = world.card_ids[0]
    with db.transaction() as tx:
        cards_service.move_card(tx, card_id, "in_progress", world.actor_id)
        cards_service.claim_card(tx, card_id, key.actor_id)
    moved = await client.post(f"/api/cards/{card_id}/move", json={"laneId": "done"})
    comment = await client.post(
        f"/api/cards/{card_id}/comments", json={"body": "Stop", "kind": "blocker"}
    )
    edited = await client.patch(f"/api/cards/{card_id}", json={"title": "Renamed"})
    assert moved.status_code == 403
    assert comment.status_code == 403
    assert edited.status_code == 403


async def test_tick_untick_and_unknown_acceptance_item(
    running_app: FastAPI, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key()
    async with connect(running_app, raw) as session:
        plan = (await call(session, "get_plan"))["data"]
        created = (
            await call(
                session,
                "create_cards",
                cards=[{"plan_section_id": plan["sections"][0]["id"], "title": "Ticks", "acceptance": ["Shown"]}],
            )
        )["data"]
        key = created[0]["card"]["key"]
        await call(session, "set_status", key=key, status="in_progress")
        await call(session, "claim_card", key=key)
        item_id = created[0]["card"]["acceptance"][0]["id"]
        ticked = await call(session, "tick_acceptance", key=key, item_id=item_id, done=True)
        unticked = await call(session, "tick_acceptance", key=key, item_id=item_id, done=False)
        missing = await session.call_tool("tick_acceptance", {"key": key, "item_id": "missing", "done": True})
        trail = await call(session, "get_card_events", key=key, n=20)
    assert ticked["data"]["acceptance"][0]["done"] is True
    assert unticked["data"]["acceptance"][0]["done"] is False
    assert missing.isError is True
    headings = [event["heading"] for event in trail["data"]["events"]]
    assert any("ticked" in heading for heading in headings)
    assert any("unticked" in heading for heading in headings)


async def test_card_events_order_cap_scope_and_empty(
    running_app: FastAPI, db: Database, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key()
    scoped, _ = make_key("Design only", label_names=["design"])
    card_id = world.card_ids[0]
    with db.transaction() as tx:
        tx.run("DELETE FROM events WHERE card_id = :c", c=card_id)
    async with connect(running_app, raw) as session:
        empty = await call(session, "get_card_events", key="SM-1", n=10)
    assert empty["data"]["events"] == []
    assert empty["data"]["card"]["key"] == "SM-1"

    with db.transaction() as tx:
        for i in range(60):
            tx.run(
                """INSERT INTO events (id, board_id, card_id, actor_id, type, at, summary)
                   VALUES (:id, :b, :c, :a, 'card_updated', :at, :summary)""",
                id=f"evt-{i:02d}", b=world.board_id, c=card_id, a=world.actor_id,
                at=f"2027-01-01T00:{i // 60:02d}:{i % 60:02d}.000000Z", summary=f"event {i}",
            )
    async with connect(running_app, raw) as session:
        capped = await call(session, "get_card_events", key="SM-1", n=100)
    headings = [event["heading"] for event in capped["data"]["events"]]
    assert len(headings) == 50
    assert headings[0] == "event 10"
    assert headings[-1] == "event 59"

    async with connect(running_app, scoped) as session:
        hidden = await session.call_tool("get_card_events", {"key": "SM-1", "n": 5})
    assert hidden.isError is True


async def test_add_stack_versions_and_refuses_a_scoped_key(
    running_app: FastAPI, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key()
    scoped, _ = make_key("Narrow", label_names=["dev"])
    async with connect(running_app, raw) as session:
        added = await call(session, "add_stack", name="SQLite", category="Database", catalog_id="sqlite", why="Local")
        again = await call(session, "add_stack", name="Other name", category="Database", catalog_id="sqlite")
    assert added["data"]["version"] == 2
    assert added["data"]["stack"][0]["name"] == "SQLite"
    assert added["data"]["stack"][0]["why"] == "Local"
    assert again["data"]["version"] == 2
    assert len(again["data"]["stack"]) == 1

    async with connect(running_app, scoped) as session:
        refused = await session.call_tool("add_stack", {"name": "Redis", "category": "Database"})
    assert refused.isError is True


async def test_review_stays_open_for_content_and_a_human_marks_done(
    running_app: FastAPI, client: httpx.AsyncClient, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key()
    async with connect(running_app, raw) as session:
        plan = (await call(session, "get_plan"))["data"]
        created = (
            await call(
                session,
                "create_cards",
                cards=[{"plan_section_id": plan["sections"][0]["id"], "title": "Review me", "acceptance": ["Ready"]}],
            )
        )["data"]
        key = created[0]["card"]["key"]
        card_id = created[0]["card"]["id"]
        await call(session, "set_status", key=key, status="in_progress")
        claimed = await call(session, "claim_card", key=key)
        blocked = await call(session, "add_comment", key=key, body="Need a name", kind="blocker")
        assert blocked["data"]["kind"] == "blocker"
        resumed = await call(session, "set_status", key=key, status="in_progress")
        reviewed = await call(session, "set_status", key=key, status="review")
        still = await call(session, "set_status", key=key, status="in_progress")
        todo = await call(session, "set_status", key=key, status="todo")
        backlog = await call(session, "set_status", key=key, status="backlog")
        question = await call(session, "add_comment", key=key, body="One more look?", kind="blocker")
        card = (await call(session, "get_card", key=key))["data"]
    assert claimed["data"]["claimed"] is True
    assert resumed["data"]["card"]["laneId"] == "in_progress"
    assert resumed["data"]["card"]["claimedBy"] is not None
    assert reviewed["data"]["card"]["claimedBy"] is None
    assert still["data"]["moved"] is False
    assert todo["data"]["moved"] is False
    assert backlog["data"]["moved"] is False
    assert question["data"]["kind"] == "blocker"
    assert card["laneId"] == "review"
    done = await client.post(f"/api/cards/{card_id}/move", json={"laneId": "done"})
    assert done.status_code == 200
    assert done.json()["laneId"] == "done"


async def test_release_writes_an_unclaimed_event(
    running_app: FastAPI, db: Database, world: World, make_key: MakeKey
) -> None:
    raw, key = make_key()
    async with connect(running_app, raw) as session:
        await call(session, "set_status", key="SM-1", status="in_progress")
        await call(session, "claim_card", key="SM-1")
        await call(session, "release_card", key="SM-1")
    with db.transaction() as tx:
        row = tx.one(
            """SELECT type FROM events WHERE card_id = :c AND type = 'unclaimed' AND actor_id = :a
               ORDER BY at DESC LIMIT 1""",
            c=world.card_ids[0], a=key.actor_id,
        )
    assert row is not None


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
            tx.run("UPDATE boards SET agent_auto_pull = 0 WHERE id = :b", b=world.board_id)
            tx.run(
                """INSERT INTO comments (id, card_id, actor_id, body, kind, created_at)
                   VALUES (:id, :card, :actor, :body, 'message', :at)""",
                id=comment_id, card=world.card_ids[0], actor=world.actor_id, body="Please read this", at=now(),
            )
        first = await call(session, "list_cards")
        second = await call(session, "list_cards")
        await call(session, "get_recent_comments", key="SM-1", n=5)
        third = await call(session, "list_cards")
    assert [c["body"] for c in first["notifications"]["comments"]] == ["Please read this"]
    assert [c["body"] for c in second["notifications"]["comments"]] == ["Please read this"]
    assert "notifications" not in third
    assert key.id
