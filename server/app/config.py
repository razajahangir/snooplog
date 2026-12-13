"""Reads every setting from environment variables. Nothing secret lives in the code."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str  # "file:snooplog.db" for local SQLite, "libsql://..." for Turso
    database_auth_token: str
    replica_path: str  # local copy of the Turso database (only used for libsql:// urls)
    secret_key: str  # signs the session cookie and the login state
    google_client_id: str
    google_client_secret: str
    frontend_url: str  # where to send the browser after login, and the CORS origin
    cookie_secure: bool
    session_days: int
    allowed_hosts: tuple[str, ...]  # extra hostnames /mcp accepts (your domain), besides localhost
    dev_login: bool  # lets anyone sign in as a local test user: never turn this on in production


def load_settings() -> Settings:
    """Build Settings from the environment. Fails early if the secret key is missing."""
    secret_key = os.environ.get("SECRET_KEY", "")
    if not secret_key:
        raise RuntimeError("SECRET_KEY is not set. See .env.example.")
    return Settings(
        database_url=os.environ.get("DATABASE_URL", "file:snooplog.db"),
        database_auth_token=os.environ.get("DATABASE_AUTH_TOKEN", ""),
        replica_path=os.environ.get("REPLICA_PATH", "turso-replica.db"),
        secret_key=secret_key,
        google_client_id=os.environ.get("GOOGLE_CLIENT_ID", ""),
        google_client_secret=os.environ.get("GOOGLE_CLIENT_SECRET", ""),
        frontend_url=os.environ.get("FRONTEND_URL", "http://localhost:5173"),
        cookie_secure=os.environ.get("COOKIE_SECURE", "true").lower() != "false",
        session_days=int(os.environ.get("SESSION_DAYS", "30")),
        allowed_hosts=tuple(h.strip() for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h.strip()),
        dev_login=os.environ.get("DEV_LOGIN", "false").lower() == "true",
    )
