"""Card tools over MCP."""

import httpx
import pytest
from fastapi import FastAPI

from app.db import Database
from tests.conftest import World
from tests.mcp.helpers import MakeKey, call, connect

pytestmark = pytest.mark.anyio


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
        note = await call(
            session, "add_comment", key=key, body="Looks fine", kind="decision", reason="Matches the plan",
        )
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
        tx.run("DELETE FROM events WHERE card_id = :card_id", card_id=card_id)
    async with connect(running_app, raw) as session:
        empty = await call(session, "get_card_events", key="SM-1", n=10)
    assert empty["data"]["events"] == []
    assert empty["data"]["card"]["key"] == "SM-1"

    with db.transaction() as tx:
        for index in range(60):
            tx.run(
                """INSERT INTO events (id, board_id, card_id, actor_id, type, at, summary)
                   VALUES (:id, :board_id, :card_id, :actor_id, 'card_updated', :at, :summary)""",
                id=f"evt-{index:02d}", board_id=world.board_id, card_id=card_id, actor_id=world.actor_id,
                at=f"2027-01-01T00:{index // 60:02d}:{index % 60:02d}.000000Z", summary=f"event {index}",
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
            """SELECT type FROM events WHERE card_id = :card_id AND type = 'unclaimed' AND actor_id = :actor_id
               ORDER BY at DESC LIMIT 1""",
            card_id=world.card_ids[0], actor_id=key.actor_id,
        )
    assert row is not None
