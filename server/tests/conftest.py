"""Shared test setup: a fresh app and temporary SQLite file per test, plus a user, a board and agent keys.

(An extra file beyond the planned layout: pytest only shares fixtures between test files through conftest.py.)
"""

import os
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI

from app.auth import service as auth
from app.boards import service as boards
from app.cards import service as cards
from app.cards.models import CardCreate
from app.db import Database
from app.keys import service as keys
from app.keys.models import ApiKey
from app.main import create_app
from app.plans import service as plans
from tests.fake_turso import FakeTurso
from tests.turso_server import delete_everything

# Every test that uses the app runs on a local file and on a fake Turso. With TURSO_TEST_URL set (CI does this),
# also on that server. Use a throwaway one: its tables are dropped before each test.
TURSO_TEST_URL = os.environ.pop("TURSO_TEST_URL", "")
BACKENDS = ["file", "fake_turso", *(["turso_server"] if TURSO_TEST_URL else [])]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(params=BACKENDS)
def database_url(request: pytest.FixtureRequest, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    if request.param == "fake_turso":
        monkeypatch.setattr("app.turso_http.create_http_client", FakeTurso(tmp_path / "turso.db").http_client)
        return "libsql://fake.turso.test"
    if request.param == "turso_server":
        delete_everything(TURSO_TEST_URL)
        return TURSO_TEST_URL
    return f"file:{tmp_path / 'test.db'}"


@pytest.fixture
def app(database_url: str, monkeypatch: pytest.MonkeyPatch) -> FastAPI:
    """The whole app on a throwaway database. Its MCP transport is not running; see `running_app`."""
    monkeypatch.setenv("SECRET_KEY", "test-secret")
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("DATABASE_AUTH_TOKEN", "")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    monkeypatch.setenv("SENTRY_DSN", "")
    monkeypatch.setenv("ALLOWED_HOSTS", "test")  # the test client calls http://test
    return create_app()


@pytest.fixture
async def running_app(app: FastAPI) -> AsyncIterator[FastAPI]:
    """The same app with its startup running, for tests that talk to /mcp."""
    async with app.router.lifespan_context(app):
        yield app


@pytest.fixture
def db(app: FastAPI) -> Database:
    return app.state.db  # type: ignore[no-any-return]


@dataclass
class World:
    """A signed-in user who owns one board that has a plan, two cards and the default labels."""

    user_id: str
    actor_id: str
    board_id: str
    cookie: str
    labels: dict[str, str]  # label name -> label id
    card_ids: list[str]
    section_ids: list[str]


@pytest.fixture
def world(app: FastAPI, db: Database) -> World:
    with db.transaction() as tx:
        user = auth.upsert_user(tx, "dev@example.com", "Dev Person", None)
        actor = tx.one("SELECT id FROM actors WHERE user_id = :user_id", user_id=user.id)
        assert actor is not None
        board = boards.create_board(tx, user.id, actor["id"], "Snooplog MVP", "warm")
        plans.save_plan(tx, board.id, actor["id"], "# Plan\n\n## Auth\nSign in.\n\n## Board\nColumns.\n", "Outline", [])
        sections = sorted(plans.latest_section_ids(tx, board.id))
        labels = {label.name: label.id for label in board.labels}
        card_ids = []
        for title in ("First card", "Second card"):
            data = CardCreate(title=title, lane_id="todo")
            card_ids.append(cards.create_card(tx, board.id, actor["id"], data).id)
        cookie = auth.create_session(tx, app.state.settings, user.id)
    return World(user.id, actor["id"], board.id, cookie, labels, card_ids, sections)


@pytest.fixture
def make_key(db: Database, world: World) -> Callable[..., tuple[str, ApiKey]]:
    """Create an agent key on the board. Returns the raw key and its record."""

    def make(name: str = "Agent", label_names: list[str] | None = None) -> tuple[str, ApiKey]:
        label_ids = [world.labels[label_name] for label_name in label_names or []]
        with db.transaction() as tx:
            created = keys.create_key(tx, world.board_id, world.actor_id, name, label_names is None, label_ids)
        return created.raw, created.key

    return make


@pytest.fixture
async def client(app: FastAPI, world: World) -> AsyncIterator[httpx.AsyncClient]:
    """An HTTP client that is signed in as the world's user."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://test", cookies={"sl_session": world.cookie}
    ) as http_client:
        yield http_client
