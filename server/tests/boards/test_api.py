"""REST routes for boards."""

import httpx
import pytest

from app.boards import service as boards
from app.db import Database
from tests.conftest import World

pytestmark = pytest.mark.anyio


async def test_rest_patch_foreign_label_id_is_blocked(
    client: httpx.AsyncClient, db: Database, world: World
) -> None:
    with db.transaction() as tx:
        other = boards.create_board(tx, world.user_id, world.actor_id, "Other board", "warm")
        foreign = next(label for label in other.labels if label.name == "design")

    response = await client.patch(
        f"/api/boards/{world.board_id}",
        json={
            "labels": [
                {"id": foreign.id, "name": "pwned", "color": "red"},
                {"id": world.labels["dev"], "name": "dev", "color": "blue"},
            ]
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert all(label["id"] != foreign.id for label in body["labels"])
    assert any(label["name"] == "pwned" for label in body["labels"])

    with db.transaction() as tx:
        still = tx.one("SELECT name, color, board_id FROM labels WHERE id = :id", id=foreign.id)
    assert still is not None
    assert still["name"] == "design"
    assert still["color"] == "purple"
    assert still["board_id"] == other.id


async def test_rest_hides_boards_owned_by_someone_else(client: httpx.AsyncClient, db: Database, world: World) -> None:
    with db.transaction() as tx:
        tx.run("INSERT INTO users (id, email, name) VALUES ('u2', 'other@example.com', 'Other')")
        tx.run("UPDATE boards SET owner_id = 'u2' WHERE id = :board_id", board_id=world.board_id)

    response = await client.get(f"/api/boards/{world.board_id}")

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"
