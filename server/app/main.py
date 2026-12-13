"""Creates the FastAPI app: REST under /api, MCP at /mcp, live updates at /api/boards/{id}/stream."""

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from app import auth
from app.api import boards, cards, comments, keys, plans, stream
from app.config import load_settings
from app.db import Database
from app.mcp.server import create_mcp
from app.models import AppError
from app.ratelimit import RateLimiter

log = logging.getLogger("snooplog")

MAX_BODY_BYTES = 6_000_000  # a plan or card is text; the biggest thing sent is a resized background image


async def prune_forever(app: FastAPI) -> None:
    """Once at startup, then every hour: drop expired sessions and old idempotency keys."""
    while True:
        try:
            await run_in_threadpool(app.state.db.prune)
        except Exception:
            log.exception("Pruning old rows failed")
        await asyncio.sleep(3600)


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

    app = FastAPI(title="Snooplog", lifespan=lifespan)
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

    @app.middleware("http")
    async def protect(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        """Refuse huge bodies (they would hold the database lock) and add the standard browser protections."""
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > MAX_BODY_BYTES:
            return JSONResponse({"code": "too_large", "message": "Request is too large."}, status_code=413)
        if request.url.path.startswith("/api/"):
            # Login routes are tight (they are what an attacker hammers); the rest is generous for a busy page.
            login = request.url.path.startswith("/api/auth/")
            ip = request.client.host if request.client else "unknown"
            limit, name = (30, "login") if login else (1500, "api")
            if app.state.limiter.hit(f"{name}:{ip}", 60) > limit:
                return JSONResponse(
                    {"code": "rate_limited", "message": "Too many requests. Slow down and try again in a minute."},
                    status_code=429, headers={"Retry-After": "60"},
                )  # fmt: skip
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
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
    for module in (boards, cards, comments, plans, keys, stream):
        app.include_router(module.router)

    mcp = create_mcp(app)
    app.mount("/", mcp.streamable_http_app())  # serves /mcp; mounted last so /api routes win
    return app
