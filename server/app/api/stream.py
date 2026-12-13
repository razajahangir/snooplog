"""Server-Sent Events: every new trail event on a board, as it happens."""

import asyncio
from collections import deque
from collections.abc import AsyncIterator

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from app import events
from app.auth import load_user
from app.models import TrailEvent
from app.services import boards

router = APIRouter(prefix="/api", tags=["stream"])

KEEPALIVE_SECONDS = 15
POLL_SECONDS = 2  # also look in the database, so events written by another server process arrive too
RECENT = 50


@router.get("/boards/{board_id}/stream")
async def stream_board(board_id: str, request: Request) -> StreamingResponse:
    """Stream trail events for one board. The check happens up front in its own short transaction,
    so the database lock is not held while the connection stays open."""
    db = request.app.state.db

    def check() -> str:
        with db.read_transaction() as tx:
            user = load_user(tx, request)
            boards.get_board(tx, board_id, user.id)
            row = tx.one("SELECT MAX(id) AS id FROM events WHERE board_id = :b", b=board_id)
            return str(row["id"]) if row and row["id"] else ""

    def newest() -> list[TrailEvent]:
        with db.read_transaction() as tx:
            rows = tx.all("SELECT * FROM events WHERE board_id = :b ORDER BY id DESC LIMIT :n", b=board_id, n=RECENT)
            return [boards.row_to_event(r) for r in reversed(rows)]

    # Off the event loop: waiting for the database lock here would freeze every other request.
    started_at = await run_in_threadpool(check)  # ids sort by time, so anything after this is new
    queue = events.subscribe(board_id)

    def frame(event: TrailEvent) -> str:
        return f"event: {event.type}\ndata: {event.model_dump_json(by_alias=True)}\n\n"

    async def messages() -> AsyncIterator[str]:
        sent: deque[str] = deque(maxlen=RECENT * 4)  # ids already sent, so no event goes out twice
        idle = 0.0
        try:
            while not await request.is_disconnected():
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=POLL_SECONDS)
                    if event.id not in sent:
                        sent.append(event.id)
                        idle = 0.0
                        yield frame(event)
                    continue
                except TimeoutError:
                    pass
                fresh = [e for e in await run_in_threadpool(newest) if e.id > started_at and e.id not in sent]
                for event in fresh:
                    sent.append(event.id)
                    yield frame(event)
                idle = 0.0 if fresh else idle + POLL_SECONDS
                if idle >= KEEPALIVE_SECONDS:
                    idle = 0.0
                    yield ": keepalive\n\n"  # keeps proxies from closing an idle connection
        finally:
            events.unsubscribe(board_id, queue)

    return StreamingResponse(messages(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})
