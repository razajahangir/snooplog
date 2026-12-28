"""Board, label, module, and trail shapes."""

from typing import Literal

from pydantic import Field

from app.limits import (
    BOARD_BACKGROUND_MAX,
    BOARD_NAME_MAX,
    GIT_REMOTE_MAX,
    LABEL_NAME_MAX,
    MODULE_COLOR_MAX,
    MODULE_NAME_MAX,
    THEME_ID_MAX,
)
from app.wire import Api

LabelColor = Literal["blue", "purple", "green", "orange", "red", "pink", "gray"]


class Label(Api):
    id: str
    name: str = Field(max_length=LABEL_NAME_MAX)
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
    agent_auto_pull: bool = True
    git_remote: str | None = None
    labels: list[Label]
    owner_id: str
    next_card_number: int
    created_at: str
    archived_at: str | None = None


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


class BoardCreate(Api):
    name: str = Field(min_length=1, max_length=BOARD_NAME_MAX)
    background: str = Field(max_length=BOARD_BACKGROUND_MAX)


class BoardPatch(Api):
    name: str | None = Field(default=None, max_length=BOARD_NAME_MAX)
    background: str | None = Field(default=None, max_length=BOARD_BACKGROUND_MAX)
    theme_id: str | None = Field(default=None, max_length=THEME_ID_MAX)
    background_image: str | None = None
    agent_auto_pull: bool | None = None
    git_remote: str | None = Field(default=None, max_length=GIT_REMOTE_MAX)
    labels: list[Label] | None = None  # the full list: missing labels are deleted everywhere


class ModuleCreate(Api):
    name: str = Field(min_length=1, max_length=MODULE_NAME_MAX)
    color: str = Field(max_length=MODULE_COLOR_MAX)
