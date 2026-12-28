"""config.py loads `.env` without overriding values already in the environment."""

from pathlib import Path

import pytest

from app.config import _load_dotenv, load_settings


def test_dotenv_fills_missing_keys_and_leaves_existing_ones(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("SECRET_KEY=from-file\nFRONTEND_URL=http://localhost:5173\n", encoding="utf-8")
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.setenv("FRONTEND_URL", "http://already-set")
    _load_dotenv(env_file)
    assert __import__("os").environ["SECRET_KEY"] == "from-file"
    assert __import__("os").environ["FRONTEND_URL"] == "http://already-set"


def test_load_settings_reads_secret_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SECRET_KEY", "test-secret")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    settings = load_settings()
    assert settings.secret_key == "test-secret"
    assert settings.cookie_secure is False
