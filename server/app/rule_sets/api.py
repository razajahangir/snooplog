"""REST for a board's rule set. There is no separate user default."""

from fastapi import APIRouter

from app.auth.api import CurrentActor, CurrentUser, Transaction
from app.boards import service as boards
from app.events import record_event
from app.rule_sets import service as rule_sets
from app.rule_sets.errors import EmptyRuleSet
from app.rule_sets.models import BoardRuleSet, RuleSetWrite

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
        raise EmptyRuleSet("Send the markdown for this board's rule set.")
    result = rule_sets.set_board(tx, board_id, body.markdown, body.hint or "")
    record_event(tx, board_id, actor.id, "board_updated", "updated the board rule set")
    return result
