"""REST for a board's rule set. There is no separate user default."""

from fastapi import APIRouter

from app.auth import CurrentActor, CurrentUser, Transaction
from app.events import record_event
from app.models import AppError, BoardRuleSet, RuleSetWrite
from app.services import boards, rule_sets

router = APIRouter(prefix="/api", tags=["rule-sets"])


@router.get("/boards/{board_id}/rule-set")
def get_board_rule_set(board_id: str, user: CurrentUser, tx: Transaction) -> BoardRuleSet:
    boards.get_board(tx, board_id, user.id)
    return rule_sets.for_board(tx, board_id)


@router.put("/boards/{board_id}/rule-set")
def put_board_rule_set(
    board_id: str, body: RuleSetWrite, user: CurrentUser, actor: CurrentActor, tx: Transaction
) -> BoardRuleSet:
    boards.get_board(tx, board_id, user.id)
    if body.markdown is None:
        raise AppError("empty_rule_set", "Send the markdown for this board's rule set.", 400)
    result = rule_sets.set_board(tx, board_id, body.markdown)
    record_event(tx, board_id, actor.id, "board_updated", "updated the board rule set")
    return result
