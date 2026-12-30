"""Result comparison and summary table for the evaluation (EV-3)."""
from __future__ import annotations

from collections import defaultdict


def _norm(v, tol: float):
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return round(float(v) / tol) * tol if tol else float(v)
    return str(v)


def rows_match(actual: list[dict], expected: list[dict], tol: float = 0.01) -> bool:
    """Compare as multisets of value tuples, ignoring column names, order and tiny numeric drift."""
    def key(rows):
        return sorted(tuple(_norm(v, tol) for v in r.values()) for r in rows)
    if len(actual) != len(expected):
        return False
    if actual and expected and len(actual[0]) != len(expected[0]):
        return False
    return key(actual) == key(expected)


def summarize(run_id: str, results: list[dict], questions: list) -> str:
    by_mode: dict[str, list[dict]] = defaultdict(list)
    for r in results:
        by_mode[r["mode"]].append(r)
    lines = [f"# Evaluation run {run_id}", "",
             "| Mode | Questions | Exec success | Result match | Match on definition questions | Clarified | Avg seconds | Avg LLM calls |",
             "|---|---|---|---|---|---|---|---|"]
    for mode in sorted(by_mode):
        rs = by_mode[mode]
        n = len(rs)
        defs = [r for r in rs if questions[r["qid"] - 1][1]]
        lines.append(
            f"| {mode} | {n} | {sum(r['exec_ok'] for r in rs)}/{n} | {sum(r['match'] for r in rs)}/{n} | "
            f"{sum(r['match'] for r in defs)}/{len(defs)} | {sum(r['clarified'] for r in rs)}/{n} | "
            f"{sum(r['seconds'] for r in rs) / n:.1f} | {sum(r['llm_calls'] for r in rs) / n:.1f} |")
    return "\n".join(lines) + "\n"
