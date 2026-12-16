"""Per-user default agent rules and per-board overrides. `NULL` on a board means inherit the owner's default."""

from app.db import Tx, now
from app.models import AppError, BoardRuleSet, DefaultRuleSet
from app.rule_set import DEFAULT_RULE_SET, INSTALL_HINT

MAX_MARKDOWN = 50_000


def get_default(tx: Tx, user_id: str) -> DefaultRuleSet:
    """This user's saved default, or the built-in template if they have never set one."""
    row = tx.one(
        "SELECT markdown, updated_at FROM user_default_rule_sets WHERE user_id = :u",
        u=user_id,
    )
    if row is None:
        return DefaultRuleSet(markdown=DEFAULT_RULE_SET, updated_at="")
    return DefaultRuleSet(markdown=row["markdown"], updated_at=row["updated_at"])


def set_default(tx: Tx, user_id: str, markdown: str) -> DefaultRuleSet:
    """Save this user's default and bump only their boards that still inherit it."""
    text = _clean(markdown)
    at = now()
    if tx.one("SELECT 1 AS x FROM user_default_rule_sets WHERE user_id = :u", u=user_id) is None:
        tx.run(
            """INSERT INTO user_default_rule_sets (user_id, markdown, updated_at, version)
               VALUES (:u, :m, :at, 1)""",
            u=user_id, m=text, at=at,
        )  # fmt: skip
    else:
        tx.run(
            """UPDATE user_default_rule_sets
               SET markdown = :m, updated_at = :at, version = version + 1
               WHERE user_id = :u""",
            u=user_id, m=text, at=at,
        )  # fmt: skip
    # Only this owner's boards still on the default must re-fetch; other tenants are untouched.
    tx.run(
        """UPDATE boards SET rule_set_version = rule_set_version + 1
           WHERE owner_id = :u AND rule_set IS NULL""",
        u=user_id,
    )  # fmt: skip
    return get_default(tx, user_id)


def resolved_for_board(tx: Tx, board_id: str) -> BoardRuleSet:
    """The rules this board's agents must follow: the override, or the board owner's live default."""
    board = tx.one("SELECT rule_set, owner_id FROM boards WHERE id = :id", id=board_id)
    if board is None:
        raise AppError("not_found", "Board not found.", 404)
    override = board["rule_set"]
    if override:
        return BoardRuleSet(markdown=override, source="board", uses_default=False, install=INSTALL_HINT)
    default = get_default(tx, board["owner_id"])
    return BoardRuleSet(markdown=default.markdown, source="default", uses_default=True, install=INSTALL_HINT)


def set_board_override(tx: Tx, board_id: str, markdown: str | None) -> BoardRuleSet:
    """`None` or blank markdown clears the override so the board follows the owner's default again."""
    value = None if markdown is None or not markdown.strip() else _clean(markdown)
    changed = tx.run(
        "UPDATE boards SET rule_set = :m, rule_set_version = rule_set_version + 1 WHERE id = :id",
        m=value, id=board_id,
    )  # fmt: skip
    if changed == 0:
        raise AppError("not_found", "Board not found.", 404)
    return resolved_for_board(tx, board_id)


def version_for_board(tx: Tx, board_id: str) -> int:
    row = tx.one("SELECT rule_set_version AS v FROM boards WHERE id = :id", id=board_id)
    return int(row["v"]) if row and row["v"] is not None else 0


def _clean(markdown: str) -> str:
    text = markdown.strip()
    if not text:
        raise AppError("empty_rule_set", "Rule set markdown cannot be empty.", 400)
    if len(text) > MAX_MARKDOWN:
        raise AppError("too_long", f"Rule set must be at most {MAX_MARKDOWN} characters.", 400)
    return text
