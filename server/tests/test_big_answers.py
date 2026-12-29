"""Turso refuses answers above 10 MB. An account that has more than that must still load."""

from app.boards import service as boards
from app.boards.models import BoardPatch
from app.db import Database
from app.limits import PLAN_MARKDOWN_MAX
from app.plans import queries as plan_queries
from app.plans import service as plans
from tests.conftest import World


def test_pages_return_every_row_once_and_in_order(db: Database) -> None:
    with db.transaction() as tx:
        tx.run("CREATE TABLE numbers (n INTEGER)")
        for number in range(10):
            tx.defer("INSERT INTO numbers VALUES (:n)", n=number)
        for page_size in (3, 5, 10, 50):
            rows = tx.all_in_pages(page_size, "SELECT n FROM numbers WHERE n >= :low ORDER BY n", low=1)
            assert [row["n"] for row in rows] == list(range(1, 10))
        tx.run("DROP TABLE numbers")


def test_boards_with_large_background_images_load(db: Database, world: World) -> None:
    image = "data:image/png;base64," + "A" * 1_900_000
    with db.transaction() as tx:
        for number in range(6):
            board = boards.create_board(tx, world.user_id, world.actor_id, f"Board {number}", "warm")
            boards.update_board(tx, board.id, world.user_id, world.actor_id, BoardPatch(background_image=image))
    with db.read_transaction() as tx:
        listed = boards.list_boards(tx, world.user_id)
    assert [board.background_image for board in listed] == [None, *[image] * 6]


def test_a_long_plan_history_loads(db: Database, world: World) -> None:
    markdown = "x" * PLAN_MARKDOWN_MAX
    with db.transaction() as tx:
        for version in range(2, 122):
            plan_queries.insert_plan_version(tx, world.board_id, version, world.actor_id, "", markdown, "now")
    with db.read_transaction() as tx:
        assert [item.version for item in plans.get_plan(tx, world.board_id).versions] == list(range(1, 122))
