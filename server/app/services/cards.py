"""Cards: create, edit, move, claim, dependencies, and the agent-facing operations on them.

REST and MCP both call these functions. Each one runs inside the caller's transaction and writes its own
trail event, so a change and its event are saved together or not at all.
"""

import json

from app.db import Row, Tx, new_id, now
from app.events import record_event
from app.git_branch import check_branch_name
from app.limits import CARD_DESCRIPTION_MAX, require_max_chars
from app.safe_input import require_safe_payload, require_safe_text
from app.models import (
    AcceptanceItem,
    AgentCard,
    AgentCardDetail,
    ApiKey,
    AppError,
    Card,
    CardCreate,
    CardEventRow,
    CardEvents,
    CardLink,
    CardPatch,
    ClaimResult,
    Comment,
    CreatedCard,
    DeleteResult,
    Dependency,
    DependencyInfo,
    Label,
    NewAgentCard,
    ReleaseResult,
    Status,
    StatusResult,
)  # fmt: skip

LANE_NAMES = {
    "backlog": "Backlog", "todo": "To do", "in_progress": "In progress",
    "blocked": "Blocked", "review": "Review", "done": "Done",
}  # fmt: skip
MAX_CARDS_PER_CALL = 25
DELETABLE_LANES = ("backlog", "todo")
_CARD_PATCH_COLUMNS = frozenset({"title", "description", "module_id", "branch"})

# A key sees a card when it has all labels, or shares at least one label with the card.
IN_KEY_SCOPE = """(:all_labels = 1 OR EXISTS (
    SELECT 1 FROM card_labels cl JOIN api_key_labels kl ON kl.label_id = cl.label_id
    WHERE cl.card_id = c.id AND kl.api_key_id = :key_id))"""


# ---- Reading ----------------------------------------------------------------------------------


def get_card(tx: Tx, card_id: str) -> Card:
    row = tx.one("SELECT * FROM cards WHERE id = :id", id=card_id)
    if row is None:
        raise AppError("not_found", "Card not found.", 404)
    return _to_cards(tx, [row])[0]


def require_owned_card(tx: Tx, card_id: str, user_id: str) -> Card:
    """The card, if it is on one of this user's boards."""
    card = get_card(tx, card_id)
    if tx.one("SELECT 1 AS x FROM boards WHERE id = :b AND owner_id = :u", b=card.board_id, u=user_id) is None:
        raise AppError("not_found", "Card not found.", 404)
    return card


def list_cards(tx: Tx, board_id: str) -> list[Card]:
    rows = tx.all("SELECT * FROM cards WHERE board_id = :b ORDER BY status, position", b=board_id)
    return _to_cards(tx, rows)


# ---- Writing (used by the web app and by agents) ----------------------------------------------------


def create_card(
    tx: Tx, board_id: str, actor_id: str, data: CardCreate, plan_section_id: str | None = None,
    idempotency_key: str | None = None,
) -> Card:  # fmt: skip
    """Create a card. Its key is `prefix-n` from the board's counter, which only goes up."""
    require_max_chars(data.description, CARD_DESCRIPTION_MAX, "Card description")
    require_safe_text(data.title, "Card title")
    require_safe_text(data.description, "Card description")
    require_safe_payload(
        [item.model_dump() for item in data.acceptance] + [link.model_dump() for link in data.links],
        label="Card fields",
    )
    board = tx.one("SELECT key_prefix, next_card_number FROM boards WHERE id = :b", b=board_id)
    if board is None:
        raise AppError("not_found", "Board not found.", 404)
    if data.branch:
        check_branch_name(data.branch)
    _check_links(data.links)
    _check_module(tx, board_id, data.module_id)
    _check_labels(tx, board_id, data.labels)
    tx.run("UPDATE boards SET next_card_number = next_card_number + 1 WHERE id = :b", b=board_id)
    card_id = new_id()
    key = f"{board['key_prefix']}-{board['next_card_number']}"
    position = data.position
    if position is None:
        position = _position_at(tx, board_id, data.lane_id, card_id, None)
    tx.run(
        """INSERT INTO cards (id, board_id, key, status, title, description, module_id, branch,
                              plan_section_id, idempotency_key, position, created_at)
           VALUES (:id, :board, :key, :status, :title, :description, :module, :branch,
                   :section, :idem, :position, :at)""",
        id=card_id, board=board_id, key=key, status=data.lane_id, title=data.title, description=data.description,
        module=data.module_id, branch=data.branch, section=plan_section_id, idem=idempotency_key,
        position=position, at=now(),
    )  # fmt: skip
    _replace_labels(tx, card_id, data.labels)
    _replace_acceptance(tx, card_id, data.acceptance)
    _replace_links(tx, card_id, data.links)
    record_event(tx, board_id, actor_id, "card_created", f"created {key} {data.title}", card_id=card_id)
    return get_card(tx, card_id)


def actor_kind(tx: Tx, actor_id: str) -> str:
    row = tx.one("SELECT kind FROM actors WHERE id = :id", id=actor_id)
    return row["kind"] if row else "human"


def assert_claim_allows_write(tx: Tx, card: Card, actor_id: str) -> None:
    """Humans cannot change a claimed card. Another agent cannot either. The claimer can."""
    if not card.claimed_by:
        return
    if actor_kind(tx, actor_id) == "human" or card.claimed_by != actor_id:
        raise AppError(
            "claim_locked",
            f"{card.key} is claimed. Release the claim before changing it.",
            403,
        )


def update_card(tx: Tx, card_id: str, actor_id: str, patch: CardPatch) -> Card:
    """Change only the fields that were sent. Branch names are format-checked and stored for monitoring only."""
    card = get_card(tx, card_id)
    assert_claim_allows_write(tx, card, actor_id)
    sent = patch.model_dump(exclude_unset=True)
    if not sent:
        return card
    if "description" in sent and sent["description"] is not None:
        require_max_chars(sent["description"], CARD_DESCRIPTION_MAX, "Card description")
        require_safe_text(sent["description"], "Card description")
    if "title" in sent and sent["title"] is not None:
        require_safe_text(sent["title"], "Card title")
    if patch.acceptance is not None:
        require_safe_payload([item.model_dump() for item in patch.acceptance], label="Acceptance")
    if patch.links is not None:
        require_safe_payload([link.model_dump() for link in patch.links], label="Links")
        _check_links(patch.links)
    if "module_id" in sent:
        _check_module(tx, card.board_id, patch.module_id)
    if patch.labels is not None:
        _check_labels(tx, card.board_id, patch.labels)
        _replace_labels(tx, card_id, patch.labels)
    if patch.acceptance is not None:
        _replace_acceptance(tx, card_id, patch.acceptance)
    if patch.links is not None:
        _replace_links(tx, card_id, patch.links)
    if "branch" in sent and sent["branch"]:
        check_branch_name(sent["branch"])
    for field in ("title", "description", "module_id", "branch"):
        if field in sent:
            if field not in _CARD_PATCH_COLUMNS:
                raise AppError("invalid_field", f"Cannot update card field {field}.", 400)
            tx.run(f"UPDATE cards SET {field} = :value WHERE id = :id", value=sent[field], id=card_id)  # allowlisted
    if "branch" in sent and sent["branch"] and sent["branch"] != card.branch:
        record_event(tx, card.board_id, actor_id, "branch_pushed", f"pushed {sent['branch']}", card_id=card_id)
    else:
        changed = ", ".join(sent)
        record_event(tx, card.board_id, actor_id, "card_updated", f"updated {card.key} ({changed})", card_id=card_id)
    return get_card(tx, card_id)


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
    position = _position_at(tx, card.board_id, status, card_id, index)
    tx.run("UPDATE cards SET status = :s, position = :p WHERE id = :id", s=status, p=position, id=card_id)
    summary = f"moved {card.key} to {LANE_NAMES[status]}"
    record_event(tx, card.board_id, actor_id, "card_moved", summary, card_id=card_id, reason=reason)
    # Leaving In progress drops the claim, except Blocked, so the same agent can resume.
    if card.lane_id == "in_progress" and status not in ("in_progress", "blocked") and card.claimed_by:
        tx.run("UPDATE cards SET claimed_by = NULL, claimed_at = NULL WHERE id = :id", id=card_id)
        record_event(tx, card.board_id, actor_id, "unclaimed", f"released {card.key}", card_id=card_id)
    return get_card(tx, card_id)


def _assert_may_leave_blocked(tx: Tx, card: Card, actor_id: str, new_status: Status) -> None:
    """Reject agent unblocks unless this actor claimed the card. Humans are unrestricted."""
    if card.lane_id != "blocked" or new_status == "blocked":
        return
    row = tx.one("SELECT kind FROM actors WHERE id = :id", id=actor_id)
    if row is not None and row["kind"] == "human":
        return
    if card.claimed_by == actor_id:
        return
    raise AppError(
        "blocked_locked",
        f"Only the agent that claimed {card.key} (or a human) can move it out of Blocked.",
        403,
    )


def may_claim_as(tx: Tx, card_id: str, me_actor_id: str, claim_for: str) -> bool:
    """You may claim for yourself, or for an agent that holds a key on the card's board. Nobody else."""
    if claim_for == me_actor_id:
        return True
    return (
        tx.one(
            """SELECT 1 AS x FROM api_keys k JOIN cards c ON c.board_id = k.board_id
               WHERE c.id = :card AND k.actor_id = :actor""",
            card=card_id,
            actor=claim_for,
        )  # fmt: skip
        is not None
    )


def claim_card(tx: Tx, card_id: str, actor_id: str) -> bool:
    """Try to claim a card. Returns False when someone else holds it.

    The claim is one UPDATE guarded by `claimed_by IS NULL`: when two agents race, the database lets
    exactly one of them change the row, and the other sees zero rows changed.
    """
    changed = tx.run(
        "UPDATE cards SET claimed_by = :actor, claimed_at = :at WHERE id = :id AND claimed_by IS NULL",
        actor=actor_id, at=now(), id=card_id,
    )  # fmt: skip
    card = get_card(tx, card_id)
    if changed == 1:
        record_event(
            tx,
            card.board_id,
            actor_id,
            "claimed",
            f"claimed {card.key}",
            card_id=card_id,
            detail="claim_card",
        )
        return True
    return card.claimed_by == actor_id  # claiming a card you already hold is fine


def release_card(tx: Tx, card_id: str, actor_id: str) -> Card:
    """Let go of a card."""
    card = get_card(tx, card_id)
    tx.run("UPDATE cards SET claimed_by = NULL, claimed_at = NULL WHERE id = :id", id=card_id)
    record_event(tx, card.board_id, actor_id, "unclaimed", f"released {card.key}", card_id=card_id)
    return get_card(tx, card_id)


# ---- Comments on a card (read side; writing them lives in comments.py) --------------------------------


def row_to_comment(row: Row) -> Comment:
    return Comment(
        id=row["id"], card_id=row["card_id"], actor_id=row["actor_id"], body=row["body"],
        created_at=row["created_at"], kind=row["kind"], pinned=row["kind"] == "decision",
        reason=row["reason"], resolved_at=row["resolved_at"], resolved_by=row["resolved_by"],
    )  # fmt: skip


def recent_comments(tx: Tx, card_id: str, n: int) -> list[Comment]:
    """The last `n` comments, oldest first."""
    rows = tx.all(
        "SELECT * FROM comments WHERE card_id = :c ORDER BY created_at DESC, id DESC LIMIT :n", c=card_id, n=n
    )
    return [row_to_comment(row) for row in reversed(rows)]


# ---- Dependencies ------------------------------------------------------------------------------------


def list_dependencies(tx: Tx, user_id: str) -> list[Dependency]:
    rows = tx.all(
        """SELECT d.* FROM card_dependencies d JOIN cards c ON c.id = d.card_id JOIN boards b ON b.id = c.board_id
           WHERE b.owner_id = :u""",
        u=user_id,
    )  # fmt: skip
    return [Dependency(card_id=r["card_id"], depends_on_card_id=r["depends_on_card_id"]) for r in rows]


def add_dependency(tx: Tx, card_id: str, depends_on_id: str, actor_id: str) -> Dependency:
    """Make a card wait on another. Same board, not itself, and never a loop."""
    card, other = get_card(tx, card_id), get_card(tx, depends_on_id)
    if card.id == other.id:
        raise AppError("self_dependency", "A card cannot wait on itself.", 400)
    if card.board_id != other.board_id:
        raise AppError("cross_board_dependency", "Both cards must be on the same board.", 400)
    dependency = Dependency(card_id=card_id, depends_on_card_id=depends_on_id)
    if tx.one(
        "SELECT 1 AS x FROM card_dependencies WHERE card_id = :c AND depends_on_card_id = :d",
        c=card_id,
        d=depends_on_id,
    ):
        return dependency
    # A loop appears when the card we want to wait on already waits (directly or not) on this card.
    if _waits_on(tx, card.board_id, start=depends_on_id, target=card_id):
        raise AppError("dependency_cycle", f"{other.key} already waits on {card.key}. That would make a loop.", 409)
    tx.run(
        "INSERT INTO card_dependencies (card_id, depends_on_card_id) VALUES (:c, :d)",
        c=card_id,
        d=depends_on_id,
    )
    record_event(tx, card.board_id, actor_id, "card_updated", f"made {card.key} wait on {other.key}", card_id=card_id)
    return dependency


def remove_dependency(tx: Tx, card_id: str, depends_on_id: str, actor_id: str) -> None:
    card, other = get_card(tx, card_id), get_card(tx, depends_on_id)
    if tx.run(
        "DELETE FROM card_dependencies WHERE card_id = :c AND depends_on_card_id = :d",
        c=card_id,
        d=depends_on_id,
    ):
        summary = f"removed {other.key} from what {card.key} waits on"
        record_event(tx, card.board_id, actor_id, "card_updated", summary, card_id=card_id)


# ---- What agents can do ----------------------------------------------------------------------------


def list_cards_for_agent(tx: Tx, key: ApiKey, status: Status | None, limit: int) -> list[AgentCard]:
    """Cards the key may see, optionally in one lane. An empty scope gives an empty list, not an error."""
    rows = tx.all(
        f"""SELECT c.* FROM cards c WHERE c.board_id = :board AND (:status IS NULL OR c.status = :status)
              AND {IN_KEY_SCOPE} ORDER BY c.position, c.created_at LIMIT :limit""",
        board=key.board_id, status=status, limit=max(1, min(limit, 100)), **scope_params(key),
    )  # fmt: skip
    return [
        AgentCard(**card.model_dump(), blocked_by_dependencies=_is_blocked(tx, card.id)) for card in _to_cards(tx, rows)
    ]


def get_card_for_agent(tx: Tx, key: ApiKey, card_key: str) -> AgentCardDetail:
    """The brief, acceptance, links, dependencies with their status, and the last two comments."""
    card = find_card_for_agent(tx, key, card_key)
    rows = tx.all(
        """SELECT c.id, c.key, c.title, c.status FROM card_dependencies d JOIN cards c ON c.id = d.depends_on_card_id
           WHERE d.card_id = :id ORDER BY c.key""",
        id=card.id,
    )  # fmt: skip
    dependencies = [
        DependencyInfo(id=r["id"], key=r["key"], title=r["title"], status=r["status"], done=r["status"] == "done")
        for r in rows
    ]  # fmt: skip
    return AgentCardDetail(
        **card.model_dump(),
        blocked_by_dependencies=any(not d.done for d in dependencies),
        dependencies=dependencies,
        recent_comments=recent_comments(tx, card.id, 2),
    )


def find_card_for_agent(tx: Tx, key: ApiKey, card_key: str) -> Card:
    """Find a card by its key (SL-3) on the key's board, inside the key's label scope."""
    row = tx.one(
        f"SELECT c.* FROM cards c WHERE c.board_id = :board AND c.key = :card_key AND {IN_KEY_SCOPE}",
        board=key.board_id, card_key=card_key.upper(), **scope_params(key),
    )  # fmt: skip
    if row is None:
        raise AppError("not_found", f"No card {card_key} is visible to this key.", 404)
    return _to_cards(tx, [row])[0]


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
    if _is_blocked(tx, card.id):
        return ClaimResult(claimed=False, message=f"{card.key} waits on cards that are not Done yet.", card=card)
    if not claim_card(tx, card.id, key.actor_id):
        return ClaimResult(claimed=False, message=f"{card.key} was claimed by someone else just now.", card=card)
    return ClaimResult(claimed=True, message=f"You now hold {card.key}.", card=get_card(tx, card.id))


def tick_acceptance_for_agent(tx: Tx, key: ApiKey, card_key: str, item_id: str, done: bool) -> Card:
    """Tick or untick one acceptance row. Allowed in In progress (the claimer) and in Review."""
    card = find_card_for_agent(tx, key, card_key)
    if card.lane_id not in ("in_progress", "review"):
        raise AppError(
            "wrong_lane",
            f"Tick acceptance on {card.key} from In progress or Review, not {LANE_NAMES[card.lane_id]}.",
            403,
        )
    if card.lane_id == "in_progress" and card.claimed_by not in (None, key.actor_id):
        raise AppError("claim_locked", f"{card.key} is claimed by someone else.", 403)
    row = tx.one(
        "SELECT id FROM acceptance_items WHERE id = :id AND card_id = :card", id=item_id, card=card.id
    )
    if row is None:
        raise AppError("not_found", "Acceptance item not found on this card.", 404)
    tx.run("UPDATE acceptance_items SET done = :done WHERE id = :id", done=int(done), id=item_id)
    record_event(
        tx, card.board_id, key.actor_id, "card_updated",
        f"{'ticked' if done else 'unticked'} acceptance on {card.key}", card_id=card.id,
    )  # fmt: skip
    return get_card(tx, card.id)


def card_events_for_agent(tx: Tx, key: ApiKey, card_key: str, n: int) -> CardEvents:
    """Trail rows for one card, oldest first, plus the full card. `n` is capped at 50."""
    card = find_card_for_agent(tx, key, card_key)
    limit = max(1, min(n, 50))
    rows = tx.all(
        """SELECT e.id, e.at, e.type, e.summary, e.reason, e.actor_id, COALESCE(a.name, '') AS actor_name
           FROM events e LEFT JOIN actors a ON a.id = e.actor_id
           WHERE e.card_id = :card ORDER BY e.at DESC, e.id DESC LIMIT :n""",
        card=card.id, n=limit,
    )  # fmt: skip
    events = [
        CardEventRow(
            id=r["id"], at=r["at"], type=r["type"], heading=r["summary"], detail=r["reason"] or "",
            actor_id=r["actor_id"], actor_name=r["actor_name"],
        )
        for r in reversed(rows)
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
    board = tx.one("SELECT allow_backlog_to_todo FROM boards WHERE id = :b", b=card.board_id)
    allowed = bool(board and board["allow_backlog_to_todo"])
    if card.lane_id == "backlog" and status == "todo" and not allowed:
        # Return a refusal instead of raising: raising would roll back the locked_move event below.
        message = f"Refused: only a human can move {card.key} from Backlog to To do on this board."
        record_event(tx, card.board_id, key.actor_id, "locked_move", message, card_id=card.id, reason=reason)
        return StatusResult(moved=False, message=message, card=card)
    try:
        moved = move_card(tx, card.id, status, key.actor_id, reason=reason)
    except AppError as error:
        if error.code not in ("blocked_locked", "claim_locked"):
            raise
        # Soft refuse so the locked_move trail event is kept (raising would roll the tx back).
        record_event(tx, card.board_id, key.actor_id, "locked_move", error.message, card_id=card.id, reason=reason)
        return StatusResult(moved=False, message=error.message, card=card)
    return StatusResult(moved=True, message=f"Moved {card.key} to {LANE_NAMES[status]}.", card=moved)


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


def delete_card(tx: Tx, card_id: str, actor_id: str) -> Card:
    """Remove a Backlog or To do card. Children cascade; the trail keeps the event."""
    card = get_card(tx, card_id)
    _require_deletable(card)
    tx.run("DELETE FROM cards WHERE id = :id", id=card_id)
    record_event(tx, card.board_id, actor_id, "card_deleted", f"deleted {card.key}", card_id=card_id)
    return card


def delete_card_for_agent(tx: Tx, key: ApiKey, card_key: str) -> DeleteResult:
    card = find_card_for_agent(tx, key, card_key)
    delete_card(tx, card.id, key.actor_id)
    return DeleteResult(deleted=True, key=card.key)


def _require_deletable(card: Card) -> None:
    if card.lane_id not in DELETABLE_LANES:
        raise AppError(
            "locked_delete",
            f"Only Backlog and To do cards can be deleted. {card.key} is in {LANE_NAMES[card.lane_id]}.",
            409,
        )


def create_cards_for_agent(
    tx: Tx, key: ApiKey, new_cards: list[NewAgentCard], section_ids: set[str]
) -> list[CreatedCard]:  # fmt: skip
    """Create cards in Backlog from plan sections (`section_ids` are the latest plan's). Safe to repeat:
    the same section + title is not created twice."""
    if len(new_cards) > MAX_CARDS_PER_CALL:
        raise AppError("too_many_cards", f"Send at most {MAX_CARDS_PER_CALL} cards per call.", 400)
    for new in new_cards:  # check everything first so a bad card creates nothing
        if new.plan_section_id not in section_ids:
            raise AppError(
                "unknown_section",
                f'Unknown plan section "{new.plan_section_id}". Use an id from get_plan.',
                400,
            )
    results: list[CreatedCard] = []
    for new in new_cards:
        # The title is part of the key because one plan section often needs several cards.
        idempotency_key = f"{key.board_id}:{new.plan_section_id}:{new.title.strip().lower()}"
        existing = tx.one(
            "SELECT id FROM cards WHERE board_id = :b AND idempotency_key = :k",
            b=key.board_id,
            k=idempotency_key,
        )
        if existing:
            results.append(CreatedCard(card=get_card(tx, existing["id"]), created=False))
            continue
        data = CardCreate(
            title=new.title, description=new.description, module_id=_module_id_by_name(tx, key.board_id, new.module),
            labels=_labels_for_agent(tx, key, new.labels), acceptance=[AcceptanceItem(text=t) for t in new.acceptance],
        )  # fmt: skip
        card = create_card(tx, key.board_id, key.actor_id, data, new.plan_section_id, idempotency_key)
        results.append(CreatedCard(card=card, created=True))
    return results


# ---- Private helpers ------------------------------------------------------------------------------


def scope_params(key: ApiKey) -> dict[str, object]:
    return {"all_labels": int(key.all_labels), "key_id": key.id}


def _is_blocked(tx: Tx, card_id: str) -> bool:
    """True when any card this one waits on is not Done."""
    row = tx.one(
        """SELECT 1 AS x FROM card_dependencies d JOIN cards c ON c.id = d.depends_on_card_id
           WHERE d.card_id = :id AND c.status <> 'done' LIMIT 1""",
        id=card_id,
    )  # fmt: skip
    return row is not None


def _waits_on(tx: Tx, board_id: str, start: str, target: str) -> bool:
    """True when `start` waits on `target`, directly or through other cards (a walk over the board's dependencies)."""
    rows = tx.all(
        "SELECT d.* FROM card_dependencies d JOIN cards c ON c.id = d.card_id WHERE c.board_id = :b",
        b=board_id,
    )
    waits_on: dict[str, list[str]] = {}
    for row in rows:
        waits_on.setdefault(row["card_id"], []).append(row["depends_on_card_id"])
    seen: set[str] = set()
    to_visit = [start]
    while to_visit:
        card_id = to_visit.pop()
        if card_id == target:
            return True
        if card_id in seen:
            continue
        seen.add(card_id)
        to_visit.extend(waits_on.get(card_id, []))
    return False


def _position_at(tx: Tx, board_id: str, status: str, moving_id: str, index: int | None) -> float:
    """The fractional position for a card dropped at `index` in a lane (0 = top, None = bottom)."""
    rows = tx.all(
        "SELECT position FROM cards WHERE board_id = :b AND status = :s AND id <> :id ORDER BY position",
        b=board_id, s=status, id=moving_id,
    )  # fmt: skip
    positions = [row["position"] for row in rows]
    i = len(positions) if index is None else max(0, min(index, len(positions)))
    before = positions[i - 1] if i > 0 else None
    after = positions[i] if i < len(positions) else None
    if after is None:
        return 0.0 if before is None else before + 1
    if before is None:
        return float(after) - 1
    return float(before + after) / 2


def _module_id_by_name(tx: Tx, board_id: str, name: str | None) -> str | None:
    if name is None:
        return None
    row = tx.one("SELECT id FROM modules WHERE board_id = :b AND name = :n COLLATE NOCASE", b=board_id, n=name)
    if row is None:
        names = [m["name"] for m in tx.all("SELECT name FROM modules WHERE board_id = :b", b=board_id)]
        raise AppError("unknown_module", f'No module called "{name}". Modules: {", ".join(names) or "none"}.', 400)
    return str(row["id"])


def _labels_for_agent(tx: Tx, key: ApiKey, names: list[str] | None) -> list[Label]:
    """Labels for a new agent card.

    Without names the card gets the key's own scope, or it would vanish from the key's view.
    """
    rows = tx.all("SELECT * FROM labels WHERE board_id = :b", b=key.board_id)
    by_name = {row["name"]: row for row in rows}
    if names is None:
        chosen = [] if key.all_labels else [row for row in rows if row["id"] in key.label_ids]
    else:
        unknown = [n for n in names if n.lower() not in by_name]
        if unknown:
            raise AppError("unknown_label", f"Unknown labels: {', '.join(unknown)}. Labels: {', '.join(by_name)}.", 400)
        chosen = [by_name[n.lower()] for n in names]
        out_of_scope = [r["name"] for r in chosen if not key.all_labels and r["id"] not in key.label_ids]
        if out_of_scope:
            raise AppError("label_out_of_scope", f"This key cannot use labels: {', '.join(out_of_scope)}.", 400)
    return [Label(id=r["id"], name=r["name"], color=r["color"]) for r in chosen]


def _check_links(links: list[CardLink]) -> None:
    for link in links:
        if not link.url.startswith(("http://", "https://")):
            raise AppError("bad_link", f"Links must start with http:// or https:// ({link.url}).", 400)


def _check_module(tx: Tx, board_id: str, module_id: str | None) -> None:
    if (
        module_id
        and tx.one("SELECT 1 AS x FROM modules WHERE id = :m AND board_id = :b", m=module_id, b=board_id) is None
    ):
        raise AppError("bad_module", "That module is not on this board.", 400)


def _check_labels(tx: Tx, board_id: str, labels: list[Label]) -> None:
    for label in labels:
        if tx.one("SELECT 1 AS x FROM labels WHERE id = :l AND board_id = :b", l=label.id, b=board_id) is None:
            raise AppError("bad_label", f"Label {label.name} is not on this board.", 400)


def _replace_labels(tx: Tx, card_id: str, labels: list[Label]) -> None:
    tx.run("DELETE FROM card_labels WHERE card_id = :c", c=card_id)
    for label in labels:
        tx.run("INSERT INTO card_labels (card_id, label_id) VALUES (:c, :l)", c=card_id, l=label.id)


def _replace_acceptance(tx: Tx, card_id: str, items: list[AcceptanceItem]) -> None:
    mine = {r["id"] for r in tx.all("SELECT id FROM acceptance_items WHERE card_id = :c", c=card_id)}
    tx.run("DELETE FROM acceptance_items WHERE card_id = :c", c=card_id)
    for order, item in enumerate(items):
        item_id = item.id if item.id in mine else new_id()  # an id from another card must not be reused
        tx.run(
            "INSERT INTO acceptance_items (id, card_id, text, ord, done) VALUES (:id, :c, :text, :ord, :done)",
            id=item_id, c=card_id, text=item.text, ord=order, done=int(item.done),
        )  # fmt: skip


def _replace_links(tx: Tx, card_id: str, links: list[CardLink]) -> None:
    mine = {r["id"] for r in tx.all("SELECT id FROM card_links WHERE card_id = :c", c=card_id)}
    tx.run("DELETE FROM card_links WHERE card_id = :c", c=card_id)
    for link in links:
        link_id = link.id if link.id in mine else new_id()
        tx.run(
            "INSERT INTO card_links (id, card_id, label, url) VALUES (:id, :c, :label, :url)",
            id=link_id, c=card_id, label=link.label, url=link.url,
        )  # fmt: skip


def _to_cards(tx: Tx, rows: list[Row]) -> list[Card]:
    """Build cards with their labels, checklist and links, using one query per child table."""
    if not rows:
        return []
    ids = json.dumps([row["id"] for row in rows])
    labels: dict[str, list[Label]] = {}
    for r in tx.all(
        """SELECT cl.card_id, l.id, l.name, l.color FROM card_labels cl JOIN labels l ON l.id = cl.label_id
           WHERE cl.card_id IN (SELECT value FROM json_each(:ids)) ORDER BY l.name""",
        ids=ids,
    ):  # fmt: skip
        labels.setdefault(r["card_id"], []).append(Label(id=r["id"], name=r["name"], color=r["color"]))
    acceptance: dict[str, list[AcceptanceItem]] = {}
    for r in tx.all(
        "SELECT * FROM acceptance_items WHERE card_id IN (SELECT value FROM json_each(:ids)) ORDER BY ord",
        ids=ids,
    ):
        item = AcceptanceItem(id=r["id"], text=r["text"], order=r["ord"], done=bool(r["done"]))
        acceptance.setdefault(r["card_id"], []).append(item)
    links: dict[str, list[CardLink]] = {}
    for r in tx.all(
        "SELECT * FROM card_links WHERE card_id IN (SELECT value FROM json_each(:ids)) ORDER BY rowid",
        ids=ids,
    ):
        links.setdefault(r["card_id"], []).append(CardLink(id=r["id"], label=r["label"], url=r["url"]))
    return [
        Card(
            id=r["id"], key=r["key"], board_id=r["board_id"], lane_id=r["status"], title=r["title"],
            description=r["description"], acceptance=acceptance.get(r["id"], []), module_id=r["module_id"],
            links=links.get(r["id"], []), labels=labels.get(r["id"], []), claimed_by=r["claimed_by"],
            claimed_at=r["claimed_at"], branch=r["branch"], plan_section_id=r["plan_section_id"],
            idempotency_key=r["idempotency_key"], position=r["position"], created_at=r["created_at"],
        )
        for r in rows
    ]  # fmt: skip
