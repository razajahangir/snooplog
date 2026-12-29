"""The MCP server: the tools agents use, and the one wrapper that gives each reply its notifications.

Every tool is a plain function `tool(tx, agent, ...)`. The wrapper in `create_mcp` finds the key from the
`Authorization` header, opens the transaction, records that the key was used, calls the tool, and adds
`notifications`. Tools therefore never take a board id, never check the key, and never build notifications.
"""

import inspect
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import urlparse

from fastapi import FastAPI
from mcp.server.fastmcp import Context, FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from pydantic_core import to_jsonable_python
from starlette.concurrency import run_in_threadpool

from app.auth.service import agent_from_header
from app.boards.errors import BoardArchived
from app.boards.service import board_is_archived
from app.client_ip import client_ip
from app.db import Tx
from app.error_reporting import report_error
from app.errors import AppError, RateLimited
from app.keys.models import ApiKey
from app.keys.service import notifications_for, touch_key
from app.mcp.tools import TOOLS
from app.ratelimit import RateLimiter
from app.request_timings import name_agent_tool


def _register_feature_tools() -> None:
    """Import feature tools so `@tool` fills TOOLS before create_mcp registers them."""
    from app.cards import mcp as cards_mcp
    from app.comments import mcp as comments_mcp
    from app.plans import mcp as plans_mcp
    from app.rule_sets import mcp as rule_sets_mcp

    del cards_mcp, comments_mcp, plans_mcp, rule_sets_mcp


def create_mcp(app: FastAPI) -> FastMCP:
    """Build the MCP server and register every tool behind the notifications wrapper."""
    _register_feature_tools()
    mcp = FastMCP(
        "Snooplog",
        stateless_http=True,  # every request carries its own key, so no session affinity is needed
        json_response=True,
        streamable_http_path="/mcp",
        # Only answer requests addressed to localhost or to our own domain, so a web page cannot reach a
        # local server through DNS rebinding. Set ALLOWED_HOSTS to your domain when deployed.
        transport_security=_transport_security(app),
    )
    for fn in TOOLS:
        mcp.tool()(_with_notifications(app, fn))
    return mcp


def _transport_security(app: FastAPI) -> TransportSecuritySettings:
    settings = app.state.settings
    frontend_host = urlparse(settings.frontend_url).hostname
    names = {"localhost", "127.0.0.1", "[::1]", *settings.allowed_hosts, *([frontend_host] if frontend_host else [])}
    hosts = [host for name in sorted(names) for host in (name, f"{name}:*")]
    # Production (secure cookies) only allows https origins for non-loopback hosts.
    schemes = ("http", "https") if not settings.cookie_secure else ("https",)
    loopback = {"localhost", "127.0.0.1", "[::1]", "localhost:*", "127.0.0.1:*", "[::1]:*"}
    origins: list[str] = []
    for host in hosts:
        for scheme in schemes:
            origins.append(f"{scheme}://{host}")
        if settings.cookie_secure and host in loopback:
            origins.append(f"http://{host}")
    return TransportSecuritySettings(enable_dns_rebinding_protection=True, allowed_hosts=hosts, allowed_origins=origins)


def _with_notifications(app: FastAPI, fn: Callable[..., Any]) -> Callable[..., Awaitable[dict[str, Any]]]:
    """Wrap a tool so its reply is `{ data, notifications?, changes? }`.

    This is the only place notifications are built. It also authenticates the key and records `last_used_at`.
    """

    async def call(**arguments: Any) -> dict[str, Any]:
        context: Context[Any, Any, Any] = arguments.pop("context")
        request = context.request_context.request
        authorization = request.headers.get("authorization") if request else None
        name_agent_tool(fn.__name__)
        ip = client_ip(request) if request else "unknown"
        try:
            data, (notifications, changes) = await run_in_threadpool(_run_tool, app, fn, arguments, authorization, ip)
        except AppError:
            raise
        except Exception as error:  # FastMCP turns this into a normal reply, so nothing else would report it
            report_error(error)
            raise
        return _reply(data, notifications, changes)

    # FastMCP builds the tool's input schema from this signature: hide `tx` and `agent` from agents,
    # and ask FastMCP to hand us its request context instead.
    visible = list(inspect.signature(fn).parameters.values())[2:]
    context_param = inspect.Parameter("context", inspect.Parameter.KEYWORD_ONLY, annotation=Context)
    call.__signature__ = inspect.Signature([*visible, context_param])  # type: ignore[attr-defined]
    call.__annotations__ = {"context": Context}  # FastMCP finds the context parameter through these
    call.__name__ = fn.__name__
    call.__doc__ = fn.__doc__
    return call


def _run_tool(
    app: FastAPI,
    fn: Callable[..., Any],
    arguments: dict[str, Any],
    authorization: str | None,
    ip: str,
) -> tuple[Any, Any]:
    limiter = app.state.limiter
    with app.state.db.transaction() as tx:
        agent = _agent_or_count_failure(tx, limiter, authorization, ip)
        if board_is_archived(tx, agent.board_id):
            raise BoardArchived()
        touch_key(tx, agent.id)
        if limiter.hit(f"mcp:{agent.id}", 60) > 300:
            raise RateLimited("Too many MCP requests. Try again in a minute.")
        data = fn(tx, agent, **arguments)
        # After the tool ran, so a get_plan / get_rule_set is not also announced as stale.
        return data, notifications_for(tx, agent)


def _agent_or_count_failure(tx: Tx, limiter: RateLimiter, authorization: str | None, ip: str) -> ApiKey:
    try:
        return agent_from_header(tx, authorization)
    except AppError as error:
        if error.status == 401 and limiter.hit(f"keyfail:{ip}", 60) > 10:
            # Lock out only further failures. A valid key is never blocked by this counter.
            raise RateLimited("Too many failed attempts. Try again in a minute.") from error
        raise


def _reply(data: Any, notifications: Any, changes: Any) -> dict[str, Any]:
    reply: dict[str, Any] = {"data": to_jsonable_python(data, by_alias=True)}
    if notifications:  # left out when there is nothing to say
        reply["notifications"] = to_jsonable_python(notifications, by_alias=True)
    if changes:
        reply["changes"] = changes.model_dump(exclude_none=True)
    return reply
