"""Plan, stack, and catalog shapes for REST and MCP."""

from typing import Annotated, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.cards.models import Status
from app.limits import (
    PLAN_MARKDOWN_MAX,
    RULE_HINT_MAX,
    STACK_CATALOG_ID_MAX,
    STACK_CATEGORY_MAX,
    STACK_NAME_MAX,
    STACK_WHY_MAX,
)
from app.safe_input import MAX_INPUT_DEPTH, check_safe_depth, check_safe_text
from app.wire import Api


class StackItem(Api):
    position: int = 0  # the server numbers items by their order in the list
    name: str = Field(max_length=STACK_NAME_MAX)
    category: str = Field(max_length=STACK_CATEGORY_MAX)
    catalog_id: str | None = Field(default=None, max_length=STACK_CATALOG_ID_MAX)
    why: str | None = Field(default=None, max_length=STACK_WHY_MAX)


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


class PlanVersionCreate(Api):
    markdown: Annotated[str, Field(max_length=PLAN_MARKDOWN_MAX), AfterValidator(check_safe_text)]
    hint: Annotated[str, Field(default="", max_length=RULE_HINT_MAX), AfterValidator(check_safe_text)] = ""
    stack: list[StackItem] = []

    @model_validator(mode="after")
    def _reject_extreme_nesting(self) -> Self:
        check_safe_depth(self.model_dump(), max_depth=MAX_INPUT_DEPTH, label="Plan")
        return self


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


class NewStackItem(BaseModel):
    """One technology in a plan's stack, as an agent sends it."""

    name: Annotated[str, Field(max_length=STACK_NAME_MAX), AfterValidator(check_safe_text)]
    category: Annotated[str, Field(max_length=STACK_CATEGORY_MAX), AfterValidator(check_safe_text)]
    catalog_id: str | None = Field(default=None, max_length=STACK_CATALOG_ID_MAX)
    why: Annotated[
        str | None,
        Field(default=None, max_length=STACK_WHY_MAX),
        AfterValidator(lambda value: check_safe_text(value) if value is not None else value),
    ] = None

    @model_validator(mode="after")
    def _reject_extreme_nesting(self) -> "NewStackItem":
        check_safe_depth(self.model_dump(), max_depth=MAX_INPUT_DEPTH, label="Stack item")
        return self
