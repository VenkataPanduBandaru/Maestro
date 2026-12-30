"""Thin Snowflake wrappers. Everything takes a `Runner` so tests can use a fake.

UNVERIFIED against a live account: Cortex Search, COMPLETE and Analyst availability depend on
the account region and the role's privileges. Run `setup.sql` section 0 checks first.
"""
from __future__ import annotations

import json
import time
from typing import Any, Callable, Protocol


class Runner(Protocol):
    def run(self, sql: str, params: tuple | None = None) -> list[dict[str, Any]]: ...


class ConnectorRunner:
    """Runner over a snowflake-connector connection or a Snowpark-like session."""

    def __init__(self, conn) -> None:
        self._conn = conn

    def run(self, sql: str, params: tuple | None = None) -> list[dict[str, Any]]:
        import snowflake.connector

        with self._conn.cursor(snowflake.connector.DictCursor) as cur:
            cur.execute(sql, params)
            return list(cur.fetchall()) if cur.description else []


def search(runner: Runner, service: str, query: str, collection: str, limit: int) -> list[dict]:
    """Cortex Search restricted to one collection. Returns [{text, source_file, ...}]."""
    spec = json.dumps({
        "query": query,
        "columns": ["TEXT", "SOURCE_FILE", "SECTION_TITLE", "COLLECTION"],
        "filter": {"@eq": {"COLLECTION": collection}},
        "limit": limit,
    })
    rows = runner.run("SELECT SNOWFLAKE.CORTEX.SEARCH_PREVIEW(%s, %s) AS R", (service, spec))
    results = json.loads(rows[0]["R"]).get("results", []) if rows else []
    return [
        {"text": r.get("TEXT", ""), "source_file": r.get("SOURCE_FILE", ""),
         "section_title": r.get("SECTION_TITLE", ""), "collection": collection,
         "score": r.get("@scores", {}).get("cosine_similarity")}
        for r in results
    ]


def complete(runner: Runner, model: str, prompt: str) -> str:
    rows = runner.run("SELECT SNOWFLAKE.CORTEX.COMPLETE(%s, %s) AS R", (model, prompt))
    return str(rows[0]["R"]) if rows else ""


def timed(fn: Callable[[], Any]) -> tuple[Any, float]:
    start = time.perf_counter()
    result = fn()
    return result, time.perf_counter() - start
