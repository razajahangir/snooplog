"""Boards, their labels and modules, and the trail. Every board belongs to exactly one owner."""

import re

from app.background_image import validate_background_image
from app.db import Row, Tx, new_id, now
from app.events import record_event
from app.git_branch import validate_git_remote
from app.models import Actor, AppError, Board, BoardPatch, Label, Module, TrailEvent
from app.rule_set import DEFAULT_RULE_SET
from app.services.keys import row_to_actor

MODULE_COLORS = ("brand", "todo", "backlog", "progress", "review", "danger", "subtle")
# Explicit allowlist — never interpolate untrusted keys into SQL.
_BOARD_PATCH_COLUMNS = frozenset(
    {"name", "background", "theme_id", "background_image", "allow_backlog_to_todo", "agent_auto_pull", "git_remote"}
)


def row_to_label(row: Row) -> Label:
    return Label(id=row["id"], name=row["name"], color=row["color"])


def get_board(tx: Tx, board_id: str, user_id: str) -> Board:
    """Return the board if this user owns it. A board you do not own looks like a board that does not exist."""
    row = tx.one("SELECT * FROM boards WHERE id = :id AND owner_id = :user_id", id=board_id, user_id=user_id)
    if row is None:
        raise AppError("not_found", "Board not found.", 404)
    return _to_board(tx, row)


def list_boards(tx: Tx, user_id: str) -> list[Board]:
    rows = tx.all("SELECT * FROM boards WHERE owner_id = :user_id ORDER BY created_at", user_id=user_id)
    return [_to_board(tx, row) for row in rows]


def create_board(tx: Tx, user_id: str, actor_id: str, name: str, background: str) -> Board:
    """Create a board with the default `design` and `dev` labels."""
    board_id = new_id()
    tx.run(
        """INSERT INTO boards (id, name, key_prefix, background, theme_id, owner_id, created_at, rule_set)
           VALUES (:id, :name, :prefix, :background, 'paper-mint', :owner_id, :created_at, :rules)""",
        id=board_id, name=name, prefix=_unused_prefix(tx, name), background=background,
        owner_id=user_id, created_at=now(), rules=DEFAULT_RULE_SET,
    )  # fmt: skip
    for label_name, color in (("design", "purple"), ("dev", "blue")):
        tx.run(
            "INSERT INTO labels (id, board_id, name, color) VALUES (:id, :board_id, :name, :color)",
            id=new_id(), board_id=board_id, name=label_name, color=color,
        )  # fmt: skip
    record_event(tx, board_id, actor_id, "board_updated", f"created board {name}")
    return get_board(tx, board_id, user_id)


def set_archived(tx: Tx, board_id: str, user_id: str, actor_id: str, archived: bool) -> Board:
    """Hide a board from the list (or bring it back). Nothing is deleted."""
    get_board(tx, board_id, user_id)
    tx.run("UPDATE boards SET archived_at = :at WHERE id = :id", at=now() if archived else None, id=board_id)
    record_event(tx, board_id, actor_id, "board_updated", "archived the board" if archived else "restored the board")
    return get_board(tx, board_id, user_id)


def delete_board(tx: Tx, board_id: str, user_id: str) -> None:
    """Delete the board and everything in it (cards, comments, plan, trail, API keys). Cannot be undone."""
    get_board(tx, board_id, user_id)
    agent_ids = [r["actor_id"] for r in tx.all("SELECT actor_id FROM api_keys WHERE board_id = :b", b=board_id)]
    tx.run("DELETE FROM boards WHERE id = :id", id=board_id)  # the rest goes with it (ON DELETE CASCADE)
    for actor_id in agent_ids:  # the agents that only existed for this board's keys
        tx.run("DELETE FROM actors WHERE id = :id AND kind = 'agent'", id=actor_id)


def update_board(tx: Tx, board_id: str, user_id: str, actor_id: str, patch: BoardPatch) -> Board:
    """Apply only the fields that were sent. `labels` replaces the whole label list."""
    get_board(tx, board_id, user_id)
    changes = patch.model_dump(exclude_unset=True, exclude={"labels"})
    for field, value in changes.items():
        if field not in _BOARD_PATCH_COLUMNS:
            raise AppError("invalid_field", f"Cannot update board field {field}.", 400)
        if field in ("allow_backlog_to_todo", "agent_auto_pull"):
            value = int(value)
        if field == "git_remote" and value:
            value = validate_git_remote(value)
        if field == "background_image":
            value = validate_background_image(value)
        tx.run(f"UPDATE boards SET {field} = :value WHERE id = :id", value=value, id=board_id)  # field from allowlist
    if patch.labels is not None:
        _replace_labels(tx, board_id, patch.labels)
    record_event(tx, board_id, actor_id, "board_updated", "changed board settings")
    return get_board(tx, board_id, user_id)


def list_modules(tx: Tx, board_id: str) -> list[Module]:
    rows = tx.all("SELECT * FROM modules WHERE board_id = :board_id ORDER BY ord", board_id=board_id)
    return [_to_module(row) for row in rows]


def create_module(tx: Tx, board_id: str, actor_id: str, name: str, color: str) -> Module:
    """Add a module. Names are unique per board, ignoring case."""
    if color not in MODULE_COLORS:
        raise AppError("bad_color", f"Module color must be one of {', '.join(MODULE_COLORS)}.")
    if tx.one("SELECT 1 AS x FROM modules WHERE board_id = :b AND name = :n COLLATE NOCASE", b=board_id, n=name):
        raise AppError("duplicate_module", f'A module called "{name}" already exists.', 409)
    order = tx.one("SELECT COUNT(*) AS n FROM modules WHERE board_id = :b", b=board_id)
    module_id = new_id()
    tx.run(
        "INSERT INTO modules (id, board_id, name, color, ord) VALUES (:id, :b, :name, :color, :ord)",
        id=module_id, b=board_id, name=name, color=color, ord=order["n"] if order else 0,
    )  # fmt: skip
    record_event(tx, board_id, actor_id, "board_updated", f"added module {name}")
    return Module(id=module_id, board_id=board_id, name=name, color=color, order=order["n"] if order else 0)


def delete_module(tx: Tx, module_id: str, user_id: str, actor_id: str) -> None:
    """Delete a module. Its cards keep existing: the foreign key sets their module_id to null."""
    row = tx.one(
        """SELECT m.* FROM modules m JOIN boards b ON b.id = m.board_id
           WHERE m.id = :id AND b.owner_id = :user_id""",
        id=module_id, user_id=user_id,
    )  # fmt: skip
    if row is None:
        raise AppError("not_found", "Module not found.", 404)
    tx.run("DELETE FROM modules WHERE id = :id", id=module_id)
    record_event(tx, row["board_id"], actor_id, "board_updated", f"deleted module {row['name']}")


def list_events(tx: Tx, board_id: str) -> list[TrailEvent]:
    """The trail, newest first."""
    rows = tx.all("SELECT * FROM events WHERE board_id = :b ORDER BY at DESC", b=board_id)
    return [row_to_event(row) for row in rows]


def row_to_event(row: Row) -> TrailEvent:
    return TrailEvent(**row)


def list_actors(tx: Tx, user_id: str) -> list[Actor]:
    """The user's own actor plus the agent actors of the keys on their boards."""
    rows = tx.all(
        """SELECT * FROM actors WHERE user_id = :user_id
           OR id IN (SELECT k.actor_id FROM api_keys k JOIN boards b ON b.id = k.board_id
                     WHERE b.owner_id = :user_id)""",
        user_id=user_id,
    )  # fmt: skip
    return [row_to_actor(row) for row in rows]


def _to_board(tx: Tx, row: Row) -> Board:
    labels = tx.all("SELECT * FROM labels WHERE board_id = :b ORDER BY name", b=row["id"])
    return Board(
        id=row["id"], name=row["name"], key_prefix=row["key_prefix"], background=row["background"],
        theme_id=row["theme_id"], background_image=row["background_image"],
        allow_backlog_to_todo=bool(row["allow_backlog_to_todo"]),
        agent_auto_pull=bool(row["agent_auto_pull"]),
        git_remote=row["git_remote"],
        labels=[row_to_label(r) for r in labels],
        owner_id=row["owner_id"], next_card_number=row["next_card_number"], created_at=row["created_at"],
        archived_at=row["archived_at"],
    )  # fmt: skip


def _to_module(row: Row) -> Module:
    return Module(id=row["id"], board_id=row["board_id"], name=row["name"], color=row["color"], order=row["ord"])


def _unused_prefix(tx: Tx, name: str) -> str:
    """Card key prefix from the board name: "Snooplog MVP" -> SM, then SM2 if SM is taken."""
    letters = re.sub(r"[^a-z0-9 ]", "", name, flags=re.IGNORECASE).strip()
    words = letters.split()
    base = ("".join(w[0] for w in words) if len(words) > 1 else letters[:2]).upper()[:3] or "BD"
    prefix, n = base, 2
    while tx.one("SELECT 1 AS x FROM boards WHERE key_prefix = :p", p=prefix):
        prefix = f"{base}{n}"
        n += 1
    return prefix


def _replace_labels(tx: Tx, board_id: str, labels: list[Label]) -> None:
    """Make the board's labels equal `labels`. Deleting a label cascades to cards and key scopes (rule 4).

    Only IDs that already belong to this board are updated. Unknown or foreign IDs get a fresh
    UUID so a client cannot overwrite another board's (or tenant's) label row via ON CONFLICT.
    """
    names = [label.name.strip().lower() for label in labels]
    if len(set(names)) != len(names):
        raise AppError("duplicate_label", "Label names must be unique on a board.", 409)
    existing = {row["id"] for row in tx.all("SELECT id FROM labels WHERE board_id = :b", b=board_id)}
    keep = {label.id for label in labels if label.id in existing}
    for label_id in existing - keep:
        tx.run("DELETE FROM labels WHERE id = :id AND board_id = :b", id=label_id, b=board_id)
    for label in labels:
        name = label.name.strip().lower()
        if label.id in existing:
            tx.run(
                "UPDATE labels SET name = :name, color = :color WHERE id = :id AND board_id = :b",
                name=name, color=label.color, id=label.id, b=board_id,
            )  # fmt: skip
        else:
            tx.run(
                "INSERT INTO labels (id, board_id, name, color) VALUES (:id, :b, :name, :color)",
                id=new_id(), b=board_id, name=name, color=label.color,
            )  # fmt: skip

