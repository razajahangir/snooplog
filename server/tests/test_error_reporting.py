"""Sentry hears about unexpected errors only, and never receives personal data or secrets."""

import json
from collections.abc import Callable, Iterator
from typing import Any

import httpx
import pytest
import sentry_sdk
from fastapi import FastAPI

from app.config import load_settings
from app.error_reporting import start_error_reporting
from app.keys.models import ApiKey
from app.mcp import tools
from tests.conftest import World
from tests.mcp.helpers import connect

pytestmark = pytest.mark.anyio


class Recorder(sentry_sdk.transport.Transport):
    def __init__(self) -> None:
        super().__init__()
        self.sent: list[dict[str, Any]] = []

    def capture_envelope(self, envelope: Any) -> None:
        self.sent += [event for item in envelope.items if (event := item.get_event())]


@pytest.fixture
def recorder(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> Iterator[Recorder]:
    transport = Recorder()
    monkeypatch.setenv("SENTRY_DSN", "https://public@sentry.test/1")
    start_error_reporting(load_settings(), transport)
    yield transport
    sentry_sdk.get_global_scope().set_client(None)


async def test_a_crash_is_reported_without_personal_data(
    app: FastAPI, world: World, recorder: Recorder, monkeypatch: pytest.MonkeyPatch
) -> None:
    def crash(*_: Any, **__: Any) -> None:
        raise RuntimeError("something broke")

    monkeypatch.setattr("app.cards.service.update_card", crash)
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://test", cookies={"sl_session": world.cookie}
    ) as client:
        response = await client.patch(
            f"/api/cards/{world.card_ids[0]}?email=private@example.com",
            json={"title": "Private title"},
            headers={"X-Test": "private-header", "CF-Connecting-IP": "203.0.113.9"},
        )
    assert response.status_code == 500
    assert len(recorder.sent) == 1
    text = json.dumps(recorder.sent[0], default=str)
    assert "something broke" in text
    for private in ("Private title", "private@", "private-header", "203.0.113.9", world.cookie, "dev@example.com"):
        assert private not in text


async def test_an_expected_refusal_is_not_reported(
    app: FastAPI, world: World, client: httpx.AsyncClient, recorder: Recorder
) -> None:
    assert (await client.get("/api/cards/missing")).status_code == 404
    assert recorder.sent == []


async def test_a_crash_inside_an_agent_tool_is_reported(
    running_app: FastAPI, make_key: Callable[..., tuple[str, ApiKey]], recorder: Recorder,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw, _ = make_key()

    def crash(*_: Any, **__: Any) -> None:
        raise RuntimeError("tool broke")

    assert tools.TOOLS
    monkeypatch.setattr("app.cards.agent_cards.list_cards_for_agent", crash)
    async with connect(running_app, raw) as session:
        assert (await session.call_tool("list_cards", {})).isError
        assert (await session.call_tool("get_card", {"key": "NO-1"})).isError
    text = json.dumps(recorder.sent, default=str)
    assert "tool broke" in text
    assert raw not in text
    assert "NO-1" not in text
