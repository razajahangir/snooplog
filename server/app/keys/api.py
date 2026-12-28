"""REST routes for API keys. The raw key is returned once, when it is created."""

from fastapi import APIRouter

from app.auth.api import CurrentActor, CurrentUser, Transaction
from app.boards import service as boards
from app.keys import service as keys
from app.keys.models import ApiKey, CreatedKey, KeyCreate, KeyLabels

router = APIRouter(prefix="/api", tags=["keys"])


@router.get("/keys")
def list_keys(user: CurrentUser, tx: Transaction) -> list[ApiKey]:
    return keys.list_keys(tx, user.id)


@router.post("/boards/{board_id}/keys", status_code=201)
def create_key(board_id: str, body: KeyCreate, user: CurrentUser, actor: CurrentActor, tx: Transaction) -> CreatedKey:
    boards.get_board(tx, board_id, user.id)
    return keys.create_key(tx, board_id, actor.id, body.name, body.all_labels, body.label_ids)


@router.post("/keys/{key_id}/revoke")
def revoke_key(key_id: str, user: CurrentUser, actor: CurrentActor, tx: Transaction) -> ApiKey:
    return keys.revoke_key(tx, keys.get_owned_key(tx, key_id, user.id), actor.id)


@router.put("/keys/{key_id}/labels")
def set_key_labels(key_id: str, body: KeyLabels, user: CurrentUser, actor: CurrentActor, tx: Transaction) -> ApiKey:
    key = keys.get_owned_key(tx, key_id, user.id)
    return keys.set_key_labels(tx, key, actor.id, body.all_labels, body.label_ids)


@router.post("/keys/{key_id}/test")
def test_connection(key_id: str, user: CurrentUser, tx: Transaction) -> ApiKey:
    """The "Test connection" button: marks the key as used and writes a connection_tested event."""
    return keys.test_connection(tx, keys.get_owned_key(tx, key_id, user.id))
