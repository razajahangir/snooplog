"""SQL for card dependencies."""

from app.db import Row, Tx


def dependencies_for_owner(tx: Tx, user_id: str) -> list[Row]:
    return tx.all(
        """SELECT card_dependencies.* FROM card_dependencies
           JOIN cards ON cards.id = card_dependencies.card_id
           JOIN boards ON boards.id = cards.board_id
           WHERE boards.owner_id = :user_id""",
        user_id=user_id,
    )


def dependency_exists(tx: Tx, card_id: str, depends_on_id: str) -> Row | None:
    return tx.one(
        """SELECT 1 AS present FROM card_dependencies
           WHERE card_id = :card_id AND depends_on_card_id = :depends_on_id""",
        card_id=card_id,
        depends_on_id=depends_on_id,
    )


def insert_dependency(tx: Tx, card_id: str, depends_on_id: str) -> None:
    tx.defer(
        "INSERT INTO card_dependencies (card_id, depends_on_card_id) VALUES (:card_id, :depends_on_id)",
        card_id=card_id,
        depends_on_id=depends_on_id,
    )


def delete_dependency(tx: Tx, card_id: str, depends_on_id: str) -> int:
    return tx.run(
        "DELETE FROM card_dependencies WHERE card_id = :card_id AND depends_on_card_id = :depends_on_id",
        card_id=card_id,
        depends_on_id=depends_on_id,
    )


def board_dependencies(tx: Tx, board_id: str) -> list[Row]:
    return tx.all(
        """SELECT card_dependencies.* FROM card_dependencies
           JOIN cards ON cards.id = card_dependencies.card_id
           WHERE cards.board_id = :board_id""",
        board_id=board_id,
    )
