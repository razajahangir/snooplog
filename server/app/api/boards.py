"""REST routes for boards, labels (inside the board), modules, the trail and actors."""

from typing import Annotated

from fastapi import APIRouter, Header

from app.auth import CurrentActor, CurrentUser, Transaction
from app.db import now
from app.models import Actor, AppError, Board, BoardCreate, BoardPatch, Module, ModuleCreate, TrailEvent
from app.services import boards

router = APIRouter(prefix="/api", tags=["boards"])


@router.get("/boards")
def list_boards(user: CurrentUser, tx: Transaction) -> list[Board]:
    return boards.list_boards(tx, user.id)


@router.get("/boards/{board_id}")
def get_board(board_id: str, user: CurrentUser, tx: Transaction) -> Board:
    return boards.get_board(tx, board_id, user.id)


@router.post("/boards", status_code=201)
def create_board(
    body: BoardCreate,
    user: CurrentUser,
    actor: CurrentActor,
    tx: Transaction,
    idempotency_key: Annotated[str | None, Header(max_length=100)] = None,
) -> Board:
    """Send the same `Idempotency-Key` again and you get the first board back, not a second one."""
    if idempotency_key:
        # Claim the key first so parallel creates cannot insert two boards for one key.
        claimed = tx.run(
            """INSERT OR IGNORE INTO idempotency_keys (user_id, key, resource_id, created_at)
               VALUES (:u, :k, '', :c)""",
            u=user.id, k=idempotency_key, c=now(),
        )
        if claimed == 0:
            seen = tx.one(
                "SELECT resource_id FROM idempotency_keys WHERE user_id = :u AND key = :k",
                u=user.id, k=idempotency_key,
            )
            if seen and seen["resource_id"]:
                return boards.get_board(tx, seen["resource_id"], user.id)
            raise AppError("conflict", "A board create with this Idempotency-Key is already in progress.", 409)
    board = boards.create_board(tx, user.id, actor.id, body.name, body.background)
    if idempotency_key:
        tx.run(
            "UPDATE idempotency_keys SET resource_id = :r WHERE user_id = :u AND key = :k",
            u=user.id, k=idempotency_key, r=board.id,
        )  # fmt: skip
    return board


@router.patch("/boards/{board_id}")
def update_board(board_id: str, body: BoardPatch, user: CurrentUser, actor: CurrentActor, tx: Transaction) -> Board:
    return boards.update_board(tx, board_id, user.id, actor.id, body)


@router.post("/boards/{board_id}/archive")
def archive_board(board_id: str, user: CurrentUser, actor: CurrentActor, tx: Transaction) -> Board:
    return boards.set_archived(tx, board_id, user.id, actor.id, True)


@router.post("/boards/{board_id}/unarchive")
def unarchive_board(board_id: str, user: CurrentUser, actor: CurrentActor, tx: Transaction) -> Board:
    return boards.set_archived(tx, board_id, user.id, actor.id, False)


@router.delete("/boards/{board_id}", status_code=204)
def delete_board(board_id: str, user: CurrentUser, tx: Transaction) -> None:
    boards.delete_board(tx, board_id, user.id)


@router.get("/boards/{board_id}/modules")
def list_modules(board_id: str, user: CurrentUser, tx: Transaction) -> list[Module]:
    boards.get_board(tx, board_id, user.id)
    return boards.list_modules(tx, board_id)


@router.post("/boards/{board_id}/modules", status_code=201)
def create_module(board_id: str, body: ModuleCreate, user: CurrentUser, actor: CurrentActor, tx: Transaction) -> Module:
    boards.get_board(tx, board_id, user.id)
    return boards.create_module(tx, board_id, actor.id, body.name, body.color)


@router.delete("/modules/{module_id}", status_code=204)
def delete_module(module_id: str, user: CurrentUser, actor: CurrentActor, tx: Transaction) -> None:
    boards.delete_module(tx, module_id, user.id, actor.id)


@router.get("/boards/{board_id}/events")
def list_events(board_id: str, user: CurrentUser, tx: Transaction) -> list[TrailEvent]:
    boards.get_board(tx, board_id, user.id)
    return boards.list_events(tx, board_id)


@router.get("/actors")
def list_actors(user: CurrentUser, tx: Transaction) -> list[Actor]:
    return boards.list_actors(tx, user.id)
