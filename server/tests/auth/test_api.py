"""REST auth: a session is required."""

import httpx
import pytest
from fastapi import FastAPI

from tests.conftest import World

pytestmark = pytest.mark.anyio


async def test_rest_requires_a_session(app: FastAPI, world: World) -> None:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as anonymous:
        response = await anonymous.get("/api/boards")

    assert response.status_code == 401
    assert response.json()["code"] == "unauthorized"


def test_google_login_callback_uses_the_frontend_url(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.auth.api import google_callback_url
    from app.config import load_settings

    monkeypatch.setenv("SECRET_KEY", "test-secret")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    monkeypatch.setenv("FRONTEND_URL", "https://app.snooplog.dev/")
    assert google_callback_url(load_settings()) == "https://app.snooplog.dev/api/auth/callback"


async def test_login_routes_are_rate_limited(client: httpx.AsyncClient) -> None:
    codes = [(await client.get("/api/auth/dev-login")).status_code for _ in range(32)]
    assert codes[-1] == 429
    assert 429 not in codes[:30]
