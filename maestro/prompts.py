"""FR-3.2 and FR-1.3: prompt assembly and response parsing (no Snowflake calls)."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"

REWRITE_INSTRUCTIONS = (
    "You rewrite a user's analytics question into one precise, self-contained analytical question "
    "for a text-to-SQL system.\n"
    "Rules:\n"
    "- Use the exact business definitions found in the context.\n"
    "- Use the exact table and column names found in the context. Do not invent fields.\n"
    "- Output only the rewritten question.\n"
    f"- If the context is not enough to answer, output {NEEDS_CLARIFICATION}: followed by one "
    "question for the user."
)


def _format_chunks(label: str, chunks: list[dict]) -> str:
    if not chunks:
        return f"## {label}\n(none)"
    lines = [f"## {label}"]
    for i, c in enumerate(chunks, 1):
        lines.append(f"[{label[0]}{i}] ({c.get('source_file', '?')}) {c.get('text', '')}")
    return "\n".join(lines)


def build_rewrite_prompt(question: str, business: list[dict], technical: list[dict]) -> str:
    return (
        f"{REWRITE_INSTRUCTIONS}\n\n"
        f"{_format_chunks('BUSINESS', business)}\n\n{_format_chunks('TECHNICAL', technical)}\n\n"
        f"User question: {question}\n\nRewritten question:"
    )


@dataclass(frozen=True)
class RewriteResult:
    prompt: str | None
    clarification: str | None


def parse_rewrite_response(raw: str) -> RewriteResult:
    text = (raw or "").strip().strip('"')
    if text.upper().startswith(NEEDS_CLARIFICATION):
        question = text[len(NEEDS_CLARIFICATION):].lstrip(" :-\n")
        return RewriteResult(None, question or "Could you give more detail about your question?")
    if not text:
        return RewriteResult(None, "The question could not be interpreted. Could you rephrase it?")
    return RewriteResult(text, None)


PARSE_FIELDS = (
    "report_name", "business_purpose", "metrics", "dimensions", "filters",
    "time_grain", "refresh_frequency", "source_systems", "open_questions",
)


def build_parse_prompt(document_text: str) -> str:
    return (
        "Extract a report specification from the requirement document below.\n"
        "Return only JSON. For each of these keys return an object "
        '{"value": <value>, "confidence": <0 to 1>}: '
        + ", ".join(PARSE_FIELDS)
        + ".\nmetrics is a list of {name, definition}. Use confidence below 0.5 when the document "
        "does not state the value clearly, and never guess a value.\n\n"
        f"Document:\n{document_text}"
    )


def extract_json(raw: str) -> dict:
    """Pull the first JSON object out of an LLM reply (it may be wrapped in text or fences)."""
    m = re.search(r"\{.*\}", raw or "", re.DOTALL)
    if not m:
        raise ValueError("no JSON object in model output")
    return json.loads(m.group(0))


@dataclass(frozen=True)
class ParsedRequirement:
    fields: dict[str, dict]
    low_confidence: tuple[str, ...]


def normalize_parsed(data: dict, threshold: float = 0.7) -> ParsedRequirement:
    """FR-1.5: attach a confidence to every field and flag the ones under the threshold."""
    fields: dict[str, dict] = {}
    low: list[str] = []
    for key in PARSE_FIELDS:
        item = data.get(key)
        if isinstance(item, dict) and "value" in item:
            value, conf = item["value"], item.get("confidence", 0.0)
        else:
            value, conf = item, 0.0  # missing or unscored values count as unsure
        try:
            conf = min(1.0, max(0.0, float(conf)))
        except (TypeError, ValueError):
            conf = 0.0
        fields[key] = {"value": value, "confidence": conf}
        if conf < threshold:
            low.append(key)
    return ParsedRequirement(fields, tuple(low))
