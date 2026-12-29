"""Create cards for an agent. A bad card is skipped; the rest of the batch is still made."""

from app.boards.models import Label
from app.cards import queries
from app.cards.errors import LabelOutOfScope, TooManyCards, UnknownLabel, UnknownModule, UnknownSection
from app.cards.models import AcceptanceItem, CardCreate, CreateCardsResult, CreatedCard, NewAgentCard
from app.cards.service import add_card, get_card
from app.db import Row, Tx
from app.keys.models import ApiKey

MAX_CARDS_PER_CALL = 25


def create_cards_for_agent(
    tx: Tx, key: ApiKey, new_cards: list[NewAgentCard], section_ids: set[str]
) -> CreateCardsResult:
    """Create valid cards in Backlog. A bad card is skipped with a warning; the rest are still made."""
    if len(new_cards) > MAX_CARDS_PER_CALL:
        raise TooManyCards(MAX_CARDS_PER_CALL)
    results: list[CreatedCard] = []
    warnings: list[str] = []
    board_labels = queries.labels_for_board(tx, key.board_id)
    for new in new_cards:
        created = _create_one_card(tx, key, new, section_ids, board_labels)
        results.append(created)
        if created.warning:
            warnings.append(created.warning)
    return CreateCardsResult(cards=results, warnings=warnings)


def _create_one_card(
    tx: Tx, key: ApiKey, new: NewAgentCard, section_ids: set[str], board_labels: list[Row]
) -> CreatedCard:
    if new.plan_section_id not in section_ids:
        warning = str(UnknownSection(new.plan_section_id).message)
        return CreatedCard(key="", title=new.title, created=False, warning=warning)
    try:
        module_id = _module_id_by_name(tx, key.board_id, new.module)
        labels = _labels_for_agent(key, new.labels, board_labels)
    except (UnknownModule, UnknownLabel, LabelOutOfScope) as error:
        return CreatedCard(key="", title=new.title, created=False, warning=error.message)
    idempotency_key = f"{key.board_id}:{new.plan_section_id}:{new.title.strip().lower()}"
    existing = queries.card_by_idempotency(tx, key.board_id, idempotency_key)
    if existing:
        card = get_card(tx, existing["id"])
        return CreatedCard(key=card.key, title=card.title, created=False)
    data = CardCreate(
        title=new.title, description=new.description, module_id=module_id, labels=labels,
        acceptance=[AcceptanceItem(text=text) for text in new.acceptance],
    )  # fmt: skip
    _card_id, card_key = add_card(tx, key.board_id, key.actor_id, data, new.plan_section_id, idempotency_key)
    return CreatedCard(key=card_key, title=new.title, created=True)


def _module_id_by_name(tx: Tx, board_id: str, name: str | None) -> str | None:
    if name is None:
        return None
    row = queries.module_by_name(tx, board_id, name)
    if row is None:
        names = [module["name"] for module in queries.module_names(tx, board_id)]
        raise UnknownModule(name, ", ".join(names) or "none")
    return str(row["id"])


def _labels_for_agent(key: ApiKey, names: list[str] | None, rows: list[Row]) -> list[Label]:
    """Labels for a new agent card.

    Without names the card gets the key's own scope, or it would vanish from the key's view.
    """
    by_name = {row["name"]: row for row in rows}
    if names is None:
        chosen = [] if key.all_labels else [row for row in rows if row["id"] in key.label_ids]
    else:
        unknown = [name for name in names if name.lower() not in by_name]
        if unknown:
            raise UnknownLabel(", ".join(unknown), ", ".join(by_name))
        chosen = [by_name[name.lower()] for name in names]
        out_of_scope = [row["name"] for row in chosen if not key.all_labels and row["id"] not in key.label_ids]
        if out_of_scope:
            raise LabelOutOfScope(", ".join(out_of_scope))
    return [Label(id=row["id"], name=row["name"], color=row["color"]) for row in chosen]
