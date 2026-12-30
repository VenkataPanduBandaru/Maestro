"""Question -> (RAG) -> Cortex Analyst -> validated SQL -> result. Implements FR-3 to FR-5, FR-8."""
from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable

from . import snowflake_io as sf
from .analyst import AnalystAnswer
from .config import Config
from .prompts import build_rewrite_prompt, parse_rewrite_response
from .sql_optimizer import optimize_sql
from .sql_validator import SqlValidationError, validate_sql

AnalystFn = Callable[[str], AnalystAnswer]


@dataclass
class RequestResult:
    request_id: str
    question: str
    use_rag: bool
    status: str = "NEW"
    rewritten_prompt: str | None = None
    clarification: str | None = None
    sources: list[dict] = field(default_factory=list)
    analyst_sql: str | None = None
    final_sql: str | None = None
    interpretation: str = ""
    rows: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None
    llm_calls: int = 0
    steps: list[dict] = field(default_factory=list)  # for MAESTRO_LOG (NFR-5)

    @property
    def needs_review(self) -> bool:
        return self.status in {"NEEDS_REVIEW", "FAILED"}


def _log(res: RequestResult, step: str, seconds: float, outcome: str, **extra: Any) -> None:
    res.steps.append({"step": step, "seconds": round(seconds, 3), "outcome": outcome,
                      "input_hash": hashlib.sha256(res.question.encode()).hexdigest()[:16], **extra})


def answer_question(
    runner: sf.Runner,
    analyst: AnalystFn,
    question: str,
    cfg: Config,
    use_rag: bool = True,
) -> RequestResult:
    res = RequestResult(uuid.uuid4().hex, question, use_rag)
    prompt = question

    if use_rag:
        service = cfg.fq("KB_SEARCH")
        (biz, tech), secs = sf.timed(lambda: (
            sf.search(runner, service, question, "BUSINESS", cfg.top_k),
            sf.search(runner, service, question, "TECHNICAL", cfg.top_k),
        ))
        res.sources = [c for c in biz + tech if (c.get("score") is None or c["score"] >= cfg.min_relevance)]
        res.status = "RETRIEVED"
        _log(res, "retrieve", secs, f"{len(res.sources)} chunks")
        if not res.sources:  # FR-3.4: do not call Analyst
            res.clarification = "I found no documentation for this question. Which metric or table do you mean?"
            res.status = "NEEDS_REVIEW"
            return res
        biz = [c for c in res.sources if c["collection"] == "BUSINESS"]
        tech = [c for c in res.sources if c["collection"] == "TECHNICAL"]
        raw, secs = sf.timed(lambda: sf.complete(runner, cfg.llm_model, build_rewrite_prompt(question, biz, tech)))
        res.llm_calls += 1
        rewrite = parse_rewrite_response(raw)
        _log(res, "rewrite", secs, "clarify" if rewrite.clarification else "ok", model=cfg.llm_model)
        if rewrite.clarification:
            res.clarification, res.status = rewrite.clarification, "NEEDS_REVIEW"
            return res
        prompt = rewrite.prompt or question
        res.rewritten_prompt = prompt

    try:
        answer, secs = sf.timed(lambda: analyst(prompt))
    except Exception as e:  # transport or API failure
        res.status, res.error = "FAILED", f"Cortex Analyst call failed: {e}"
        return res
    res.analyst_sql, res.interpretation = answer.sql, answer.interpretation
    _log(res, "analyst", secs, "sql" if answer.sql else "no_sql")
    if not answer.sql:
        res.clarification = answer.interpretation or "Cortex Analyst could not produce SQL."
        res.status = "NEEDS_REVIEW"
        return res
    res.status = "SQL_GENERATED"

    try:
        optimized = optimize_sql(answer.sql)
        validated = validate_sql(optimized.after, cfg.allowed_schemas, cfg.row_limit)
        res.final_sql = validated.sql
        runner.run(f"EXPLAIN USING TEXT {validated.sql}")  # FR-5.4: compile check
    except SqlValidationError as e:
        res.status, res.error = "NEEDS_REVIEW", f"SQL validation failed: {e}"
        _log(res, "validate", 0.0, "rejected")
        return res
    except Exception as e:
        res.status, res.error = "NEEDS_REVIEW", f"SQL did not compile: {e}"
        _log(res, "explain", 0.0, "failed")
        return res

    try:
        res.rows, secs = sf.timed(lambda: runner.run(res.final_sql))
    except Exception as e:
        res.status, res.error = "FAILED", f"Execution failed: {e}"
        return res
    _log(res, "execute", secs, f"{len(res.rows)} rows")
    res.status = "COMPLETED"
    return res
