"""Plan tools over MCP."""

import pytest
from fastapi import FastAPI

from tests.conftest import World
from tests.mcp.helpers import MakeKey, call, connect

pytestmark = pytest.mark.anyio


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
    assert [section["title"] for section in saved["sections"]] == ["New plan", "Part"]
    assert saved["stack"][0]["name"] == "FastAPI"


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


async def test_label_scoped_key_cannot_save_plan(
    running_app: FastAPI, world: World, make_key: MakeKey
) -> None:
    raw, _ = make_key("Scoped", label_names=["dev"])
    async with connect(running_app, raw) as session:
        result = await session.call_tool(
            "save_plan",
            {"markdown": "# Nope\n", "stack": [], "hint": "attack"},
        )
    assert result.isError is True
    assert "full-scope" in str(result.content).lower() or "forbidden" in str(result.content).lower()
