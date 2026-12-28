"""SQL for the board rule set."""

from app.db import Row, Tx


def board_rules(tx: Tx, board_id: str) -> Row | None:
    return tx.one(
        "SELECT rule_set, agent_auto_pull FROM boards WHERE id = :board_id",
        board_id=board_id,
    )


def update_rule_set(tx: Tx, board_id: str, markdown: str) -> int:
    return tx.run(
        "UPDATE boards SET rule_set = :markdown, rule_set_version = rule_set_version + 1 WHERE id = :board_id",
        markdown=markdown,
        board_id=board_id,
    )


def rule_set_version(tx: Tx, board_id: str) -> Row | None:
    return tx.one(
        "SELECT rule_set_version AS version FROM boards WHERE id = :board_id",
        board_id=board_id,
    )
