"""The route that deletes the signed-in user's account."""

from fastapi import APIRouter, Request, Response

from app.account import service
from app.auth.api import CurrentUser, Transaction, clear_session_cookie

router = APIRouter(prefix="/api", tags=["account"])


@router.delete("/me", status_code=204)
def delete_account(user: CurrentUser, request: Request, response: Response, tx: Transaction) -> None:
    service.delete_account(tx, user.id)
    clear_session_cookie(response, request.app.state.settings)
