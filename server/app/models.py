"""Pydantic models for everything that crosses the REST or MCP boundary, and the one error class.

Field names are camelCase on the wire so they match src/types.ts exactly.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel

Status = Literal["backlog", "todo", "in_progress", "blocked", "review", "done"]
CommentKind = Literal["message", "blocker", "decision"]
LabelColor = Literal["blue", "purple", "green", "orange", "red", "pink", "gray"]


class AppError(Exception):
    """A rule was broken or something was not found. main.py turns it into `{ code, message }`."""

    def __init__(self, code: str, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


class Api(BaseModel):
    """Base for wire models: camelCase names, but Python code can use snake_case."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


# ---- Responses (shapes from src/types.ts) ------------------------------------------------------


class User(Api):
    id: str
    email: str
    name: str
    avatar_url: str | None


class Actor(Api):
    id: str
    name: str
    kind: Literal["human", "agent"]
    initials: str
    user_id: str | None


class Label(Api):
    id: str
    name: str
    color: LabelColor


class Module(Api):
    id: str
    board_id: str
    name: str
    color: str
    order: int


class Board(Api):
    id: str
    name: str
    key_prefix: str
    background: str
    theme_id: str
    background_image: str | None
    allow_backlog_to_todo: bool
    git_remote: str | None = None
    labels: list[Label]
    owner_id: str
    next_card_number: int
    created_at: str
    archived_at: str | None = None


class AcceptanceItem(Api):
    id: str = ""  # empty on input means "give it a new id"
    text: str
    order: int = 0
    done: bool = False


class CardLink(Api):
    id: str = ""
    label: str = Field(max_length=200)
    url: str = Field(max_length=2000)

    @field_validator("url")
    @classmethod
    def only_web_links(cls, url: str) -> str:
        """Links are shown as clickable. `javascript:` and `data:` URLs would run code in the viewer's browser."""
        if not url.lower().startswith(("http://", "https://", "mailto:")):
            raise ValueError("must start with http://, https:// or mailto:")
        return url


class Card(Api):
    id: str
    key: str
    board_id: str
    lane_id: Status
    title: str
    description: str
    acceptance: list[AcceptanceItem]
    module_id: str | None
    links: list[CardLink]
    labels: list[Label]
    claimed_by: str | None
    claimed_at: str | None
    branch: str | None
    plan_section_id: str | None
    idempotency_key: str | None
    position: float
    created_at: str


class Dependency(Api):
    card_id: str
    depends_on_card_id: str


class Comment(Api):
    id: str
    card_id: str
    actor_id: str
    body: str
    created_at: str
    kind: CommentKind
    pinned: bool  # a decision is "pinned"; this is derived, never stored
    reason: str | None
    resolved_at: str | None
    resolved_by: str | None


class TrailEvent(Api):
    id: str
    board_id: str
    card_id: str | None
    actor_id: str
    type: str
    at: str
    reason: str | None
    summary: str
    detail: str | None
    comment_id: str | None
    version: int | None = None


class StackItem(Api):
    position: int = 0  # the server numbers items by their order in the list
    name: str
    category: str
    catalog_id: str | None = None
    why: str | None = None


class PlanVersion(Api):
    version: int
    author_id: str
    stack: list[StackItem]
    markdown: str
    hint: str
    created_at: str


class Plan(Api):
    board_id: str
    versions: list[PlanVersion]


class CatalogTech(Api):
    id: str
    name: str
    category: str
    icon: str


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


class AgentNotifications(BaseModel):
    """Plain BaseModel on purpose: the contract spells it `plan_updated`, not camelCase."""

    comments: list[Comment]
    plan_updated: bool


# ---- Requests ------------------------------------------------------------------------------------


class BoardCreate(Api):
    name: str = Field(min_length=1, max_length=100)
    background: str


class BoardPatch(Api):
    name: str | None = None
    background: str | None = None
    theme_id: str | None = None
    background_image: str | None = None
    allow_backlog_to_todo: bool | None = None
    git_remote: str | None = None
    labels: list[Label] | None = None  # the full list: missing labels are deleted everywhere


class ModuleCreate(Api):
    name: str
    color: str


class CardCreate(Api):
    lane_id: Status = "backlog"
    title: str = Field(min_length=1, max_length=300)
    description: str = Field(default="", max_length=50_000)
    acceptance: list[AcceptanceItem] = []
    module_id: str | None = None
    links: list[CardLink] = []
    labels: list[Label] = []
    branch: str | None = None
    position: float | None = None


class CardPatch(Api):
    title: str | None = None
    description: str | None = None
    acceptance: list[AcceptanceItem] | None = None
    module_id: str | None = None
    links: list[CardLink] | None = None
    labels: list[Label] | None = None
    branch: str | None = None


class MoveCard(Api):
    lane_id: Status
    index: int = 0
    reason: str | None = None


class ClaimCard(Api):
    actor_id: str | None = None  # null releases the card


class CommentCreate(Api):
    body: str = Field(min_length=1, max_length=20_000)
    kind: CommentKind = "message"
    reason: str | None = None


class PlanVersionCreate(Api):
    markdown: str = Field(max_length=500_000)
    hint: str = ""
    stack: list[StackItem] = []


class KeyCreate(Api):
    name: str = Field(min_length=1, max_length=100)
    all_labels: bool = True
    label_ids: list[str] = []


class KeyLabels(Api):
    all_labels: bool
    label_ids: list[str] = []


# ---- MCP inputs and results (snake_case, as in the tool descriptions) -----------------------------


class NewAgentCard(BaseModel):
    """One card in `create_cards`. `module` and `labels` are names, because agents do not know ids."""

    plan_section_id: str
    title: str
    description: str = ""
    module: str | None = None
    labels: list[str] | None = None  # omitted: the card gets the key's own label scope
    acceptance: list[str] = []


class CreatedCard(Api):
    card: Card
    created: bool  # false when the same section + title already had a card


class StatusResult(Api):
    moved: bool
    message: str
    card: Card


class AgentCard(Card):
    """A card as agents see it, with the rule "skip this card" spelled out. Snake_case, as in the contract."""

    blocked_by_dependencies: bool = Field(alias="blocked_by_dependencies")


class DependencyInfo(Api):
    id: str
    key: str
    title: str
    status: Status
    done: bool


class AgentCardDetail(AgentCard):
    dependencies: list[DependencyInfo]
    recent_comments: list[Comment]  # the last two


class ClaimResult(Api):
    claimed: bool
    message: str
    card: Card | None


class DeleteResult(Api):
    deleted: bool
    key: str


class PlanSection(Api):
    id: str
    title: str
    markdown: str


class PlanForAgent(Api):
    version: int
    author_id: str
    hint: str
    created_at: str
    stack: list[StackItem]
    markdown: str  # section id comments removed
    sections: list[PlanSection]


class RenamedSection(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    from_title: str = Field(alias="from")
    to: str


class CardRef(Api):
    id: str
    key: str
    title: str
    status: Status


class RemovedSection(Api):
    id: str
    title: str
    cards: list[CardRef]  # cards that still point at the removed section (only ones the key may see)


class PlanChanges(Api):
    from_version: int
    to_version: int
    added: list[PlanSection]
    renamed: list[RenamedSection]
    removed: list[RemovedSection]
