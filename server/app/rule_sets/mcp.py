"""MCP tool for the board rule set."""

from typing import Any

from app.db import Tx
from app.keys.models import ApiKey
from app.keys.service import mark_rule_set_seen
from app.mcp.tools import tool
from app.rule_sets.service import for_board, version_for_board


@tool
def get_rule_set(tx: Tx, agent: ApiKey) -> Any:
    """The rules every agent must follow on this board, plus `version`, `hint`, and `gitRemote`.
    Write `markdown` into the project rule-set path in `install`. Call again only when `version` changes."""
    rules = for_board(tx, agent.board_id)
    mark_rule_set_seen(tx, agent.id, version_for_board(tx, agent.board_id))
    return rules
