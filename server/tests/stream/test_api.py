"""The live stream must never block the event loop, and must not wait behind a slow write."""

import asyncio
import threading

import pytest
from fastapi import FastAPI
from starlette.requests import Request

from app.db import Database
from app.stream.api import stream_board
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
