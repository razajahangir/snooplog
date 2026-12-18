"""Pydantic models for everything that crosses the REST or MCP boundary, and the one error class.

Field names are camelCase on the wire so they match src/types.ts exactly.
"""

from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.alias_generators import to_camel

from app.limits import CARD_DESCRIPTION_MAX, COMMENT_BODY_MAX, PLAN_MARKDOWN_MAX
from app.safe_input import MAX_INPUT_DEPTH, check_safe_depth, check_safe_text

SafeText = Annotated[str, AfterValidator(check_safe_text)]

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
    agent_auto_pull: bool = True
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


class BoardRuleSet(Api):
    markdown: str
    install: str
    agent_auto_pull: bool


class RuleSetWrite(Api):
    markdown: str | None = None


class AgentNotifications(BaseModel):
    """Plain BaseModel on purpose: the contract spells it `plan_updated`, not camelCase."""

    comments: list[Comment]
    plan_updated: bool


class AgentChanges(BaseModel):
    """One-shot ping on the next MCP call after a plan or rule-set write. Omitted keys did not change."""

    rule_set: Literal["updated"] | None = None
    plan: Literal["updated"] | None = None
    since_version: int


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
    agent_auto_pull: bool | None = None
    git_remote: str | None = None
    labels: list[Label] | None = None  # the full list: missing labels are deleted everywhere


class ModuleCreate(Api):
    name: str
    color: str


class CardCreate(Api):
    lane_id: Status = "backlog"
    title: Annotated[str, Field(min_length=1, max_length=300), AfterValidator(check_safe_text)]
    description: Annotated[str, Field(default="", max_length=CARD_DESCRIPTION_MAX), AfterValidator(check_safe_text)]
    acceptance: list[AcceptanceItem] = []
    module_id: str | None = None
    links: list[CardLink] = []
    labels: list[Label] = []
    branch: str | None = None
    position: float | None = None

    @model_validator(mode="after")
    def _reject_extreme_nesting(self) -> Self:
        check_safe_depth(self.model_dump(), max_depth=MAX_INPUT_DEPTH, label="Card")
        return self


class CardPatch(Api):
    title: Annotated[str | None, Field(default=None, max_length=300), AfterValidator(lambda v: check_safe_text(v) if v is not None else v)]
    description: Annotated[
        str | None,
        Field(default=None, max_length=CARD_DESCRIPTION_MAX),
        AfterValidator(lambda v: check_safe_text(v) if v is not None else v),
    ]
    acceptance: list[AcceptanceItem] | None = None
    module_id: str | None = None
    links: list[CardLink] | None = None
    labels: list[Label] | None = None
    branch: str | None = None

    @model_validator(mode="after")
    def _reject_extreme_nesting(self) -> Self:
        check_safe_depth(self.model_dump(exclude_unset=True), max_depth=MAX_INPUT_DEPTH, label="Card")
        return self


class MoveCard(Api):
    lane_id: Status
    index: int = 0
    reason: Annotated[str | None, AfterValidator(lambda v: check_safe_text(v) if v is not None else v)] = None


class ClaimCard(Api):
    actor_id: str | None = None  # null releases the card


class CommentCreate(Api):
    body: Annotated[str, Field(min_length=1, max_length=COMMENT_BODY_MAX), AfterValidator(check_safe_text)]
    kind: CommentKind = "message"
    reason: Annotated[str | None, AfterValidator(lambda v: check_safe_text(v) if v is not None else v)] = None


class PlanVersionCreate(Api):
    markdown: Annotated[str, Field(max_length=PLAN_MARKDOWN_MAX), AfterValidator(check_safe_text)]
    hint: SafeText = ""
    stack: list[StackItem] = []

    @model_validator(mode="after")
    def _reject_extreme_nesting(self) -> Self:
        check_safe_depth(self.model_dump(), max_depth=MAX_INPUT_DEPTH, label="Plan")
        return self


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
    title: Annotated[str, Field(min_length=1, max_length=300), AfterValidator(check_safe_text)]
    description: Annotated[str, Field(default="", max_length=CARD_DESCRIPTION_MAX), AfterValidator(check_safe_text)]
    module: Annotated[str | None, AfterValidator(lambda v: check_safe_text(v) if v is not None else v)] = None
    labels: list[str] | None = None  # omitted: the card gets the key's own label scope
    acceptance: list[SafeText] = []

    @model_validator(mode="after")
    def _reject_extreme_nesting(self) -> Self:
        check_safe_depth(self.model_dump(), max_depth=MAX_INPUT_DEPTH, label="Card")
        return self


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


class ReleaseResult(Api):
    released: bool
    message: str
    card: Card | None


class CardEventRow(Api):
    """One trail row for a card. `heading` is the summary; `detail` is the move reason, if any."""

    id: str
    at: str
    type: str
    heading: str
    detail: str
    actor_id: str
    actor_name: str


class CardEvents(Api):
    """Trail rows plus the full card, so a pull is not a preview."""

    card: Card
    events: list[CardEventRow]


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
