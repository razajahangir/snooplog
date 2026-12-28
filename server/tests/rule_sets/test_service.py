"""Board rule sets: one markdown per board, no user-level default."""

import pytest

from app.boards import service as boards
from app.db import Database
from app.rule_sets import service as rule_sets
from app.rule_sets.compact_rule_set import COMPACT_AGENT_RULE_SET
from app.rule_sets.default_rule_set import DEFAULT_RULE_SET, RULE_MARKER
from app.rule_sets.previous_rule_sets import (
    GITHUB_ASK_RULE_SET,
    PRE_MARKER_RULE_SET,
    PREVIOUS_DEFAULT_RULE_SET,
    STREAMLINED_RULE_SET,
)
from app.rule_sets.upgrade import upgraded_markdown
from tests.conftest import World

pytestmark = pytest.mark.anyio

MCP_TOOLS = [
    "get_rule_set", "get_plan", "save_plan", "add_stack", "get_plan_changes", "create_cards", "list_cards",
    "get_card", "claim_card", "release_card", "tick_acceptance", "get_card_events", "set_status", "update_card",
    "finish_card", "get_updates", "delete_card", "add_comment", "get_recent_comments",
]


def test_new_board_stores_the_canned_rule_set(db: Database, world: World) -> None:
    with db.transaction() as tx:
        other = boards.create_board(tx, world.user_id, world.actor_id, "Second", "mint")
        resolved = rule_sets.for_board(tx, other.id)
    assert resolved.markdown == DEFAULT_RULE_SET
    assert resolved.agent_auto_pull is True
    assert ".cursor/rules/snooplog.mdc" in resolved.install


def test_default_rule_set_names_every_mcp_tool_and_stays_short() -> None:
    missing = [name for name in MCP_TOOLS if name not in DEFAULT_RULE_SET]
    assert missing == []
    assert RULE_MARKER in DEFAULT_RULE_SET
    assert "Write for a human" in DEFAULT_RULE_SET
    assert "gitRemote" in DEFAULT_RULE_SET
    assert "finish_card" in DEFAULT_RULE_SET
    assert "get_updates" in DEFAULT_RULE_SET
    assert len(DEFAULT_RULE_SET) < 4600
    assert len(DEFAULT_RULE_SET) < len(PREVIOUS_DEFAULT_RULE_SET)


def test_board_rule_set_does_not_follow_another_board(db: Database, world: World) -> None:
    with db.transaction() as tx:
        other = boards.create_board(tx, world.user_id, world.actor_id, "Other", "mint")
        rule_sets.set_board(tx, world.board_id, "# Only this board\n")
        mine = rule_sets.for_board(tx, world.board_id)
        theirs = rule_sets.for_board(tx, other.id)
    assert mine.markdown == "# Only this board"
    assert theirs.markdown == DEFAULT_RULE_SET


def test_previous_canned_rule_set_is_replaced(db: Database, world: World) -> None:
    with db.transaction() as tx:
        tx.run(
            "UPDATE boards SET rule_set = :markdown WHERE id = :board_id",
            markdown=PREVIOUS_DEFAULT_RULE_SET, board_id=world.board_id,
        )
    db._seed_board_rules()
    with db.transaction() as tx:
        text = rule_sets.for_board(tx, world.board_id).markdown
    assert text == DEFAULT_RULE_SET


def test_compact_canned_rule_set_is_replaced(db: Database, world: World) -> None:
    with db.transaction() as tx:
        tx.run(
            "UPDATE boards SET rule_set = :markdown WHERE id = :board_id",
            markdown=COMPACT_AGENT_RULE_SET, board_id=world.board_id,
        )
    db._seed_board_rules()
    with db.transaction() as tx:
        text = rule_sets.for_board(tx, world.board_id).markdown
    assert text == DEFAULT_RULE_SET
    assert "claim_card" in text


def test_github_ask_canned_rule_set_is_replaced(db: Database, world: World) -> None:
    with db.transaction() as tx:
        tx.run(
            "UPDATE boards SET rule_set = :markdown WHERE id = :board_id",
            markdown=GITHUB_ASK_RULE_SET, board_id=world.board_id,
        )
    db._seed_board_rules()
    with db.transaction() as tx:
        text = rule_sets.for_board(tx, world.board_id).markdown
    assert text == DEFAULT_RULE_SET


def test_streamlined_canned_rule_set_is_replaced(db: Database, world: World) -> None:
    with db.transaction() as tx:
        tx.run(
            "UPDATE boards SET rule_set = :markdown WHERE id = :board_id",
            markdown=STREAMLINED_RULE_SET, board_id=world.board_id,
        )
    db._seed_board_rules()
    with db.transaction() as tx:
        text = rule_sets.for_board(tx, world.board_id).markdown
    assert text == DEFAULT_RULE_SET
    assert "gitRemote" in text


def test_stacked_canned_rule_sets_are_replaced(db: Database, world: World) -> None:
    stacked = f"{PREVIOUS_DEFAULT_RULE_SET}\n\n{PRE_MARKER_RULE_SET}"
    with db.transaction() as tx:
        tx.run(
            "UPDATE boards SET rule_set = :markdown WHERE id = :board_id",
            markdown=stacked, board_id=world.board_id,
        )
    db._seed_board_rules()
    with db.transaction() as tx:
        text = rule_sets.for_board(tx, world.board_id).markdown
    assert text == DEFAULT_RULE_SET


def test_old_claim_lock_sentences_are_replaced(db: Database, world: World) -> None:
    old_lock = (
        "- While an agent has claimed a card, the card is **fully read-only for humans** "
        "(status and content). Humans cannot change status, comments, or fields. "
        "They can only **Release claim**."
    )
    custom = f"# Local extra\n{old_lock}\n- Keep this."
    with db.transaction() as tx:
        tx.run(
            "UPDATE boards SET rule_set = :markdown WHERE id = :board_id",
            markdown=custom, board_id=world.board_id,
        )
    db._seed_board_rules()
    with db.transaction() as tx:
        text = rule_sets.for_board(tx, world.board_id).markdown
    assert old_lock not in text
    assert "Humans can always edit, comment, move, and unblock a claimed card." in text
    assert text.endswith("- Keep this.")
    assert RULE_MARKER in text


def test_old_backlog_toggle_sentence_is_replaced(db: Database, world: World) -> None:
    old = "- Never pull Backlog → To do unless the board toggle is enabled."
    new = "- Never pull Backlog → To do. A human moves a card into To do."
    custom = f"# Local extra\n{old}\n- Keep this."
    with db.transaction() as tx:
        tx.run(
            "UPDATE boards SET rule_set = :markdown WHERE id = :board_id",
            markdown=custom, board_id=world.board_id,
        )
    db._seed_board_rules()
    with db.transaction() as tx:
        text = rule_sets.for_board(tx, world.board_id).markdown
    assert old not in text
    assert new in text
    assert text.endswith("- Keep this.")


def test_custom_rule_text_is_prepended_once_and_agent_tables_are_gone(db: Database, world: World) -> None:
    custom = "# Local extra\n- Keep this."
    with db.transaction() as tx:
        tx.run(
            "UPDATE boards SET rule_set = :markdown WHERE id = :board_id",
            markdown=custom, board_id=world.board_id,
        )
    db._seed_board_rules()
    db._seed_board_rules()
    with db.transaction() as tx:
        text = rule_sets.for_board(tx, world.board_id).markdown
        tables = {row["name"] for row in tx.all("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert text.index(RULE_MARKER) < text.index("Local extra")
    assert text.endswith(custom)
    assert "user_default_rule_sets" not in tables
    assert "default_rule_set" not in tables


def test_custom_rule_text_is_not_replaced_when_it_already_has_the_marker() -> None:
    custom = f"{DEFAULT_RULE_SET}\n\n# Local extra\n- Keep this."
    assert upgraded_markdown(custom) == custom
