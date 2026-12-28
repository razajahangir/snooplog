"""The list of MCP tools. Feature `mcp.py` files mark functions with `@tool`."""

from collections.abc import Callable
from typing import Any

TOOLS: list[Callable[..., Any]] = []


def tool(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Mark a function as an MCP tool. `create_mcp` registers everything marked this way."""
    TOOLS.append(fn)
    return fn
