"""REST routes for comments on a card."""

from fastapi import APIRouter

from app.auth.api import CurrentActor, CurrentUser, Transaction
from app.boards import service as boards
from app.cards import service as cards
from app.comments import service as comments
from app.comments.models import Comment, CommentCreate

router = APIRouter(prefix="/api", tags=["comments"])


@router.get("/boards/{board_id}/comments")
def list_board_comments(board_id: str, user: CurrentUser, tx: Transaction) -> list[Comment]:
    boards.get_board(tx, board_id, user.id)
    return comments.list_board_comments(tx, board_id)


@router.get("/cards/{card_id}/comments")
def list_comments(card_id: str, user: CurrentUser, tx: Transaction) -> list[Comment]:
    cards.require_owned_card(tx, card_id, user.id)
    return comments.list_comments(tx, card_id)


@router.post("/cards/{card_id}/comments", status_code=201)
def add_comment(card_id: str, body: CommentCreate, user: CurrentUser, actor: CurrentActor, tx: Transaction) -> Comment:
    cards.require_owned_card(tx, card_id, user.id)
    return comments.add_comment(tx, card_id, actor.id, body.body, body.kind, body.reason)


@router.post("/comments/{comment_id}/resolve")
def resolve_comment(comment_id: str, user: CurrentUser, actor: CurrentActor, tx: Transaction) -> Comment:
    comments.require_owned_comment(tx, comment_id, user.id)
    return comments.resolve_comment(tx, comment_id, actor.id)
