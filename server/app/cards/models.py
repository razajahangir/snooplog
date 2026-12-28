"""Card shapes for REST and MCP."""

from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, Field, field_validator, model_validator

from app.boards.models import Label
from app.comments.models import Comment
from app.limits import CARD_DESCRIPTION_MAX
from app.safe_input import MAX_INPUT_DEPTH, check_safe_depth, check_safe_text
from app.wire import Api, SafeText

Status = Literal["backlog", "todo", "in_progress", "blocked", "review", "done"]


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
