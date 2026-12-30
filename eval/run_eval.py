"""EV-2, EV-3: run every question in modes A, B, C and write EVAL_RESULTS and docs/evaluation.md.

Usage: python -m eval.run_eval
A = Analyst only. B = Analyst + RAG rewrite. C = B with approved examples in the knowledge base.
Needs a live DEV Snowflake session (see README). UNVERIFIED until run.
"""
from __future__ import annotations

import uuid
from pathlib import Path

from maestro.analyst import ask_analyst
from maestro.config import Config
from maestro.connect import analyst_post, local_runner
from maestro.ingest import collect, load
from maestro.pipeline import RequestResult, answer_question

from .questions import QUESTIONS
from .scoring import rows_match, summarize


def _reference(runner, sql: str) -> list[dict]:
    return runner.run(sql)


def main() -> None:
    cfg, runner = Config(), local_runner()
    post = analyst_post(runner)
    model_file = f"@{cfg.fq('MAESTRO_SEMANTIC_STAGE')}/maestro_semantic_model.yaml"
    analyst = lambda q: ask_analyst(post, model_file, q)  # noqa: E731
    run_id, results = uuid.uuid4().hex[:12], []

    runner.run(f"DELETE FROM {cfg.fq('EVAL_QUESTIONS')}")
    for i, (diff, needs_def, q, ref) in enumerate(QUESTIONS, 1):
        runner.run(f"INSERT INTO {cfg.fq('EVAL_QUESTIONS')} VALUES (%s,%s,%s,%s,%s)", (i, diff, needs_def, q, ref))

    docs = Path("data/docs")
    for mode, rag, examples in (("A", False, False), ("B", True, False), ("C", True, True)):
        load(runner, cfg, collect(docs, cfg, with_examples=examples))
        for i, (_, _, q, ref) in enumerate(QUESTIONS, 1):
            res: RequestResult = answer_question(runner, analyst, q, cfg, use_rag=rag)
            expected = _reference(runner, ref)
            matched = res.status == "COMPLETED" and rows_match(res.rows, expected)
            secs = sum(s["seconds"] for s in res.steps)
            row = dict(mode=mode, qid=i, status=res.status, exec_ok=res.status == "COMPLETED",
                       match=matched, clarified=bool(res.clarification), seconds=secs, llm_calls=res.llm_calls)
            results.append(row)
            runner.run(f"INSERT INTO {cfg.fq('EVAL_RESULTS')} (RUN_ID, MODE, QUESTION_ID, STATUS, EXEC_OK, MATCH, "
                       "CLARIFIED, SECONDS, LLM_CALLS) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                       (run_id, mode, i, res.status, row["exec_ok"], matched, row["clarified"], secs, res.llm_calls))
    Path("docs").mkdir(exist_ok=True)
    Path("docs/evaluation_results.md").write_text(summarize(run_id, results, QUESTIONS), encoding="utf-8")
    print(f"run {run_id} written to docs/evaluation_results.md")


if __name__ == "__main__":
    main()
