"""Turn card rows into Card models, including labels, acceptance, and links."""

import json

from app.boards.models import Label
from app.cards import acceptance_queries, queries
from app.cards.models import AcceptanceItem, Card, CardLink
from app.db import Row, Tx


def cards_from_rows(tx: Tx, rows: list[Row]) -> list[Card]:
    """Build cards with their labels, checklist and links, using one query per child table."""
    if not rows:
        return []
    ids = json.dumps([row["id"] for row in rows])
    labels: dict[str, list[Label]] = {}
    for row in queries.labels_for_cards(tx, ids):
        labels.setdefault(row["card_id"], []).append(Label(id=row["id"], name=row["name"], color=row["color"]))
    acceptance: dict[str, list[AcceptanceItem]] = {}
    for row in acceptance_queries.acceptance_for_cards(tx, ids):
        item = AcceptanceItem(
            id=row["id"], text=row["text"], order=row["ord"], done=bool(row["done"]),
            note=row["note"], n=int(row["ord"]) + 1,
        )
        acceptance.setdefault(row["card_id"], []).append(item)
    links: dict[str, list[CardLink]] = {}
    for row in queries.links_for_cards(tx, ids):
        links.setdefault(row["card_id"], []).append(CardLink(id=row["id"], label=row["label"], url=row["url"]))
    return [
        Card(
            id=row["id"], key=row["key"], board_id=row["board_id"], lane_id=row["status"], title=row["title"],
            description=row["description"], acceptance=acceptance.get(row["id"], []), module_id=row["module_id"],
            links=links.get(row["id"], []), labels=labels.get(row["id"], []), claimed_by=row["claimed_by"],
            claimed_at=row["claimed_at"], branch=row["branch"], plan_section_id=row["plan_section_id"],
            idempotency_key=row["idempotency_key"], position=row["position"], created_at=row["created_at"],
            later=bool(row["later"]),
            owner_task=bool(row["owner_task"]),
            review_note=row["review_note"],
            review_url=row["review_url"],
        )
        for row in rows
    ]


def replace_labels(tx: Tx, card_id: str, labels: list[Label]) -> None:
    queries.delete_card_labels(tx, card_id)
    for label in labels:
        queries.insert_card_label(tx, card_id, label.id)


def replace_acceptance(tx: Tx, card_id: str, items: list[AcceptanceItem]) -> None:
    mine = {row["id"] for row in acceptance_queries.acceptance_ids(tx, card_id)}
    acceptance_queries.delete_acceptance(tx, card_id)
    add_acceptance(tx, card_id, items, mine)


def add_acceptance(tx: Tx, card_id: str, items: list[AcceptanceItem], mine: set[str]) -> None:
    from app.db import new_id

    for order, item in enumerate(items):
        item_id = item.id if item.id in mine else new_id()  # an id from another card must not be reused
        acceptance_queries.insert_acceptance(tx, item_id, card_id, item.text, order, int(item.done), item.note)


def replace_links(tx: Tx, card_id: str, links: list[CardLink]) -> None:
    mine = {row["id"] for row in queries.link_ids(tx, card_id)}
    queries.delete_links(tx, card_id)
    add_links(tx, card_id, links, mine)


def add_links(tx: Tx, card_id: str, links: list[CardLink], mine: set[str]) -> None:
    from app.db import new_id

    for link in links:
        link_id = link.id if link.id in mine else new_id()
        queries.insert_link(tx, link_id, card_id, link.label, link.url)


def position_at(tx: Tx, board_id: str, status: str, moving_id: str, index: int | None) -> float:
    """The fractional position for a card dropped at `index` in a lane (0 = top, None = bottom)."""
    rows = queries.positions_in_lane(tx, board_id, status, moving_id)
    positions = [row["position"] for row in rows]
    insert_at = len(positions) if index is None else max(0, min(index, len(positions)))
    before = positions[insert_at - 1] if insert_at > 0 else None
    after = positions[insert_at] if insert_at < len(positions) else None
    if after is None:
        return 0.0 if before is None else before + 1
    if before is None:
        return float(after) - 1
    return float(before + after) / 2
