"""A backup must restore to exactly the same data, and must fail loudly when it cannot."""

import gzip
import os
import stat
import time
from pathlib import Path

import pytest

from app import turso_http
from app.boards import service as boards
from app.boards.models import BoardPatch
from app.config import load_settings
from app.db import Database
from app.turso_http import TursoClient
from scripts import turso_backup
from scripts.turso_backup import BackupFailed, back_up, restore
from tests.conftest import World
from tests.fake_turso import FakeTurso


@pytest.fixture
def live(app: object, database_url: str) -> TursoClient:
    if database_url.startswith("file:"):
        pytest.skip("backups are for Turso")
    return TursoClient(database_url, "")


@pytest.fixture
def empty(live: TursoClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TursoClient:
    monkeypatch.setattr(turso_http, "create_http_client", FakeTurso(tmp_path / "restored.db").http_client)
    return TursoClient("libsql://restored.turso.test", "")


def everything(client: TursoClient) -> dict[str, list[tuple[object, ...]]]:
    transaction = client.begin(read_only=True)
    tables = [row[1] for row in transaction.execute(turso_backup.SCHEMA, []).rows if row[0] == "table"]
    rows = {table: transaction.execute(f'SELECT rowid, * FROM "{table}" ORDER BY rowid', []).rows for table in tables}
    transaction.rollback()
    return rows


def test_a_restored_backup_is_identical_and_usable(
    live: TursoClient, empty: TursoClient, db: Database, world: World, tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(turso_backup, "MAX_PAGE_BYTES", 300)  # so that every table takes several pages
    with db.transaction() as tx:
        image = "data:image/png;base64," + "A" * 5000
        boards.update_board(tx, world.board_id, world.user_id, world.actor_id, BoardPatch(background_image=image))
    backup = back_up(live, tmp_path / "backups", keep_days=30)
    counts = restore(empty, backup)
    assert counts["cards"] == 2
    assert everything(empty) == everything(live)

    monkeypatch.setenv("DATABASE_URL", "libsql://restored.turso.test")
    with Database(load_settings()).read_transaction() as tx:
        assert [board.id for board in boards.list_boards(tx, world.user_id)] == [world.board_id]


def test_backups_are_private_and_old_ones_are_deleted(live: TursoClient, world: World, tmp_path: Path) -> None:
    old, unrelated = tmp_path / "snooplog-20200101T000000Z.db.gz", tmp_path / "holiday.jpg"
    for file in (old, unrelated):
        file.write_text("x")
        os.utime(file, (time.time() - 40 * 86400,) * 2)
    backup = back_up(live, tmp_path, keep_days=30)
    assert stat.S_IMODE(backup.stat().st_mode) == 0o600
    assert not old.exists()
    assert unrelated.exists()
    assert not list(tmp_path.glob(".unfinished-*"))


def test_an_empty_database_is_not_a_backup(empty: TursoClient, tmp_path: Path) -> None:
    with pytest.raises(BackupFailed):
        back_up(empty, tmp_path / "backups", keep_days=30)
    assert list((tmp_path / "backups").iterdir()) == []


def test_restoring_over_existing_data_is_refused(live: TursoClient, world: World, tmp_path: Path) -> None:
    before = everything(live)
    backup = back_up(live, tmp_path, keep_days=30)
    with pytest.raises(BackupFailed, match="not empty"):
        restore(live, backup)
    assert everything(live) == before


def test_a_cut_off_backup_is_refused(live: TursoClient, empty: TursoClient, world: World, tmp_path: Path) -> None:
    backup = back_up(live, tmp_path, keep_days=30)
    backup.write_bytes(backup.read_bytes()[:-2000])
    with pytest.raises((EOFError, gzip.BadGzipFile)):
        restore(empty, backup)
