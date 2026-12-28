"""Git remote validation stores monitoring URLs without calling git."""

import socket

import pytest

from app import git_branch


def _public_addrinfo(host: str, *args: object, **kwargs: object) -> list[tuple[object, ...]]:
    """Pretend every hostname resolves to a public address (no real DNS in tests)."""
    del host, args, kwargs
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]


def test_validate_git_remote_does_not_call_git(monkeypatch: pytest.MonkeyPatch) -> None:
    """Storing a remote must never invoke git — monitoring URLs are SSRF-checked only."""
    monkeypatch.setattr(socket, "getaddrinfo", _public_addrinfo)

    def boom(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("git must not be invoked when validating a remote URL")

    monkeypatch.setattr("subprocess.run", boom)
    assert (
        git_branch.validate_git_remote("https://example.com/org/repo.git")
        == "https://example.com/org/repo.git"
    )


def test_verify_branch_on_remote_is_gone() -> None:
    assert not hasattr(git_branch, "verify_branch_on_remote")
