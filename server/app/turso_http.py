"""A small client for Turso's SQL-over-HTTP API (Hrana 3 pipelines). One `TursoTransaction` is one connection.

Every statement runs only if the one before it worked, so a failure can never be followed by a commit.
Turso also ends a transaction that stays open too long. Later statements would then save on their own, one by
one, so each batch first checks that the transaction is still open.
"""

import base64
import logging
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import httpx

from app import request_timings
from app.errors import DatabaseUnavailable, SaveUnconfirmed

log = logging.getLogger("snooplog.turso")
logging.getLogger("httpx").setLevel(logging.WARNING)  # it logs every request, with the database address

TIMEOUT = httpx.Timeout(10, connect=5)
BUSY_RETRY_DELAYS = (0.1, 0.3, 0.9)  # seconds; the server also waits for the lock before it answers "busy"
STILL_IN_TRANSACTION = {"type": "not", "cond": {"type": "is_autocommit"}}

Statement = tuple[str, list[Any]]


class TursoSqlError(Exception):
    """Turso refused a statement, for example because of a constraint."""

    def __init__(self, message: str, code: str | None) -> None:
        super().__init__(message)
        self.code = code or ""


@dataclass(frozen=True)
class StatementResult:
    """The parts of a database cursor that `Tx` uses."""

    description: list[tuple[str]]
    rows: list[tuple[Any, ...]]
    rowcount: int

    def fetchall(self) -> list[tuple[Any, ...]]:
        return self.rows


def http_url(database_url: str) -> str:
    """Turn `libsql://name.turso.io` into the https address of the same database."""
    parts = urlsplit(database_url)
    scheme = "http" if parts.scheme == "http" else "https"
    return urlunsplit((scheme, parts.netloc, parts.path.rstrip("/"), "", ""))


class TursoClient:
    """Shares HTTP connections between transactions. Safe to use from several threads."""

    def __init__(self, database_url: str, auth_token: str) -> None:
        self.url = http_url(database_url)
        self._token = auth_token
        self._http = create_http_client()

    def begin(self, read_only: bool = False) -> "TursoTransaction":
        return TursoTransaction(self, read_only)

    def post(self, base_url: str, baton: str | None, requests: list[dict[str, Any]]) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self._token}"} if self._token else {}
        request_timings.add("db_trips", 1)
        with request_timings.measure("db_ms"):
            response = self._http.post(
                f"{base_url}/v3/pipeline", json={"baton": baton, "requests": requests}, headers=headers
            )
        response.raise_for_status()
        reply: dict[str, Any] = response.json()
        return reply

    def close(self) -> None:
        self._http.close()


def create_http_client() -> httpx.Client:
    """Tests replace this with a client that talks to a fake server."""
    return httpx.Client(timeout=TIMEOUT)


class TursoTransaction:
    """One transaction. It opens with the first statement, so an unused one costs nothing."""

    def __init__(self, client: TursoClient, read_only: bool) -> None:
        self._client = client
        self._base_url = client.url
        self._begin_sql = "BEGIN" if read_only else "BEGIN IMMEDIATE"
        self._baton: str | None = None
        self._open = False
        self._deferred: list[Statement] = []

    def defer(self, sql: str, values: list[Any]) -> None:
        """Queue a write. It is sent, in order, with the next read or the commit."""
        self._deferred.append((sql, values))

    def execute(self, sql: str, values: list[Any]) -> StatementResult:
        statements = [*self._deferred, (sql, values)]
        self._deferred = []
        return self._send(statements)[-1]

    def commit(self) -> None:
        if not self._open and not self._deferred:
            return
        statements: list[Statement] = [*self._deferred, ("COMMIT", [])]
        self._deferred = []
        self._send(statements, commit=True)
        self._open = False

    def rollback(self) -> None:
        """Undo everything. If Turso cannot be reached, it drops the unfinished transaction by itself."""
        self._deferred = []
        if not self._open or self._baton is None:
            return
        self._open = False
        try:
            self._client.post(self._base_url, self._baton, [_batch([("ROLLBACK", [])], []), {"type": "close"}])
        except httpx.HTTPError as error:
            log.warning("Turso rollback was not confirmed: %s", type(error).__name__)

    def _send(self, statements: list[Statement], commit: bool = False) -> list[StatementResult]:
        if self._open:
            return self._send_once([], statements, commit)
        opening: list[Statement] = [("PRAGMA foreign_keys = ON", []), (self._begin_sql, [])]
        for delay in (*BUSY_RETRY_DELAYS, None):
            try:
                return self._send_once(opening, statements, commit)
            except TursoSqlError as error:
                # Busy while opening means nothing ran, so trying again is safe. Any other failure is final.
                if self._open or "BUSY" not in error.code:
                    raise
                if delay is None:
                    raise DatabaseUnavailable() from error
                request_timings.add("db_busy_retries", 1)
                time.sleep(delay)
        raise AssertionError("unreachable")

    def _send_once(self, opening: list[Statement], statements: list[Statement], commit: bool) -> list[StatementResult]:
        requests: list[dict[str, Any]] = [_batch(opening, statements)]
        if commit:
            requests.append({"type": "close"})
        try:
            reply = self._client.post(self._base_url, self._baton, requests)
            result = _batch_result(reply)
        except (httpx.HTTPError, ValueError, KeyError, IndexError) as error:
            self._baton = None
            log.error("Turso request failed: %s", _describe(error))
            if commit and not _was_refused(error):
                raise SaveUnconfirmed() from error
            raise DatabaseUnavailable() from error
        self._baton = reply.get("baton")
        self._base_url = reply.get("base_url") or self._base_url
        return self._read_steps(result, len(opening))

    def _read_steps(self, result: dict[str, Any], opening_count: int) -> list[StatementResult]:
        results, errors = result["step_results"], result["step_errors"]
        opened = opening_count == 0 or results[opening_count - 1] is not None
        self._open = opened
        for error in errors:
            if error is not None:
                raise TursoSqlError(error.get("message", "Unknown Turso error"), error.get("code"))
        if any(step is None for step in results):  # skipped without an error: the transaction had already ended
            self._open = False
            log.error("Turso ended the transaction before it finished")
            raise DatabaseUnavailable()
        return [_statement_result(step) for step in results[opening_count:]]


def _batch(opening: list[Statement], statements: list[Statement]) -> dict[str, Any]:
    """Chain the statements so that each one needs the previous one to have worked."""
    steps: list[dict[str, Any]] = []
    for sql, values in [*opening, *statements]:
        step: dict[str, Any] = {"stmt": {"sql": sql, "args": [_encode(value) for value in values], "want_rows": True}}
        if steps:
            step["condition"] = {"type": "ok", "step": len(steps) - 1}
        elif not opening:
            step["condition"] = STILL_IN_TRANSACTION
        steps.append(step)
    return {"type": "batch", "batch": {"steps": steps}}


def _batch_result(reply: dict[str, Any]) -> dict[str, Any]:
    first = reply["results"][0]
    if first["type"] != "ok":
        raise ValueError(f"Turso refused the batch: {first.get('error', {}).get('code')}")
    result: dict[str, Any] = first["response"]["result"]
    return result


def _statement_result(step: dict[str, Any]) -> StatementResult:
    return StatementResult(
        description=[(column["name"],) for column in step["cols"]],
        rows=[tuple(_decode(value) for value in row) for row in step["rows"]],
        rowcount=step["affected_row_count"],
    )


def _encode(value: Any) -> dict[str, Any]:
    if value is None:
        return {"type": "null"}
    if isinstance(value, int):  # also True and False
        return {"type": "integer", "value": str(int(value))}
    if isinstance(value, float):
        return {"type": "float", "value": value}
    if isinstance(value, str):
        return {"type": "text", "value": value}
    if isinstance(value, bytes):
        return {"type": "blob", "base64": base64.b64encode(value).decode()}
    raise TypeError(f"Cannot store a {type(value).__name__} in the database.")


def _decode(value: dict[str, Any]) -> Any:
    kind = value["type"]
    if kind == "null":
        return None
    if kind == "integer":
        return int(value["value"])
    if kind == "blob":
        text = value["base64"]
        return base64.b64decode(text + "=" * (-len(text) % 4))  # Turso leaves the padding out
    return value["value"]


def _was_refused(error: Exception) -> bool:
    """True when the request certainly did not run. After a timeout or a 5xx, a commit may have gone through."""
    if isinstance(error, httpx.HTTPStatusError):
        return error.response.status_code < 500
    return isinstance(error, httpx.ConnectError | httpx.ConnectTimeout | httpx.PoolTimeout)


def _describe(error: Exception) -> str:
    """Enough to debug with, without the database address."""
    if isinstance(error, httpx.HTTPStatusError):
        return f"HTTP {error.response.status_code}"
    return type(error).__name__
