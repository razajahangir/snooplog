"""SQL for a card's acceptance checks."""

from app.db import Row, Tx


def acceptance_on_card(tx: Tx, item_id: str, card_id: str) -> Row | None:
    return tx.one(
        "SELECT id, ord, note FROM acceptance_items WHERE id = :id AND card_id = :card_id",
        id=item_id,
        card_id=card_id,
    )


def acceptance_by_number(tx: Tx, card_id: str, number: int) -> Row | None:
    """`number` is 1-based, matching the check order a human sees."""
    return tx.one(
        "SELECT id, ord, note FROM acceptance_items WHERE card_id = :card_id AND ord = :order",
        card_id=card_id,
        order=number - 1,
    )


def set_acceptance_done(tx: Tx, item_id: str, done: int, note: str | None = None) -> None:
    if note is None:
        tx.defer("UPDATE acceptance_items SET done = :done WHERE id = :id", done=done, id=item_id)
        return
    tx.defer(
        "UPDATE acceptance_items SET done = :done, note = :note WHERE id = :id",
        done=done,
        note=note,
        id=item_id,
    )


def acceptance_progress(tx: Tx, card_id: str) -> str:
    row = tx.one(
        """SELECT COUNT(*) AS total, COALESCE(SUM(done), 0) AS done
           FROM acceptance_items WHERE card_id = :card_id""",
        card_id=card_id,
    )
    total = int(row["total"]) if row else 0
    done = int(row["done"]) if row else 0
    return f"{done} of {total}"


def acceptance_ids(tx: Tx, card_id: str) -> list[Row]:
    return tx.all("SELECT id FROM acceptance_items WHERE card_id = :card_id", card_id=card_id)


def delete_acceptance(tx: Tx, card_id: str) -> None:
    tx.defer("DELETE FROM acceptance_items WHERE card_id = :card_id", card_id=card_id)


def insert_acceptance(
    tx: Tx, item_id: str, card_id: str, text: str, order: int, done: int, note: str | None = None
) -> None:
    tx.defer(
        """INSERT INTO acceptance_items (id, card_id, text, ord, done, note)
           VALUES (:id, :card_id, :text, :order, :done, :note)""",
        id=item_id,
        card_id=card_id,
        text=text,
        order=order,
        done=done,
        note=note,
    )


def acceptance_for_cards(tx: Tx, ids_json: str) -> list[Row]:
    return tx.all_in_pages(
        1000,
        "SELECT * FROM acceptance_items WHERE card_id IN (SELECT value FROM json_each(:ids)) ORDER BY ord, id",
        ids=ids_json,
    )
