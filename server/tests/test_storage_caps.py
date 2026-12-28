"""Board storage caps and the field lengths that keep unbounded writes out."""

import pytest

from app.boards import service as boards
from app.boards.models import BoardPatch, Label
from app.cards import service as cards
from app.cards.models import CardCreate
from app.db import Database
from app.errors import AppError
from app.keys import service as keys
from app.limits import LABEL_NAME_MAX, MODULE_NAME_MAX
from app.plans import service as plans
from app.plans.models import StackItem
from tests.conftest import World


def test_board_cap(db: Database, world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(boards, "MAX_BOARDS_PER_USER", 1)
    with pytest.raises(AppError) as error, db.transaction() as tx:
        boards.create_board(tx, world.user_id, world.actor_id, "Another", "warm")
    assert error.value.code == "limit_reached"


def test_card_cap(db: Database, world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cards, "MAX_CARDS_PER_BOARD", 2)
    with pytest.raises(AppError) as error, db.transaction() as tx:
        cards.create_card(tx, world.board_id, world.actor_id, CardCreate(title="Third"))
    assert error.value.code == "limit_reached"


def test_plan_version_cap(db: Database, world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(plans, "MAX_PLAN_VERSIONS", 1)
    with pytest.raises(AppError) as error, db.transaction() as tx:
        plans.save_plan(tx, world.board_id, world.actor_id, "# Plan\n\n## Auth\nAgain.\n", "Again", [])
    assert error.value.code == "limit_reached"


def test_key_cap(db: Database, world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(keys, "MAX_KEYS_PER_BOARD", 0)
    with pytest.raises(AppError) as error, db.transaction() as tx:
        keys.create_key(tx, world.board_id, world.actor_id, "Agent", True, [])
    assert error.value.code == "limit_reached"


def test_module_cap_and_name_length(db: Database, world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(boards, "MAX_MODULES_PER_BOARD", 0)
    with pytest.raises(AppError) as error, db.transaction() as tx:
        boards.create_module(tx, world.board_id, world.actor_id, "Auth", "brand")
    assert error.value.code == "limit_reached"
    with pytest.raises(AppError) as long_name, db.transaction() as tx:
        boards.create_module(tx, world.board_id, world.actor_id, "m" * (MODULE_NAME_MAX + 1), "brand")
    assert long_name.value.code == "too_long"


def test_label_cap_and_name_length(db: Database, world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(boards, "MAX_LABELS_PER_BOARD", 2)
    labels = [
        Label(id=world.labels["design"], name="design", color="purple"),
        Label(id=world.labels["dev"], name="dev", color="blue"),
        Label(id="new", name="ops", color="green"),
    ]
    with pytest.raises(AppError) as error, db.transaction() as tx:
        boards.update_board(tx, world.board_id, world.user_id, world.actor_id, BoardPatch(labels=labels))
    assert error.value.code == "limit_reached"
    too_long = Label.model_construct(id=world.labels["design"], name="n" * (LABEL_NAME_MAX + 1), color="purple")
    with pytest.raises(AppError) as long_name, db.transaction() as tx:
        boards.update_board(
            tx, world.board_id, world.user_id, world.actor_id,
            BoardPatch.model_construct(labels=[too_long], _fields_set={"labels"}),
        )
    assert long_name.value.code == "invalid_field"


def test_board_patch_name_and_stack_fields_are_capped(db: Database, world: World) -> None:
    with pytest.raises(AppError) as name_error, db.transaction() as tx:
        boards.update_board(
            tx, world.board_id, world.user_id, world.actor_id,
            BoardPatch.model_construct(name="b" * 101, _fields_set={"name"}),
        )
    assert name_error.value.code == "too_long"
    with pytest.raises(AppError) as stack_error, db.transaction() as tx:
        plans.save_plan(
            tx, world.board_id, world.actor_id, "# Plan\n\n## Auth\nSign in.\n", "Stack",
            [StackItem.model_construct(name="n" * 201, category="db")],
        )
    assert stack_error.value.code == "too_long"
