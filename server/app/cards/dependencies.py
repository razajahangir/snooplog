"""Dependencies between cards on the same board. Loops are refused."""

import json

from app.cards import dependency_queries
from app.cards.errors import CrossBoardDependency, DependencyCycle, SelfDependency
from app.cards.models import Dependency
from app.cards.service import get_card
from app.db import Tx
from app.events import record_event


def list_dependencies(tx: Tx, user_id: str) -> list[Dependency]:
    rows = dependency_queries.dependencies_for_owner(tx, user_id)
    return [Dependency(card_id=row["card_id"], depends_on_card_id=row["depends_on_card_id"]) for row in rows]


def add_dependency(tx: Tx, card_id: str, depends_on_id: str, actor_id: str) -> Dependency:
    """Make a card wait on another. Same board, not itself, and never a loop."""
    card, other = get_card(tx, card_id), get_card(tx, depends_on_id)
    if card.id == other.id:
        raise SelfDependency()
    if card.board_id != other.board_id:
        raise CrossBoardDependency()
    dependency = Dependency(card_id=card_id, depends_on_card_id=depends_on_id)
    if dependency_queries.dependency_exists(tx, card_id, depends_on_id):
        return dependency
    # A loop appears when the card we want to wait on already waits (directly or not) on this card.
    if waits_on(tx, card.board_id, start=depends_on_id, target=card_id):
        raise DependencyCycle(other.key, card.key)
    dependency_queries.insert_dependency(tx, card_id, depends_on_id)
    record_event(tx, card.board_id, actor_id, "card_updated", f"made {card.key} wait on {other.key}", card_id=card_id)
    return dependency


def remove_dependency(tx: Tx, card_id: str, depends_on_id: str, actor_id: str) -> None:
    card, other = get_card(tx, card_id), get_card(tx, depends_on_id)
    if dependency_queries.delete_dependency(tx, card_id, depends_on_id):
        summary = f"removed {other.key} from what {card.key} waits on"
        record_event(tx, card.board_id, actor_id, "card_updated", summary, card_id=card_id)


def is_blocked(tx: Tx, card_id: str) -> bool:
    """True when any card this one waits on is not Done."""
    from app.cards import queries

    return queries.unfinished_dependencies(tx, card_id) is not None


def blocked_ids(tx: Tx, card_ids: list[str]) -> set[str]:
    """The cards among these that wait on a card that is not Done, in one query."""
    from app.cards import queries

    if not card_ids:
        return set()
    return {row["card_id"] for row in queries.blocked_card_ids(tx, json.dumps(card_ids))}


def waits_on(tx: Tx, board_id: str, start: str, target: str) -> bool:
    """True when `start` waits on `target`, directly or through other cards (a walk over the board's dependencies)."""
    rows = dependency_queries.board_dependencies(tx, board_id)
    waits: dict[str, list[str]] = {}
    for row in rows:
        waits.setdefault(row["card_id"], []).append(row["depends_on_card_id"])
    seen: set[str] = set()
    to_visit = [start]
    while to_visit:
        card_id = to_visit.pop()
        if card_id == target:
            return True
        if card_id in seen:
            continue
        seen.add(card_id)
        to_visit.extend(waits.get(card_id, []))
    return False
