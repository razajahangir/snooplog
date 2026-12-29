"""The live stream must never block the event loop, and must not wait behind a slow write."""

import asyncio
import threading
import time

import pytest
from fastapi import FastAPI
from starlette.requests import Request

from app.auth import service as auth
from app.db import Database, lowest_id_at
from app.stream.api import stream_board
from app.stream.service import newest_events
from tests.conftest import World

pytestmark = pytest.mark.anyio


async def test_stream_opens_while_a_write_holds_the_database_lock(app: FastAPI, db: Database, world: World) -> None:
    request = Request(
        {
            "type": "http", "method": "GET", "path": "/", "app": app, "query_string": b"",
            "headers": [(b"cookie", f"sl_session={world.cookie}".encode())],
        }
    )  # fmt: skip
    held = threading.Event()
    release = threading.Event()

    def hold_lock() -> None:
        with db.transaction():
            held.set()
            release.wait(5)

    holder = threading.Thread(target=hold_lock)
    holder.start()
    held.wait(5)
    try:
        pending = asyncio.create_task(stream_board(world.board_id, request))
        ticks = 0
        for _ in range(5):  # if the loop were blocked on the lock, these sleeps would never finish
            await asyncio.sleep(0.02)
            ticks += 1
        assert ticks == 5
        # Reads use their own connection, so a write that is still open does not hold the stream back.
        response = await asyncio.wait_for(pending, 2)
        assert response.media_type == "text/event-stream"
    finally:
        release.set()
        holder.join()


async def test_stream_closes_after_logout(
    app: FastAPI, db: Database, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """httpx's ASGI transport waits for the whole body, so this reads the stream generator directly."""
    monkeypatch.setattr("app.stream.api.SESSION_RECHECK_SECONDS", 0)
    monkeypatch.setattr("app.stream.api.POLL_SECONDS", 0.05)

    async def receive() -> dict[str, str]:
        await asyncio.sleep(3600)
        return {"type": "http.disconnect"}

    request = Request(
        {
            "type": "http", "method": "GET", "path": "/", "app": app, "query_string": b"",
            "headers": [(b"cookie", f"sl_session={world.cookie}".encode())],
        },
        receive,
    )  # fmt: skip
    response = await stream_board(world.board_id, request)

    async def consume() -> None:
        async for _chunk in response.body_iterator:
            pass

    pending = asyncio.create_task(consume())
    await asyncio.sleep(0.1)
    with db.transaction() as tx:
        auth.logout_user(tx, world.user_id)
    await asyncio.wait_for(pending, timeout=2)


def test_polling_finds_only_events_after_the_given_id(db: Database, world: World) -> None:
    everything = newest_events(db, world.board_id, "")
    assert len(everything) > 1
    assert newest_events(db, world.board_id, everything[0].id) == everything[1:]
    assert newest_events(db, world.board_id, lowest_id_at(time.time() + 60)) == []
