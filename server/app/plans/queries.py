"""SQL for plan versions, stack rows, and cards that still point at a removed section."""

from app.cards.queries import IN_KEY_SCOPE
from app.db import Row, Tx


def plan_versions_for_board(tx: Tx, board_id: str) -> list[Row]:
    return tx.all_in_pages(
        20,  # one version can be 100,000 characters
        "SELECT * FROM plan_versions WHERE board_id = :board_id ORDER BY version",
        board_id=board_id,
    )


def latest_plan_markdown(tx: Tx, board_id: str) -> Row | None:
    return tx.one(
        "SELECT markdown FROM plan_versions WHERE board_id = :board_id ORDER BY version DESC LIMIT 1",
        board_id=board_id,
    )


def insert_plan_version(
    tx: Tx, board_id: str, version: int, author_id: str, hint: str, markdown: str, created_at: str
) -> None:
    tx.defer(
        """INSERT INTO plan_versions (board_id, version, author_id, hint, markdown, created_at)
           VALUES (:board_id, :version, :author_id, :hint, :markdown, :created_at)""",
        board_id=board_id,
        version=version,
        author_id=author_id,
        hint=hint,
        markdown=markdown,
        created_at=created_at,
    )


def insert_stack_item(
    tx: Tx,
    board_id: str,
    version: int,
    position: int,
    name: str,
    category: str,
    catalog_id: str | None,
    why: str | None,
) -> None:
    tx.defer(
        """INSERT INTO plan_version_technologies (board_id, version, position, name, category, catalog_id, why)
           VALUES (:board_id, :version, :position, :name, :category, :catalog_id, :why)""",
        board_id=board_id,
        version=version,
        position=position,
        name=name,
        category=category,
        catalog_id=catalog_id,
        why=why,
    )


def stacks_for_board(tx: Tx, board_id: str) -> list[Row]:
    """The stack rows of every version, so reading a whole plan takes two queries, not one per version."""
    return tx.all(
        "SELECT * FROM plan_version_technologies WHERE board_id = :board_id ORDER BY version, position",
        board_id=board_id,
    )


def cards_pointing_at_section(
    tx: Tx, board_id: str, section_id: str, all_labels: int, key_id: str
) -> list[Row]:
    return tx.all(
        f"""SELECT cards.id, cards.key, cards.title, cards.status FROM cards
            WHERE cards.board_id = :board_id AND cards.plan_section_id = :section_id AND {IN_KEY_SCOPE}
            ORDER BY cards.key""",
        board_id=board_id,
        section_id=section_id,
        all_labels=all_labels,
        key_id=key_id,
    )
