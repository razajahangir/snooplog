"""What agents can do with cards: list, claim, tick, move, create, delete."""

from app.cards import acceptance_queries, mapping, queries
from app.cards.claims import claim_card, release_card
from app.cards.dependencies import blocked_ids, is_blocked
from app.cards.errors import (
    AcceptanceNotFound,
    CardNotVisible,
    CheckRequired,
    ClaimLocked,
    MarkClearForbidden,
    MarkedCard,
    MarkReasonRequired,
    ReviewRequired,
    WrongLane,
)
from app.cards.models import (
    AgentCardDetail,
    AgentCardListItem,
    Card,
    CardEventRow,
    CardEvents,
    CardLink,
    CardPatch,
    ClaimResult,
    DeleteResult,
    DependencyInfo,
    ReleaseResult,
    Status,
    StatusResult,
    TickResult,
    UpdateResult,
)
from app.cards.service import LANE_NAMES, delete_card, get_card, move_card, update_card
from app.comments.service import recent_comments
from app.db import Row, Tx
from app.errors import AppError
from app.events import record_event
from app.keys.models import ApiKey
from app.limits import CHECK_NOTE_MAX, require_max_chars
from app.safe_input import require_safe_text


def scope_params(key: ApiKey) -> dict[str, object]:
    return {"all_labels": int(key.all_labels), "key_id": key.id}


def list_cards_for_agent(
    tx: Tx, key: ApiKey, status: Status | None, limit: int, include_marked: bool = False
) -> list[AgentCardListItem]:
    """Short card rows the key may see. Later and Owner's task cards are skipped unless asked for."""
    rows = queries.cards_in_key_scope(
        tx, key.board_id, status, max(1, min(limit, 100)), int(key.all_labels), key.id,
        include_marked=int(include_marked),
    )
    waiting = blocked_ids(tx, [row["id"] for row in rows])
    items: list[AgentCardListItem] = []
    for card in mapping.cards_from_rows(tx, rows):
        items.append(
            AgentCardListItem(
                key=card.key,
                title=card.title,
                status=card.lane_id,
                checks=f"{sum(item.done for item in card.acceptance)} of {len(card.acceptance)}",
                blocked_by_dependencies=card.id in waiting,
                later=card.later,
                owner_task=card.owner_task,
            )
        )
    return items


def get_card_for_agent(tx: Tx, key: ApiKey, card_key: str) -> AgentCardDetail:
    """The brief, acceptance, links, dependencies with their status, and the last two comments."""
    card = find_card_for_agent(tx, key, card_key)
    rows = queries.dependency_targets(tx, card.id, int(key.all_labels), key.id)
    # Blocking uses every dependency. Titles are listed only when the key may see that card.
    dependencies = [
        DependencyInfo(
            id=row["id"], key=row["key"], title=row["title"],
            status=row["status"], done=row["status"] == "done",
        )
        for row in rows
        if row["in_scope"]
    ]
    return AgentCardDetail(
        **card.model_dump(),
        blocked_by_dependencies=any(row["status"] != "done" for row in rows),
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
    refused = _claim_refusal(tx, card, key)
    if refused:
        return ClaimResult(claimed=False, message=refused, key=card.key, status=card.lane_id)
    if not claim_card(tx, card.id, key.actor_id):
        return ClaimResult(
            claimed=False, message=f"{card.key} was claimed by someone else just now.",
            key=card.key, status=card.lane_id,
        )
    held = get_card(tx, card.id)
    return ClaimResult(claimed=True, message=f"You now hold {card.key}.", key=held.key, status=held.lane_id)


def tick_acceptance_for_agent(
    tx: Tx, key: ApiKey, card_key: str, item_id: str | None, check: int | None, done: bool, note: str | None
) -> TickResult:
    """Tick or untick one acceptance row. Allowed in In progress (the claimer) and in Review."""
    card = find_card_for_agent(tx, key, card_key)
    _assert_may_tick(tx, card, key)
    item = _acceptance_row(tx, card.id, item_id, check)
    clean_note = _clean_note(note)
    acceptance_queries.set_acceptance_done(tx, item["id"], int(done), clean_note)
    record_event(
        tx, card.board_id, key.actor_id, "card_updated",
        f"{'ticked' if done else 'unticked'} acceptance on {card.key}", card_id=card.id,
    )  # fmt: skip
    stored_note = clean_note if clean_note is not None else item["note"]
    return TickResult(
        key=card.key, check=int(item["ord"]) + 1, done=done,
        checks=acceptance_queries.acceptance_progress(tx, card.id), note=stored_note,
    )


def card_events_for_agent(tx: Tx, key: ApiKey, card_key: str, count: int) -> CardEvents:
    """Trail rows for one card, oldest first. `count` is capped at 50."""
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
    return CardEvents(key=card.key, events=events)


def release_card_for_agent(tx: Tx, key: ApiKey, card_key: str) -> ReleaseResult:
    """The claiming agent lets go. Anyone else is refused."""
    card = find_card_for_agent(tx, key, card_key)
    if card.claimed_by != key.actor_id:
        return ReleaseResult(released=False, message=f"You do not hold {card.key}.", key=card.key)
    release_card(tx, card.id, key.actor_id)
    return ReleaseResult(released=True, message=f"Released {card.key}.", key=card.key)


def set_status_for_agent(
    tx: Tx, key: ApiKey, card_key: str, status: Status, reason: str | None,
    review_note: str | None = None, review_url: str | None = None,
) -> StatusResult:
    """Move a card. Starting claims it. Review needs a one-line note and a link."""
    card = find_card_for_agent(tx, key, card_key)
    refused = _agent_status_refusal(card, status)
    if refused:
        record_event(tx, card.board_id, key.actor_id, "locked_move", refused, card_id=card.id, reason=reason)
        return StatusResult(moved=False, message=refused, key=card.key, status=card.lane_id, claimed=False)
    if status == "review":
        _store_review(tx, card, key.actor_id, review_note, review_url)
    try:
        moved = move_card(tx, card.id, status, key.actor_id, reason=reason)
    except AppError as error:
        if error.code not in ("blocked_locked", "claim_locked"):
            raise
        record_event(tx, card.board_id, key.actor_id, "locked_move", error.message, card_id=card.id, reason=reason)
        return StatusResult(moved=False, message=error.message, key=card.key, status=card.lane_id, claimed=False)
    claimed = moved.claimed_by == key.actor_id
    if status == "in_progress":
        claimed = _claim_after_start(tx, key, moved)
        moved = get_card(tx, moved.id)
    return StatusResult(
        moved=True, message=f"Moved {card.key} to {LANE_NAMES[status]}.",
        key=moved.key, status=moved.lane_id, claimed=moved.claimed_by == key.actor_id or claimed,
    )


def update_card_for_agent(
    tx: Tx, key: ApiKey, card_key: str, description: str | None, branch: str | None, links: list[CardLink] | None,
    later: bool | None = None, owner_task: bool | None = None, reason: str | None = None,
    review_note: str | None = None, review_url: str | None = None,
) -> UpdateResult:  # fmt: skip
    """Let an agent change description, branch, links, marks, or the review line."""
    card = find_card_for_agent(tx, key, card_key)
    if later is False or owner_task is False:
        raise MarkClearForbidden()
    if later or owner_task:
        if card.claimed_by != key.actor_id:
            raise ClaimLocked(card.key, f"Mark {card.key} only while you hold it.")
        if not reason:
            raise MarkReasonRequired()
    sent = {
        name: value
        for name, value in (
            ("description", description), ("branch", branch), ("links", links),
            ("later", later), ("owner_task", owner_task),
            ("review_note", review_note), ("review_url", review_url),
        )
        if value is not None
    }
    if reason:
        require_safe_text(reason, "Mark reason")
    update_card(tx, card.id, key.actor_id, CardPatch(**sent))
    if later or owner_task:
        mark = "Later" if later else "Owner's task"
        record_event(tx, card.board_id, key.actor_id, "card_updated", f"marked {card.key} as {mark}",
                     card_id=card.id, reason=reason)
    return UpdateResult(key=card.key, changed=list(sent))


def delete_card_for_agent(tx: Tx, key: ApiKey, card_key: str) -> DeleteResult:
    card = find_card_for_agent(tx, key, card_key)
    delete_card(tx, card.id, key.actor_id)
    return DeleteResult(deleted=True, key=card.key)


def _agent_status_refusal(card: Card, status: Status) -> str | None:
    """None when this agent move is allowed. Otherwise the refusal message."""
    if card.later:
        return f"Refused: {card.key} is marked Later."
    if card.owner_task:
        return f"Refused: {card.key} is marked Owner's task."
    if card.lane_id == "review":
        return f"Refused: {card.key} is in Review. Status stays there until a human moves it."
    if status in ("done", "backlog", "todo", "blocked"):
        return f"Refused: agents cannot move {card.key} to {LANE_NAMES[status]}."
    if status == "review" and card.lane_id == "in_progress":
        return None
    if status == "in_progress" and card.lane_id in ("backlog", "todo", "blocked", "in_progress"):
        return None
    return f"Refused: agents cannot move {card.key} from {LANE_NAMES[card.lane_id]} to {LANE_NAMES[status]}."


def _claim_refusal(tx: Tx, card: Card, key: ApiKey) -> str | None:
    if card.later:
        return f"{card.key} is marked Later."
    if card.owner_task:
        return f"{card.key} is marked Owner's task."
    if card.lane_id != "in_progress":
        return f"{card.key} is in {LANE_NAMES[card.lane_id]}, not In progress."
    if card.claimed_by not in (None, key.actor_id):
        return f"{card.key} is already claimed by someone else."
    if is_blocked(tx, card.id):
        return f"{card.key} waits on cards that are not Done yet."
    return None


def _assert_may_tick(tx: Tx, card: Card, key: ApiKey) -> None:
    if card.lane_id not in ("in_progress", "review"):
        raise WrongLane(f"Tick acceptance on {card.key} from In progress or Review, not {LANE_NAMES[card.lane_id]}.")
    if card.lane_id == "in_progress" and card.claimed_by not in (None, key.actor_id):
        raise ClaimLocked(card.key, f"{card.key} is claimed by someone else.")
    if card.later or card.owner_task:
        raise MarkedCard(card.key, "Later" if card.later else "Owner's task")


def _acceptance_row(tx: Tx, card_id: str, item_id: str | None, check: int | None) -> Row:
    if item_id:
        row = acceptance_queries.acceptance_on_card(tx, item_id, card_id)
    elif check is not None:
        row = acceptance_queries.acceptance_by_number(tx, card_id, check)
    else:
        raise CheckRequired()
    if row is None:
        raise AcceptanceNotFound()
    return row


def _clean_note(note: str | None) -> str | None:
    if note is None:
        return None
    text = note.strip()
    if not text:
        return None
    require_max_chars(text, CHECK_NOTE_MAX, "Check note")
    require_safe_text(text, "Check note")
    return text


def _store_review(tx: Tx, card: Card, actor_id: str, review_note: str | None, review_url: str | None) -> None:
    note = (review_note or card.review_note or "").strip()
    url = (review_url or card.review_url or "").strip()
    if not note or not url:
        raise ReviewRequired()
    update_card(tx, card.id, actor_id, CardPatch(review_note=note, review_url=url))


def _claim_after_start(tx: Tx, key: ApiKey, card: Card) -> bool:
    if card.claimed_by == key.actor_id:
        return True
    if card.claimed_by not in (None, key.actor_id):
        return False
    return claim_card(tx, card.id, key.actor_id)
