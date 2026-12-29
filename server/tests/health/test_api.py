"""The health check says whether the database works, and gives nothing else away."""

import httpx
import pytest
from fastapi import FastAPI

from app.db import Database

pytestmark = pytest.mark.anyio


@pytest.fixture
async def anonymous(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def test_healthy_without_signing_in(anonymous: httpx.AsyncClient) -> None:
    response = await anonymous.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok", "commit": "unknown"}


async def test_a_broken_database_answers_503_and_is_not_asked_again_at_once(
    anonymous: httpx.AsyncClient, db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[int] = []

    def broken() -> None:
        calls.append(1)
        raise RuntimeError("secret-host.turso.io refused the token")

    monkeypatch.setattr(db, "read_transaction", broken)
    first, second = await anonymous.get("/api/health"), await anonymous.get("/api/health")
    assert first.status_code == second.status_code == 503
    assert first.json() == {"status": "unavailable", "database": "unavailable", "commit": "unknown"}
    assert len(calls) == 1
