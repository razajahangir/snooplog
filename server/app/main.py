"""Creates the FastAPI app: REST under /api, MCP at /mcp, live updates at /api/boards/{id}/stream."""

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from urllib.parse import urlparse

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import auth
from app.api import boards, cards, comments, keys, plans, rule_sets, stream
from app.config import load_settings
from app.db import Database
from app.limits import MAX_BODY_BYTES
from app.mcp.server import create_mcp
from app.models import AppError
from app.ratelimit import RateLimiter

log = logging.getLogger("snooplog")


async def prune_forever(app: FastAPI) -> None:
    """Once at startup, then every hour: drop expired sessions and old idempotency keys."""
    while True:
        try:
            await run_in_threadpool(app.state.db.prune)
        except Exception:
            log.exception("Pruning old rows failed")
        await asyncio.sleep(3600)


def _too_large_response(max_bytes: int) -> JSONResponse:
    return JSONResponse(
        {"code": "too_large", "message": f"Request body must be at most {max_bytes} bytes."},
        status_code=400,
    )


async def _receive_body_capped(request: Request, max_bytes: int) -> bytes | JSONResponse:
    """Read a chunked/unknown-length body, rejecting once it exceeds `max_bytes`.

    uvicorn delivers `http.disconnect` immediately (no await) when the client hangs up.
    That message must end the loop — never `continue` past it, or the worker spins at 100% CPU.
    """
    body = bytearray()
    while True:
        message = await request.receive()
        msg_type = message.get("type")
        if msg_type == "http.disconnect":
            return JSONResponse(
                {
                    "code": "client_disconnected",
                    "message": "Client disconnected before the body finished.",
                },
                status_code=400,
            )
        if msg_type != "http.request":
            # Unknown ASGI type: abort cleanly rather than busy-loop.
            return JSONResponse(
                {
                    "code": "client_disconnected",
                    "message": "Client disconnected before the body finished.",
                },
                status_code=400,
            )
        chunk = message.get("body", b"")
        if chunk:
            body.extend(chunk)
            if len(body) > max_bytes:
                return _too_large_response(max_bytes)
        if not message.get("more_body", False):
            break
    return bytes(body)


def create_app() -> FastAPI:
    """Build the app. Settings come from environment variables."""
    settings = load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        pruner = asyncio.create_task(prune_forever(app))
        async with mcp.session_manager.run():  # the MCP transport needs to be running while we serve
            yield
        pruner.cancel()
        app.state.db.close()

    # Hide OpenAPI in production (secure cookies); keep it for local/test (COOKIE_SECURE=false).
    docs = None if settings.cookie_secure else "/docs"
    app = FastAPI(
        title="Snooplog",
        lifespan=lifespan,
        docs_url=docs,
        redoc_url=None if settings.cookie_secure else "/redoc",
        openapi_url=None if settings.cookie_secure else "/openapi.json",
    )
    app.state.settings = settings
    app.state.db = Database(settings)  # opens the database and applies any new migrations
    app.state.oauth = auth.build_oauth(settings)
    app.state.limiter = RateLimiter()

    # Authlib keeps the short-lived OAuth "state" in a Starlette session cookie during login.
    # The real login session is the separate, server-side one in auth.py.
    app.add_middleware(
        SessionMiddleware, secret_key=settings.secret_key, same_site="lax", https_only=settings.cookie_secure
    )
    app.add_middleware(
        CORSMiddleware, allow_origins=[settings.frontend_url], allow_credentials=True,
        allow_methods=["*"], allow_headers=["*"],
    )  # fmt: skip
    trusted = {"localhost", "127.0.0.1", "test", *settings.allowed_hosts}
    frontend_host = urlparse(settings.frontend_url).hostname
    if frontend_host:
        trusted.add(frontend_host)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=sorted(trusted))

    @app.middleware("http")
    async def protect(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        """Refuse huge bodies (they would hold the database lock) and add the standard browser protections."""
        # Rate-limit /api/ before buffering an unknown-length body (avoids work on floods).
        if request.url.path.startswith("/api/"):
            login = request.url.path.startswith("/api/auth/")
            ip = request.client.host if request.client else "unknown"
            limit, name = (30, "login") if login else (1500, "api")
            if app.state.limiter.hit(f"{name}:{ip}", 60) > limit:
                return JSONResponse(
                    {"code": "rate_limited", "message": "Too many requests. Slow down and try again in a minute."},
                    status_code=429, headers={"Retry-After": "60"},
                )  # fmt: skip

        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            length = request.headers.get("content-length")
            if length and length.isdigit():
                # Fast path: known size — reject before any DB work without replaying the body.
                if int(length) > MAX_BODY_BYTES:
                    return _too_large_response(MAX_BODY_BYTES)
            else:
                # Chunked / missing Content-Length: count bytes while buffering, then replay.
                capped = await _receive_body_capped(request, MAX_BODY_BYTES)
                if isinstance(capped, JSONResponse):
                    return capped
                cached = capped

                async def receive() -> dict[str, object]:
                    nonlocal cached
                    chunk, cached = cached, b""
                    return {"type": "http.request", "body": chunk, "more_body": False}

                request = Request(request.scope, receive)

        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        if settings.cookie_secure:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, error: AppError) -> JSONResponse:
        return JSONResponse({"code": error.code, "message": error.message}, status_code=error.status)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, error: RequestValidationError) -> JSONResponse:
        problems = [f"{'.'.join(str(part) for part in e['loc'][1:])}: {e['msg']}" for e in error.errors()]
        return JSONResponse({"code": "validation_error", "message": "; ".join(problems)}, status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(request: Request, error: StarletteHTTPException) -> JSONResponse:
        # Unknown routes and wrong methods, so even those answer with { code, message }.
        return JSONResponse({"code": "http_error", "message": str(error.detail)}, status_code=error.status_code)

    app.include_router(auth.router)
    for module in (boards, cards, comments, plans, keys, rule_sets, stream):
        app.include_router(module.router)

    mcp = create_mcp(app)
    app.mount("/", mcp.streamable_http_app())  # serves /mcp; mounted last so /api routes win
    return app
