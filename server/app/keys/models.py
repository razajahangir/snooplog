"""API key shapes for REST and for the MCP notification side-band."""

from typing import Literal

from pydantic import BaseModel, Field

from app.auth.models import Actor
from app.comments.models import Comment
from app.wire import Api


class ApiKey(Api):
    id: str
    board_id: str
    actor_id: str
    name: str
    last4: str
    all_labels: bool
    label_ids: list[str]
    last_used_at: str | None
    revoked_at: str | None
    created_at: str


class CreatedKey(Api):
    """The only time the raw key is ever returned."""

    key: ApiKey
    actor: Actor
    raw: str


class KeyCreate(Api):
    name: str = Field(min_length=1, max_length=100)
    all_labels: bool = True
    label_ids: list[str] = []


class KeyLabels(Api):
    all_labels: bool
    label_ids: list[str] = []


class AgentNotifications(BaseModel):
    """Plain BaseModel on purpose: the contract spells it `plan_updated`, not camelCase."""

    comments: list[Comment]
    plan_updated: bool
    updates: bool = False


class AgentChanges(BaseModel):
    """One-shot ping on the next MCP call after a plan or rule-set write. Omitted keys did not change."""

    rule_set: Literal["updated"] | None = None
    plan: Literal["updated"] | None = None
    since_version: int
    rule_set_version: int | None = None
    rule_set_hint: str | None = None
