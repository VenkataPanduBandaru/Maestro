import pytest

from maestro.chunking import chunk_document
from maestro.prompts import (
    NEEDS_CLARIFICATION, build_rewrite_prompt, extract_json, normalize_parsed, parse_rewrite_response,
)


def test_chunks_follow_headings_and_overlap():
    text = "# Glossary\n" + " ".join(f"w{i}" for i in range(700)) + "\n# KPIs\nactive customer uses SAMPLE_TRANSACTIONS"
    chunks = chunk_document(text, "g.md", "BUSINESS", ["SAMPLE_TRANSACTIONS"], chunk_tokens=130, overlap_tokens=13)
    glossary = [c for c in chunks if c.section_title == "Glossary"]
    assert len(glossary) > 1
    first, second = glossary[0].text.split(), glossary[1].text.split()
    assert first[-10:] == second[:10]  # 10-word overlap
    kpi = [c for c in chunks if c.section_title == "KPIs"][0]
    assert kpi.table_names == ("SAMPLE_TRANSACTIONS",)
    assert all(c.collection == "BUSINESS" and c.source_file == "g.md" for c in chunks)


def test_invalid_overlap_rejected():
    with pytest.raises(ValueError):
        chunk_document("x", "f", "B", chunk_tokens=10, overlap_tokens=10)


def test_empty_document_has_no_chunks():
    assert chunk_document("", "f", "B") == []


def test_rewrite_prompt_contains_context_and_question():
    p = build_rewrite_prompt("How many active customers?",
                             [{"source_file": "gl.md", "text": "active = 90 days"}],
                             [{"source_file": "dd.md", "text": "SAMPLE_TRANSACTIONS.TXN_DATE"}])
    assert "active = 90 days" in p and "SAMPLE_TRANSACTIONS.TXN_DATE" in p
    assert "How many active customers?" in p and NEEDS_CLARIFICATION in p


def test_rewrite_prompt_handles_no_context():
    assert "(none)" in build_rewrite_prompt("q", [], [])


def test_parse_rewrite_response():
    assert parse_rewrite_response("Count customers.").prompt == "Count customers."
    r = parse_rewrite_response("NEEDS_CLARIFICATION: Which period?")
    assert r.prompt is None and r.clarification == "Which period?"
    assert parse_rewrite_response("").clarification


def test_extract_json_from_fenced_reply():
    assert extract_json('Here:\n```json\n{"a": 1}\n```') == {"a": 1}
    with pytest.raises(ValueError):
        extract_json("no json")


def test_low_confidence_fields_flagged():
    data = {"report_name": {"value": "Sales", "confidence": 0.9},
            "metrics": {"value": [], "confidence": 0.4},
            "time_grain": "monthly",  # unscored -> treated as unsure
            "filters": {"value": [], "confidence": "bad"}}
    parsed = normalize_parsed(data, threshold=0.7)
    assert "report_name" not in parsed.low_confidence
    assert {"metrics", "time_grain", "filters", "dimensions"} <= set(parsed.low_confidence)
    assert parsed.fields["time_grain"]["value"] == "monthly"
