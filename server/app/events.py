"""Writes one trail event and pushes it to everyone watching that board over SSE.

`record_event` runs inside the caller's transaction, so the event is stored together with the change.
Subscribers hear about it only after the commit, so a rolled-back change is never announced.
"""

import asyncio
from typing import Any

from app.db import Tx, new_id, now
from app.models import TrailEvent

# board id -> one (event loop, queue) per open SSE connection. Single process only.
_subscribers: dict[str, list[tuple[asyncio.AbstractEventLoop, asyncio.Queue[TrailEvent]]]] = {}
MAX_STREAMS_PER_BOARD = 25


def record_event(
    tx: Tx,
    board_id: str,
    actor_id: str,
    type: str,
    summary: str,
    card_id: str | None = None,
    comment_id: str | None = None,
    reason: str | None = None,
    detail: str | None = None,
    version: int | None = None,
) -> TrailEvent:
    """Insert an events row and queue the SSE push for after the commit."""
    values: dict[str, Any] = dict(
        id=new_id(), board_id=board_id, card_id=card_id, comment_id=comment_id, actor_id=actor_id,
        type=type, at=now(), summary=summary, reason=reason, detail=detail, version=version,
    )  # fmt: skip
    tx.run(
        """INSERT INTO events (id, board_id, card_id, comment_id, actor_id, type, at, summary, reason, detail, version)
           VALUES (:id, :board_id, :card_id, :comment_id, :actor_id, :type, :at, :summary, :reason,
                   :detail, :version)""",
        **values,
    )
    event = TrailEvent(**values)
    tx.after_commit(lambda: publish(event))
    return event


def publish(event: TrailEvent) -> None:
    """Hand an event to every SSE connection on its board. Safe to call from any thread."""
    for loop, queue in _subscribers.get(event.board_id, []):
        loop.call_soon_threadsafe(queue.put_nowait, event)


def subscribe(board_id: str) -> asyncio.Queue[TrailEvent]:
    """Start listening to a board. Call `unsubscribe` with the same queue when the client leaves."""
    from app.models import AppError

    open_count = len(_subscribers.get(board_id, []))
    if open_count >= MAX_STREAMS_PER_BOARD:
        raise AppError(
            "too_many_streams",
            f"At most {MAX_STREAMS_PER_BOARD} live streams are allowed per board.",
            429,
        )
    queue: asyncio.Queue[TrailEvent] = asyncio.Queue()
    _subscribers.setdefault(board_id, []).append((asyncio.get_running_loop(), queue))
    return queue


def unsubscribe(board_id: str, queue: asyncio.Queue[TrailEvent]) -> None:
    """Stop listening."""
    _subscribers[board_id] = [(loop, q) for loop, q in _subscribers.get(board_id, []) if q is not queue]
