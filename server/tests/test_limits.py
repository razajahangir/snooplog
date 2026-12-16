"""Shared content size caps and true HTTP body-size enforcement."""

import httpx
import pytest

from app.db import Database
from app.limits import (
    CARD_DESCRIPTION_MAX,
    COMMENT_BODY_MAX,
    MAX_BODY_BYTES,
    PLAN_MARKDOWN_MAX,
    require_max_chars,
)
from app.models import AppError, CardCreate, CardPatch
from app.services import cards, comments, plans
from tests.conftest import World

pytestmark = pytest.mark.anyio


def test_require_max_chars_rejects_oversize() -> None:
    with pytest.raises(AppError) as error:
        require_max_chars("x" * (COMMENT_BODY_MAX + 1), COMMENT_BODY_MAX, "Comment body")
    assert error.value.code == "too_long"
    assert error.value.status == 400
    require_max_chars("ok", COMMENT_BODY_MAX, "Comment body")


def test_oversized_plan_markdown_is_rejected(db: Database, world: World) -> None:
    with pytest.raises(AppError) as error, db.transaction() as tx:
        plans.save_plan(
            tx, world.board_id, world.actor_id, "#" + ("a" * PLAN_MARKDOWN_MAX), "too big", []
        )
    assert error.value.code == "too_long"
    assert "Plan markdown" in error.value.message


def test_oversized_comment_body_is_rejected(db: Database, world: World) -> None:
    with pytest.raises(AppError) as error, db.transaction() as tx:
        comments.add_comment(
            tx, world.card_ids[0], world.actor_id, "c" * (COMMENT_BODY_MAX + 1), "message", None
        )
    assert error.value.code == "too_long"
    assert "Comment body" in error.value.message


def test_oversized_card_description_on_create_is_rejected(db: Database, world: World) -> None:
    # Bypass Pydantic so this asserts the service-layer guard (MCP can skip REST models).
    data = CardCreate.model_construct(
        title="Big",
        description="d" * (CARD_DESCRIPTION_MAX + 1),
        _fields_set={"title", "description"},
    )
    with pytest.raises(AppError) as error, db.transaction() as tx:
        cards.create_card(tx, world.board_id, world.actor_id, data)
    assert error.value.code == "too_long"
    assert "Card description" in error.value.message


def test_oversized_card_description_on_update_is_rejected(db: Database, world: World) -> None:
    patch = CardPatch.model_construct(
        description="d" * (CARD_DESCRIPTION_MAX + 1),
        _fields_set={"description"},
    )
    with pytest.raises(AppError) as error, db.transaction() as tx:
        cards.update_card(tx, world.card_ids[0], world.actor_id, patch)
    assert error.value.code == "too_long"
    assert "Card description" in error.value.message


async def test_rest_rejects_oversized_plan_field(client: httpx.AsyncClient, world: World) -> None:
    response = await client.post(
        f"/api/boards/{world.board_id}/plan/versions",
        json={"markdown": "#" + ("a" * PLAN_MARKDOWN_MAX), "hint": "nope", "stack": []},
    )
    assert response.status_code in (400, 422)
    body = response.json()
    assert body.get("code") in ("too_long", "validation_error")


async def test_rest_rejects_oversized_comment_field(client: httpx.AsyncClient, world: World) -> None:
    response = await client.post(
        f"/api/cards/{world.card_ids[0]}/comments",
        json={"body": "c" * (COMMENT_BODY_MAX + 1), "kind": "message"},
    )
    assert response.status_code in (400, 422)


async def test_rest_rejects_oversized_card_description_field(
    client: httpx.AsyncClient, world: World
) -> None:
    response = await client.patch(
        f"/api/cards/{world.card_ids[0]}",
        json={"description": "d" * (CARD_DESCRIPTION_MAX + 1)},
    )
    assert response.status_code in (400, 422)


async def test_http_body_over_max_bytes_is_rejected_with_400(
    client: httpx.AsyncClient, world: World
) -> None:
    """True byte-count check: Content-Length above the cap never reaches a write transaction."""
    oversized = b"x" * (MAX_BODY_BYTES + 1)
    response = await client.patch(
        f"/api/cards/{world.card_ids[0]}",
        content=oversized,
        headers={"Content-Type": "application/json", "Content-Length": str(len(oversized))},
    )
    assert response.status_code == 400
    assert response.json()["code"] == "too_large"
