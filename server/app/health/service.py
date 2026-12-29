"""One small database query, remembered for a few seconds so that health checks cannot load the database."""

import asyncio
import logging
import time

from starlette.concurrency import run_in_threadpool

from app.db import Database

log = logging.getLogger("snooplog.health")

CACHE_SECONDS = 10
TIMEOUT_SECONDS = 5


class DatabaseCheck:
    def __init__(self, db: Database) -> None:
        self._db = db
        self._lock = asyncio.Lock()
        self._checked_at: float | None = None
        self._works = False

    async def works(self) -> bool:
        async with self._lock:  # requests that arrive together share one query
            if self._checked_at is None or time.monotonic() - self._checked_at >= CACHE_SECONDS:
                self._works = await self._query()
                self._checked_at = time.monotonic()
            return self._works

    async def _query(self) -> bool:
        try:
            await asyncio.wait_for(run_in_threadpool(self._read_one_row), TIMEOUT_SECONDS)
        except Exception as error:  # whatever went wrong, the answer is "not working"
            log.error("Database health check failed: %s", type(error).__name__)
            return False
        return True

    def _read_one_row(self) -> None:
        with self._db.read_transaction() as tx:
            tx.one("SELECT name FROM schema_migrations LIMIT 1")
