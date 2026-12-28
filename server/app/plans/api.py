"""REST routes for plan versions and the technology catalog."""

from fastapi import APIRouter, Query

from app.auth.api import CurrentActor, CurrentUser, Transaction
from app.boards import service as boards
from app.plans import service as plans
from app.plans.models import CatalogTech, Plan, PlanVersionCreate

router = APIRouter(prefix="/api", tags=["plans"])


@router.get("/boards/{board_id}/plan")
def get_plan(board_id: str, user: CurrentUser, tx: Transaction) -> Plan:
    boards.get_board(tx, board_id, user.id)
    return plans.get_plan(tx, board_id)


@router.post("/boards/{board_id}/plan/versions", status_code=201)
def add_plan_version(
    board_id: str, body: PlanVersionCreate, user: CurrentUser, actor: CurrentActor, tx: Transaction
) -> int:
    """Save a new version. Returns its number, like `addPlanVersion` in the frontend."""
    boards.get_board(tx, board_id, user.id)
    return plans.save_plan(tx, board_id, actor.id, body.markdown, body.hint, body.stack)


@router.get("/technologies")
def list_technologies(user: CurrentUser) -> list[CatalogTech]:
    return plans.CATALOG


@router.get("/technologies/search")
def search_technologies(
    user: CurrentUser, query: str = Query("", alias="q"), limit: int = 8
) -> list[CatalogTech]:
    return plans.search_technologies(query, limit)
