"""What agents can do with cards: list, claim, tick, move, create, delete."""

from app.boards.models import Label
from app.cards import mapping, queries
from app.cards.claims import claim_card, release_card
from app.cards.dependencies import is_blocked
from app.cards.errors import (
    AcceptanceNotFound,
    CardNotVisible,
    ClaimLocked,
    LabelOutOfScope,
    TooManyCards,
    UnknownLabel,
    UnknownModule,
    UnknownSection,
    WrongLane,
)
from app.cards.models import (
    AcceptanceItem,
    AgentCard,
    AgentCardDetail,
    Card,
    CardCreate,
    CardEventRow,
    CardEvents,
    CardLink,
    CardPatch,
    ClaimResult,
    CreatedCard,
    DeleteResult,
    DependencyInfo,
    NewAgentCard,
    ReleaseResult,
    Status,
    StatusResult,
)
from app.cards.service import LANE_NAMES, create_card, delete_card, get_card, move_card, update_card
from app.comments.service import recent_comments
from app.db import Tx
from app.errors import AppError
from app.events import record_event
from app.keys.models import ApiKey

MAX_CARDS_PER_CALL = 25


def scope_params(key: ApiKey) -> dict[str, object]:
    return {"all_labels": int(key.all_labels), "key_id": key.id}


def list_cards_for_agent(tx: Tx, key: ApiKey, status: Status | None, limit: int) -> list[AgentCard]:
    """Cards the key may see, optionally in one lane. An empty scope gives an empty list, not an error."""
    rows = queries.cards_in_key_scope(
        tx, key.board_id, status, max(1, min(limit, 100)), int(key.all_labels), key.id
    )
    return [
        AgentCard(**card.model_dump(), blocked_by_dependencies=is_blocked(tx, card.id))
        for card in mapping.cards_from_rows(tx, rows)
    ]


def get_card_for_agent(tx: Tx, key: ApiKey, card_key: str) -> AgentCardDetail:
    """The brief, acceptance, links, dependencies with their status, and the last two comments."""
    card = find_card_for_agent(tx, key, card_key)
    rows = queries.dependency_targets(tx, card.id)
    dependencies = [
        DependencyInfo(
            id=row["id"], key=row["key"], title=row["title"],
            status=row["status"], done=row["status"] == "done",
        )
        for row in rows
    ]
    return AgentCardDetail(
        **card.model_dump(),
        blocked_by_dependencies=any(not item.done for item in dependencies),
        dependencies=dependencies,
        recent_comments=recent_comments(tx, card.id, 2),
    )


def find_card_for_agent(tx: Tx, key: ApiKey, card_key: str) -> Card:
    """Find a card by its key (SL-3) on the key's board, inside the key's label scope."""
    row = queries.card_in_key_scope(tx, key.board_id, card_key.upper(), int(key.all_labels), key.id)
    if row is None:
        raise CardNotVisible(card_key)
    return mapping.cards_from_rows(tx, [row])[0]


def claim_card_for_agent(tx: Tx, key: ApiKey, card_key: str) -> ClaimResult:
    """Claim a card for this key. Only In progress cards; refuses when taken or waiting on other cards."""
    card = find_card_for_agent(tx, key, card_key)
    if card.lane_id != "in_progress":
        return ClaimResult(
            claimed=False,
            message=f"{card.key} is in {LANE_NAMES[card.lane_id]}, not In progress.",
            card=card,
        )
    if card.claimed_by not in (None, key.actor_id):
        return ClaimResult(claimed=False, message=f"{card.key} is already claimed by someone else.", card=card)
    if is_blocked(tx, card.id):
        return ClaimResult(claimed=False, message=f"{card.key} waits on cards that are not Done yet.", card=card)
    if not claim_card(tx, card.id, key.actor_id):
        return ClaimResult(claimed=False, message=f"{card.key} was claimed by someone else just now.", card=card)
    return ClaimResult(claimed=True, message=f"You now hold {card.key}.", card=get_card(tx, card.id))


def tick_acceptance_for_agent(tx: Tx, key: ApiKey, card_key: str, item_id: str, done: bool) -> Card:
    """Tick or untick one acceptance row. Allowed in In progress (the claimer) and in Review."""
    card = find_card_for_agent(tx, key, card_key)
    if card.lane_id not in ("in_progress", "review"):
        raise WrongLane(f"Tick acceptance on {card.key} from In progress or Review, not {LANE_NAMES[card.lane_id]}.")
    if card.lane_id == "in_progress" and card.claimed_by not in (None, key.actor_id):
        raise ClaimLocked(card.key, f"{card.key} is claimed by someone else.")
    if queries.acceptance_on_card(tx, item_id, card.id) is None:
        raise AcceptanceNotFound()
    queries.set_acceptance_done(tx, item_id, int(done))
    record_event(
        tx, card.board_id, key.actor_id, "card_updated",
        f"{'ticked' if done else 'unticked'} acceptance on {card.key}", card_id=card.id,
    )  # fmt: skip
    return get_card(tx, card.id)


def card_events_for_agent(tx: Tx, key: ApiKey, card_key: str, count: int) -> CardEvents:
    """Trail rows for one card, oldest first, plus the full card. `count` is capped at 50."""
    card = find_card_for_agent(tx, key, card_key)
    limit = max(1, min(count, 50))
    rows = queries.events_for_card(tx, card.id, limit)
    events = [
        CardEventRow(
            id=row["id"], at=row["at"], type=row["type"], heading=row["summary"], detail=row["reason"] or "",
            actor_id=row["actor_id"], actor_name=row["actor_name"],
        )
        for row in reversed(rows)
    ]
    return CardEvents(card=get_card(tx, card.id), events=events)


def release_card_for_agent(tx: Tx, key: ApiKey, card_key: str) -> ReleaseResult:
    """The claiming agent lets go. Anyone else is refused."""
    card = find_card_for_agent(tx, key, card_key)
    if card.claimed_by != key.actor_id:
        return ReleaseResult(released=False, message=f"You do not hold {card.key}.", card=card)
    released = release_card(tx, card.id, key.actor_id)
    return ReleaseResult(released=True, message=f"Released {card.key}.", card=released)


def set_status_for_agent(tx: Tx, key: ApiKey, card_key: str, status: Status, reason: str | None) -> StatusResult:
    """Move a card. Agents go In progress → Review. They cannot mark Done or leave Review.

    Leaving Blocked is only allowed for the agent that claimed the card (see `move_card`).
    """
    card = find_card_for_agent(tx, key, card_key)
    refused = _agent_status_refusal(card, status)
    if refused:
        record_event(tx, card.board_id, key.actor_id, "locked_move", refused, card_id=card.id, reason=reason)
        return StatusResult(moved=False, message=refused, card=card)
    try:
        moved = move_card(tx, card.id, status, key.actor_id, reason=reason)
    except AppError as error:
        if error.code not in ("blocked_locked", "claim_locked"):
            raise
        # Soft refuse so the locked_move trail event is kept (raising would roll the tx back).
        record_event(tx, card.board_id, key.actor_id, "locked_move", error.message, card_id=card.id, reason=reason)
        return StatusResult(moved=False, message=error.message, card=card)
    return StatusResult(moved=True, message=f"Moved {card.key} to {LANE_NAMES[status]}.", card=moved)


def update_card_for_agent(
    tx: Tx, key: ApiKey, card_key: str, description: str | None, branch: str | None, links: list[CardLink] | None
) -> Card:  # fmt: skip
    """Let an agent change the description, branch and links of a card it can see."""
    card = find_card_for_agent(tx, key, card_key)
    sent = {
        name: value
        for name, value in (("description", description), ("branch", branch), ("links", links))
        if value is not None
    }
    return update_card(tx, card.id, key.actor_id, CardPatch(**sent))


def delete_card_for_agent(tx: Tx, key: ApiKey, card_key: str) -> DeleteResult:
    card = find_card_for_agent(tx, key, card_key)
    delete_card(tx, card.id, key.actor_id)
    return DeleteResult(deleted=True, key=card.key)


def create_cards_for_agent(
    tx: Tx, key: ApiKey, new_cards: list[NewAgentCard], section_ids: set[str]
) -> list[CreatedCard]:  # fmt: skip
    """Create cards in Backlog from plan sections (`section_ids` are the latest plan's). Safe to repeat:
    the same section + title is not created twice."""
    if len(new_cards) > MAX_CARDS_PER_CALL:
        raise TooManyCards(MAX_CARDS_PER_CALL)
    for new in new_cards:  # check everything first so a bad card creates nothing
        if new.plan_section_id not in section_ids:
            raise UnknownSection(new.plan_section_id)
    results: list[CreatedCard] = []
    for new in new_cards:
        # The title is part of the key because one plan section often needs several cards.
        idempotency_key = f"{key.board_id}:{new.plan_section_id}:{new.title.strip().lower()}"
        existing = queries.card_by_idempotency(tx, key.board_id, idempotency_key)
        if existing:
            results.append(CreatedCard(card=get_card(tx, existing["id"]), created=False))
            continue
        data = CardCreate(
            title=new.title, description=new.description, module_id=_module_id_by_name(tx, key.board_id, new.module),
            labels=_labels_for_agent(tx, key, new.labels),
            acceptance=[AcceptanceItem(text=text) for text in new.acceptance],
        )  # fmt: skip
        card = create_card(tx, key.board_id, key.actor_id, data, new.plan_section_id, idempotency_key)
        results.append(CreatedCard(card=card, created=True))
    return results


def _agent_status_refusal(card: Card, status: Status) -> str | None:
    """None when this agent move is allowed. Otherwise the refusal message."""
    if card.lane_id == "review":
        return f"Refused: {card.key} is in Review. Status stays there until a human moves it."
    if status in ("done", "backlog", "todo", "blocked"):
        return f"Refused: agents cannot move {card.key} to {LANE_NAMES[status]}."
    if status == "review" and card.lane_id == "in_progress":
        return None
    if status == "in_progress" and card.lane_id in ("backlog", "todo", "blocked", "in_progress"):
        return None
    return f"Refused: agents cannot move {card.key} from {LANE_NAMES[card.lane_id]} to {LANE_NAMES[status]}."


def _module_id_by_name(tx: Tx, board_id: str, name: str | None) -> str | None:
    if name is None:
        return None
    row = queries.module_by_name(tx, board_id, name)
    if row is None:
        names = [module["name"] for module in queries.module_names(tx, board_id)]
        raise UnknownModule(name, ", ".join(names) or "none")
    return str(row["id"])


def _labels_for_agent(tx: Tx, key: ApiKey, names: list[str] | None) -> list[Label]:
    """Labels for a new agent card.

    Without names the card gets the key's own scope, or it would vanish from the key's view.
    """
    rows = queries.labels_for_board(tx, key.board_id)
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
