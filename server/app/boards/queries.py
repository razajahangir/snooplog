"""SQL for boards, labels, modules, the trail list, and board-create idempotency."""

from app.db import Row, Tx


def board_for_owner(tx: Tx, board_id: str, user_id: str) -> Row | None:
    return tx.one(
        "SELECT * FROM boards WHERE id = :id AND owner_id = :user_id",
        id=board_id,
        user_id=user_id,
    )


def boards_for_owner(tx: Tx, user_id: str) -> list[Row]:
    # A background image can be 2 MB.
    return tx.all_in_pages(4, "SELECT * FROM boards WHERE owner_id = :user_id ORDER BY created_at, id", user_id=user_id)


def board_count_for_owner(tx: Tx, user_id: str) -> int:
    row = tx.one("SELECT COUNT(*) AS count FROM boards WHERE owner_id = :user_id", user_id=user_id)
    return int(row["count"]) if row else 0


def insert_board(
    tx: Tx,
    board_id: str,
    name: str,
    prefix: str,
    background: str,
    owner_id: str,
    created_at: str,
    rule_set: str,
) -> None:
    tx.defer(
        """INSERT INTO boards (id, name, key_prefix, background, theme_id, owner_id, created_at, rule_set)
           VALUES (:id, :name, :prefix, :background, 'paper-mint', :owner_id, :created_at, :rule_set)""",
        id=board_id,
        name=name,
        prefix=prefix,
        background=background,
        owner_id=owner_id,
        created_at=created_at,
        rule_set=rule_set,
    )


def insert_label(tx: Tx, label_id: str, board_id: str, name: str, color: str) -> None:
    tx.defer(
        "INSERT INTO labels (id, board_id, name, color) VALUES (:id, :board_id, :name, :color)",
        id=label_id,
        board_id=board_id,
        name=name,
        color=color,
    )


def set_archived_at(tx: Tx, board_id: str, archived_at: str | None) -> None:
    tx.defer("UPDATE boards SET archived_at = :archived_at WHERE id = :id", archived_at=archived_at, id=board_id)


def agent_actor_ids(tx: Tx, board_id: str) -> list[Row]:
    return tx.all("SELECT actor_id FROM api_keys WHERE board_id = :board_id", board_id=board_id)


def delete_board_row(tx: Tx, board_id: str) -> None:
    tx.defer("DELETE FROM boards WHERE id = :id", id=board_id)


def delete_agent_actor(tx: Tx, actor_id: str) -> None:
    tx.defer("DELETE FROM actors WHERE id = :id AND kind = 'agent'", id=actor_id)


def update_board_column(tx: Tx, board_id: str, field: str, value: object) -> None:
    tx.defer(f"UPDATE boards SET {field} = :value WHERE id = :id", value=value, id=board_id)  # field from allowlist


def labels_for_board(tx: Tx, board_id: str) -> list[Row]:
    return tx.all("SELECT * FROM labels WHERE board_id = :board_id ORDER BY name", board_id=board_id)


def labels_for_owner(tx: Tx, user_id: str) -> list[Row]:
    return tx.all(
        """SELECT labels.* FROM labels JOIN boards ON boards.id = labels.board_id
           WHERE boards.owner_id = :user_id ORDER BY labels.name""",
        user_id=user_id,
    )


def modules_for_board(tx: Tx, board_id: str) -> list[Row]:
    return tx.all("SELECT * FROM modules WHERE board_id = :board_id ORDER BY ord", board_id=board_id)


def module_name_taken(tx: Tx, board_id: str, name: str) -> Row | None:
    return tx.one(
        "SELECT 1 AS present FROM modules WHERE board_id = :board_id AND name = :name COLLATE NOCASE",
        board_id=board_id,
        name=name,
    )


def module_count(tx: Tx, board_id: str) -> Row | None:
    return tx.one("SELECT COUNT(*) AS count FROM modules WHERE board_id = :board_id", board_id=board_id)


def insert_module(tx: Tx, module_id: str, board_id: str, name: str, color: str, order: int) -> None:
    tx.defer(
        "INSERT INTO modules (id, board_id, name, color, ord) VALUES (:id, :board_id, :name, :color, :order)",
        id=module_id,
        board_id=board_id,
        name=name,
        color=color,
        order=order,
    )


def module_for_owner(tx: Tx, module_id: str, user_id: str) -> Row | None:
    return tx.one(
        """SELECT modules.* FROM modules JOIN boards ON boards.id = modules.board_id
           WHERE modules.id = :id AND boards.owner_id = :user_id""",
        id=module_id,
        user_id=user_id,
    )


def delete_module_row(tx: Tx, module_id: str) -> None:
    tx.defer("DELETE FROM modules WHERE id = :id", id=module_id)


def events_for_board(tx: Tx, board_id: str) -> list[Row]:
    return tx.all_in_pages(
        1000, "SELECT * FROM events WHERE board_id = :board_id ORDER BY at DESC, id DESC", board_id=board_id
    )


def actors_for_owner(tx: Tx, user_id: str) -> list[Row]:
    return tx.all(
        """SELECT * FROM actors WHERE user_id = :user_id
           OR id IN (SELECT api_keys.actor_id FROM api_keys JOIN boards ON boards.id = api_keys.board_id
                     WHERE boards.owner_id = :user_id)""",
        user_id=user_id,
    )


def prefix_taken(tx: Tx, prefix: str) -> Row | None:
    return tx.one("SELECT 1 AS present FROM boards WHERE key_prefix = :prefix", prefix=prefix)


def label_ids_for_board(tx: Tx, board_id: str) -> list[Row]:
    return tx.all("SELECT id FROM labels WHERE board_id = :board_id", board_id=board_id)


def delete_label(tx: Tx, label_id: str, board_id: str) -> None:
    tx.defer("DELETE FROM labels WHERE id = :id AND board_id = :board_id", id=label_id, board_id=board_id)


def update_label(tx: Tx, label_id: str, board_id: str, name: str, color: str) -> None:
    tx.defer(
        "UPDATE labels SET name = :name, color = :color WHERE id = :id AND board_id = :board_id",
        name=name,
        color=color,
        id=label_id,
        board_id=board_id,
    )


def claim_idempotency_key(tx: Tx, user_id: str, key: str, created_at: str) -> int:
    return tx.run(
        """INSERT OR IGNORE INTO idempotency_keys (user_id, key, resource_id, created_at)
           VALUES (:user_id, :key, '', :created_at)""",
        user_id=user_id,
        key=key,
        created_at=created_at,
    )


def idempotency_resource(tx: Tx, user_id: str, key: str) -> Row | None:
    return tx.one(
        "SELECT resource_id FROM idempotency_keys WHERE user_id = :user_id AND key = :key",
        user_id=user_id,
        key=key,
    )


def set_idempotency_resource(tx: Tx, user_id: str, key: str, resource_id: str) -> None:
    tx.defer(
        "UPDATE idempotency_keys SET resource_id = :resource_id WHERE user_id = :user_id AND key = :key",
        resource_id=resource_id,
        user_id=user_id,
        key=key,
    )


def archived_at_for_board(tx: Tx, board_id: str) -> Row | None:
    return tx.one("SELECT archived_at FROM boards WHERE id = :board_id", board_id=board_id)
