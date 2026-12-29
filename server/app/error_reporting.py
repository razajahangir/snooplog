"""Sends unexpected errors to Sentry when SENTRY_DSN is set: what broke and where, never who or what they sent."""

from typing import Any

import sentry_sdk

from app.config import Settings
from app.errors import AppError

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


def start_error_reporting(settings: Settings, transport: Any = None) -> None:
    if not settings.sentry_dsn:
        return
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        release=settings.commit,
        data_collection=COLLECT_NOTHING,
        max_breadcrumbs=0,
        before_send=_without_personal_data,
        transport=transport,
    )


def report_error(error: BaseException) -> None:
    """For errors that a library turns into a normal reply. Does nothing when reporting is off."""
    sentry_sdk.capture_exception(error)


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
