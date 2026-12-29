"""Where one request spent its time: the database, waiting for another save, the processor, or paused by the host."""

import time
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

import sentry_sdk
from fastapi import FastAPI, Request, Response

PREFIX = "snooplog."
CPU_STATS = Path("/sys/fs/cgroup/cpu.stat")  # Linux containers only


class RequestTimings:
    def __init__(self) -> None:
        self.tool: str | None = None
        self.numbers: dict[str, float] = {}


_current: ContextVar[RequestTimings | None] = ContextVar("request_timings", default=None)


def add(name: str, amount: float) -> None:
    """Add to one of the current request's numbers. Does nothing outside a request."""
    timings = _current.get()
    if timings is not None:
        timings.numbers[name] = timings.numbers.get(name, 0) + amount


@contextmanager
def measure(name: str) -> Iterator[None]:
    started = time.perf_counter()
    try:
        yield
    finally:
        add(name, (time.perf_counter() - started) * 1000)


def name_agent_tool(tool: str) -> None:
    """Every agent call is a POST to /mcp, so the tool name is what tells them apart."""
    timings = _current.get()
    if timings is not None:
        timings.tool = tool


def add_request_timings(app: FastAPI) -> None:
    @app.middleware("http")
    async def record_timings(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        """Attach the numbers to the request's Sentry span. Skipped when Sentry does not record this request."""
        span = sentry_sdk.get_current_span()
        if span is None or not span.sampled:
            return await call_next(request)
        timings = RequestTimings()
        token = _current.set(timings)
        cpu_before, paused_before = time.process_time(), _milliseconds_paused()
        try:
            return await call_next(request)
        finally:
            _current.reset(token)
            # These two are for the whole server, so they include work done for other requests meanwhile.
            timings.numbers["server_cpu_ms"] = (time.process_time() - cpu_before) * 1000
            timings.numbers["server_paused_ms"] = _milliseconds_paused() - paused_before
            for name, value in timings.numbers.items():
                span.set_attribute(PREFIX + name, round(value))
            if timings.tool:
                span.name = f"agent {timings.tool}"
                span.set_attribute("sentry.segment.name.source", "custom")


def _milliseconds_paused() -> float:
    """How long the host has paused this container for using more processor time than it may."""
    try:
        for line in CPU_STATS.read_text(encoding="ascii").splitlines():
            if line.startswith("throttled_usec "):
                return int(line.split()[1]) / 1000
    except OSError:
        pass
    return 0
