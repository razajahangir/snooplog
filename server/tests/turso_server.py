"""Empties the throwaway Turso server that tests may run against."""

from typing import Any

import httpx


def delete_everything(url: str) -> None:
    tables = _run(
        url,
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' AND name NOT LIKE 'libsql_%'",
    )[0]["rows"]
    # Foreign keys are off here, or dropping one table would fail on the rows of another.
    _run(url, "PRAGMA foreign_keys = OFF", *(f'DROP TABLE "{row[0]["value"]}"' for row in tables))


def _run(url: str, *statements: str) -> list[dict[str, Any]]:
    steps = [{"stmt": {"sql": sql, "want_rows": True}} for sql in statements]
    requests = [{"type": "batch", "batch": {"steps": steps}}, {"type": "close"}]
    reply = httpx.post(f"{url}/v3/pipeline", json={"baton": None, "requests": requests}).raise_for_status().json()
    result = reply["results"][0]["response"]["result"]
    assert not any(result["step_errors"]), result["step_errors"]
    results: list[dict[str, Any]] = result["step_results"]
    return results
