"""Card shapes for REST and MCP."""

from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, Field, field_validator, model_validator

from app.boards.models import Label
from app.comments.models import Comment
from app.limits import ACCEPTANCE_TEXT_MAX, CARD_DESCRIPTION_MAX, CHECK_NOTE_MAX, LABEL_NAME_MAX, MAX_LABELS_PER_BOARD
from app.safe_input import MAX_INPUT_DEPTH, check_safe_depth, check_safe_text
from app.wire import Api, SafeText

Status = Literal["backlog", "todo", "in_progress", "blocked", "review", "done"]


class AcceptanceItem(Api):
    id: str = ""  # empty on input means "give it a new id"
    text: str = Field(max_length=ACCEPTANCE_TEXT_MAX)
    order: int = 0
    done: bool = False
    note: str | None = Field(default=None, max_length=CHECK_NOTE_MAX)
    n: int = 0  # 1-based check number for agents; 0 means "fill from order"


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
    later: bool = False
    owner_task: bool = False
    review_note: str | None = None
    review_url: str | None = None


class Dependency(Api):
    card_id: str
    depends_on_card_id: str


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
    title: Annotated[
        str | None,
        Field(default=None, max_length=300),
        AfterValidator(lambda value: check_safe_text(value) if value is not None else value),
    ]
    description: Annotated[
        str | None,
        Field(default=None, max_length=CARD_DESCRIPTION_MAX),
        AfterValidator(lambda value: check_safe_text(value) if value is not None else value),
    ]
    acceptance: list[AcceptanceItem] | None = None
    module_id: str | None = None
    links: list[CardLink] | None = None
    labels: list[Label] | None = None
    branch: str | None = None
    later: bool | None = None
    owner_task: bool | None = None
    review_note: Annotated[
        str | None,
        Field(default=None, max_length=200),
        AfterValidator(lambda value: check_safe_text(value) if value is not None else value),
    ] = None
    review_url: str | None = None

    @model_validator(mode="after")
    def _reject_extreme_nesting(self) -> Self:
        check_safe_depth(self.model_dump(exclude_unset=True), max_depth=MAX_INPUT_DEPTH, label="Card")
        return self


class MoveCard(Api):
    lane_id: Status
    index: int = 0
    reason: Annotated[
        str | None,
        AfterValidator(lambda value: check_safe_text(value) if value is not None else value),
    ] = None


class ClaimCard(Api):
    actor_id: str | None = None  # null releases the card


class NewAgentCard(BaseModel):
    """One card in `create_cards`. `module` and `labels` are names, because agents do not know ids."""

    plan_section_id: str
    title: Annotated[str, Field(min_length=1, max_length=300), AfterValidator(check_safe_text)]
    description: Annotated[str, Field(default="", max_length=CARD_DESCRIPTION_MAX), AfterValidator(check_safe_text)]
    module: Annotated[
        str | None,
        AfterValidator(lambda value: check_safe_text(value) if value is not None else value),
    ] = None
    labels: list[Annotated[str, Field(max_length=LABEL_NAME_MAX)]] | None = Field(
        default=None, max_length=MAX_LABELS_PER_BOARD
    )  # omitted: the card gets the key's own label scope
    acceptance: list[SafeText] = []

    @model_validator(mode="after")
    def _reject_extreme_nesting(self) -> Self:
        check_safe_depth(self.model_dump(), max_depth=MAX_INPUT_DEPTH, label="Card")
        return self


class CreatedCard(Api):
    key: str
    title: str
    created: bool  # false when the same section + title already had a card
    warning: str | None = None


class CreateCardsResult(Api):
    cards: list[CreatedCard]
    warnings: list[str]


class StatusResult(Api):
    moved: bool
    message: str
    key: str
    status: Status
    claimed: bool


class AgentCardListItem(Api):
    """Short row for `list_cards`. Full detail stays on `get_card`."""

    key: str
    title: str
    status: Status
    checks: str
    blocked_by_dependencies: bool = Field(alias="blocked_by_dependencies")
    later: bool = False
    owner_task: bool = False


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
    key: str
    status: Status


class ReleaseResult(Api):
    released: bool
    message: str
    key: str


class TickResult(Api):
    key: str
    check: int
    done: bool
    checks: str
    note: str | None = None


class CommentResult(Api):
    key: str
    kind: str
    status: Status


class UpdateResult(Api):
    key: str
    changed: list[str]


class FinishTick(Api):
    check: int
    note: str | None = None


class FinishResult(Api):
    key: str
    status: Status
    checks: str
    message: str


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
    """Trail rows for one card. Full card detail stays on `get_card`."""

    key: str
    events: list[CardEventRow]


class BoardUpdate(Api):
    """One board change an agent has not read yet."""

    at: str
    type: str
    key: str | None
    heading: str


class DeleteResult(Api):
    deleted: bool
    key: str
