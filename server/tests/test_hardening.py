"""Medium-finding hardening: backgrounds, SSE caps, docs off in prod, chunked bodies."""

import asyncio
import base64
import json
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from starlette.requests import Request
from starlette.types import Message, Scope

from app import events
from app.background_image import validate_background_image
from app.errors import AppError
from app.limits import MAX_BODY_BYTES
from app.main import _receive_body_capped

pytestmark = pytest.mark.anyio


def _request_from_messages(messages: list[Message]) -> Request:
    """Build a Starlette Request whose ASGI receive() yields the given messages in order."""
    queue = list(messages)

    async def receive() -> Message:
        if not queue:
            # Mimic uvicorn after disconnect: immediate http.disconnect with no await.
            return {"type": "http.disconnect"}
        return queue.pop(0)

    scope: Scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/api/cards/x",
        "raw_path": b"/api/cards/x",
        "query_string": b"",
        "headers": [],
        "client": ("127.0.0.1", 50000),
        "server": ("test", 80),
    }
    return Request(scope, receive)


def test_background_image_rejects_css_breakout_and_non_data_urls() -> None:
    with pytest.raises(AppError) as error:
        validate_background_image('data:image/png;base64,abc" ); color:red;')
    assert error.value.code == "invalid_background"
    with pytest.raises(AppError):
        validate_background_image("https://evil.example/x.png")
    with pytest.raises(AppError):
        validate_background_image("javascript:alert(1)")


def test_background_image_accepts_data_png() -> None:
    raw = base64.b64encode(b"\x89PNG\r\n").decode()
    value = f"data:image/png;base64,{raw}"
    assert validate_background_image(value) == value


async def test_sse_subscribe_caps_per_board() -> None:
    board = "board-stream-cap"
    queues = [events.subscribe(board) for _ in range(events.MAX_STREAMS_PER_BOARD)]
    with pytest.raises(AppError) as error:
        events.subscribe(board)
    assert error.value.code == "too_many_streams"
    for queue in queues:
        events.unsubscribe(board, queue)


async def test_openapi_hidden_when_cookie_secure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.main import create_app

    monkeypatch.setenv("SECRET_KEY", "test-secret-key-for-production-mode!!")
    monkeypatch.setenv("DATABASE_URL", f"file:{tmp_path / 'prod.db'}")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    monkeypatch.setenv("ALLOWED_HOSTS", "test")
    app = create_app()
    assert app.docs_url is None
    assert app.openapi_url is None
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        assert (await client.get("/openapi.json")).status_code == 404


async def test_production_accepts_api_snooplog_host(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.main import create_app

    monkeypatch.setenv("SECRET_KEY", "test-secret-key-for-production-mode!!")
    monkeypatch.setenv("DATABASE_URL", f"file:{tmp_path / 'prod-host.db'}")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    monkeypatch.delenv("ALLOWED_HOSTS", raising=False)
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="https://api.snooplog.dev") as client:
        assert (await client.get("/api/me")).status_code == 401
    async with httpx.AsyncClient(transport=transport, base_url="https://evil.example") as client:
        assert (await client.get("/api/me")).status_code == 400


async def test_chunked_body_disconnect_mid_stream_aborts_without_hang() -> None:
    """C1: client hangs up mid-chunked body → abort cleanly; must not spin the event loop."""
    request = _request_from_messages(
        [
            {"type": "http.request", "body": b'{"partial":', "more_body": True},
            {"type": "http.disconnect"},
        ]
    )
    result = await asyncio.wait_for(_receive_body_capped(request, MAX_BODY_BYTES), timeout=1.0)
    assert isinstance(result, JSONResponse)
    assert result.status_code == 400
    assert json.loads(bytes(result.body))["code"] == "client_disconnected"


async def test_chunked_body_size_cap_still_counts_complete_body() -> None:
    """Complete multi-chunk bodies still assemble and reject when over the byte cap."""
    ok = await _receive_body_capped(
        _request_from_messages(
            [
                {"type": "http.request", "body": b"hello ", "more_body": True},
                {"type": "http.request", "body": b"world", "more_body": False},
            ]
        ),
        max_bytes=100,
    )
    assert ok == b"hello world"

    oversized = await _receive_body_capped(
        _request_from_messages(
            [
                {"type": "http.request", "body": b"aa", "more_body": True},
                {"type": "http.request", "body": b"bbb", "more_body": False},
            ]
        ),
        max_bytes=3,
    )
    assert isinstance(oversized, JSONResponse)
    assert oversized.status_code == 400
    assert json.loads(bytes(oversized.body))["code"] == "too_large"


async def test_chunked_body_disconnect_through_protect_middleware(app: FastAPI) -> None:
    """Full ASGI path: no Content-Length, one chunk, then disconnect → 400, finishes under 1s."""
    messages: list[Message] = [
        {"type": "http.request", "body": b'{"markdown":"# x"}', "more_body": True},
        {"type": "http.disconnect"},
    ]
    queue = list(messages)

    async def receive() -> Message:
        if not queue:
            return {"type": "http.disconnect"}
        return queue.pop(0)

    scope: Scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/api/boards/any/plan/versions",
        "raw_path": b"/api/boards/any/plan/versions",
        "query_string": b"",
        "headers": [
            (b"host", b"test"),
            (b"content-type", b"application/json"),
        ],
        "client": ("127.0.0.1", 50000),
        "server": ("test", 80),
    }
    status: dict[str, int] = {}
    body = bytearray()

    async def send(message: Message) -> None:
        if message["type"] == "http.response.start":
            status["code"] = message["status"]
        elif message["type"] == "http.response.body":
            body.extend(message.get("body", b""))

    await asyncio.wait_for(app(scope, receive, send), timeout=1.0)
    assert status["code"] == 400
    assert json.loads(bytes(body))["code"] == "client_disconnected"
