"""API keys, the agent actor each one acts as, and what each key has already read (notifications)."""

import hashlib
import re
import secrets
import string

from app.db import Row, Tx, new_id, now
from app.events import record_event
from app.models import Actor, AgentChanges, AgentNotifications, ApiKey, AppError, Comment, CreatedKey
from app.services import rule_sets as rule_sets_service
from app.services.cards import row_to_comment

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
    _check_labels_belong_to_board(tx, board_id, label_ids)
    raw = new_raw_key()
    actor_id, key_id = new_id(), new_id()
    tx.run(
        "INSERT INTO actors (id, name, kind, initials) VALUES (:id, :name, 'agent', :initials)",
        id=actor_id, name=name, initials=initials_of(name),
    )  # fmt: skip
    tx.run(
        """INSERT INTO api_keys (id, board_id, actor_id, name, key_hash, last4, all_labels, created_at)
           VALUES (:id, :board_id, :actor_id, :name, :hash, :last4, :all_labels, :created_at)""",
        id=key_id, board_id=board_id, actor_id=actor_id, name=name, hash=hash_key(raw), last4=raw[-4:],
        all_labels=int(all_labels), created_at=now(),
    )  # fmt: skip
    _store_key_labels(tx, key_id, [] if all_labels else label_ids)
    record_event(tx, board_id, human_actor_id, "board_updated", f"created API key {name}")
    actor_row = tx.one("SELECT * FROM actors WHERE id = :id", id=actor_id)
    assert actor_row is not None
    return CreatedKey(key=get_key(tx, key_id), actor=row_to_actor(actor_row), raw=raw)


def get_key(tx: Tx, key_id: str) -> ApiKey:
    row = tx.one("SELECT * FROM api_keys WHERE id = :id", id=key_id)
    if row is None:
        raise AppError("not_found", "API key not found.", 404)
    return _to_key(tx, row)


def get_owned_key(tx: Tx, key_id: str, user_id: str) -> ApiKey:
    """The key, if it sits on one of this user's boards."""
    key = get_key(tx, key_id)
    if tx.one("SELECT 1 AS x FROM boards WHERE id = :b AND owner_id = :u", b=key.board_id, u=user_id) is None:
        raise AppError("not_found", "API key not found.", 404)
    return key


def list_keys(tx: Tx, user_id: str) -> list[ApiKey]:
    rows = tx.all(
        """SELECT k.* FROM api_keys k JOIN boards b ON b.id = k.board_id
           WHERE b.owner_id = :user_id ORDER BY k.created_at""",
        user_id=user_id,
    )  # fmt: skip
    return [_to_key(tx, row) for row in rows]


def revoke_key(tx: Tx, key: ApiKey, actor_id: str) -> ApiKey:
    """Revoking twice keeps the first time."""
    if key.revoked_at is None:
        tx.run("UPDATE api_keys SET revoked_at = :t WHERE id = :id", t=now(), id=key.id)
        record_event(tx, key.board_id, actor_id, "board_updated", f"revoked API key {key.name}")
    return get_key(tx, key.id)


def set_key_labels(tx: Tx, key: ApiKey, actor_id: str, all_labels: bool, label_ids: list[str]) -> ApiKey:
    """Change which labels a key may see."""
    _check_labels_belong_to_board(tx, key.board_id, label_ids)
    tx.run("UPDATE api_keys SET all_labels = :a WHERE id = :id", a=int(all_labels), id=key.id)
    _store_key_labels(tx, key.id, [] if all_labels else label_ids)
    record_event(tx, key.board_id, actor_id, "board_updated", f"changed label scope of {key.name}")
    return get_key(tx, key.id)


def touch_key(tx: Tx, key_id: str) -> None:
    """Remember that the key was just used. "Connected" means used in the last 5 minutes."""
    tx.run("UPDATE api_keys SET last_used_at = :t WHERE id = :id", t=now(), id=key_id)


def test_connection(tx: Tx, key: ApiKey) -> ApiKey:
    """The "Test connection" button: marks the key used and leaves a trail event."""
    touch_key(tx, key.id)
    record_event(tx, key.board_id, key.actor_id, "connection_tested", "connected via MCP")
    return get_key(tx, key.id)


def find_active_key(tx: Tx, raw: str) -> ApiKey:
    """Look up a raw key from an Authorization header. Unknown and revoked keys are refused."""
    row = tx.one("SELECT * FROM api_keys WHERE key_hash = :h", h=hash_key(raw))
    if row is None:
        raise AppError("invalid_key", "Unknown API key.", 401)
    if row["revoked_at"] is not None:
        raise AppError("revoked_key", "This API key was revoked.", 401)
    return _to_key(tx, row)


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
    board = tx.one("SELECT agent_auto_pull FROM boards WHERE id = :b", b=key.board_id)
    auto_pull = bool(board["agent_auto_pull"]) if board and board["agent_auto_pull"] is not None else True
    # Ask-first leaves the cursors where they are, so the ping stays until a real fetch.
    if auto_pull:
        if plan_updated:
            mark_plan_seen(tx, key.id, latest_plan)
        if rules_updated:
            mark_rule_set_seen(tx, key.id, latest_rules)
        if card_id and comments:
            mark_comments_read(tx, key.id, card_id, comments[-1].id)
    notes = None
    if comments or plan_updated:
        notes = AgentNotifications(comments=comments, plan_updated=plan_updated)
    changes = None
    if plan_updated or rules_updated:
        changes = AgentChanges(
            rule_set="updated" if rules_updated else None,
            plan="updated" if plan_updated else None,
            since_version=latest_plan if plan_updated else latest_rules,
        )
    return notes, changes


def mark_comments_read(tx: Tx, key_id: str, card_id: str, comment_id: str) -> None:
    """Move this key's read cursor on a card up to `comment_id`."""
    tx.run(
        """INSERT INTO read_cursors (api_key_id, card_id, last_comment_id) VALUES (:k, :c, :m)
           ON CONFLICT (api_key_id, ifnull(card_id, '')) DO UPDATE SET last_comment_id = :m""",
        k=key_id, c=card_id, m=comment_id,
    )  # fmt: skip


def mark_plan_seen(tx: Tx, key_id: str, version: int) -> None:
    """Record that this key has read plan `version` (the cursor never goes backwards)."""
    tx.run(
        """INSERT INTO read_cursors (api_key_id, card_id, last_plan_version) VALUES (:k, NULL, :v)
           ON CONFLICT (api_key_id, ifnull(card_id, '')) DO UPDATE
           SET last_plan_version = max(last_plan_version, :v)""",
        k=key_id, v=version,
    )  # fmt: skip


def mark_rule_set_seen(tx: Tx, key_id: str, version: int) -> None:
    """Record that this key has been told about (or has read) rule-set generation `version`."""
    tx.run(
        """INSERT INTO read_cursors (api_key_id, card_id, last_rule_set_version) VALUES (:k, NULL, :v)
           ON CONFLICT (api_key_id, ifnull(card_id, '')) DO UPDATE
           SET last_rule_set_version = max(last_rule_set_version, :v)""",
        k=key_id, v=version,
    )  # fmt: skip


def _claimed_card_id(tx: Tx, key: ApiKey) -> str | None:
    """The card this key holds and has not finished, if any."""
    row = tx.one(
        """SELECT id FROM cards WHERE board_id = :b AND claimed_by = :actor AND status <> 'done'
           ORDER BY claimed_at DESC LIMIT 1""",
        b=key.board_id, actor=key.actor_id,
    )  # fmt: skip
    return row["id"] if row else None


def _unread_comments(tx: Tx, key: ApiKey, card_id: str) -> list[Comment]:
    cursor = tx.one(
        "SELECT last_comment_id FROM read_cursors WHERE api_key_id = :k AND card_id = :c", k=key.id, c=card_id
    )
    last = cursor["last_comment_id"] if cursor else None
    # Comments are ordered by (created_at, id); "after the cursor" is a row-value comparison.
    rows = tx.all(
        """SELECT * FROM comments
           WHERE card_id = :card AND actor_id <> :actor
             AND (:last IS NULL OR (created_at, id) > (SELECT created_at, id FROM comments WHERE id = :last))
           ORDER BY created_at, id""",
        card=card_id, actor=key.actor_id, last=last,
    )  # fmt: skip
    return [row_to_comment(row) for row in rows]


def _latest_plan_version(tx: Tx, board_id: str) -> int:
    row = tx.one("SELECT COALESCE(MAX(version), 0) AS v FROM plan_versions WHERE board_id = :b", b=board_id)
    return int(row["v"]) if row else 0


def _plan_version_seen(tx: Tx, key_id: str) -> int:
    row = tx.one("SELECT last_plan_version AS v FROM read_cursors WHERE api_key_id = :k AND card_id IS NULL", k=key_id)
    return int(row["v"]) if row and row["v"] is not None else 0


def _rule_set_version_seen(tx: Tx, key_id: str) -> int:
    row = tx.one(
        "SELECT last_rule_set_version AS v FROM read_cursors WHERE api_key_id = :k AND card_id IS NULL", k=key_id
    )
    return int(row["v"]) if row and row["v"] is not None else 0


def _to_key(tx: Tx, row: Row) -> ApiKey:
    label_rows = tx.all("SELECT label_id FROM api_key_labels WHERE api_key_id = :k", k=row["id"])
    return ApiKey(
        id=row["id"], board_id=row["board_id"], actor_id=row["actor_id"], name=row["name"], last4=row["last4"],
        all_labels=bool(row["all_labels"]), label_ids=[r["label_id"] for r in label_rows],
        last_used_at=row["last_used_at"], revoked_at=row["revoked_at"], created_at=row["created_at"],
    )  # fmt: skip


def _store_key_labels(tx: Tx, key_id: str, label_ids: list[str]) -> None:
    tx.run("DELETE FROM api_key_labels WHERE api_key_id = :k", k=key_id)
    for label_id in label_ids:
        tx.run("INSERT INTO api_key_labels (api_key_id, label_id) VALUES (:k, :l)", k=key_id, l=label_id)


def _check_labels_belong_to_board(tx: Tx, board_id: str, label_ids: list[str]) -> None:
    for label_id in label_ids:
        if tx.one("SELECT 1 AS x FROM labels WHERE id = :l AND board_id = :b", l=label_id, b=board_id) is None:
            raise AppError("bad_label", f"Label {label_id} is not on this board.", 400)


def initials_of(name: str) -> str:
    """ "Cursor – dev" -> "Cu", "Claude Code" -> "CC"."""
    words = re.sub(r"[^a-z0-9 ]", " ", name, flags=re.IGNORECASE).split()
    if not words:
        return "A"
    letters = words[0][0] + words[1][0] if len(words) > 1 else words[0][:2]
    return letters[0].upper() + letters[1:]
