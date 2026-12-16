"""Google login, the session cookie, and API key checks.

Browsers get a signed cookie holding a session id; the session row on the server decides who they are.
Agents send `Authorization: Bearer sl_live_...` instead, checked against the stored key hash.
"""

from collections.abc import Iterator
from typing import Annotated

from authlib.integrations.starlette_client import OAuth
from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse
from itsdangerous import BadSignature, URLSafeSerializer
from starlette.concurrency import run_in_threadpool

from app.config import Settings
from app.db import Tx, new_id, now
from app.models import Actor, ApiKey, AppError, User
from app.services import keys
from app.services.keys import initials_of, row_to_actor

COOKIE_NAME = "sl_session"
router = APIRouter()


def build_oauth(settings: Settings) -> OAuth:
    """Register Google as an OpenID Connect provider."""
    oauth = OAuth()
    oauth.register(
        name="google",
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_kwargs={"scope": "openid email profile"},
    )
    return oauth


# ---- Dependencies the routes use -------------------------------------------------------------------


def get_tx(request: Request) -> Iterator[Tx]:
    """One transaction per request: committed when the route returns, rolled back if it raises."""
    db = request.app.state.db
    # GET requests only read, so they skip the write lock and never queue behind a slow write.
    with db.read_transaction() if request.method in ("GET", "HEAD") else db.transaction() as tx:
        yield tx


Transaction = Annotated[Tx, Depends(get_tx)]


def current_user(request: Request, tx: Transaction) -> User:
    return load_user(tx, request)


def current_actor(user: Annotated[User, Depends(current_user)], tx: Transaction) -> Actor:
    """The signed-in person as an actor, for comments, claims and trail events."""
    row = tx.one("SELECT * FROM actors WHERE user_id = :u", u=user.id)
    if row is None:
        raise AppError("unauthorized", "This user has no actor.", 401)
    return row_to_actor(row)


CurrentUser = Annotated[User, Depends(current_user)]
CurrentActor = Annotated[Actor, Depends(current_actor)]


def load_user(tx: Tx, request: Request) -> User:
    """Read the session cookie and return the user it belongs to, or raise 401."""
    settings: Settings = request.app.state.settings
    cookie = request.cookies.get(COOKIE_NAME)
    if not cookie:
        raise AppError("unauthorized", "Sign in first.", 401)
    try:
        session_id = URLSafeSerializer(settings.secret_key, salt="session").loads(cookie)
    except BadSignature as error:
        raise AppError("unauthorized", "Invalid session cookie.", 401) from error
    row = tx.one(
        """SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id
           WHERE s.id = :id AND s.expires_at > :now""",
        id=session_id, now=now(),
    )  # fmt: skip
    if row is None:
        raise AppError("unauthorized", "Your session has expired. Sign in again.", 401)
    return User(id=row["id"], email=row["email"], name=row["name"], avatar_url=row["avatar_url"])


def agent_from_header(tx: Tx, authorization: str | None) -> ApiKey:
    """The API key behind `Authorization: Bearer sl_live_...`. Missing, unknown and revoked keys raise 401."""
    if not authorization or not authorization.startswith("Bearer "):
        raise AppError("missing_key", "Send your key as `Authorization: Bearer sl_live_...`.", 401)
    return keys.find_active_key(tx, authorization.removeprefix("Bearer ").strip())


# ---- Sessions ---------------------------------------------------------------------------------------


def upsert_user(tx: Tx, email: str, name: str, avatar_url: str | None) -> User:
    """Create the user (and their human actor) on first login, or refresh their name and picture."""
    row = tx.one("SELECT id FROM users WHERE email = :e", e=email)
    if row is None:
        user_id = new_id()
        tx.run(
            "INSERT INTO users (id, email, name, avatar_url) VALUES (:id, :e, :n, :a)",
            id=user_id, e=email, n=name, a=avatar_url,
        )  # fmt: skip
        tx.run(
            "INSERT INTO actors (id, name, kind, initials, user_id) VALUES (:id, :n, 'human', :i, :u)",
            id=new_id(), n=name, i=initials_of(name), u=user_id,
        )  # fmt: skip
    else:
        user_id = row["id"]
        tx.run("UPDATE users SET name = :n, avatar_url = :a WHERE id = :id", n=name, a=avatar_url, id=user_id)
    return User(id=user_id, email=email, name=name, avatar_url=avatar_url)


def create_session(tx: Tx, settings: Settings, user_id: str) -> str:
    """Store a session row and return the signed cookie value that points at it."""
    session_id = new_id()
    tx.run(
        "INSERT INTO sessions (id, user_id, created_at, expires_at) VALUES (:id, :u, :c, :e)",
        id=session_id, u=user_id, c=now(), e=now(plus_days=settings.session_days),
    )  # fmt: skip
    return URLSafeSerializer(settings.secret_key, salt="session").dumps(session_id)


# ---- Routes ----------------------------------------------------------------------------------------


@router.get("/api/auth/login")
async def login(request: Request) -> Response:
    """Send the browser to Google."""
    redirect_uri = str(request.url_for("auth_callback"))
    response: Response = await request.app.state.oauth.google.authorize_redirect(request, redirect_uri)
    return response


@router.get("/api/auth/callback", name="auth_callback")
async def auth_callback(request: Request) -> Response:
    """Google sends the browser back here. Create the session and return to the web app."""
    settings: Settings = request.app.state.settings
    token = await request.app.state.oauth.google.authorize_access_token(request)
    info = token["userinfo"]
    if info.get("email_verified") is False:
        raise AppError("email_unverified", "Sign in with a verified Google email address.", 403)
    picture = info.get("picture")
    if picture and not str(picture).startswith("https://"):
        picture = None

    def save() -> str:
        with request.app.state.db.transaction() as tx:
            user = upsert_user(tx, info["email"], info.get("name") or info["email"], picture)
            return create_session(tx, settings, user.id)

    cookie = await run_in_threadpool(save)  # off the event loop, see stream.py
    response = RedirectResponse(settings.frontend_url)
    response.set_cookie(
        COOKIE_NAME, cookie, max_age=settings.session_days * 86400, httponly=True,
        secure=settings.cookie_secure, samesite="lax", path="/",
    )  # fmt: skip
    return response


@router.get("/api/auth/dev-login")
async def dev_login(request: Request) -> Response:
    """Test sign-in without Google. Only exists when DEV_LOGIN=true, otherwise it is a 404."""
    settings: Settings = request.app.state.settings
    if not settings.dev_login or not settings.frontend_url.startswith(("http://localhost", "http://127.0.0.1")):
        raise AppError("not_found", "Not found.", 404)  # never available on a real domain

    def save() -> str:
        with request.app.state.db.transaction() as tx:
            user = upsert_user(tx, "dev@snooplog.local", "Dev User", None)
            return create_session(tx, settings, user.id)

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
    tx.run("DELETE FROM sessions WHERE user_id = :u", u=user.id)
    response.delete_cookie(
        COOKIE_NAME, path="/", secure=settings.cookie_secure, httponly=True, samesite="lax"
    )


@router.get("/api/me")
def me(user: CurrentUser) -> User:
    return user


@router.get("/api/users")
def list_users(user: CurrentUser) -> list[User]:
    """Single user per board in v1, so the only user you can see is you."""
    return [user]
