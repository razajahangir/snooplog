"""Boards, their labels and modules, and the trail. Every board belongs to exactly one owner."""

import re

from app.auth.models import Actor
from app.background_image import validate_background_image
from app.boards import queries
from app.boards.errors import (
    BadModuleColor,
    BoardNotFound,
    DuplicateLabel,
    DuplicateModule,
    IdempotencyConflict,
    InvalidBoardField,
    ModuleNotFound,
    TooManyBoards,
    TooManyLabels,
    TooManyModules,
)
from app.boards.models import Board, BoardPatch, Label, Module, TrailEvent
from app.db import Row, Tx, new_id, now
from app.events import record_event
from app.git_branch import validate_git_remote
from app.keys.service import row_to_actor
from app.limits import (
    BOARD_BACKGROUND_MAX,
    BOARD_NAME_MAX,
    LABEL_NAME_MAX,
    MAX_BOARDS_PER_USER,
    MAX_LABELS_PER_BOARD,
    MAX_MODULES_PER_BOARD,
    MODULE_NAME_MAX,
    THEME_ID_MAX,
    require_max_chars,
)
from app.rule_sets.default_rule_set import DEFAULT_RULE_SET

MODULE_COLORS = ("brand", "todo", "backlog", "progress", "review", "danger", "subtle")
# Explicit allowlist — never interpolate untrusted keys into SQL.
_BOARD_PATCH_COLUMNS = frozenset(
    {"name", "background", "theme_id", "background_image", "agent_auto_pull", "git_remote"}
)


def row_to_label(row: Row) -> Label:
    return Label(id=row["id"], name=row["name"], color=row["color"])


def get_board(tx: Tx, board_id: str, user_id: str) -> Board:
    """Return the board if this user owns it. A board you do not own looks like a board that does not exist."""
    row = queries.board_for_owner(tx, board_id, user_id)
    if row is None:
        raise BoardNotFound()
    return _to_board(row, queries.labels_for_board(tx, row["id"]))


def list_boards(tx: Tx, user_id: str) -> list[Board]:
    labels: dict[str, list[Row]] = {}
    for label in queries.labels_for_owner(tx, user_id):
        labels.setdefault(label["board_id"], []).append(label)
    return [_to_board(row, labels.get(row["id"], [])) for row in queries.boards_for_owner(tx, user_id)]


def create_board(tx: Tx, user_id: str, actor_id: str, name: str, background: str) -> Board:
    """Create a board with the default `design` and `dev` labels."""
    require_max_chars(name, BOARD_NAME_MAX, "Board name")
    require_max_chars(background, BOARD_BACKGROUND_MAX, "Board background")
    if queries.board_count_for_owner(tx, user_id) >= MAX_BOARDS_PER_USER:
        raise TooManyBoards(MAX_BOARDS_PER_USER)
    board_id = new_id()
    queries.insert_board(tx, board_id, name, _unused_prefix(tx, name), background, user_id, now(), DEFAULT_RULE_SET)
    for label_name, color in (("design", "purple"), ("dev", "blue")):
        queries.insert_label(tx, new_id(), board_id, label_name, color)
    record_event(tx, board_id, actor_id, "board_updated", f"created board {name}")
    return get_board(tx, board_id, user_id)


def create_board_once(
    tx: Tx, user_id: str, actor_id: str, name: str, background: str, idempotency_key: str | None
) -> Board:
    """Send the same `Idempotency-Key` again and you get the first board back, not a second one."""
    if idempotency_key:
        # Claim the key first so parallel creates cannot insert two boards for one key.
        claimed = queries.claim_idempotency_key(tx, user_id, idempotency_key, now())
        if claimed == 0:
            seen = queries.idempotency_resource(tx, user_id, idempotency_key)
            if seen and seen["resource_id"]:
                return get_board(tx, seen["resource_id"], user_id)
            raise IdempotencyConflict()
    board = create_board(tx, user_id, actor_id, name, background)
    if idempotency_key:
        queries.set_idempotency_resource(tx, user_id, idempotency_key, board.id)
    return board


def set_archived(tx: Tx, board_id: str, user_id: str, actor_id: str, archived: bool) -> Board:
    """Hide a board from the list (or bring it back). Nothing is deleted."""
    get_board(tx, board_id, user_id)
    queries.set_archived_at(tx, board_id, now() if archived else None)
    record_event(tx, board_id, actor_id, "board_updated", "archived the board" if archived else "restored the board")
    return get_board(tx, board_id, user_id)


def delete_board(tx: Tx, board_id: str, user_id: str) -> None:
    """Delete the board and everything in it (cards, comments, plan, trail, API keys). Cannot be undone."""
    get_board(tx, board_id, user_id)
    agent_ids = [row["actor_id"] for row in queries.agent_actor_ids(tx, board_id)]
    queries.delete_board_row(tx, board_id)  # the rest goes with it (ON DELETE CASCADE)
    for actor_id in agent_ids:  # the agents that only existed for this board's keys
        queries.delete_agent_actor(tx, actor_id)


def update_board(tx: Tx, board_id: str, user_id: str, actor_id: str, patch: BoardPatch) -> Board:
    """Apply only the fields that were sent. `labels` replaces the whole label list."""
    get_board(tx, board_id, user_id)
    changes = patch.model_dump(exclude_unset=True, exclude={"labels"})
    for field, value in changes.items():
        if field not in _BOARD_PATCH_COLUMNS:
            raise InvalidBoardField(field)
        if field == "agent_auto_pull":
            value = int(value)
        if field == "name" and isinstance(value, str):
            require_max_chars(value, BOARD_NAME_MAX, "Board name")
        if field == "background" and isinstance(value, str):
            require_max_chars(value, BOARD_BACKGROUND_MAX, "Board background")
        if field == "theme_id" and isinstance(value, str):
            require_max_chars(value, THEME_ID_MAX, "Theme")
        if field == "git_remote" and value:
            value = validate_git_remote(value)
        if field == "background_image":
            value = validate_background_image(value)
        queries.update_board_column(tx, board_id, field, value)
    if patch.labels is not None:
        _replace_labels(tx, board_id, patch.labels)
    record_event(tx, board_id, actor_id, "board_updated", "changed board settings")
    return get_board(tx, board_id, user_id)


def list_modules(tx: Tx, board_id: str) -> list[Module]:
    return [_to_module(row) for row in queries.modules_for_board(tx, board_id)]


def create_module(tx: Tx, board_id: str, actor_id: str, name: str, color: str) -> Module:
    """Add a module. Names are unique per board, ignoring case."""
    require_max_chars(name, MODULE_NAME_MAX, "Module name")
    if color not in MODULE_COLORS:
        raise BadModuleColor(MODULE_COLORS)
    if queries.module_name_taken(tx, board_id, name):
        raise DuplicateModule(name)
    order_row = queries.module_count(tx, board_id)
    order = order_row["count"] if order_row else 0
    if order >= MAX_MODULES_PER_BOARD:
        raise TooManyModules(MAX_MODULES_PER_BOARD)
    module_id = new_id()
    queries.insert_module(tx, module_id, board_id, name, color, order)
    record_event(tx, board_id, actor_id, "board_updated", f"added module {name}")
    return Module(id=module_id, board_id=board_id, name=name, color=color, order=order)


def delete_module(tx: Tx, module_id: str, user_id: str, actor_id: str) -> None:
    """Delete a module. Its cards keep existing: the foreign key sets their module_id to null."""
    row = queries.module_for_owner(tx, module_id, user_id)
    if row is None:
        raise ModuleNotFound()
    queries.delete_module_row(tx, module_id)
    record_event(tx, row["board_id"], actor_id, "board_updated", f"deleted module {row['name']}")


def list_events(tx: Tx, board_id: str) -> list[TrailEvent]:
    """The trail, newest first."""
    return [row_to_event(row) for row in queries.events_for_board(tx, board_id)]


def row_to_event(row: Row) -> TrailEvent:
    return TrailEvent(**row)


def list_actors(tx: Tx, user_id: str) -> list[Actor]:
    """The user's own actor plus the agent actors of the keys on their boards."""
    return [row_to_actor(row) for row in queries.actors_for_owner(tx, user_id)]


def board_is_archived(tx: Tx, board_id: str) -> bool:
    row = queries.archived_at_for_board(tx, board_id)
    return row is not None and row["archived_at"] is not None


def _to_board(row: Row, labels: list[Row]) -> Board:
    return Board(
        id=row["id"], name=row["name"], key_prefix=row["key_prefix"], background=row["background"],
        theme_id=row["theme_id"], background_image=row["background_image"],
        agent_auto_pull=bool(row["agent_auto_pull"]),
        git_remote=row["git_remote"],
        labels=[row_to_label(label_row) for label_row in labels],
        owner_id=row["owner_id"], next_card_number=row["next_card_number"], created_at=row["created_at"],
        archived_at=row["archived_at"],
    )  # fmt: skip


def _to_module(row: Row) -> Module:
    return Module(id=row["id"], board_id=row["board_id"], name=row["name"], color=row["color"], order=row["ord"])


def _unused_prefix(tx: Tx, name: str) -> str:
    """Card key prefix from the board name: "Snooplog MVP" -> SM, then SM2 if SM is taken."""
    letters = re.sub(r"[^a-z0-9 ]", "", name, flags=re.IGNORECASE).strip()
    words = letters.split()
    base = ("".join(word[0] for word in words) if len(words) > 1 else letters[:2]).upper()[:3] or "BD"
    prefix, suffix = base, 2
    while queries.prefix_taken(tx, prefix):
        prefix = f"{base}{suffix}"
        suffix += 1
    return prefix


def _replace_labels(tx: Tx, board_id: str, labels: list[Label]) -> None:
    """Make the board's labels equal `labels`. Deleting a label cascades to cards and key scopes (rule 4).

    Only IDs that already belong to this board are updated. Unknown or foreign IDs get a fresh
    UUID so a client cannot overwrite another board's (or tenant's) label row via ON CONFLICT.
    """
    if len(labels) > MAX_LABELS_PER_BOARD:
        raise TooManyLabels(MAX_LABELS_PER_BOARD)
    names = [label.name.strip().lower() for label in labels]
    if any(not name or len(name) > LABEL_NAME_MAX for name in names):
        raise InvalidBoardField("labels")
    if len(set(names)) != len(names):
        raise DuplicateLabel()
    existing = {row["id"] for row in queries.label_ids_for_board(tx, board_id)}
    keep = {label.id for label in labels if label.id in existing}
    for label_id in existing - keep:
        queries.delete_label(tx, label_id, board_id)
    for label in labels:
        name = label.name.strip().lower()
        if label.id in existing:
            queries.update_label(tx, label.id, board_id, name, label.color)
        else:
            queries.insert_label(tx, new_id(), board_id, name, label.color)
