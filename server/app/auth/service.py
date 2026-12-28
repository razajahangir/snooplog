"""Sessions, users, and API-key lookup. No FastAPI imports."""

from authlib.integrations.starlette_client import OAuth
from itsdangerous import BadSignature, URLSafeSerializer

from app.auth import queries
from app.auth.errors import (
    EmailUnverified,
    InvalidSessionCookie,
    MissingKey,
    SessionExpired,
    SignInFirst,
    UserHasNoActor,
)
from app.auth.models import Actor, User
from app.config import Settings
from app.db import Tx, new_id, now
from app.keys.models import ApiKey
from app.keys.service import find_active_key, initials_of, row_to_actor

COOKIE_NAME = "sl_session"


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


def actor_for_user(tx: Tx, user_id: str) -> Actor:
    """The signed-in person as an actor, for comments, claims and trail events."""
    row = queries.actor_for_user(tx, user_id)
    if row is None:
        raise UserHasNoActor()
    return row_to_actor(row)


def user_from_cookie(tx: Tx, settings: Settings, cookie: str | None) -> User:
    """Read the session cookie and return the user it belongs to, or raise 401."""
    if not cookie:
        raise SignInFirst()
    try:
        session_id = URLSafeSerializer(settings.secret_key, salt="session").loads(cookie)
    except BadSignature as error:
        raise InvalidSessionCookie() from error
    row = queries.user_for_session(tx, session_id, now())
    if row is None:
        raise SessionExpired()
    return User(id=row["id"], email=row["email"], name=row["name"], avatar_url=row["avatar_url"])


def agent_from_header(tx: Tx, authorization: str | None) -> ApiKey:
    """The API key behind `Authorization: Bearer sl_live_...`. Missing, unknown and revoked keys raise 401."""
    if not authorization or not authorization.startswith("Bearer "):
        raise MissingKey()
    return find_active_key(tx, authorization.removeprefix("Bearer ").strip())


def upsert_user(tx: Tx, email: str, name: str, avatar_url: str | None) -> User:
    """Create the user (and their human actor) on first login, or refresh their name and picture."""
    row = queries.user_id_for_email(tx, email)
    if row is None:
        user_id = new_id()
        queries.insert_user(tx, user_id, email, name, avatar_url)
        queries.insert_human_actor(tx, new_id(), name, initials_of(name), user_id)
    else:
        user_id = row["id"]
        queries.update_user_profile(tx, user_id, name, avatar_url)
    return User(id=user_id, email=email, name=name, avatar_url=avatar_url)


def create_session(tx: Tx, settings: Settings, user_id: str) -> str:
    """Store a session row and return the signed cookie value that points at it."""
    session_id = new_id()
    queries.insert_session(tx, session_id, user_id, now(), now(plus_days=settings.session_days))
    return URLSafeSerializer(settings.secret_key, salt="session").dumps(session_id)


def logout_user(tx: Tx, user_id: str) -> None:
    queries.delete_sessions_for_user(tx, user_id)


def verified_picture(picture: object) -> str | None:
    if picture and str(picture).startswith("https://"):
        return str(picture)
    return None


def require_verified_email(email_verified: object) -> None:
    if email_verified is not True:
        raise EmailUnverified()
