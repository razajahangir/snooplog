"""REST for the live default rule set and a board's override."""

from fastapi import APIRouter

from app.auth import CurrentActor, CurrentUser, Transaction
from app.events import record_event
from app.models import AppError, BoardRuleSet, DefaultRuleSet, RuleSetWrite
from app.services import boards, rule_sets

router = APIRouter(prefix="/api", tags=["rule-sets"])


@router.get("/rule-set")
def get_default_rule_set(user: CurrentUser, tx: Transaction) -> DefaultRuleSet:
    return rule_sets.get_default(tx, user.id)


@router.put("/rule-set")
def put_default_rule_set(body: RuleSetWrite, user: CurrentUser, tx: Transaction) -> DefaultRuleSet:
    if body.markdown is None:
        raise AppError("empty_rule_set", "Send the markdown for the default rule set.", 400)
    return rule_sets.set_default(tx, user.id, body.markdown)


@router.get("/boards/{board_id}/rule-set")
def get_board_rule_set(board_id: str, user: CurrentUser, tx: Transaction) -> BoardRuleSet:
    boards.get_board(tx, board_id, user.id)
    return rule_sets.resolved_for_board(tx, board_id)


@router.put("/boards/{board_id}/rule-set")
def put_board_rule_set(
    board_id: str, body: RuleSetWrite, user: CurrentUser, actor: CurrentActor, tx: Transaction
) -> BoardRuleSet:
    boards.get_board(tx, board_id, user.id)
    result = rule_sets.set_board_override(tx, board_id, body.markdown)
    record_event(
        tx, board_id, actor.id, "board_updated",
        "restored default agent rules" if result.uses_default else "set custom agent rules",
    )  # fmt: skip
    return result
