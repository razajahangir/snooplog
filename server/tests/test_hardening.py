"""Medium-finding hardening: backgrounds, plan scope, branch on create, SSE caps, docs off in prod."""

import asyncio
import base64
import json

import httpx
import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from starlette.requests import Request

from app import events
from app.background_image import validate_background_image
from app.db import Database
from app.limits import MAX_BODY_BYTES
from app.main import _receive_body_capped
from app.models import AppError, BoardPatch, CardCreate, CardPatch
from app.services import boards, cards
from tests.conftest import World
from tests.test_mcp import MakeKey, call, connect

pytestmark = pytest.mark.anyio


def _request_from_messages(messages: list[dict[str, object]]) -> Request:
    """Build a Starlette Request whose ASGI receive() yields the given messages in order."""
    queue = list(messages)

    async def receive() -> dict[str, object]:
        if not queue:
            # Mimic uvicorn after disconnect: immediate http.disconnect with no await.
            return {"type": "http.disconnect"}
        return queue.pop(0)  # type: ignore[return-value]

    scope: dict[str, object] = {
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


def test_board_patch_rejects_bad_background(db: Database, world: World) -> None:
    with pytest.raises(AppError) as error, db.transaction() as tx:
        boards.update_board(
            tx,
            world.board_id,
            world.user_id,
            world.actor_id,
            BoardPatch(background_image="http://evil/x"),
        )
    assert error.value.code == "invalid_background"


def test_create_card_rejects_invalid_branch(db: Database, world: World) -> None:
    with pytest.raises(AppError) as error, db.transaction() as tx:
        cards.create_card(
            tx,
            world.board_id,
            world.actor_id,
            CardCreate(title="X", branch="not a branch"),
        )
    assert error.value.code == "invalid_branch"


def test_create_card_accepts_valid_branch(db: Database, world: World) -> None:
    with db.transaction() as tx:
        card = cards.create_card(
            tx,
            world.board_id,
            world.actor_id,
            CardCreate(title="Branched", branch="feat/sl-99"),
        )
    assert card.branch == "feat/sl-99"


async def test_sse_subscribe_caps_per_board() -> None:
    board = "board-stream-cap"
    queues = [events.subscribe(board) for _ in range(events.MAX_STREAMS_PER_BOARD)]
    with pytest.raises(AppError) as error:
        events.subscribe(board)
    assert error.value.code == "too_many_streams"
    for q in queues:
        events.unsubscribe(board, q)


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


async def test_openapi_hidden_when_cookie_secure(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.main import create_app

    monkeypatch.setenv("SECRET_KEY", "test-secret")
    monkeypatch.setenv("DATABASE_URL", f"file:{tmp_path / 'prod.db'}")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    monkeypatch.setenv("ALLOWED_HOSTS", "test")
    app = create_app()
    assert app.docs_url is None
    assert app.openapi_url is None
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        assert (await client.get("/openapi.json")).status_code == 404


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
    messages = [
        {"type": "http.request", "body": b'{"markdown":"# x"}', "more_body": True},
        {"type": "http.disconnect"},
    ]
    queue = list(messages)

    async def receive() -> dict[str, object]:
        if not queue:
            return {"type": "http.disconnect"}
        return queue.pop(0)

    scope: dict[str, object] = {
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

    async def send(message: dict[str, object]) -> None:
        if message["type"] == "http.response.start":
            status["code"] = int(message["status"])  # type: ignore[arg-type]
        elif message["type"] == "http.response.body":
            body.extend(message.get("body", b""))  # type: ignore[arg-type]

    await asyncio.wait_for(app(scope, receive, send), timeout=1.0)
    assert status["code"] == 400
    assert json.loads(bytes(body))["code"] == "client_disconnected"
