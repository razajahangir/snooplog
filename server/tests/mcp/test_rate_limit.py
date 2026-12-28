"""A valid MCP key is not blocked by failed attempts from the same IP."""

import pytest
from fastapi import FastAPI

from app.errors import AppError, RateLimited
from app.mcp.server import _run_tool
from tests.conftest import World
from tests.mcp.helpers import MakeKey


def _ok(tx: object, agent: object) -> dict[str, bool]:
    del tx, agent
    return {"ok": True}


def test_valid_key_works_after_failed_attempts_on_the_same_ip(
    app: FastAPI, world: World, make_key: MakeKey
) -> None:
    del world
    raw, _ = make_key()
    for _ in range(12):
        app.state.limiter.hit("keyfail:203.0.113.5", 60)
    data, _notifications = _run_tool(app, _ok, {}, f"Bearer {raw}", "203.0.113.5")
    assert data == {"ok": True}


def test_repeated_bad_keys_are_rate_limited(app: FastAPI, world: World) -> None:
    del world
    for _ in range(10):
        with pytest.raises(AppError) as error:
            _run_tool(app, _ok, {}, "Bearer sl_live_not-a-real-key", "203.0.113.9")
        assert error.value.status == 401
    with pytest.raises(RateLimited):
        _run_tool(app, _ok, {}, "Bearer sl_live_not-a-real-key", "203.0.113.9")
