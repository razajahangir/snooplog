"""get_rule_set over MCP returns the board rule set."""

import pytest
from fastapi import FastAPI

from app.db import Database
from app.rule_sets import service as rule_sets
from app.rule_sets.default_rule_set import DEFAULT_RULE_SET
from tests.conftest import World
from tests.mcp.helpers import MakeKey, call, connect

pytestmark = pytest.mark.anyio


async def test_mcp_get_rule_set_is_the_board(
    running_app: FastAPI, db: Database, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key()
    async with connect(running_app, raw) as session:
        first = (await call(session, "get_rule_set"))["data"]
    assert first["markdown"] == DEFAULT_RULE_SET
    assert first["agentAutoPull"] is True
    assert first["version"] >= 1
    assert "hint" in first
    assert "gitRemote" in first
    assert "source" not in first

    with db.transaction() as tx:
        rule_sets.set_board(tx, world.board_id, "# MCP custom\n")

    async with connect(running_app, raw) as session:
        second = (await call(session, "get_rule_set"))["data"]
    assert second["markdown"] == "# MCP custom"
