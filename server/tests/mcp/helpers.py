"""MCP client helpers shared by tests that talk to /mcp."""

import json
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

import httpx
from fastapi import FastAPI
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from app.keys.models import ApiKey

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
