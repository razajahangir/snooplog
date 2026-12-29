"""REST routes for Google login, the session cookie, and the signed-in user."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse
from starlette.concurrency import run_in_threadpool

from app.auth import service
from app.auth.errors import AuthNotFound
from app.auth.models import Actor, User
from app.auth.service import COOKIE_NAME
from app.config import Settings
from app.db import Tx

router = APIRouter()


def get_tx(request: Request) -> Iterator[Tx]:
    """One transaction per request: committed when the route returns, rolled back if it raises."""
    db = request.app.state.db
    # GET requests only read, so they skip the write lock and never queue behind a slow write.
    with db.read_transaction() if request.method in ("GET", "HEAD") else db.transaction() as tx:
        yield tx


# scope="function" commits before the response goes out. The default commits after it, so a failed save looked saved.
Transaction = Annotated[Tx, Depends(get_tx, scope="function")]


def load_user(tx: Tx, request: Request) -> User:
    settings: Settings = request.app.state.settings
    return service.user_from_cookie(tx, settings, request.cookies.get(COOKIE_NAME))


def current_user(request: Request, tx: Transaction) -> User:
    return load_user(tx, request)


def current_actor(user: Annotated[User, Depends(current_user)], tx: Transaction) -> Actor:
    return service.actor_for_user(tx, user.id)


CurrentUser = Annotated[User, Depends(current_user)]
CurrentActor = Annotated[Actor, Depends(current_actor)]


def google_callback_url(settings: Settings) -> str:
    """Google returns to the web app origin, which may proxy /api to this server."""
    return f"{settings.frontend_url}/api/auth/callback"


def _set_session_cookie(response: Response, settings: Settings, cookie: str) -> None:
    response.set_cookie(
        COOKIE_NAME,
        cookie,
        max_age=settings.session_days * 86400,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(COOKIE_NAME, path="/", secure=settings.cookie_secure, httponly=True, samesite="lax")


@router.get("/api/auth/login")
async def login(request: Request) -> Response:
    """Send the browser to Google."""
    settings: Settings = request.app.state.settings
    redirect_uri = google_callback_url(settings)
    response: Response = await request.app.state.oauth.google.authorize_redirect(request, redirect_uri)
    return response


@router.get("/api/auth/callback", name="auth_callback")
async def auth_callback(request: Request) -> Response:
    """Google sends the browser back here. Create the session and return to the web app."""
    settings: Settings = request.app.state.settings
    token = await request.app.state.oauth.google.authorize_access_token(request)
    info = token["userinfo"]
    service.require_verified_email(info.get("email_verified"))
    picture = service.verified_picture(info.get("picture"))

    def save() -> str:
        with request.app.state.db.transaction() as tx:
            user = service.upsert_user(tx, info["email"], info.get("name") or info["email"], picture)
            return service.create_session(tx, settings, user.id)

    cookie = await run_in_threadpool(save)  # off the event loop, see stream.py
    response = RedirectResponse(settings.frontend_url)
    _set_session_cookie(response, settings, cookie)
    return response


@router.get("/api/auth/dev-login")
async def dev_login(request: Request) -> Response:
    """Test sign-in without Google. Only exists when DEV_LOGIN=true, otherwise it is a 404."""
    settings: Settings = request.app.state.settings
    if not settings.dev_login or not settings.frontend_url.startswith(("http://localhost", "http://127.0.0.1")):
        raise AuthNotFound()  # never available on a real domain

    def save() -> str:
        with request.app.state.db.transaction() as tx:
            user = service.upsert_user(tx, "dev@snooplog.local", "Dev User", None)
            return service.create_session(tx, settings, user.id)

    cookie = await run_in_threadpool(save)
    response = RedirectResponse(settings.frontend_url)
    response.set_cookie(
        COOKIE_NAME, cookie, max_age=settings.session_days * 86400, httponly=True,
        secure=settings.cookie_secure, samesite="lax", path="/",
    )  # fmt: skip
    return response


@router.post("/api/auth/logout", status_code=204)
def logout(request: Request, response: Response, tx: Transaction) -> None:
    """Delete the session row and the cookie."""
    settings: Settings = request.app.state.settings
    user = load_user(tx, request)
    service.logout_user(tx, user.id)
    clear_session_cookie(response, settings)


@router.get("/api/me")
def signed_in_user(user: CurrentUser) -> User:
    return user


@router.get("/api/users")
def list_users(user: CurrentUser) -> list[User]:
    """Single user per board in v1, so the only user you can see is you."""
    return [user]
