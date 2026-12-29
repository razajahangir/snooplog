"""Saving to Turso: all or nothing, and never reported as saved unless it was."""

from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from app import turso_http
from app.errors import DatabaseUnavailable, SaveUnconfirmed
from app.turso_http import TursoClient, TursoSqlError
from tests.fake_turso import FakeTurso


@pytest.fixture
def fake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FakeTurso:
    server = FakeTurso(tmp_path / "turso.db")
    monkeypatch.setattr(turso_http, "create_http_client", server.http_client)
    monkeypatch.setattr(turso_http, "BUSY_RETRY_DELAYS", (0.0, 0.0))
    transaction = TursoClient("libsql://fake.turso.test", "").begin()
    transaction.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, body)", [])
    transaction.commit()
    return server


@pytest.fixture
def client(fake: FakeTurso) -> TursoClient:
    return TursoClient("libsql://fake.turso.test", "")


def bodies(client: TursoClient) -> list[object]:
    transaction = client.begin(read_only=True)
    rows = transaction.execute("SELECT body FROM notes ORDER BY id", []).rows
    transaction.rollback()
    return [row[0] for row in rows]


def broken_client(answer: Callable[[httpx.Request], httpx.Response]) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(answer))


def test_values_come_back_unchanged(client: TursoClient) -> None:
    values: list[object] = [None, 2**60, 1.5, "naïve ☕", b"\x00\xff", ""]
    transaction = client.begin()
    for value in values:
        transaction.defer("INSERT INTO notes (body) VALUES (?1)", [value])
    transaction.commit()
    assert bodies(client) == values


def test_deferred_writes_are_visible_to_the_next_read_in_one_request(client: TursoClient, fake: FakeTurso) -> None:
    transaction = client.begin()
    before = fake.requests
    for number in range(20):
        transaction.defer("INSERT INTO notes (body) VALUES (?1)", [number])
    assert transaction.execute("SELECT count(*) FROM notes", []).rows == [(20,)]
    transaction.commit()
    assert fake.requests - before == 2


def test_one_bad_statement_undoes_the_whole_transaction(client: TursoClient) -> None:
    transaction = client.begin()
    transaction.defer("INSERT INTO notes VALUES (1, 'first')", [])
    transaction.defer("INSERT INTO notes VALUES (1, 'duplicate')", [])
    transaction.defer("INSERT INTO notes VALUES (2, 'after the failure')", [])
    with pytest.raises(TursoSqlError):
        transaction.commit()
    transaction.rollback()
    assert bodies(client) == []


def test_nothing_is_saved_after_turso_ends_a_slow_transaction(client: TursoClient, fake: FakeTurso) -> None:
    transaction = client.begin()
    transaction.execute("INSERT INTO notes (body) VALUES ('early')", [])
    fake.end_open_transactions()
    transaction.defer("INSERT INTO notes (body) VALUES ('late')", [])
    with pytest.raises(DatabaseUnavailable):
        transaction.commit()
    assert bodies(client) == []


def test_a_busy_database_is_retried_then_reported(client: TursoClient) -> None:
    holder = client.begin()
    holder.execute("INSERT INTO notes (body) VALUES ('holder')", [])
    with pytest.raises(DatabaseUnavailable):
        client.begin().execute("INSERT INTO notes (body) VALUES ('waiting')", [])
    holder.commit()
    assert bodies(client) == ["holder"]


@pytest.mark.parametrize("status", [None, 502])
def test_a_commit_without_an_answer_is_unconfirmed(
    client: TursoClient, monkeypatch: pytest.MonkeyPatch, status: int | None
) -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        if status is None:
            raise httpx.ReadTimeout("no answer", request=request)
        return httpx.Response(status)

    monkeypatch.setattr(client, "_http", broken_client(answer))
    transaction = client.begin()
    transaction.defer("INSERT INTO notes (body) VALUES ('maybe')", [])
    with pytest.raises(SaveUnconfirmed):
        transaction.commit()


def test_a_refused_connection_means_nothing_was_saved(client: TursoClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    monkeypatch.setattr(client, "_http", broken_client(answer))
    transaction = client.begin()
    transaction.defer("INSERT INTO notes (body) VALUES ('no')", [])
    with pytest.raises(DatabaseUnavailable):
        transaction.commit()
