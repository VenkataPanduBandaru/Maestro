"""FR-1 parsing flow and FR-6.2/6.3 report definition and pipeline skeleton."""
from __future__ import annotations

import json
import re

from . import snowflake_io as sf
from .config import Config
from .prompts import ParsedRequirement, build_parse_prompt, extract_json, normalize_parsed


def parse_requirement(runner: sf.Runner, cfg: Config, document_text: str) -> ParsedRequirement:
    """One LLM call. Raises ValueError if the model does not return JSON."""
    raw = sf.complete(runner, cfg.llm_model, build_parse_prompt(document_text[:20000]))
    return normalize_parsed(extract_json(raw), cfg.confidence_threshold)


def questions_for_report(parsed: ParsedRequirement) -> list[str]:
    """One analytical question per metric, using the parsed dimensions, filters and grain."""
    f = parsed.fields
    metrics = f["metrics"]["value"] or []
    dims, grain = f["dimensions"]["value"], f["time_grain"]["value"]
    flt = f["filters"]["value"]
    out = []
    for m in metrics:
        name = m.get("name") if isinstance(m, dict) else str(m)
        q = f"What is {name}"
        if dims:
            q += f" by {', '.join(map(str, dims)) if isinstance(dims, list) else dims}"
        if grain:
            q += f" at {grain} grain"
        if flt:
            q += f", with filters: {', '.join(map(str, flt)) if isinstance(flt, list) else flt}"
        out.append(q + "?")
    return out


def build_report_definition(parsed: ParsedRequirement, visuals: list[dict]) -> str:
    """JSON report definition. `visuals` is [{question, sql}] from answered questions."""
    return json.dumps({
        "report_name": parsed.fields["report_name"]["value"],
        "purpose": parsed.fields["business_purpose"]["value"],
        "refresh": parsed.fields["refresh_frequency"]["value"],
        "needs_review": list(parsed.low_confidence),
        "fields": parsed.fields,
        "visuals": visuals,
    }, indent=2, default=str)


def pipeline_skeleton(report_name: str, sql: str, cfg: Config) -> str:
    """FR-6.3: statement text only. Maestro never executes it."""
    table = re.sub(r"[^A-Za-z0-9]+", "_", report_name or "REPORT").strip("_").upper()
    return (
        f"-- Skeleton for review. Not executed by Maestro.\n"
        f"CREATE OR REPLACE TABLE {cfg.fq('BI_' + table)} AS\n{sql.rstrip(';')};\n"
    )
