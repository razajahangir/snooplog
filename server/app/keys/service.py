"""API keys, the agent actor each one acts as, and what each key has already read (notifications)."""

import hashlib
import re
import secrets
import string

from app.auth.models import Actor
from app.cards.agent_updates import has_unread_updates
from app.comments.models import Comment
from app.comments.service import row_to_comment
from app.db import Row, Tx, new_id, now
from app.events import record_event
from app.keys import queries
from app.keys.errors import BadLabel, KeyNotFound, RevokedKey, TooManyKeys, UnknownKey
from app.keys.models import AgentChanges, AgentNotifications, ApiKey, CreatedKey
from app.limits import MAX_KEYS_PER_BOARD
from app.rule_sets import queries as rule_set_queries
from app.rule_sets import service as rule_sets_service

KEY_ALPHABET = string.ascii_letters + string.digits


def row_to_actor(row: Row) -> Actor:
    return Actor(id=row["id"], name=row["name"], kind=row["kind"], initials=row["initials"], user_id=row["user_id"])


def hash_key(raw: str) -> str:
    """Only this hash is stored. The raw key cannot be recovered."""
    return hashlib.sha256(raw.encode()).hexdigest()


def new_raw_key() -> str:
    """`sl_live_` plus 32 random letters and digits."""
    return "sl_live_" + "".join(secrets.choice(KEY_ALPHABET) for _ in range(32))


def create_key(
    tx: Tx, board_id: str, human_actor_id: str, name: str, all_labels: bool, label_ids: list[str]
) -> CreatedKey:
    """Create a key and the agent actor it acts as. The raw key is returned here, once, and never again."""
    if queries.key_count_for_board(tx, board_id) >= MAX_KEYS_PER_BOARD:
        raise TooManyKeys(MAX_KEYS_PER_BOARD)
    _check_labels_belong_to_board(tx, board_id, label_ids)
    raw = new_raw_key()
    actor_id, key_id = new_id(), new_id()
    queries.insert_agent_actor(tx, actor_id, name, initials_of(name))
    queries.insert_key(tx, key_id, board_id, actor_id, name, hash_key(raw), raw[-4:], int(all_labels), now())
    _store_key_labels(tx, key_id, [] if all_labels else label_ids)
    record_event(tx, board_id, human_actor_id, "board_updated", f"created API key {name}")
    actor_row = queries.actor_by_id(tx, actor_id)
    assert actor_row is not None
    return CreatedKey(key=get_key(tx, key_id), actor=row_to_actor(actor_row), raw=raw)


def get_key(tx: Tx, key_id: str) -> ApiKey:
    row = queries.key_by_id(tx, key_id)
    if row is None:
        raise KeyNotFound()
    return _to_key(row, queries.label_ids_for_key(tx, row["id"]))


def get_owned_key(tx: Tx, key_id: str, user_id: str) -> ApiKey:
    """The key, if it sits on one of this user's boards."""
    key = get_key(tx, key_id)
    if queries.board_owned_by(tx, key.board_id, user_id) is None:
        raise KeyNotFound()
    return key


def list_keys(tx: Tx, user_id: str) -> list[ApiKey]:
    labels: dict[str, list[Row]] = {}
    for label in queries.key_labels_for_owner(tx, user_id):
        labels.setdefault(label["api_key_id"], []).append(label)
    return [_to_key(row, labels.get(row["id"], [])) for row in queries.keys_for_owner(tx, user_id)]


def revoke_key(tx: Tx, key: ApiKey, actor_id: str) -> ApiKey:
    """Revoking twice keeps the first time."""
    if key.revoked_at is None:
        queries.set_revoked_at(tx, key.id, now())
        record_event(tx, key.board_id, actor_id, "board_updated", f"revoked API key {key.name}")
    return get_key(tx, key.id)


def set_key_labels(tx: Tx, key: ApiKey, actor_id: str, all_labels: bool, label_ids: list[str]) -> ApiKey:
    """Change which labels a key may see."""
    _check_labels_belong_to_board(tx, key.board_id, label_ids)
    queries.set_all_labels(tx, key.id, int(all_labels))
    _store_key_labels(tx, key.id, [] if all_labels else label_ids)
    record_event(tx, key.board_id, actor_id, "board_updated", f"changed label scope of {key.name}")
    return get_key(tx, key.id)


def touch_key(tx: Tx, key_id: str) -> None:
    """Remember that the key was just used. "Connected" means used in the last 5 minutes."""
    queries.touch_last_used(tx, key_id, now())


def test_connection(tx: Tx, key: ApiKey) -> ApiKey:
    """The "Test connection" button: marks the key used and leaves a trail event."""
    touch_key(tx, key.id)
    record_event(tx, key.board_id, key.actor_id, "connection_tested", "connected via MCP")
    return get_key(tx, key.id)


def find_active_key(tx: Tx, raw: str) -> ApiKey:
    """Look up a raw key from an Authorization header. Unknown and revoked keys are refused."""
    row = queries.key_by_hash(tx, hash_key(raw))
    if row is None:
        raise UnknownKey()
    if row["revoked_at"] is not None:
        raise RevokedKey()
    return _to_key(row, queries.label_ids_for_key(tx, row["id"]))


def notifications_for(tx: Tx, key: ApiKey) -> tuple[AgentNotifications | None, AgentChanges | None]:
    """Side-band for the next MCP reply: unread comments, plus a one-shot plan/rule-set ping.

    Delivering comments moves the comment cursor. Delivering `changes` moves the plan/rule-set
    cursors so the same generation is not announced again (the agent should then call get_plan
    or get_rule_set). `get_plan` / `get_rule_set` also advance those cursors, so a fetch does
    not also ping.
    """
    card_id = _claimed_card_id(tx, key)
    comments = _unread_comments(tx, key, card_id) if card_id else []
    latest_plan = _latest_plan_version(tx, key.board_id)
    seen_plan = _plan_version_seen(tx, key.id)
    latest_rules = rule_sets_service.version_for_board(tx, key.board_id)
    seen_rules = _rule_set_version_seen(tx, key.id)
    plan_updated = latest_plan > seen_plan
    rules_updated = latest_rules > seen_rules
    board = queries.board_auto_pull(tx, key.board_id)
    auto_pull = bool(board["agent_auto_pull"]) if board and board["agent_auto_pull"] is not None else True
    # Ask-first leaves the cursors where they are, so the ping stays until a real fetch.
    if auto_pull:
        if plan_updated:
            mark_plan_seen(tx, key.id, latest_plan)
        if rules_updated:
            mark_rule_set_seen(tx, key.id, latest_rules)
        if card_id and comments:
            mark_comments_read(tx, key.id, card_id, comments[-1].id)
    updates = has_unread_updates(tx, key)
    notes = None
    if comments or plan_updated or updates:
        notes = AgentNotifications(comments=comments, plan_updated=plan_updated, updates=updates)
    changes = None
    if plan_updated or rules_updated:
        hint = rule_set_queries.rule_set_hint(tx, key.board_id) if rules_updated else None
        changes = AgentChanges(
            rule_set="updated" if rules_updated else None,
            plan="updated" if plan_updated else None,
            since_version=latest_plan if plan_updated else latest_rules,
            rule_set_version=latest_rules if rules_updated else None,
            rule_set_hint=(hint or "Rules updated") if rules_updated else None,
        )
    return notes, changes


def mark_comments_read(tx: Tx, key_id: str, card_id: str, comment_id: str) -> None:
    """Move this key's read cursor on a card up to `comment_id`."""
    queries.upsert_comment_cursor(tx, key_id, card_id, comment_id)


def mark_plan_seen(tx: Tx, key_id: str, version: int) -> None:
    """Record that this key has read plan `version` (the cursor never goes backwards)."""
    queries.upsert_plan_cursor(tx, key_id, version)


def mark_rule_set_seen(tx: Tx, key_id: str, version: int) -> None:
    """Record that this key has been told about (or has read) rule-set generation `version`."""
    queries.upsert_rule_set_cursor(tx, key_id, version)


def _claimed_card_id(tx: Tx, key: ApiKey) -> str | None:
    """The card this key holds and has not finished, if any."""
    row = queries.claimed_card_id(tx, key.board_id, key.actor_id)
    return row["id"] if row else None


def _unread_comments(tx: Tx, key: ApiKey, card_id: str) -> list[Comment]:
    cursor = queries.last_comment_id(tx, key.id, card_id)
    last = cursor["last_comment_id"] if cursor else None
    # Comments are ordered by (created_at, id); "after the cursor" is a row-value comparison.
    rows = queries.unread_comments(tx, card_id, key.actor_id, last)
    return [row_to_comment(row) for row in rows]


def _latest_plan_version(tx: Tx, board_id: str) -> int:
    row = queries.latest_plan_version(tx, board_id)
    return int(row["version"]) if row else 0


def _plan_version_seen(tx: Tx, key_id: str) -> int:
    row = queries.plan_version_seen(tx, key_id)
    return int(row["version"]) if row and row["version"] is not None else 0


def _rule_set_version_seen(tx: Tx, key_id: str) -> int:
    row = queries.rule_set_version_seen(tx, key_id)
    return int(row["version"]) if row and row["version"] is not None else 0


def _to_key(row: Row, label_rows: list[Row]) -> ApiKey:
    return ApiKey(
        id=row["id"], board_id=row["board_id"], actor_id=row["actor_id"], name=row["name"], last4=row["last4"],
        all_labels=bool(row["all_labels"]), label_ids=[label_row["label_id"] for label_row in label_rows],
        last_used_at=row["last_used_at"], revoked_at=row["revoked_at"], created_at=row["created_at"],
    )  # fmt: skip


def _store_key_labels(tx: Tx, key_id: str, label_ids: list[str]) -> None:
    queries.delete_key_labels(tx, key_id)
    for label_id in label_ids:
        queries.insert_key_label(tx, key_id, label_id)


def _check_labels_belong_to_board(tx: Tx, board_id: str, label_ids: list[str]) -> None:
    for label_id in label_ids:
        if queries.label_on_board(tx, label_id, board_id) is None:
            raise BadLabel(label_id)


def initials_of(name: str) -> str:
    """ "Cursor – dev" -> "Cu", "Claude Code" -> "CC"."""
    words = re.sub(r"[^a-z0-9 ]", " ", name, flags=re.IGNORECASE).split()
    if not words:
        return "A"
    letters = words[0][0] + words[1][0] if len(words) > 1 else words[0][:2]
    return letters[0].upper() + letters[1:]
