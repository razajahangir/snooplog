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


def test_frontend_url_drops_a_trailing_slash(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SECRET_KEY", "test-secret")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    monkeypatch.setenv("FRONTEND_URL", "https://app.snooplog.dev/")
    settings = load_settings()
    assert settings.frontend_url == "https://app.snooplog.dev"


def test_allowed_hosts_accept_urls_and_production_names(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-for-production-mode!!")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    monkeypatch.setenv("ALLOWED_HOSTS", "https://api.snooplog.dev, extra.example")
    settings = load_settings()
    assert settings.allowed_hosts == ("api.snooplog.dev", "extra.example", "app.snooplog.dev")


def test_production_rejects_a_short_or_example_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COOKIE_SECURE", "true")
    monkeypatch.setenv("SECRET_KEY", "test-secret")
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        load_settings()
    monkeypatch.setenv("SECRET_KEY", "dev-only-change-me")
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        load_settings()


def test_local_mode_accepts_a_short_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COOKIE_SECURE", "false")
    monkeypatch.setenv("SECRET_KEY", "test-secret")
    assert load_settings().secret_key == "test-secret"
