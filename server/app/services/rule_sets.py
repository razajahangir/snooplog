"""The one rule set on a board. Agents read it with `get_rule_set`."""

from app.db import Tx
from app.models import AppError, BoardRuleSet
from app.rule_set import DEFAULT_RULE_SET, INSTALL_HINT

MAX_MARKDOWN = 50_000


def for_board(tx: Tx, board_id: str) -> BoardRuleSet:
    """The rules stored on this board, plus whether agents auto-pull updates."""
    board = tx.one("SELECT rule_set, agent_auto_pull FROM boards WHERE id = :id", id=board_id)
    if board is None:
        raise AppError("not_found", "Board not found.", 404)
    markdown = board["rule_set"] or DEFAULT_RULE_SET
    return BoardRuleSet(
        markdown=markdown,
        install=INSTALL_HINT,
        agent_auto_pull=bool(board["agent_auto_pull"]),
    )


def set_board(tx: Tx, board_id: str, markdown: str) -> BoardRuleSet:
    """Replace this board's rule set. Empty text is refused."""
    text = _clean(markdown)
    changed = tx.run(
        "UPDATE boards SET rule_set = :m, rule_set_version = rule_set_version + 1 WHERE id = :id",
        m=text, id=board_id,
    )  # fmt: skip
    if changed == 0:
        raise AppError("not_found", "Board not found.", 404)
    return for_board(tx, board_id)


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
