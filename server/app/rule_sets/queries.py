"""SQL for the board rule set."""

from app.db import Row, Tx


def board_rules(tx: Tx, board_id: str) -> Row | None:
    return tx.one(
        """SELECT rule_set, agent_auto_pull, rule_set_version, rule_set_hint, git_remote
           FROM boards WHERE id = :board_id""",
        board_id=board_id,
    )


def update_rule_set(tx: Tx, board_id: str, markdown: str, hint: str) -> int:
    return tx.run(
        """UPDATE boards SET rule_set = :markdown, rule_set_hint = :hint,
                  rule_set_version = rule_set_version + 1 WHERE id = :board_id""",
        markdown=markdown,
        hint=hint,
        board_id=board_id,
    )


def rule_set_hint(tx: Tx, board_id: str) -> str:
    row = tx.one("SELECT rule_set_hint AS hint FROM boards WHERE id = :board_id", board_id=board_id)
    return str(row["hint"]) if row and row["hint"] else ""


def rule_set_version(tx: Tx, board_id: str) -> Row | None:
    return tx.one(
        "SELECT rule_set_version AS version FROM boards WHERE id = :board_id",
        board_id=board_id,
    )
