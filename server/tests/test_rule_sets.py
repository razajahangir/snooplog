"""Board rule sets: one markdown per board, no user-level default."""

import httpx
import pytest
from fastapi import FastAPI

from app.rule_set import DEFAULT_RULE_SET
from app.services import boards, rule_sets
from tests.conftest import World
from tests.test_mcp import MakeKey, call, connect

pytestmark = pytest.mark.anyio


def test_new_board_stores_the_canned_rule_set(db, world: World) -> None:
    from app.db import Database

    assert isinstance(db, Database)
    with db.transaction() as tx:
        other = boards.create_board(tx, world.user_id, world.actor_id, "Second", "mint")
        resolved = rule_sets.for_board(tx, other.id)
    assert resolved.markdown == DEFAULT_RULE_SET
    assert resolved.agent_auto_pull is True
    assert ".cursor/rules/snooplog.mdc" in resolved.install


def test_board_rule_set_does_not_follow_another_board(db, world: World) -> None:
    with db.transaction() as tx:
        other = boards.create_board(tx, world.user_id, world.actor_id, "Other", "mint")
        rule_sets.set_board(tx, world.board_id, "# Only this board\n")
        mine = rule_sets.for_board(tx, world.board_id)
        theirs = rule_sets.for_board(tx, other.id)
    assert mine.markdown == "# Only this board"
    assert theirs.markdown == DEFAULT_RULE_SET


async def test_rest_rule_set_is_board_only(client: httpx.AsyncClient, world: World) -> None:
    missing = await client.get("/api/rule-set")
    assert missing.status_code == 404

    board = await client.get(f"/api/boards/{world.board_id}/rule-set")
    assert board.status_code == 200
    assert board.json()["markdown"] == DEFAULT_RULE_SET
    assert board.json()["agentAutoPull"] is True
    assert "usesDefault" not in board.json()

    saved = await client.put(f"/api/boards/{world.board_id}/rule-set", json={"markdown": "# Board only\n"})
    assert saved.status_code == 200
    assert saved.json()["markdown"] == "# Board only"

    empty = await client.put(f"/api/boards/{world.board_id}/rule-set", json={"markdown": None})
    assert empty.status_code == 400


async def test_mcp_get_rule_set_is_the_board(
    running_app: FastAPI, db, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key()
    async with connect(running_app, raw) as session:
        first = (await call(session, "get_rule_set"))["data"]
    assert first["markdown"] == DEFAULT_RULE_SET
    assert first["agentAutoPull"] is True
    assert "source" not in first

    with db.transaction() as tx:
        rule_sets.set_board(tx, world.board_id, "# MCP custom\n")

    async with connect(running_app, raw) as session:
        second = (await call(session, "get_rule_set"))["data"]
    assert second["markdown"] == "# MCP custom"


def test_custom_rule_text_is_prepended_once_and_agent_tables_are_gone(db, world: World) -> None:
    from app.rule_set import RULE_MARKER

    custom = "# Local extra\n- Keep this."
    with db.transaction() as tx:
        tx.run("UPDATE boards SET rule_set = :m WHERE id = :b", m=custom, b=world.board_id)
    db._seed_board_rules()
    db._seed_board_rules()
    with db.transaction() as tx:
        text = rule_sets.for_board(tx, world.board_id).markdown
        tables = {row["name"] for row in tx.all("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert text.index(RULE_MARKER) < text.index("Local extra")
    assert text.endswith(custom)
    assert "user_default_rule_sets" not in tables
    assert "default_rule_set" not in tables
