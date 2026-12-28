"""MCP tools for the plan and stack."""

from typing import Annotated, Any

from pydantic import AfterValidator, Field

from app.db import Tx
from app.keys.models import ApiKey
from app.keys.service import mark_plan_seen
from app.limits import PLAN_MARKDOWN_MAX, RULE_HINT_MAX, STACK_CATALOG_ID_MAX, STACK_WHY_MAX
from app.mcp.tools import tool
from app.plans.errors import PlanForbidden
from app.plans.models import NewStackItem, StackItem
from app.plans.service import add_stack_item, get_plan_for_agent, plan_changes_for_agent
from app.plans.service import save_plan as store_plan
from app.safe_input import check_safe_text

PlanMarkdown = Annotated[str, Field(max_length=PLAN_MARKDOWN_MAX), AfterValidator(check_safe_text)]
SafeHint = Annotated[str, Field(max_length=RULE_HINT_MAX), AfterValidator(check_safe_text)]


@tool
def get_plan(tx: Tx, agent: ApiKey, version: int | None = None) -> Any:
    """The latest plan (or a given version) with its sections [{id, title, markdown}] and stack.
    Use a section id as `plan_section_id` when creating cards."""
    plan = get_plan_for_agent(tx, agent.board_id, version)
    if plan:
        mark_plan_seen(tx, agent.id, plan.version)
    return plan


@tool
def save_plan(tx: Tx, agent: ApiKey, markdown: PlanMarkdown, stack: list[NewStackItem], hint: SafeHint) -> Any:
    """Save a new plan version. A full rewrite sends the full markdown and the full `stack` list.
    One new technology can use `add_stack` instead; either way the stack is a new version, not an edit.
    Every heading gets a stable section id. `hint` is a short note on what changed.
    Only full-scope keys (`all_labels`) may save the plan."""
    if not agent.all_labels:
        raise PlanForbidden("Only full-scope API keys can save the plan. Create a key with all labels enabled.")
    items = [StackItem(**item.model_dump()) for item in stack]
    version = store_plan(tx, agent.board_id, agent.actor_id, markdown, hint, items)
    mark_plan_seen(tx, agent.id, version)  # you wrote it, so you have seen it
    return get_plan_for_agent(tx, agent.board_id, version)


@tool
def add_stack(
    tx: Tx,
    agent: ApiKey,
    name: Annotated[str, Field(min_length=1, max_length=200), AfterValidator(check_safe_text)],
    category: Annotated[str, Field(min_length=1, max_length=80), AfterValidator(check_safe_text)],
    why: Annotated[
        str | None,
        Field(default=None, max_length=STACK_WHY_MAX),
        AfterValidator(lambda value: check_safe_text(value) if value is not None else value),
    ] = None,
    catalog_id: Annotated[str | None, Field(default=None, max_length=STACK_CATALOG_ID_MAX)] = None,
) -> Any:
    """Append one technology to the current stack as a new plan version. Stack history is versioned
    this way. A duplicate (same catalog id, or the same name when there is no catalog id) changes nothing.
    Use `save_plan` for a full rewrite. Only full-scope keys (`all_labels`) may call this."""
    if not agent.all_labels:
        raise PlanForbidden("Only full-scope API keys can add to the stack. Create a key with all labels enabled.")
    version = add_stack_item(tx, agent.board_id, agent.actor_id, name, category, why, catalog_id)
    mark_plan_seen(tx, agent.id, version)
    return get_plan_for_agent(tx, agent.board_id, version)


@tool
def get_plan_changes(tx: Tx, agent: ApiKey, from_version: int, to_version: int) -> Any:
    """Sections added, renamed and removed between two versions, plus the cards that point at removed sections."""
    changes = plan_changes_for_agent(tx, agent, from_version, to_version)
    mark_plan_seen(tx, agent.id, to_version)
    return changes
