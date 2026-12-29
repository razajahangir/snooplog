"""Server-Sent Events: every new trail event on a board, as it happens."""

import asyncio
import time
from collections import deque
from collections.abc import AsyncIterator

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from app import events
from app.auth.api import load_user
from app.boards import service as boards
from app.boards.models import TrailEvent
from app.db import Database, lowest_id_at
from app.errors import AppError
from app.stream.service import RECENT, latest_event_id, newest_events

router = APIRouter(prefix="/api", tags=["stream"])

KEEPALIVE_SECONDS = 15
POLL_SECONDS = 10  # also look in the database, so events written by another server process arrive too
OVERLAP_SECONDS = 30  # look back this far, because an id is made before its transaction commits
SESSION_RECHECK_SECONDS = 15  # close the stream after logout; tests monkeypatch this short


@router.get("/boards/{board_id}/stream")
async def stream_board(board_id: str, request: Request) -> StreamingResponse:
    """Stream trail events for one board. The check happens up front in its own short transaction,
    so the database lock is not held while the connection stays open."""
    db = request.app.state.db

    def check() -> str:
        with db.read_transaction() as tx:
            user = load_user(tx, request)
            boards.get_board(tx, board_id, user.id)
            return latest_event_id(tx, board_id)

    # Off the event loop: waiting for the database lock here would freeze every other request.
    started_at = await run_in_threadpool(check)  # ids sort by time, so anything after this is new
    queue = events.subscribe(board_id)
    return StreamingResponse(
        _messages(request, board_id, db, started_at, queue),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache"},
    )


def _frame(event: TrailEvent) -> str:
    return f"event: {event.type}\ndata: {event.model_dump_json(by_alias=True)}\n\n"


async def _messages(
    request: Request, board_id: str, db: Database, started_at: str, queue: asyncio.Queue[TrailEvent]
) -> AsyncIterator[str]:
    sent: deque[str] = deque(maxlen=RECENT * 4)  # ids already sent, so no event goes out twice
    idle = 0.0
    last_check = time.monotonic()
    try:
        while not await request.is_disconnected():
            if time.monotonic() - last_check >= SESSION_RECHECK_SECONDS:
                if not await run_in_threadpool(_session_still_valid, request, board_id, db):
                    break
                last_check = time.monotonic()
            yielded, idle = await _next_frames(request, db, board_id, started_at, queue, sent, idle)
            for frame in yielded:
                yield frame
    finally:
        events.unsubscribe(board_id, queue)


def _session_still_valid(request: Request, board_id: str, db: Database) -> bool:
    """False when the session row is gone or the board is no longer readable."""
    try:
        with db.read_transaction() as tx:
            user = load_user(tx, request)
            boards.get_board(tx, board_id, user.id)
    except AppError:
        return False
    return True


async def _next_frames(
    request: Request,
    db: Database,
    board_id: str,
    started_at: str,
    queue: asyncio.Queue[TrailEvent],
    sent: deque[str],
    idle: float,
) -> tuple[list[str], float]:
    del request
    try:
        event = await asyncio.wait_for(queue.get(), timeout=POLL_SECONDS)
        if event.id not in sent:
            sent.append(event.id)
            return [_frame(event)], 0.0
        return [], idle
    except TimeoutError:
        pass
    after_id = max(started_at, lowest_id_at(time.time() - POLL_SECONDS - OVERLAP_SECONDS))
    fresh = [
        event
        for event in await run_in_threadpool(newest_events, db, board_id, after_id)
        if event.id not in sent
    ]
    frames = []
    for event in fresh:
        sent.append(event.id)
        frames.append(_frame(event))
    idle = 0.0 if fresh else idle + POLL_SECONDS
    if idle >= KEEPALIVE_SECONDS:
        frames.append(": keepalive\n\n")  # keeps proxies from closing an idle connection
        idle = 0.0
    return frames, idle
