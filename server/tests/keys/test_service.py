"""API keys: the raw value is never stored."""

from collections.abc import Callable

import pytest

from app.db import Database
from app.keys.models import ApiKey
from tests.conftest import World

pytestmark = pytest.mark.anyio

MakeKey = Callable[..., tuple[str, ApiKey]]


async def test_the_raw_key_is_never_stored(db: Database, world: World, make_key: MakeKey) -> None:
    raw, key = make_key()

    with db.transaction() as tx:
        row = tx.one("SELECT key_hash, last4 FROM api_keys WHERE id = :id", id=key.id)

    assert row is not None
    assert raw not in row["key_hash"]
    assert row["last4"] == raw[-4:]
    assert raw.startswith("sl_live_") and len(raw) == len("sl_live_") + 32
