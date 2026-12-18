"""The MCP server: the 12 tools agents use, and the one wrapper that gives each reply its notifications.

Every tool is a plain function `tool(tx, agent, ...)`. The wrapper in `create_mcp` finds the key from the
`Authorization` header, opens the transaction, records that the key was used, calls the tool, and adds
`notifications`. Tools therefore never take a board id, never check the key, and never build notifications.
"""

import inspect
from collections.abc import Awaitable, Callable
from typing import Annotated, Any
from urllib.parse import urlparse

from fastapi import FastAPI
from mcp.server.fastmcp import Context, FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import AfterValidator, BaseModel, Field, model_validator
from pydantic_core import to_jsonable_python
from starlette.concurrency import run_in_threadpool

from app.auth import agent_from_header
from app.db import Tx
from app.limits import CARD_DESCRIPTION_MAX, COMMENT_BODY_MAX, PLAN_MARKDOWN_MAX
from app.models import ApiKey, AppError, CardLink, CommentKind, NewAgentCard, StackItem, Status
from app.safe_input import MAX_INPUT_DEPTH, check_safe_depth, check_safe_text
from app.services import cards as cards_service
from app.services import comments as comments_service
from app.services import keys as keys_service
from app.services import plans as plans_service
from app.services import rule_sets as rule_sets_service

PlanMarkdown = Annotated[str, Field(max_length=PLAN_MARKDOWN_MAX), AfterValidator(check_safe_text)]
CommentBody = Annotated[str, Field(min_length=1, max_length=COMMENT_BODY_MAX), AfterValidator(check_safe_text)]
OptionalCardDescription = Annotated[
    str | None,
    Field(default=None, max_length=CARD_DESCRIPTION_MAX),
    AfterValidator(lambda v: check_safe_text(v) if v is not None else v),
]
SafeHint = Annotated[str, AfterValidator(check_safe_text)]
OptionalSafeReason = Annotated[str | None, AfterValidator(lambda v: check_safe_text(v) if v is not None else v)]


class NewStackItem(BaseModel):
    """One technology in a plan's stack, as an agent sends it."""

    name: Annotated[str, AfterValidator(check_safe_text)]
    category: Annotated[str, AfterValidator(check_safe_text)]
    catalog_id: str | None = None
    why: Annotated[str | None, AfterValidator(lambda v: check_safe_text(v) if v is not None else v)] = None

    @model_validator(mode="after")
    def _reject_extreme_nesting(self) -> "NewStackItem":
        check_safe_depth(self.model_dump(), max_depth=MAX_INPUT_DEPTH, label="Stack item")
        return self


TOOLS: list[Callable[..., Any]] = []


def tool(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Mark a function as an MCP tool. `create_mcp` registers everything marked this way."""
    TOOLS.append(fn)
    return fn


# ---- Plan -------------------------------------------------------------------------------------------


@tool
def get_rule_set(tx: Tx, agent: ApiKey) -> Any:
    """The rules every agent must follow on this board. Write `markdown` into the project rule-set
    path in `install`, then call this tool again at the start of each session."""
    rules = rule_sets_service.for_board(tx, agent.board_id)
    keys_service.mark_rule_set_seen(tx, agent.id, rule_sets_service.version_for_board(tx, agent.board_id))
    return rules


@tool
def get_plan(tx: Tx, agent: ApiKey, version: int | None = None) -> Any:
    """The latest plan (or a given version) with its sections [{id, title, markdown}] and stack.
    Use a section id as `plan_section_id` when creating cards."""
    plan = plans_service.get_plan_for_agent(tx, agent.board_id, version)
    if plan:
        keys_service.mark_plan_seen(tx, agent.id, plan.version)
    return plan


@tool
def save_plan(tx: Tx, agent: ApiKey, markdown: PlanMarkdown, stack: list[NewStackItem], hint: SafeHint) -> Any:
    """Save a new plan version. A full rewrite sends the full markdown and the full `stack` list.
    One new technology can use `add_stack` instead; either way the stack is a new version, not an edit.
    Every heading gets a stable section id. `hint` is a short note on what changed.
    Only full-scope keys (`all_labels`) may save the plan."""
    if not agent.all_labels:
        raise AppError(
            "forbidden",
            "Only full-scope API keys can save the plan. Create a key with all labels enabled.",
            403,
        )
    items = [StackItem(**item.model_dump()) for item in stack]
    version = plans_service.save_plan(tx, agent.board_id, agent.actor_id, markdown, hint, items)
    keys_service.mark_plan_seen(tx, agent.id, version)  # you wrote it, so you have seen it
    return plans_service.get_plan_for_agent(tx, agent.board_id, version)


@tool
def add_stack(
    tx: Tx,
    agent: ApiKey,
    name: Annotated[str, Field(min_length=1, max_length=200), AfterValidator(check_safe_text)],
    category: Annotated[str, Field(min_length=1, max_length=80), AfterValidator(check_safe_text)],
    why: Annotated[str | None, AfterValidator(lambda v: check_safe_text(v) if v is not None else v)] = None,
    catalog_id: str | None = None,
) -> Any:
    """Append one technology to the current stack as a new plan version. Stack history is versioned
    this way. A duplicate (same catalog id, or the same name when there is no catalog id) changes nothing.
    Use `save_plan` for a full rewrite. Only full-scope keys (`all_labels`) may call this."""
    if not agent.all_labels:
        raise AppError(
            "forbidden",
            "Only full-scope API keys can add to the stack. Create a key with all labels enabled.",
            403,
        )
    version = plans_service.add_stack_item(tx, agent.board_id, agent.actor_id, name, category, why, catalog_id)
    keys_service.mark_plan_seen(tx, agent.id, version)
    return plans_service.get_plan_for_agent(tx, agent.board_id, version)


@tool
def get_plan_changes(tx: Tx, agent: ApiKey, from_version: int, to_version: int) -> Any:
    """Sections added, renamed and removed between two versions, plus the cards that point at removed sections."""
    changes = plans_service.plan_changes_for_agent(tx, agent, from_version, to_version)
    keys_service.mark_plan_seen(tx, agent.id, to_version)
    return changes


# ---- Cards ------------------------------------------------------------------------------------------


@tool
def create_cards(tx: Tx, agent: ApiKey, cards: list[NewAgentCard]) -> Any:
    """Create up to 25 cards in Backlog from plan sections. Repeating a call never makes duplicates
    (same plan_section_id + title). `module` and `labels` are names."""
    section_ids = plans_service.latest_section_ids(tx, agent.board_id)
    return cards_service.create_cards_for_agent(tx, agent, cards, section_ids)


@tool
def list_cards(tx: Tx, agent: ApiKey, status: Status | None = None, limit: int = 25) -> Any:
    """Cards this key may see, optionally in one status. Skip cards with blocked_by_dependencies = true."""
    return cards_service.list_cards_for_agent(tx, agent, status, limit)


@tool
def get_card(tx: Tx, agent: ApiKey, key: str) -> Any:
    """One card by key (e.g. SL-3): brief, acceptance, links, dependencies with status, and the last 2 comments."""
    return cards_service.get_card_for_agent(tx, agent, key)


@tool
def claim_card(tx: Tx, agent: ApiKey, key: str) -> Any:
    """Claim a card. Only In progress. claimed=false if the card is in another lane, held, or waiting."""
    return cards_service.claim_card_for_agent(tx, agent, key)


@tool
def release_card(tx: Tx, agent: ApiKey, key: str) -> Any:
    """Release a card you claimed. released=false if you do not hold it."""
    return cards_service.release_card_for_agent(tx, agent, key)


@tool
def tick_acceptance(tx: Tx, agent: ApiKey, key: str, item_id: str, done: bool = True) -> Any:
    """Tick or untick one acceptance item by id. In progress (the claimer) or Review."""
    return cards_service.tick_acceptance_for_agent(tx, agent, key, item_id, done)


@tool
def get_card_events(tx: Tx, agent: ApiKey, key: str, n: int = 20) -> Any:
    """Trail rows for one card, oldest first, plus the full card. heading is the summary;
    detail is the reason text. n is capped at 50."""
    return cards_service.card_events_for_agent(tx, agent, key, n)


@tool
def set_status(tx: Tx, agent: ApiKey, key: str, status: Status, reason: OptionalSafeReason = None) -> Any:
    """Move a card to a status and say why. From In progress the only status move is Review.
    Done, To do, Backlog, and any move out of Review are refused."""
    return cards_service.set_status_for_agent(tx, agent, key, status, reason)


@tool
def update_card(
    tx: Tx,
    agent: ApiKey,
    key: str,
    description: OptionalCardDescription = None,
    branch: str | None = None,
    links: list[CardLink] | None = None,
) -> Any:  # fmt: skip
    """Change description, branch, or links (http/https). Branch must be a git ref (recorded for monitoring only)."""
    return cards_service.update_card_for_agent(tx, agent, key, description, branch, links)


@tool
def delete_card(tx: Tx, agent: ApiKey, key: str) -> Any:
    """Delete a Backlog or To do card by key (e.g. SL-3). Other lanes are refused. Repeat is not_found."""
    return cards_service.delete_card_for_agent(tx, agent, key)


# ---- Comments ---------------------------------------------------------------------------------------


@tool
def add_comment(
    tx: Tx,
    agent: ApiKey,
    key: str,
    body: CommentBody,
    kind: CommentKind = "message",
    reason: OptionalSafeReason = None,
) -> Any:
    """Comment on a card. Use kind 'blocker' for a question (it moves an In progress card to Blocked) or
    'decision' with a one-line `reason`."""
    card = cards_service.find_card_for_agent(tx, agent, key)
    return comments_service.add_comment(tx, card.id, agent.actor_id, body, kind, reason)


@tool
def get_recent_comments(tx: Tx, agent: ApiKey, key: str, n: int = 2) -> Any:
    """The last `n` comments on a card, oldest first. Reading them marks them as read."""
    card = cards_service.find_card_for_agent(tx, agent, key)
    recent = cards_service.recent_comments(tx, card.id, max(1, min(n, 50)))
    if recent:
        keys_service.mark_comments_read(tx, agent.id, card.id, recent[-1].id)
    return recent


# ---- The wrapper ------------------------------------------------------------------------------------


def create_mcp(app: FastAPI) -> FastMCP:
    """Build the MCP server and register every tool behind the notifications wrapper."""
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
    hosts = [h for name in sorted(names) for h in (name, f"{name}:*")]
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
        ip = request.client.host if request and request.client else "unknown"
        limiter = app.state.limiter

        def run() -> tuple[Any, Any]:
            if limiter.count(f"keyfail:{ip}", 60) >= 10:
                raise AppError("rate_limited", "Too many failed attempts. Try again in a minute.", 429)
            with app.state.db.transaction() as tx:
                try:
                    agent = agent_from_header(tx, authorization)
                except AppError as error:
                    if error.status == 401:
                        limiter.hit(f"keyfail:{ip}", 60)  # wrong, revoked or missing key
                    raise
                board = tx.one("SELECT archived_at FROM boards WHERE id = :b", b=agent.board_id)
                if board is not None and board["archived_at"] is not None:
                    raise AppError(
                        "board_archived", "This board is archived. A person must restore it before agents use it.", 403
                    )
                keys_service.touch_key(tx, agent.id)
                if limiter.hit(f"mcp:{agent.id}", 60) > 300:
                    raise AppError("rate_limited", "Too many MCP requests. Try again in a minute.", 429)
                data = fn(tx, agent, **arguments)
                # After the tool ran, so a get_plan / get_rule_set is not also announced as stale.
                return data, keys_service.notifications_for(tx, agent)

        # Off the event loop: the database lock can be held by a request that needs the loop to finish.
        data, (notifications, changes) = await run_in_threadpool(run)
        reply: dict[str, Any] = {"data": to_jsonable_python(data, by_alias=True)}
        if notifications:  # left out when there is nothing to say
            reply["notifications"] = to_jsonable_python(notifications, by_alias=True)
        if changes:
            reply["changes"] = changes.model_dump(exclude_none=True)
        return reply

    # FastMCP builds the tool's input schema from this signature: hide `tx` and `agent` from agents,
    # and ask FastMCP to hand us its request context instead.
    visible = list(inspect.signature(fn).parameters.values())[2:]
    context_param = inspect.Parameter("context", inspect.Parameter.KEYWORD_ONLY, annotation=Context)
    call.__signature__ = inspect.Signature([*visible, context_param])  # type: ignore[attr-defined]
    call.__annotations__ = {"context": Context}  # FastMCP finds the context parameter through these
    call.__name__ = fn.__name__
    call.__doc__ = fn.__doc__
    return call
