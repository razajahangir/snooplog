"""Cards: create, edit, move, and delete. REST and MCP both call these functions."""

from app.boards.models import Label
from app.cards import mapping, queries
from app.cards.errors import (
    BadCardLabel,
    BadLink,
    BadModule,
    BlockedLocked,
    BoardMissing,
    CardNotFound,
    ClaimLocked,
    InvalidCardField,
    LockedDelete,
    TooManyCardsOnBoard,
)
from app.cards.models import AcceptanceItem, Card, CardCreate, CardLink, CardPatch, Status
from app.db import Tx, new_id, now
from app.events import record_event
from app.git_branch import check_branch_name
from app.limits import ACCEPTANCE_TEXT_MAX, CARD_DESCRIPTION_MAX, CHECK_NOTE_MAX, MAX_CARDS_PER_BOARD, require_max_chars
from app.safe_input import require_safe_payload, require_safe_text

LANE_NAMES = {
    "backlog": "Backlog", "todo": "To do", "in_progress": "In progress",
    "blocked": "Blocked", "review": "Review", "done": "Done",
}  # fmt: skip
DELETABLE_LANES = ("backlog", "todo")
_CARD_PATCH_COLUMNS = frozenset({
    "title", "description", "module_id", "branch", "later", "owner_task", "review_note", "review_url",
})


def get_card(tx: Tx, card_id: str) -> Card:
    row = queries.card_by_id(tx, card_id)
    if row is None:
        raise CardNotFound()
    return mapping.cards_from_rows(tx, [row])[0]


def require_owned_card(tx: Tx, card_id: str, user_id: str) -> Card:
    """The card, if it is on one of this user's boards."""
    card = get_card(tx, card_id)
    if queries.board_owned_by(tx, card.board_id, user_id) is None:
        raise CardNotFound()
    return card


def list_cards(tx: Tx, board_id: str) -> list[Card]:
    return mapping.cards_from_rows(tx, queries.cards_for_board(tx, board_id))


def create_card(
    tx: Tx, board_id: str, actor_id: str, data: CardCreate, plan_section_id: str | None = None,
    idempotency_key: str | None = None,
) -> Card:  # fmt: skip
    """Create a card and return it as stored."""
    card_id, _key = add_card(tx, board_id, actor_id, data, plan_section_id, idempotency_key)
    return get_card(tx, card_id)


def add_card(
    tx: Tx, board_id: str, actor_id: str, data: CardCreate, plan_section_id: str | None = None,
    idempotency_key: str | None = None,
) -> tuple[str, str]:  # fmt: skip
    """Store a new card and return its id and key. The key is `prefix-n` from the board's counter, which only
    goes up."""
    _validate_create(data)
    board = queries.board_counter(tx, board_id)
    if board is None:
        raise BoardMissing()
    if board["card_count"] >= MAX_CARDS_PER_BOARD:
        raise TooManyCardsOnBoard(MAX_CARDS_PER_BOARD)
    if data.branch:
        check_branch_name(data.branch)
    _check_links(data.links)
    _check_module(tx, board_id, data.module_id)
    _check_labels(tx, board_id, data.labels)
    queries.bump_card_number(tx, board_id)
    card_id = new_id()
    key = f"{board['key_prefix']}-{board['next_card_number']}"
    position = (
        data.position if data.position is not None
        else mapping.position_at(tx, board_id, data.lane_id, card_id, None)
    )
    queries.insert_card(
        tx, card_id, board_id, key, data.lane_id, data.title, data.description, data.module_id, data.branch,
        plan_section_id, idempotency_key, position, now(),
    )
    mapping.replace_labels(tx, card_id, data.labels)
    mapping.add_acceptance(tx, card_id, data.acceptance, mine=set())
    mapping.add_links(tx, card_id, data.links, mine=set())
    record_event(tx, board_id, actor_id, "card_created", f"created {key} {data.title}", card_id=card_id)
    return card_id, key


def actor_kind(tx: Tx, actor_id: str) -> str:
    row = queries.actor_kind(tx, actor_id)
    return row["kind"] if row else "human"


def assert_claim_allows_write(tx: Tx, card: Card, actor_id: str) -> None:
    """Humans may always write. Another agent cannot change a card it does not hold."""
    if not card.claimed_by:
        return
    if actor_kind(tx, actor_id) == "human":
        return
    if card.claimed_by != actor_id:
        raise ClaimLocked(card.key)


def update_card(tx: Tx, card_id: str, actor_id: str, patch: CardPatch) -> Card:
    """Change only the fields that were sent. Branch names are format-checked and stored for monitoring only."""
    card = get_card(tx, card_id)
    assert_claim_allows_write(tx, card, actor_id)
    sent = patch.model_dump(exclude_unset=True)
    if not sent:
        return card
    _validate_patch(tx, card, patch, sent)
    _apply_child_replacements(tx, card_id, patch)
    if "branch" in sent and sent["branch"]:
        check_branch_name(sent["branch"])
    _write_scalar_fields(tx, card_id, sent)
    _record_update_event(tx, card, actor_id, sent)
    updated = get_card(tx, card_id)
    if (updated.later or updated.owner_task) and updated.claimed_by:
        queries.clear_claim(tx, card_id)
        record_event(tx, card.board_id, actor_id, "unclaimed", f"released {card.key}", card_id=card_id)
        return get_card(tx, card_id)
    return updated


def move_card(
    tx: Tx, card_id: str, status: Status, actor_id: str, index: int | None = None, reason: str | None = None
) -> Card:  # fmt: skip
    """Move a card to a lane at `index` (None = bottom). It takes the midpoint of its new neighbours.

    Leaving Blocked is restricted: humans may always unblock; an agent may only unblock a card
    it currently claims. Other agents are rejected (no set_status / resolve bypass).
    """
    card = get_card(tx, card_id)
    if reason:
        require_safe_text(reason, "Move reason")
    assert_claim_allows_write(tx, card, actor_id)
    _assert_may_leave_blocked(tx, card, actor_id, status)
    position = mapping.position_at(tx, card.board_id, status, card_id, index)
    queries.set_status_and_position(tx, card_id, status, position)
    record_event(
        tx, card.board_id, actor_id, "card_moved",
        f"moved {card.key} to {LANE_NAMES[status]}", card_id=card_id, reason=reason,
    )
    # Claims only stick while work is underway. Review, Done, To do, and Backlog drop them.
    if status not in ("in_progress", "blocked") and card.claimed_by:
        queries.clear_claim(tx, card_id)
        record_event(tx, card.board_id, actor_id, "unclaimed", f"released {card.key}", card_id=card_id)
    return get_card(tx, card_id)


def delete_card(tx: Tx, card_id: str, actor_id: str) -> Card:
    """Remove a Backlog or To do card. Children cascade; the trail keeps the event."""
    card = get_card(tx, card_id)
    _require_deletable(card)
    queries.delete_card_row(tx, card_id)
    record_event(tx, card.board_id, actor_id, "card_deleted", f"deleted {card.key}", card_id=card_id)
    return card


def _validate_create(data: CardCreate) -> None:
    require_max_chars(data.description, CARD_DESCRIPTION_MAX, "Card description")
    require_safe_text(data.title, "Card title")
    require_safe_text(data.description, "Card description")
    require_safe_payload(
        [item.model_dump() for item in data.acceptance] + [link.model_dump() for link in data.links],
        label="Card fields",
    )
    _check_acceptance_lengths(data.acceptance)


def _validate_patch(tx: Tx, card: Card, patch: CardPatch, sent: dict[str, object]) -> None:
    if "description" in sent and sent["description"] is not None:
        require_max_chars(str(sent["description"]), CARD_DESCRIPTION_MAX, "Card description")
        require_safe_text(str(sent["description"]), "Card description")
    if "title" in sent and sent["title"] is not None:
        require_safe_text(str(sent["title"]), "Card title")
    if patch.acceptance is not None:
        require_safe_payload([item.model_dump() for item in patch.acceptance], label="Acceptance")
        _check_acceptance_lengths(patch.acceptance)
    if patch.links is not None:
        require_safe_payload([link.model_dump() for link in patch.links], label="Links")
        _check_links(patch.links)
    if "module_id" in sent:
        _check_module(tx, card.board_id, patch.module_id)
    if patch.labels is not None:
        _check_labels(tx, card.board_id, patch.labels)
    if "review_note" in sent and sent["review_note"]:
        require_max_chars(str(sent["review_note"]), 200, "Review note")
        require_safe_text(str(sent["review_note"]), "Review note")
    if "review_url" in sent and sent["review_url"]:
        _check_review_url(str(sent["review_url"]))


def _apply_child_replacements(tx: Tx, card_id: str, patch: CardPatch) -> None:
    if patch.labels is not None:
        mapping.replace_labels(tx, card_id, patch.labels)
    if patch.acceptance is not None:
        mapping.replace_acceptance(tx, card_id, patch.acceptance)
    if patch.links is not None:
        mapping.replace_links(tx, card_id, patch.links)


def _write_scalar_fields(tx: Tx, card_id: str, sent: dict[str, object]) -> None:
    for field in ("title", "description", "module_id", "branch", "review_note", "review_url"):
        if field in sent:
            if field not in _CARD_PATCH_COLUMNS:
                raise InvalidCardField(field)
            queries.update_card_column(tx, card_id, field, sent[field])
    for field in ("later", "owner_task"):
        if field in sent:
            queries.update_card_column(tx, card_id, field, int(bool(sent[field])))


def _record_update_event(tx: Tx, card: Card, actor_id: str, sent: dict[str, object]) -> None:
    if "branch" in sent and sent["branch"] and sent["branch"] != card.branch:
        record_event(tx, card.board_id, actor_id, "branch_pushed", f"pushed {sent['branch']}", card_id=card.id)
        return
    changed = ", ".join(sent)
    record_event(tx, card.board_id, actor_id, "card_updated", f"updated {card.key} ({changed})", card_id=card.id)


def _assert_may_leave_blocked(tx: Tx, card: Card, actor_id: str, new_status: Status) -> None:
    """Reject agent unblocks unless this actor claimed the card. Humans are unrestricted."""
    if card.lane_id != "blocked" or new_status == "blocked":
        return
    row = queries.actor_kind(tx, actor_id)
    if row is not None and row["kind"] == "human":
        return
    if card.claimed_by == actor_id:
        return
    raise BlockedLocked(card.key)


def _require_deletable(card: Card) -> None:
    if card.lane_id not in DELETABLE_LANES:
        raise LockedDelete(card.key, LANE_NAMES[card.lane_id])


def _check_acceptance_lengths(items: list[AcceptanceItem]) -> None:
    for item in items:
        require_max_chars(item.text, ACCEPTANCE_TEXT_MAX, "Acceptance text")
        if item.note:
            require_max_chars(item.note, CHECK_NOTE_MAX, "Check note")


def _check_links(links: list[CardLink]) -> None:
    for link in links:
        if not link.url.startswith(("http://", "https://")):
            raise BadLink(link.url)


def _check_review_url(url: str) -> None:
    if not url.startswith(("http://", "https://")):
        raise BadLink(url)


def _check_module(tx: Tx, board_id: str, module_id: str | None) -> None:
    if module_id and queries.module_on_board(tx, module_id, board_id) is None:
        raise BadModule()


def _check_labels(tx: Tx, board_id: str, labels: list[Label]) -> None:
    if not labels:
        return
    on_board = {row["id"] for row in queries.labels_for_board(tx, board_id)}
    for label in labels:
        if label.id not in on_board:
            raise BadCardLabel(label.name)
