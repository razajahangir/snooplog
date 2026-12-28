"""REST for a board's rule set."""

import httpx
import pytest

from app.rule_sets.default_rule_set import DEFAULT_RULE_SET
from tests.conftest import World

pytestmark = pytest.mark.anyio


async def test_rest_rule_set_is_board_only(client: httpx.AsyncClient, world: World) -> None:
    missing = await client.get("/api/rule-set")
    assert missing.status_code == 404

    board = await client.get(f"/api/boards/{world.board_id}/rule-set")
    assert board.status_code == 200
    assert board.json()["markdown"] == DEFAULT_RULE_SET
    assert board.json()["agentAutoPull"] is True
    assert board.json()["version"] >= 1
    assert "gitRemote" in board.json()
    assert "usesDefault" not in board.json()

    saved = await client.put(f"/api/boards/{world.board_id}/rule-set", json={"markdown": "# Board only\n"})
    assert saved.status_code == 200
    assert saved.json()["markdown"] == "# Board only"

    empty = await client.put(f"/api/boards/{world.board_id}/rule-set", json={"markdown": None})
    assert empty.status_code == 400
