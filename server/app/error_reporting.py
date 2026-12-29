"""Sends unexpected errors and request timings to Sentry when SENTRY_DSN is set: what broke or was slow and where,
never who or what they sent."""

from typing import Any

import sentry_sdk
from sentry_sdk.integrations.httpx import HttpxIntegration
from sentry_sdk.integrations.mcp import MCPIntegration

from app.config import Settings
from app.errors import AppError
from app.request_timings import PREFIX

# Sentry collects all of these unless told not to.
COLLECT_NOTHING: Any = {
    "user_info": False,
    "cookies": {"mode": "off"},
    "http_headers": {"request": {"mode": "off"}},
    "http_bodies": [],
    "url_query_params": {"mode": "off"},
    "graphql": {"document": False, "variables": False},
    "gen_ai": {"inputs": False, "outputs": False},
    "mcp": {"inputs": False, "outputs": False},
    "database_query_data": False,
    "queues": False,
    "stack_frame_variables": False,
}

# Health checks are constant, and a live stream stays open for as long as the browser tab.
NOT_TIMED = ("/api/health", "/stream")
TIMING_FACTS = ("http.request.method", "http.response.status_code", PREFIX, "sentry.")


def start_error_reporting(settings: Settings, transport: Any = None) -> None:
    if not settings.sentry_dsn:
        return
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        release=settings.commit,
        data_collection=COLLECT_NOTHING,
        max_breadcrumbs=0,
        before_send=_without_personal_data,
        traces_sampler=_should_time,
        before_send_span=_only_timing_facts,
        # They would record every database trip and agent call separately: too much work for a small server.
        disabled_integrations=[HttpxIntegration, MCPIntegration],
        transport=transport,
    )


def report_error(error: BaseException) -> None:
    """For errors that a library turns into a normal reply. Does nothing when reporting is off."""
    sentry_sdk.capture_exception(error)


def _should_time(context: dict[str, Any]) -> bool:
    path = str((context.get("asgi_scope") or {}).get("path", ""))
    return not path.endswith(NOT_TIMED)


def _only_timing_facts(span: Any, hint: dict[str, Any]) -> Any:
    """Keep the route, status and numbers. Addresses, browser details and anything new are left out."""
    attributes = {key: value for key, value in span.get("attributes", {}).items() if key.startswith(TIMING_FACTS)}
    if attributes.get("sentry.segment.name.source") == "url":  # no route matched, so the name is what was typed
        span["name"] = attributes["sentry.segment.name"] = "unknown address"
    span["attributes"] = attributes
    return span


def _without_personal_data(event: Any, hint: dict[str, Any]) -> Any:
    """A second line of defence, in case an SDK update starts collecting something new."""
    error = (hint.get("exc_info") or (None, None))[1]
    if isinstance(error, AppError):  # a rule doing its job, for example "card not found"
        return None
    event.pop("user", None)
    event.pop("server_name", None)
    request = event.get("request")
    if request:
        event["request"] = {
            "method": request.get("method"),
            "url": str(request.get("url", "")).split("?")[0],
        }
    return event
