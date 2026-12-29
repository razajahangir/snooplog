"""Lists are read with one query per kind of row, not one per item, and every row lands on the right parent."""

from collections.abc import Callable, Iterator

import pytest

from app.boards import service as boards
from app.cards import agent_cards, dependencies
from app.cards import service as cards
from app.cards.models import AcceptanceItem, CardCreate
from app.db import Database, Tx
from app.keys import service as keys
from app.keys.models import ApiKey
from app.plans import service as plans
from app.plans.models import StackItem
from tests.conftest import World


@pytest.fixture
def statements(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    sent: list[str] = []
    original = Tx.all

    def counted(self: Tx, sql: str, **params: object) -> object:
        sent.append(sql)
        return original(self, sql, **params)

    monkeypatch.setattr(Tx, "all", counted)
    yield sent


def test_card_list_shows_progress_and_waiting_cards(
    db: Database, world: World, make_key: Callable[..., tuple[str, ApiKey]], statements: list[str]
) -> None:
    _, agent = make_key()
    first, second = world.card_ids
    checks = [AcceptanceItem(text="a", done=True), AcceptanceItem(text="b"), AcceptanceItem(text="c")]
    with db.transaction() as tx:
        dependencies.add_dependency(tx, second, first, world.actor_id)
        cards.create_card(
            tx, world.board_id, world.actor_id, CardCreate(title="Checked", lane_id="todo", acceptance=checks)
        )
        statements.clear()
        listed = {item.title: item for item in agent_cards.list_cards_for_agent(tx, agent, None, 25)}
    assert len(statements) == 5
    assert listed["Checked"].checks == "1 of 3"
    assert listed["First card"].checks == "0 of 0"
    assert {title for title, item in listed.items() if item.blocked_by_dependencies} == {"Second card"}


def test_boards_keep_their_own_labels(db: Database, world: World, statements: list[str]) -> None:
    with db.transaction() as tx:
        boards.create_board(tx, world.user_id, world.actor_id, "Second", "warm")
        statements.clear()
        listed = boards.list_boards(tx, world.user_id)
        assert len(statements) == 2
        assert listed == [boards.get_board(tx, board.id, world.user_id) for board in listed]
        assert [len(board.labels) for board in listed] == [2, 2]


def test_keys_keep_their_own_label_scope(
    db: Database, world: World, make_key: Callable[..., tuple[str, ApiKey]], statements: list[str]
) -> None:
    make_key("Everything")
    make_key("Designer", ["design"])
    with db.transaction() as tx:
        statements.clear()
        listed = {key.name: key.label_ids for key in keys.list_keys(tx, world.user_id)}
    assert len(statements) == 2
    assert listed == {"Everything": [], "Designer": [world.labels["design"]]}


def test_plan_versions_keep_their_own_stack(db: Database, world: World, statements: list[str]) -> None:
    stack = [StackItem(name="React", category="Frontend"), StackItem(name="SQLite", category="Database")]
    with db.transaction() as tx:
        plans.save_plan(tx, world.board_id, world.actor_id, "# Plan\n", "stack", stack)
        statements.clear()
        versions = plans.get_plan(tx, world.board_id).versions
    assert len(statements) == 2
    assert [[item.name for item in version.stack] for version in versions] == [[], ["React", "SQLite"]]
