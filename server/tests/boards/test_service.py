"""Board label updates, git remote validation, and module/label cascade."""

import socket
from collections.abc import Callable

import pytest

from app.auth import service as auth
from app.boards import service as boards
from app.boards.models import BoardPatch, Label
from app.cards import service as cards
from app.cards.models import CardPatch
from app.db import Database
from app.errors import AppError
from app.keys.models import ApiKey
from tests.conftest import World

pytestmark = pytest.mark.anyio

MakeKey = Callable[..., tuple[str, ApiKey]]


def _public_addrinfo(host: str, *args: object, **kwargs: object) -> list[tuple[object, ...]]:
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
        victim_actor = tx.one("SELECT id FROM actors WHERE user_id = :user_id", user_id=victim.id)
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
    monkeypatch.setattr(socket, "getaddrinfo", _public_addrinfo)
    # Literal IPs / localhost must still be blocked even if DNS is mocked for names.
    if "localhost" in remote:
        monkeypatch.setattr(
            socket,
            "getaddrinfo",
            lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))],
        )
    with pytest.raises(AppError) as error, db.transaction() as tx:
        boards.update_board(
            tx, world.board_id, world.user_id, world.actor_id, BoardPatch(git_remote=remote)
        )
    assert error.value.code == "invalid_remote"


def test_public_https_git_remote_is_accepted(
    db: Database, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(socket, "getaddrinfo", _public_addrinfo)
    with db.transaction() as tx:
        board = boards.update_board(
            tx,
            world.board_id,
            world.user_id,
            world.actor_id,
            BoardPatch(git_remote="https://example.com/org/repo.git"),
        )
    assert board.git_remote == "https://example.com/org/repo.git"


def test_board_patch_rejects_bad_background(db: Database, world: World) -> None:
    with pytest.raises(AppError) as error, db.transaction() as tx:
        boards.update_board(
            tx,
            world.board_id,
            world.user_id,
            world.actor_id,
            BoardPatch(background_image="http://evil/x"),
        )
    assert error.value.code == "invalid_background"


def test_removing_a_label_removes_it_from_cards_and_key_scopes(db: Database, world: World, make_key: MakeKey) -> None:
    _, key = make_key("Dev", label_names=["dev"])
    dev = Label(id=world.labels["dev"], name="dev", color="blue")
    design = Label(id=world.labels["design"], name="design", color="purple")
    with db.transaction() as tx:
        cards.update_card(tx, world.card_ids[0], world.actor_id, CardPatch(labels=[dev]))

    with db.transaction() as tx:
        boards.update_board(tx, world.board_id, world.user_id, world.actor_id, BoardPatch(labels=[design]))

    with db.transaction() as tx:
        assert cards.get_card(tx, world.card_ids[0]).labels == []
        assert tx.all("SELECT * FROM api_key_labels WHERE api_key_id = :key_id", key_id=key.id) == []


def test_deleting_a_module_leaves_its_cards_without_a_module(db: Database, world: World) -> None:
    with db.transaction() as tx:
        module = boards.create_module(tx, world.board_id, world.actor_id, "Auth", "brand")
        cards.update_card(tx, world.card_ids[0], world.actor_id, CardPatch(module_id=module.id))

    with db.transaction() as tx:
        boards.delete_module(tx, module.id, world.user_id, world.actor_id)

    with db.transaction() as tx:
        assert cards.get_card(tx, world.card_ids[0]).module_id is None
