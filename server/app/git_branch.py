"""Validate a card's branch name, and optionally check it exists on the board's git remote."""

from __future__ import annotations

import re
import subprocess

from app.models import AppError

# A single git ref (no leading slash, no '..', no spaces). Examples: feat/sl-38, main.
_BRANCH = re.compile(r"^(?!/)(?!.*(?:\.\.|@{|//))[A-Za-z0-9][A-Za-z0-9._/-]{0,198}[A-Za-z0-9]$")


def check_branch_name(name: str) -> None:
    """Refuse names git would not accept as a branch. Empty is allowed (clears the field)."""
    if not name:
        return
    if name.endswith(".lock") or not _BRANCH.fullmatch(name):
        raise AppError(
            "invalid_branch",
            "Branch must be a git ref: letters, digits, '/', '-', '_'; no spaces or '..'.",
            400,
        )


def verify_branch_on_remote(remote: str, name: str) -> None:
    """Ask the remote if `refs/heads/<name>` exists. Does not clone."""
    check_branch_name(name)
    try:
        result = subprocess.run(
            ["git", "ls-remote", "--heads", "--exit-code", remote, f"refs/heads/{name}"],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise AppError("git_unavailable", "Could not check the git remote for that branch.", 502) from error
    if result.returncode != 0:
        raise AppError(
            "unknown_branch",
            f"No branch {name} on the board git remote. Push it first, or pick a name that exists.",
            400,
        )
