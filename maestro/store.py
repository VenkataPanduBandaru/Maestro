"""FR-7 and FR-8: persist requests, the review queue, step logs and approved queries."""
from __future__ import annotations

import json

from .config import Config
from .pipeline import RequestResult
from .snowflake_io import Runner


def save_request(runner: Runner, cfg: Config, res: RequestResult, user: str) -> None:
    runner.run(
        f"INSERT INTO {cfg.fq('REQUESTS')} (REQUEST_ID, USER_NAME, USE_RAG, STATUS, QUESTION, "
        "REWRITTEN_PROMPT, CLARIFICATION, ANALYST_SQL, FINAL_SQL, INTERPRETATION, SOURCES, ERROR) "
        "SELECT %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,PARSE_JSON(%s),%s",
        (res.request_id, user, res.use_rag, res.status, res.question, res.rewritten_prompt,
         res.clarification, res.analyst_sql, res.final_sql, res.interpretation,
         json.dumps(res.sources), res.error),
    )
    for s in res.steps:
        runner.run(
            f"INSERT INTO {cfg.fq('MAESTRO_LOG')} (REQUEST_ID, STEP, SECONDS, OUTCOME, DETAIL) "
            "SELECT %s,%s,%s,%s,PARSE_JSON(%s)",
            (res.request_id, s["step"], s["seconds"], s["outcome"], json.dumps(s)),
        )
    if res.needs_review:
        runner.run(
            f"INSERT INTO {cfg.fq('REVIEW_QUEUE')} (REQUEST_ID, REASON, STATE) SELECT %s,%s,'OPEN'",
            (res.request_id, res.error or res.clarification or res.status),
        )


def approve_query(runner: Runner, cfg: Config, request_id: str, question: str, sql: str, reviewer: str) -> None:
    """FR-7.3: store the approved pair. A later ingest adds it to the TECHNICAL collection."""
    runner.run(
        f"INSERT INTO {cfg.fq('APPROVED_QUERIES')} (REQUEST_ID, QUESTION, SQL_TEXT, APPROVED_BY) "
        "SELECT %s,%s,%s,%s",
        (request_id, question, sql, reviewer),
    )
    runner.run(
        f"UPDATE {cfg.fq('REVIEW_QUEUE')} SET STATE='APPROVED' WHERE REQUEST_ID=%s", (request_id,)
    )


def user_history(runner: Runner, cfg: Config, user: str, limit: int = 50) -> list[dict]:
    return runner.run(
        f"SELECT REQUEST_ID, CREATED_AT, STATUS, QUESTION FROM {cfg.fq('REQUESTS')} "
        "WHERE USER_NAME=%s ORDER BY CREATED_AT DESC LIMIT %s", (user, limit),
    )
