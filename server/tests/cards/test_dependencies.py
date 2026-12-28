"""Dependencies between cards: self, cycle, and cross-board waits are refused."""

import pytest

from app.boards import service as boards
from app.cards import service as cards
from app.cards.dependencies import add_dependency
from app.cards.models import CardCreate
from app.db import Database
from app.errors import AppError
from tests.conftest import World

pytestmark = pytest.mark.anyio


def test_a_card_cannot_wait_on_itself(db: Database, world: World) -> None:
    with pytest.raises(AppError) as error, db.transaction() as tx:
        add_dependency(tx, world.card_ids[0], world.card_ids[0], world.actor_id)

    assert error.value.code == "self_dependency"


def test_dependency_cycle_is_rejected(db: Database, world: World) -> None:
    first, second = world.card_ids
    with db.transaction() as tx:
        third = cards.create_card(tx, world.board_id, world.actor_id, CardCreate(title="Third")).id
        add_dependency(tx, first, second, world.actor_id)  # first waits on second
        add_dependency(tx, second, third, world.actor_id)  # second waits on third

    with pytest.raises(AppError) as error, db.transaction() as tx:
        add_dependency(tx, third, first, world.actor_id)  # third waiting on first closes the loop

    assert error.value.code == "dependency_cycle"


def test_dependency_across_boards_is_rejected(db: Database, world: World) -> None:
    with db.transaction() as tx:
        other_board = boards.create_board(tx, world.user_id, world.actor_id, "Other", "mint")
        other_card = cards.create_card(tx, other_board.id, world.actor_id, CardCreate(title="Elsewhere")).id

    with pytest.raises(AppError) as error, db.transaction() as tx:
        add_dependency(tx, world.card_ids[0], other_card, world.actor_id)

    assert error.value.code == "cross_board_dependency"
