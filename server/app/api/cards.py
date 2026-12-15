"""REST routes for cards and the dependencies between them."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.auth import CurrentActor, CurrentUser, Transaction
from app.models import AppError, Card, CardCreate, CardPatch, ClaimCard, Dependency, MoveCard
from app.services import boards, cards

router = APIRouter(prefix="/api", tags=["cards"])


@router.get("/boards/{board_id}/cards")
def list_cards(board_id: str, user: CurrentUser, tx: Transaction) -> list[Card]:
    boards.get_board(tx, board_id, user.id)
    return cards.list_cards(tx, board_id)


@router.get("/cards/{card_id}")
def get_card(card_id: str, user: CurrentUser, tx: Transaction) -> Card:
    return cards.require_owned_card(tx, card_id, user.id)


@router.post("/boards/{board_id}/cards", status_code=201)
def create_card(board_id: str, body: CardCreate, user: CurrentUser, actor: CurrentActor, tx: Transaction) -> Card:
    boards.get_board(tx, board_id, user.id)
    return cards.create_card(tx, board_id, actor.id, body)


@router.patch("/cards/{card_id}")
def update_card(card_id: str, body: CardPatch, user: CurrentUser, actor: CurrentActor, tx: Transaction) -> Card:
    cards.require_owned_card(tx, card_id, user.id)
    return cards.update_card(tx, card_id, actor.id, body)


@router.post("/cards/{card_id}/move")
def move_card(card_id: str, body: MoveCard, user: CurrentUser, actor: CurrentActor, tx: Transaction) -> Card:
    cards.require_owned_card(tx, card_id, user.id)
    return cards.move_card(tx, card_id, body.lane_id, actor.id, body.index, body.reason)


@router.delete("/cards/{card_id}", status_code=204)
def delete_card(card_id: str, user: CurrentUser, actor: CurrentActor, tx: Transaction) -> None:
    """Delete a Backlog or To do card. Other lanes are refused."""
    cards.require_owned_card(tx, card_id, user.id)
    cards.delete_card(tx, card_id, actor.id)


@router.post("/cards/{card_id}/claim")
def claim_card(card_id: str, body: ClaimCard, user: CurrentUser, actor: CurrentActor, tx: Transaction) -> Card:
    """Claim a card (for the signed-in person), or release it when `actorId` is null."""
    cards.require_owned_card(tx, card_id, user.id)
    if body.actor_id is None:
        return cards.release_card(tx, card_id, actor.id)
    if not cards.may_claim_as(tx, card_id, actor.id, body.actor_id):
        raise AppError("forbidden", "You can only claim a card for yourself or for an agent on this board.", 403)
    if not cards.claim_card(tx, card_id, body.actor_id):
        raise AppError("already_claimed", "Someone else already holds this card.", 409)
    return cards.get_card(tx, card_id)


@router.get("/dependencies")
def list_dependencies(user: CurrentUser, tx: Transaction) -> list[Dependency]:
    return cards.list_dependencies(tx, user.id)


@router.post("/dependencies", status_code=201)
def add_dependency(body: Dependency, user: CurrentUser, actor: CurrentActor, tx: Transaction) -> Dependency:
    cards.require_owned_card(tx, body.card_id, user.id)
    return cards.add_dependency(tx, body.card_id, body.depends_on_card_id, actor.id)


@router.delete("/dependencies", status_code=204)
def remove_dependency(
    card_id: Annotated[str, Query(alias="cardId")],
    depends_on_card_id: Annotated[str, Query(alias="dependsOnCardId")],
    user: CurrentUser, actor: CurrentActor, tx: Transaction,
) -> None:  # fmt: skip
    cards.require_owned_card(tx, card_id, user.id)
    cards.remove_dependency(tx, card_id, depends_on_card_id, actor.id)
