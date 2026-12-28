"""Git remote validation stores monitoring URLs without calling git or DNS."""

import socket

import pytest

from app import git_branch
from app.errors import AppError


def test_validate_git_remote_does_not_call_git_or_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    """Storing a remote must never invoke git or resolve the host."""

    def boom(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("git and DNS must not be used when validating a remote URL")

    monkeypatch.setattr("subprocess.run", boom)
    monkeypatch.setattr(socket, "getaddrinfo", boom)
    assert git_branch.validate_git_remote("https://example.com/org/repo.git") == "https://example.com/org/repo.git"


def test_localhost_and_metadata_hosts_are_rejected() -> None:
    for remote in (
        "https://localhost/repo.git",
        "https://metadata.google.internal/computeMetadata/v1/",
        "https://127.0.0.1/repo.git",
    ):
        with pytest.raises(AppError) as error:
            git_branch.validate_git_remote(remote)
        assert error.value.code == "invalid_remote"


def test_git_remote_length_is_capped() -> None:
    remote = "https://example.com/" + ("a" * 500)
    with pytest.raises(AppError) as error:
        git_branch.validate_git_remote(remote)
    assert error.value.code == "invalid_remote"


def test_verify_branch_on_remote_is_gone() -> None:
    assert not hasattr(git_branch, "verify_branch_on_remote")
