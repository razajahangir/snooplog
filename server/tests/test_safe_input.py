"""LLM/agent input verification: scripts, null bytes, and extreme nesting."""

import pytest

from app.db import Database
from app.models import AppError, CardCreate, CardPatch, CommentCreate, PlanVersionCreate
from app.safe_input import (
    MAX_INPUT_DEPTH,
    check_safe_depth,
    check_safe_text,
    require_safe_payload,
    require_safe_text,
)
from app.services import cards, comments, plans
from tests.conftest import World

pytestmark = pytest.mark.anyio


def test_null_byte_in_text_is_rejected() -> None:
    with pytest.raises(ValueError, match="null"):
        check_safe_text("hello\x00world", "Field")
    with pytest.raises(AppError) as error:
        require_safe_text("hello\x00world", "Field")
    assert error.value.code == "unsafe_input"
    assert error.value.status == 400


@pytest.mark.parametrize(
    "payload",
    [
        "<script>alert(1)</script>",
        "Click <SCRIPT src=x></SCRIPT>",
        'Hello <img src=x onerror="alert(1)">',
        "go javascript:alert(1)",
        '<div onclick="steal()">x</div>',
        "<iframe src=evil>",
    ],
)
def test_script_and_handler_patterns_are_rejected(payload: str) -> None:
    with pytest.raises(ValueError, match="script|event-handler|disallowed"):
        check_safe_text(payload, "Field")
    with pytest.raises(AppError) as error:
        require_safe_text(payload, "Field")
    assert error.value.code == "unsafe_input"


def test_safe_markdown_is_allowed() -> None:
    check_safe_text("# Title\n\nUse `npm install` and https://example.com\n", "Plan")


def test_extreme_nesting_is_rejected() -> None:
    nested: object = "leaf"
    for _ in range(MAX_INPUT_DEPTH + 2):
        nested = [nested]
    with pytest.raises(ValueError, match="nested too deeply"):
        check_safe_depth(nested, max_depth=MAX_INPUT_DEPTH)
    with pytest.raises(AppError) as error:
        require_safe_payload(nested, max_depth=MAX_INPUT_DEPTH)
    assert error.value.code == "unsafe_input"


def test_nesting_at_limit_is_allowed() -> None:
    nested: object = "ok"
    for _ in range(MAX_INPUT_DEPTH):
        nested = {"k": nested}
    check_safe_depth(nested, max_depth=MAX_INPUT_DEPTH)


def test_service_rejects_script_in_plan_markdown(db: Database, world: World) -> None:
    with pytest.raises(AppError) as error, db.transaction() as tx:
        plans.save_plan(tx, world.board_id, world.actor_id, "# X\n<script>x</script>\n", "hint", [])
    assert error.value.code == "unsafe_input"


def test_service_rejects_null_byte_in_comment(db: Database, world: World) -> None:
    with pytest.raises(AppError) as error, db.transaction() as tx:
        comments.add_comment(tx, world.card_ids[0], world.actor_id, "bad\x00comment", "message", None)
    assert error.value.code == "unsafe_input"


def test_service_rejects_script_in_card_description(db: Database, world: World) -> None:
    data = CardCreate.model_construct(
        title="T",
        description='<img onerror="x" src=x>',
        _fields_set={"title", "description"},
    )
    with pytest.raises(AppError) as error, db.transaction() as tx:
        cards.create_card(tx, world.board_id, world.actor_id, data)
    assert error.value.code == "unsafe_input"


def test_service_rejects_deeply_nested_payload() -> None:
    nested: object = "x"
    for _ in range(MAX_INPUT_DEPTH + 3):
        nested = [nested]
    with pytest.raises(AppError) as error:
        require_safe_payload(nested, label="Acceptance")
    assert error.value.code == "unsafe_input"


def test_pydantic_request_models_reject_scripts() -> None:
    with pytest.raises(Exception):
        CommentCreate(body="<script>x</script>")
    with pytest.raises(Exception):
        PlanVersionCreate(markdown="javascript:alert(1)", hint="h", stack=[])
    with pytest.raises(Exception):
        CardCreate(title="ok", description="<script>x</script>")
