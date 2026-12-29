"""Sentry gets one record per request: the route and where the time went, never ids, addresses or content."""

import json
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
import sentry_sdk
from fastapi import FastAPI

from app import request_timings
from app.config import load_settings
from app.error_reporting import start_error_reporting
from app.keys.models import ApiKey
from tests.conftest import World
from tests.mcp.helpers import call, connect

pytestmark = pytest.mark.anyio


class SpanRecorder(sentry_sdk.transport.Transport):
    def __init__(self) -> None:
        super().__init__()
        self.text = ""

    def capture_envelope(self, envelope: Any) -> None:
        self.text += envelope.serialize().decode()

    def spans(self) -> list[dict[str, Any]]:
        sentry_sdk.flush()
        found = [json.loads(line) for line in self.text.splitlines() if '"items":' in line]
        return [span for batch in found for span in batch["items"]]


@pytest.fixture
def recorder(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> Iterator[SpanRecorder]:
    transport = SpanRecorder()
    monkeypatch.setenv("SENTRY_DSN", "https://public@sentry.test/1")
    start_error_reporting(load_settings(), transport)
    yield transport
    sentry_sdk.get_global_scope().set_client(None)


def _number(span: dict[str, Any], name: str) -> int:
    value: int = span["attributes"][f"snooplog.{name}"]["value"]
    return value


async def test_a_save_is_timed_without_personal_data(
    app: FastAPI, world: World, recorder: SpanRecorder, database_url: str
) -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test", cookies={"sl_session": world.cookie}
    ) as client:
        response = await client.patch(
            f"/api/cards/{world.card_ids[0]}?email=private@example.com",
            json={"title": "Private title"},
            headers={"User-Agent": "private-browser", "CF-Connecting-IP": "203.0.113.9"},
        )
    assert response.status_code == 200
    [span] = recorder.spans()
    assert span["name"] == "/api/cards/{card_id}"
    assert _number(span, "save_queue_ms") >= 0
    assert _number(span, "server_paused_ms") >= 0
    if not database_url.startswith("file:"):
        assert _number(span, "db_trips") > 1
        assert _number(span, "db_ms") >= 0
    for private in ("Private title", "private@", "private-browser", "203.0.113.9", world.cookie, world.card_ids[0]):
        assert private not in recorder.text


async def test_an_agent_call_is_named_after_its_tool(
    running_app: FastAPI, make_key: Callable[..., tuple[str, ApiKey]], recorder: SpanRecorder
) -> None:
    raw, _ = make_key()
    async with connect(running_app, raw) as session:
        await call(session, "list_cards")
    named = [span for span in recorder.spans() if span["name"] == "agent list_cards"]
    assert len(named) == 1
    assert named[0]["attributes"]["sentry.segment.name"]["value"] == "agent list_cards"
    assert raw not in recorder.text


async def test_health_checks_are_not_timed_and_unknown_addresses_are_not_sent(
    client: httpx.AsyncClient, recorder: SpanRecorder
) -> None:
    await client.get("/api/health")
    await client.get("/nothing/private-name")
    assert len(recorder.spans()) == 1
    assert "private-name" not in recorder.text


def test_reads_how_long_the_host_paused_the_server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    stats = tmp_path / "cpu.stat"
    stats.write_text("usage_usec 100126\nnr_throttled 8\nthrottled_usec 606560\n")
    monkeypatch.setattr(request_timings, "CPU_STATS", stats)
    assert request_timings._milliseconds_paused() == 606.56
    monkeypatch.setattr(request_timings, "CPU_STATS", tmp_path / "missing")
    assert request_timings._milliseconds_paused() == 0
