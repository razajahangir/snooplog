"""Deleting an account removes everything of that user, and nothing of anyone else."""

from collections.abc import Callable

import httpx
import pytest

from app.auth import service as auth
from app.boards import service as boards
from app.cards import service as cards
from app.cards.claims import claim_card
from app.cards.models import CardCreate
from app.comments.service import add_comment
from app.db import Database, Row
from app.keys import service as keys
from app.keys.models import ApiKey
from app.plans import service as plans
from tests.conftest import World

pytestmark = pytest.mark.anyio


def everything(db: Database) -> dict[str, list[Row]]:
    with db.read_transaction() as tx:
        tables = tx.all(
            """SELECT name FROM sqlite_master WHERE type = 'table'
               AND name NOT LIKE 'sqlite_%' AND name NOT LIKE 'libsql_%' ORDER BY name"""
        )
        return {row["name"]: tx.all(f'SELECT * FROM "{row["name"]}" ORDER BY rowid') for row in tables}


async def test_only_the_deleted_users_rows_disappear(
    client: httpx.AsyncClient, db: Database, world: World, make_key: Callable[..., tuple[str, ApiKey]]
) -> None:
    raw, agent = make_key("Agent", ["design"])
    with db.transaction() as tx:
        cards.move_card(tx, world.card_ids[0], "in_progress", world.actor_id)
        assert claim_card(tx, world.card_ids[0], agent.actor_id)
        add_comment(tx, world.card_ids[0], agent.actor_id, "A question", "message", None)
        add_comment(tx, world.card_ids[0], world.actor_id, "An answer", "message", None)
    created = await client.post(
        "/api/boards", json={"name": "Second", "background": "warm"}, headers={"Idempotency-Key": "once"}
    )
    assert created.status_code == 201
    mine = everything(db)

    with db.transaction() as tx:
        other = auth.upsert_user(tx, "other@example.com", "Other Person", None)
        actor = auth.actor_for_user(tx, other.id)
        board = boards.create_board(tx, other.id, actor.id, "Theirs", "warm")
        plans.save_plan(tx, board.id, actor.id, "# Plan\n", "", [])
        cards.create_card(tx, board.id, actor.id, CardCreate(title="Their card", lane_id="todo"))
        keys.create_key(tx, board.id, actor.id, "Their agent", True, [])
    both = everything(db)

    response = await client.delete("/api/me")

    assert response.status_code == 204
    assert 'sl_session=""' in response.headers["set-cookie"]
    theirs = {table: [row for row in rows if row not in mine[table]] for table, rows in both.items()}
    theirs["schema_migrations"] = mine["schema_migrations"]
    assert everything(db) == theirs
    client.cookies.set("sl_session", world.cookie)
    assert (await client.get("/api/me")).status_code == 401
    with db.transaction() as tx, pytest.raises(Exception, match="key"):
        auth.agent_from_header(tx, f"Bearer {raw}")


async def test_signing_in_is_required(client: httpx.AsyncClient, world: World) -> None:
    client.cookies.clear()
    assert (await client.delete("/api/me")).status_code == 401
