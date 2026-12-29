"""Answers Turso's pipeline API from a SQLite file, so tests need no network. Covers what `turso_http` uses."""

import base64
import json
import secrets
import sqlite3
from pathlib import Path
from typing import Any

import httpx


class FakeTurso:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._streams: dict[str, sqlite3.Connection] = {}
        self.requests = 0

    def http_client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self.answer))

    def end_open_transactions(self) -> None:
        """What Turso does to a transaction that takes too long: undone, but the connection stays usable."""
        for connection in self._streams.values():
            connection.rollback()

    def answer(self, request: httpx.Request) -> httpx.Response:
        self.requests += 1
        body = json.loads(request.content)
        baton = body["baton"]
        if baton is None:
            connection = sqlite3.connect(self._path, isolation_level=None, check_same_thread=False, timeout=0)
            connection.execute("PRAGMA journal_mode=WAL")
        elif baton in self._streams:
            connection = self._streams.pop(baton)
        else:
            return httpx.Response(400, text="Received an invalid baton")
        results: list[dict[str, Any]] = []
        next_baton: str | None = secrets.token_hex(8)
        for item in body["requests"]:
            if item["type"] == "close":
                connection.close()
                next_baton = None
                results.append({"type": "ok", "response": {"type": "close"}})
            else:
                result = _run_batch(connection, item["batch"]["steps"])
                results.append({"type": "ok", "response": {"type": "batch", "result": result}})
        if next_baton:
            self._streams[next_baton] = connection
        return httpx.Response(200, json={"baton": next_baton, "base_url": None, "results": results})


def _run_batch(connection: sqlite3.Connection, steps: list[dict[str, Any]]) -> dict[str, Any]:
    results: list[dict[str, Any] | None] = []
    errors: list[dict[str, Any] | None] = []
    for step in steps:
        result = error = None
        if _holds(step.get("condition"), connection, results):
            try:
                result = _run(connection, step["stmt"])
            except sqlite3.Error as problem:
                error = {"message": str(problem), "code": problem.sqlite_errorname}
        results.append(result)
        errors.append(error)
    return {"step_results": results, "step_errors": errors}


def _holds(condition: dict[str, Any] | None, connection: sqlite3.Connection, results: list[Any]) -> bool:
    if condition is None:
        return True
    if condition["type"] == "ok":
        return results[condition["step"]] is not None
    if condition["type"] == "not":
        return not _holds(condition["cond"], connection, results)
    assert condition["type"] == "is_autocommit"
    return not connection.in_transaction


def _run(connection: sqlite3.Connection, statement: dict[str, Any]) -> dict[str, Any]:
    values = {str(number): _from_wire(value) for number, value in enumerate(statement["args"], start=1)}  # ?1, ?2
    cursor = connection.execute(statement["sql"], values)
    rows = cursor.fetchall()
    return {
        "cols": [{"name": column[0]} for column in cursor.description or []],
        "rows": [[_to_wire(value) for value in row] for row in rows],
        "affected_row_count": max(cursor.rowcount, 0),
    }


def _from_wire(value: dict[str, Any]) -> Any:
    if value["type"] == "null":
        return None
    if value["type"] == "blob":
        return base64.b64decode(value["base64"])
    return int(value["value"]) if value["type"] == "integer" else value["value"]


def _to_wire(value: Any) -> dict[str, Any]:
    if value is None:
        return {"type": "null"}
    if isinstance(value, bytes):
        return {"type": "blob", "base64": base64.b64encode(value).decode().rstrip("=")}
    if isinstance(value, int):
        return {"type": "integer", "value": str(value)}
    return {"type": "float" if isinstance(value, float) else "text", "value": value}
