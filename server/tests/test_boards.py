"""Board label updates and git remote validation (SSRF-safe storage; no ls-remote)."""

import socket

import httpx
import pytest

from app import auth, git_branch
from app.db import Database
from app.models import AppError, BoardPatch, Label
from app.services import boards
from tests.conftest import World

pytestmark = pytest.mark.anyio


def _public_addrinfo(host: str, *args: object, **kwargs: object) -> list:
    """Pretend every hostname resolves to a public address (no real DNS in tests)."""
    del host, args, kwargs
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]



def test_renaming_own_label_by_id_still_works(db: Database, world: World) -> None:
    design_id = world.labels["design"]
    dev_id = world.labels["dev"]
    with db.transaction() as tx:
        updated = boards.update_board(
            tx,
            world.board_id,
            world.user_id,
            world.actor_id,
            BoardPatch(
                labels=[
                    Label(id=design_id, name="ux", color="purple"),
                    Label(id=dev_id, name="dev", color="blue"),
                ]
            ),
        )
    by_id = {label.id: label for label in updated.labels}
    assert by_id[design_id].name == "ux"
    assert by_id[dev_id].name == "dev"
    assert len(updated.labels) == 2


def test_foreign_label_id_does_not_overwrite_another_boards_label(db: Database, world: World) -> None:
    """Attack: PATCH labels with another board's label id must not change that other row."""
    with db.transaction() as tx:
        victim = auth.upsert_user(tx, "label-victim@example.com", "Victim", None)
        victim_actor = tx.one("SELECT id FROM actors WHERE user_id = :u", u=victim.id)
        assert victim_actor is not None
        victim_board = boards.create_board(tx, victim.id, victim_actor["id"], "Victim board", "mint")
        victim_label = next(label for label in victim_board.labels if label.name == "design")
        victim_id = victim_label.id

        attacker_board = boards.update_board(
            tx,
            world.board_id,
            world.user_id,
            world.actor_id,
            BoardPatch(
                labels=[
                    Label(id=victim_id, name="pwned", color="red"),
                    Label(id=world.labels["dev"], name="dev", color="blue"),
                ]
            ),
        )

        still = tx.one("SELECT name, color, board_id FROM labels WHERE id = :id", id=victim_id)
        assert still is not None
        attacker_names = {label.name for label in attacker_board.labels}
        attacker_ids = {label.id for label in attacker_board.labels}

    assert still["name"] == "design"
    assert still["color"] == "purple"
    assert still["board_id"] == victim_board.id
    assert "pwned" in attacker_names
    assert victim_id not in attacker_ids  # foreign id was replaced with a fresh UUID


async def test_rest_patch_foreign_label_id_is_blocked(
    client: httpx.AsyncClient, db: Database, world: World
) -> None:
    with db.transaction() as tx:
        other = boards.create_board(tx, world.user_id, world.actor_id, "Other board", "warm")
        foreign = next(label for label in other.labels if label.name == "design")

    response = await client.patch(
        f"/api/boards/{world.board_id}",
        json={
            "labels": [
                {"id": foreign.id, "name": "pwned", "color": "red"},
                {"id": world.labels["dev"], "name": "dev", "color": "blue"},
            ]
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert all(label["id"] != foreign.id for label in body["labels"])
    assert any(label["name"] == "pwned" for label in body["labels"])

    with db.transaction() as tx:
        still = tx.one("SELECT name, color, board_id FROM labels WHERE id = :id", id=foreign.id)
    assert still is not None
    assert still["name"] == "design"
    assert still["color"] == "purple"
    assert still["board_id"] == other.id


@pytest.mark.parametrize(
    "remote",
    [
        "http://example.com/repo.git",
        "ssh://git@example.com/repo.git",
        "git@github.com:org/repo.git",
        "https://127.0.0.1/repo.git",
        "https://localhost/repo.git",
        "https://169.254.169.254/latest/meta-data",
        "https://192.168.1.10/repo.git",
        "https://10.0.0.5/repo.git",
        "https://172.16.0.1/repo.git",
    ],
)
def test_private_loopback_and_non_https_git_remotes_are_rejected(
    db: Database, world: World, remote: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(git_branch.socket, "getaddrinfo", _public_addrinfo)
    # Literal IPs / localhost must still be blocked even if DNS is mocked for names.
    if "localhost" in remote:
        monkeypatch.setattr(
            git_branch.socket,
            "getaddrinfo",
            lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))],
        )
    with pytest.raises(AppError) as error, db.transaction() as tx:
        boards.update_board(
            tx, world.board_id, world.user_id, world.actor_id, BoardPatch(git_remote=remote)
        )
    assert error.value.code == "invalid_remote"


def test_public_https_git_remote_is_accepted(
    db: Database, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(git_branch.socket, "getaddrinfo", _public_addrinfo)
    with db.transaction() as tx:
        board = boards.update_board(
            tx,
            world.board_id,
            world.user_id,
            world.actor_id,
            BoardPatch(git_remote="https://example.com/org/repo.git"),
        )
    assert board.git_remote == "https://example.com/org/repo.git"


def test_validate_git_remote_does_not_call_git(monkeypatch: pytest.MonkeyPatch) -> None:
    """Storing a remote must never invoke git — monitoring URLs are SSRF-checked only."""
    monkeypatch.setattr(git_branch.socket, "getaddrinfo", _public_addrinfo)

    def boom(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("git must not be invoked when validating a remote URL")

    monkeypatch.setattr("subprocess.run", boom)
    assert (
        git_branch.validate_git_remote("https://example.com/org/repo.git")
        == "https://example.com/org/repo.git"
    )


def test_verify_branch_on_remote_is_gone() -> None:
    assert not hasattr(git_branch, "verify_branch_on_remote")

