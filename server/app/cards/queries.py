"""SQL for cards, labels, links, claims, and key scope."""

from app.db import Row, Tx

# A key sees a card when it has all labels, or shares at least one label with the card.
IN_KEY_SCOPE = """(:all_labels = 1 OR EXISTS (
    SELECT 1 FROM card_labels JOIN api_key_labels ON api_key_labels.label_id = card_labels.label_id
    WHERE card_labels.card_id = cards.id AND api_key_labels.api_key_id = :key_id))"""


def card_by_id(tx: Tx, card_id: str) -> Row | None:
    return tx.one("SELECT * FROM cards WHERE id = :id", id=card_id)


def board_owned_by(tx: Tx, board_id: str, user_id: str) -> Row | None:
    return tx.one(
        "SELECT 1 AS present FROM boards WHERE id = :board_id AND owner_id = :user_id",
        board_id=board_id,
        user_id=user_id,
    )


def cards_for_board(tx: Tx, board_id: str) -> list[Row]:
    return tx.all_in_pages(
        200, "SELECT * FROM cards WHERE board_id = :board_id ORDER BY status, position, id", board_id=board_id
    )


def board_counter(tx: Tx, board_id: str) -> Row | None:
    return tx.one(
        """SELECT key_prefix, next_card_number,
                  (SELECT COUNT(*) FROM cards WHERE cards.board_id = boards.id) AS card_count
           FROM boards WHERE id = :board_id""",
        board_id=board_id,
    )


def bump_card_number(tx: Tx, board_id: str) -> None:
    tx.defer("UPDATE boards SET next_card_number = next_card_number + 1 WHERE id = :board_id", board_id=board_id)


def insert_card(
    tx: Tx,
    card_id: str,
    board_id: str,
    key: str,
    status: str,
    title: str,
    description: str,
    module_id: str | None,
    branch: str | None,
    plan_section_id: str | None,
    idempotency_key: str | None,
    position: float,
    created_at: str,
) -> None:
    tx.defer(
        """INSERT INTO cards (id, board_id, key, status, title, description, module_id, branch,
                              plan_section_id, idempotency_key, position, created_at)
           VALUES (:id, :board_id, :key, :status, :title, :description, :module_id, :branch,
                   :plan_section_id, :idempotency_key, :position, :created_at)""",
        id=card_id,
        board_id=board_id,
        key=key,
        status=status,
        title=title,
        description=description,
        module_id=module_id,
        branch=branch,
        plan_section_id=plan_section_id,
        idempotency_key=idempotency_key,
        position=position,
        created_at=created_at,
    )


def actor_kind(tx: Tx, actor_id: str) -> Row | None:
    return tx.one("SELECT kind FROM actors WHERE id = :id", id=actor_id)


def update_card_column(tx: Tx, card_id: str, field: str, value: object) -> None:
    tx.defer(f"UPDATE cards SET {field} = :value WHERE id = :id", value=value, id=card_id)  # allowlisted


def set_status_and_position(tx: Tx, card_id: str, status: str, position: float) -> None:
    tx.defer(
        "UPDATE cards SET status = :status, position = :position WHERE id = :id",
        status=status,
        position=position,
        id=card_id,
    )


def clear_claim(tx: Tx, card_id: str) -> None:
    tx.defer("UPDATE cards SET claimed_by = NULL, claimed_at = NULL WHERE id = :id", id=card_id)


def try_claim(tx: Tx, card_id: str, actor_id: str, claimed_at: str) -> int:
    return tx.run(
        "UPDATE cards SET claimed_by = :actor_id, claimed_at = :claimed_at WHERE id = :id AND claimed_by IS NULL",
        actor_id=actor_id,
        claimed_at=claimed_at,
        id=card_id,
    )


def agent_holds_key_on_card_board(tx: Tx, card_id: str, actor_id: str) -> Row | None:
    return tx.one(
        """SELECT 1 AS present FROM api_keys JOIN cards ON cards.board_id = api_keys.board_id
           WHERE cards.id = :card_id AND api_keys.actor_id = :actor_id""",
        card_id=card_id,
        actor_id=actor_id,
    )


def delete_card_row(tx: Tx, card_id: str) -> None:
    tx.defer("DELETE FROM cards WHERE id = :id", id=card_id)


def card_by_idempotency(tx: Tx, board_id: str, idempotency_key: str) -> Row | None:
    return tx.one(
        "SELECT id FROM cards WHERE board_id = :board_id AND idempotency_key = :idempotency_key",
        board_id=board_id,
        idempotency_key=idempotency_key,
    )


def cards_in_key_scope(
    tx: Tx, board_id: str, status: str | None, limit: int, all_labels: int, key_id: str,
    include_marked: int = 1,
) -> list[Row]:
    return tx.all(
        f"""SELECT cards.* FROM cards WHERE cards.board_id = :board_id AND (:status IS NULL OR cards.status = :status)
              AND {IN_KEY_SCOPE}
              AND (:include_marked = 1 OR (cards.later = 0 AND cards.owner_task = 0))
              ORDER BY cards.position, cards.created_at LIMIT :limit""",
        board_id=board_id,
        status=status,
        limit=limit,
        all_labels=all_labels,
        key_id=key_id,
        include_marked=include_marked,
    )


def card_in_key_scope(tx: Tx, board_id: str, card_key: str, all_labels: int, key_id: str) -> Row | None:
    return tx.one(
        f"SELECT cards.* FROM cards WHERE cards.board_id = :board_id AND cards.key = :card_key AND {IN_KEY_SCOPE}",
        board_id=board_id,
        card_key=card_key,
        all_labels=all_labels,
        key_id=key_id,
    )


def unfinished_dependencies(tx: Tx, card_id: str) -> Row | None:
    return tx.one(
        """SELECT 1 AS present FROM card_dependencies
           JOIN cards ON cards.id = card_dependencies.depends_on_card_id
           WHERE card_dependencies.card_id = :card_id AND cards.status <> 'done' LIMIT 1""",
        card_id=card_id,
    )


def blocked_card_ids(tx: Tx, card_ids_json: str) -> list[Row]:
    """Which of these cards wait on a card that is not Done."""
    return tx.all(
        """SELECT DISTINCT card_dependencies.card_id FROM card_dependencies
           JOIN cards ON cards.id = card_dependencies.depends_on_card_id
           WHERE card_dependencies.card_id IN (SELECT value FROM json_each(:ids)) AND cards.status <> 'done'""",
        ids=card_ids_json,
    )


def dependency_targets(tx: Tx, card_id: str, all_labels: int, key_id: str) -> list[Row]:
    return tx.all(
        f"""SELECT cards.id, cards.key, cards.title, cards.status, ({IN_KEY_SCOPE}) AS in_scope
           FROM card_dependencies
           JOIN cards ON cards.id = card_dependencies.depends_on_card_id
           WHERE card_dependencies.card_id = :card_id ORDER BY cards.key""",
        card_id=card_id,
        all_labels=all_labels,
        key_id=key_id,
    )


def events_for_card(tx: Tx, card_id: str, limit: int) -> list[Row]:
    return tx.all(
        """SELECT events.id, events.at, events.type, events.summary, events.reason, events.actor_id,
                  COALESCE(actors.name, '') AS actor_name
           FROM events LEFT JOIN actors ON actors.id = events.actor_id
           WHERE events.card_id = :card_id ORDER BY events.at DESC, events.id DESC LIMIT :limit""",
        card_id=card_id,
        limit=limit,
    )


def module_by_name(tx: Tx, board_id: str, name: str) -> Row | None:
    return tx.one(
        "SELECT id FROM modules WHERE board_id = :board_id AND name = :name COLLATE NOCASE",
        board_id=board_id,
        name=name,
    )


def module_names(tx: Tx, board_id: str) -> list[Row]:
    return tx.all("SELECT name FROM modules WHERE board_id = :board_id", board_id=board_id)


def labels_for_board(tx: Tx, board_id: str) -> list[Row]:
    return tx.all("SELECT * FROM labels WHERE board_id = :board_id", board_id=board_id)


def module_on_board(tx: Tx, module_id: str, board_id: str) -> Row | None:
    return tx.one(
        "SELECT 1 AS present FROM modules WHERE id = :module_id AND board_id = :board_id",
        module_id=module_id,
        board_id=board_id,
    )



def delete_card_labels(tx: Tx, card_id: str) -> None:
    tx.defer("DELETE FROM card_labels WHERE card_id = :card_id", card_id=card_id)


def insert_card_label(tx: Tx, card_id: str, label_id: str) -> None:
    tx.defer(
        "INSERT INTO card_labels (card_id, label_id) VALUES (:card_id, :label_id)",
        card_id=card_id,
        label_id=label_id,
    )


def link_ids(tx: Tx, card_id: str) -> list[Row]:
    return tx.all("SELECT id FROM card_links WHERE card_id = :card_id", card_id=card_id)


def delete_links(tx: Tx, card_id: str) -> None:
    tx.defer("DELETE FROM card_links WHERE card_id = :card_id", card_id=card_id)


def insert_link(tx: Tx, link_id: str, card_id: str, label: str, url: str) -> None:
    tx.defer(
        "INSERT INTO card_links (id, card_id, label, url) VALUES (:id, :card_id, :label, :url)",
        id=link_id,
        card_id=card_id,
        label=label,
        url=url,
    )


def labels_for_cards(tx: Tx, ids_json: str) -> list[Row]:
    return tx.all(
        """SELECT card_labels.card_id, labels.id, labels.name, labels.color
           FROM card_labels JOIN labels ON labels.id = card_labels.label_id
           WHERE card_labels.card_id IN (SELECT value FROM json_each(:ids)) ORDER BY labels.name""",
        ids=ids_json,
    )


def links_for_cards(tx: Tx, ids_json: str) -> list[Row]:
    return tx.all(
        "SELECT * FROM card_links WHERE card_id IN (SELECT value FROM json_each(:ids)) ORDER BY rowid",
        ids=ids_json,
    )


def positions_in_lane(tx: Tx, board_id: str, status: str, moving_id: str) -> list[Row]:
    return tx.all(
        """SELECT position FROM cards WHERE board_id = :board_id AND status = :status AND id <> :moving_id
           ORDER BY position""",
        board_id=board_id,
        status=status,
        moving_id=moving_id,
    )
