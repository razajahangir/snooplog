"""Reads every setting from `.env` and the environment. Nothing secret lives in the code."""

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


def _load_dotenv(path: Path = _ENV_FILE) -> None:
    """Fill missing environment variables from `.env`. Already-set values win, so tests stay isolated."""
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if not key or key in os.environ:
            continue
        os.environ[key] = value.strip().strip("'").strip('"')


@dataclass(frozen=True)
class Settings:
    database_url: str  # "file:snooplog.db" for local SQLite, "libsql://..." for Turso
    database_auth_token: str
    secret_key: str  # signs the session cookie and the login state
    google_client_id: str
    google_client_secret: str
    frontend_url: str  # where to send the browser after login, and the CORS origin
    cookie_secure: bool
    session_days: int
    allowed_hosts: tuple[str, ...]  # extra hostnames /mcp accepts (your domain), besides localhost
    sentry_dsn: str  # where errors are reported; empty turns reporting off
    commit: str  # the running git commit, set by Render
    dev_login: bool  # lets anyone sign in as a local test user: never turn this on in production


_WEAK_SECRETS = frozenset({"dev-only-change-me", "test-secret", "changeme", "secret", "change-me"})


def load_settings() -> Settings:
    """Build Settings from `.env` and the environment. Fails early if the secret key is missing."""
    _load_dotenv()
    secret_key = os.environ.get("SECRET_KEY", "")
    cookie_secure = os.environ.get("COOKIE_SECURE", "true").lower() != "false"
    _require_secret_key(secret_key, cookie_secure)
    return Settings(
        database_url=os.environ.get("DATABASE_URL", "file:snooplog.db"),
        database_auth_token=os.environ.get("DATABASE_AUTH_TOKEN", ""),
        secret_key=secret_key,
        google_client_id=os.environ.get("GOOGLE_CLIENT_ID", ""),
        google_client_secret=os.environ.get("GOOGLE_CLIENT_SECRET", ""),
        frontend_url=os.environ.get("FRONTEND_URL", "http://localhost:5173").rstrip("/"),
        cookie_secure=cookie_secure,
        session_days=int(os.environ.get("SESSION_DAYS", "30")),
        allowed_hosts=_allowed_hosts(cookie_secure),
        sentry_dsn=os.environ.get("SENTRY_DSN", ""),
        commit=os.environ.get("RENDER_GIT_COMMIT", "unknown"),
        dev_login=os.environ.get("DEV_LOGIN", "false").lower() == "true",
    )


def _require_secret_key(secret_key: str, cookie_secure: bool) -> None:
    """Local short secrets stay allowed. Production refuses short or example values."""
    if not secret_key:
        raise RuntimeError("SECRET_KEY is not set. See .env.example.")
    if not cookie_secure:
        return
    weak = secret_key in _WEAK_SECRETS or secret_key.startswith("dev-only")
    if len(secret_key) < 32 or weak:
        raise RuntimeError("SECRET_KEY must be at least 32 random characters when COOKIE_SECURE is true.")


def _hostname(value: str) -> str:
    """Turn a hostname or URL into a bare hostname."""
    text = value.strip()
    if "://" in text:
        return urlparse(text).hostname or ""
    return text.split("/")[0].split(":")[0]


def _allowed_hosts(cookie_secure: bool) -> tuple[str, ...]:
    """Hosts the API and /mcp accept. Production always includes the live Snooplog names."""
    hosts = [_hostname(part) for part in os.environ.get("ALLOWED_HOSTS", "").split(",")]
    names = [host for host in hosts if host]
    if cookie_secure:
        for host in ("api.snooplog.dev", "app.snooplog.dev"):
            if host not in names:
                names.append(host)
    return tuple(names)
