"""Rate limits use Cloudflare's connecting IP, not a client-supplied forwarded header."""

from fastapi import FastAPI
from starlette.requests import Request
from starlette.types import Scope

from app.client_ip import client_ip
from app.main import _rate_limit_api


def _request(
    headers: list[tuple[bytes, bytes]] | None = None,
    client: tuple[str, int] | None = ("10.0.0.1", 9),
    path: str = "/api/boards",
) -> Request:
    scope: Scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "headers": headers or [],
        "client": client,
        "server": ("test", 80),
    }
    return Request(scope)


def test_cloudflare_connecting_ip_wins_over_the_socket_peer() -> None:
    request = _request(headers=[(b"cf-connecting-ip", b"203.0.113.8")])
    assert client_ip(request) == "203.0.113.8"


def test_invalid_cloudflare_header_falls_back_to_the_socket_peer() -> None:
    request = _request(headers=[(b"cf-connecting-ip", b"not-an-ip")])
    assert client_ip(request) == "10.0.0.1"


def test_x_forwarded_for_is_ignored() -> None:
    request = _request(headers=[(b"x-forwarded-for", b"203.0.113.8")])
    assert client_ip(request) == "10.0.0.1"


def test_api_rate_limit_keys_on_the_cloudflare_ip(app: FastAPI) -> None:
    limiter = app.state.limiter
    for _ in range(1500):
        limiter.hit("api:203.0.113.8", 60)
    blocked = _rate_limit_api(app, _request(headers=[(b"cf-connecting-ip", b"203.0.113.8")]))
    other = _rate_limit_api(app, _request(headers=[(b"cf-connecting-ip", b"203.0.113.9")]))
    spoofed = _rate_limit_api(
        app,
        _request(headers=[(b"x-forwarded-for", b"203.0.113.8")], client=("198.51.100.4", 9)),
    )
    assert blocked is not None and blocked.status_code == 429
    assert other is None
    assert spoofed is None
