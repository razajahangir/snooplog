"""The one rule set on a board. Agents read it with `get_rule_set`."""

from app.db import Tx
from app.limits import RULE_HINT_MAX, RULE_MARKDOWN_MAX, require_max_chars
from app.rule_sets import queries
from app.rule_sets.default_rule_set import DEFAULT_RULE_SET, INSTALL_HINT
from app.rule_sets.errors import EmptyRuleSet, RuleSetBoardNotFound, RuleSetTooLong
from app.rule_sets.models import BoardRuleSet

MAX_MARKDOWN = RULE_MARKDOWN_MAX


def for_board(tx: Tx, board_id: str) -> BoardRuleSet:
    """The rules stored on this board, plus whether agents auto-pull updates."""
    board = queries.board_rules(tx, board_id)
    if board is None:
        raise RuleSetBoardNotFound()
    markdown = board["rule_set"] or DEFAULT_RULE_SET
    return BoardRuleSet(
        markdown=markdown,
        install=INSTALL_HINT,
        agent_auto_pull=bool(board["agent_auto_pull"]),
        version=int(board["rule_set_version"] or 1),
        hint=board["rule_set_hint"] or "",
        git_remote=board["git_remote"],
    )


def set_board(tx: Tx, board_id: str, markdown: str, hint: str = "") -> BoardRuleSet:
    """Replace this board's rule set. Empty text is refused."""
    text = _clean(markdown)
    clean_hint = hint.strip()
    require_max_chars(clean_hint, RULE_HINT_MAX, "Rule hint")
    changed = queries.update_rule_set(tx, board_id, text, clean_hint)
    if changed == 0:
        raise RuleSetBoardNotFound()
    return for_board(tx, board_id)


def version_for_board(tx: Tx, board_id: str) -> int:
    row = queries.rule_set_version(tx, board_id)
    return int(row["version"]) if row and row["version"] is not None else 0


def _clean(markdown: str) -> str:
    text = markdown.strip()
    if not text:
        raise EmptyRuleSet()
    if len(text) > MAX_MARKDOWN:
        raise RuleSetTooLong(MAX_MARKDOWN)
    return text
