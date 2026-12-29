"""SQL for API keys, their label scope, and read cursors."""

from app.db import Row, Tx


def insert_agent_actor(tx: Tx, actor_id: str, name: str, initials: str) -> None:
    tx.defer(
        "INSERT INTO actors (id, name, kind, initials) VALUES (:id, :name, 'agent', :initials)",
        id=actor_id,
        name=name,
        initials=initials,
    )


def insert_key(
    tx: Tx,
    key_id: str,
    board_id: str,
    actor_id: str,
    name: str,
    key_hash: str,
    last4: str,
    all_labels: int,
    created_at: str,
) -> None:
    tx.defer(
        """INSERT INTO api_keys (id, board_id, actor_id, name, key_hash, last4, all_labels, created_at)
           VALUES (:id, :board_id, :actor_id, :name, :hash, :last4, :all_labels, :created_at)""",
        id=key_id,
        board_id=board_id,
        actor_id=actor_id,
        name=name,
        hash=key_hash,
        last4=last4,
        all_labels=all_labels,
        created_at=created_at,
    )


def actor_by_id(tx: Tx, actor_id: str) -> Row | None:
    return tx.one("SELECT * FROM actors WHERE id = :id", id=actor_id)


def key_by_id(tx: Tx, key_id: str) -> Row | None:
    return tx.one("SELECT * FROM api_keys WHERE id = :id", id=key_id)


def key_by_hash(tx: Tx, key_hash: str) -> Row | None:
    return tx.one("SELECT * FROM api_keys WHERE key_hash = :hash", hash=key_hash)


def board_owned_by(tx: Tx, board_id: str, user_id: str) -> Row | None:
    return tx.one(
        "SELECT 1 AS owned FROM boards WHERE id = :board_id AND owner_id = :user_id",
        board_id=board_id,
        user_id=user_id,
    )


def key_count_for_board(tx: Tx, board_id: str) -> int:
    row = tx.one("SELECT COUNT(*) AS count FROM api_keys WHERE board_id = :board_id", board_id=board_id)
    return int(row["count"]) if row else 0


def keys_for_owner(tx: Tx, user_id: str) -> list[Row]:
    return tx.all(
        """SELECT api_keys.* FROM api_keys
           JOIN boards ON boards.id = api_keys.board_id
           WHERE boards.owner_id = :user_id ORDER BY api_keys.created_at""",
        user_id=user_id,
    )


def set_revoked_at(tx: Tx, key_id: str, revoked_at: str) -> None:
    tx.defer("UPDATE api_keys SET revoked_at = :revoked_at WHERE id = :id", revoked_at=revoked_at, id=key_id)


def set_all_labels(tx: Tx, key_id: str, all_labels: int) -> None:
    tx.defer("UPDATE api_keys SET all_labels = :all_labels WHERE id = :id", all_labels=all_labels, id=key_id)


def touch_last_used(tx: Tx, key_id: str, last_used_at: str) -> None:
    tx.defer("UPDATE api_keys SET last_used_at = :last_used_at WHERE id = :id", last_used_at=last_used_at, id=key_id)


def label_ids_for_key(tx: Tx, key_id: str) -> list[Row]:
    return tx.all("SELECT label_id FROM api_key_labels WHERE api_key_id = :key_id", key_id=key_id)


def key_labels_for_owner(tx: Tx, user_id: str) -> list[Row]:
    return tx.all(
        """SELECT api_key_labels.* FROM api_key_labels
           JOIN api_keys ON api_keys.id = api_key_labels.api_key_id
           JOIN boards ON boards.id = api_keys.board_id WHERE boards.owner_id = :user_id""",
        user_id=user_id,
    )


def delete_key_labels(tx: Tx, key_id: str) -> None:
    tx.defer("DELETE FROM api_key_labels WHERE api_key_id = :key_id", key_id=key_id)


def insert_key_label(tx: Tx, key_id: str, label_id: str) -> None:
    tx.defer(
        "INSERT INTO api_key_labels (api_key_id, label_id) VALUES (:key_id, :label_id)",
        key_id=key_id,
        label_id=label_id,
    )


def label_on_board(tx: Tx, label_id: str, board_id: str) -> Row | None:
    return tx.one(
        "SELECT 1 AS present FROM labels WHERE id = :label_id AND board_id = :board_id",
        label_id=label_id,
        board_id=board_id,
    )


def claimed_card_id(tx: Tx, board_id: str, actor_id: str) -> Row | None:
    return tx.one(
        """SELECT id FROM cards WHERE board_id = :board_id AND claimed_by = :actor_id AND status <> 'done'
           ORDER BY claimed_at DESC LIMIT 1""",
        board_id=board_id,
        actor_id=actor_id,
    )


def last_comment_id(tx: Tx, key_id: str, card_id: str) -> Row | None:
    return tx.one(
        "SELECT last_comment_id FROM read_cursors WHERE api_key_id = :key_id AND card_id = :card_id",
        key_id=key_id,
        card_id=card_id,
    )


def unread_comments(tx: Tx, card_id: str, actor_id: str, last_comment_id: str | None) -> list[Row]:
    return tx.all(
        """SELECT * FROM comments
           WHERE card_id = :card_id AND actor_id <> :actor_id
             AND (:last_comment_id IS NULL OR (created_at, id) > (
                 SELECT created_at, id FROM comments WHERE id = :last_comment_id))
           ORDER BY created_at, id""",
        card_id=card_id,
        actor_id=actor_id,
        last_comment_id=last_comment_id,
    )


def latest_plan_version(tx: Tx, board_id: str) -> Row | None:
    return tx.one(
        "SELECT COALESCE(MAX(version), 0) AS version FROM plan_versions WHERE board_id = :board_id",
        board_id=board_id,
    )


def plan_version_seen(tx: Tx, key_id: str) -> Row | None:
    return tx.one(
        "SELECT last_plan_version AS version FROM read_cursors WHERE api_key_id = :key_id AND card_id IS NULL",
        key_id=key_id,
    )


def rule_set_version_seen(tx: Tx, key_id: str) -> Row | None:
    return tx.one(
        "SELECT last_rule_set_version AS version FROM read_cursors WHERE api_key_id = :key_id AND card_id IS NULL",
        key_id=key_id,
    )


def board_auto_pull(tx: Tx, board_id: str) -> Row | None:
    return tx.one("SELECT agent_auto_pull FROM boards WHERE id = :board_id", board_id=board_id)


def upsert_comment_cursor(tx: Tx, key_id: str, card_id: str, comment_id: str) -> None:
    tx.defer(
        """INSERT INTO read_cursors (api_key_id, card_id, last_comment_id) VALUES (:key_id, :card_id, :comment_id)
           ON CONFLICT (api_key_id, ifnull(card_id, '')) DO UPDATE SET last_comment_id = :comment_id""",
        key_id=key_id,
        card_id=card_id,
        comment_id=comment_id,
    )


def upsert_plan_cursor(tx: Tx, key_id: str, version: int) -> None:
    tx.defer(
        """INSERT INTO read_cursors (api_key_id, card_id, last_plan_version) VALUES (:key_id, NULL, :version)
           ON CONFLICT (api_key_id, ifnull(card_id, '')) DO UPDATE
           SET last_plan_version = max(last_plan_version, :version)""",
        key_id=key_id,
        version=version,
    )


def upsert_rule_set_cursor(tx: Tx, key_id: str, version: int) -> None:
    tx.defer(
        """INSERT INTO read_cursors (api_key_id, card_id, last_rule_set_version) VALUES (:key_id, NULL, :version)
           ON CONFLICT (api_key_id, ifnull(card_id, '')) DO UPDATE
           SET last_rule_set_version = max(last_rule_set_version, :version)""",
        key_id=key_id,
        version=version,
    )
