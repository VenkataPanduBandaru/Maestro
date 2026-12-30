import json

from maestro.config import Config
from maestro.prompts import normalize_parsed
from maestro.report import build_report_definition, parse_requirement, pipeline_skeleton, questions_for_report

CFG = Config()


class LlmRunner:
    def __init__(self, reply):
        self.reply = reply

    def run(self, sql, params=None):
        return [{"R": self.reply}]


GOOD = json.dumps({
    "report_name": {"value": "Monthly Net Revenue", "confidence": 0.95},
    "business_purpose": {"value": "track revenue", "confidence": 0.9},
    "metrics": {"value": [{"name": "net revenue", "definition": "x"}], "confidence": 0.9},
    "dimensions": {"value": ["month", "region"], "confidence": 0.9},
    "filters": {"value": ["last 12 months"], "confidence": 0.8},
    "time_grain": {"value": "monthly", "confidence": 0.9},
    "refresh_frequency": {"value": "daily", "confidence": 0.9},
    "source_systems": {"value": [], "confidence": 0.3},
    "open_questions": {"value": [], "confidence": 0.9},
})


def test_parse_flags_low_confidence():
    p = parse_requirement(LlmRunner("Sure:\n" + GOOD), CFG, "doc")
    assert p.low_confidence == ("source_systems",)


def test_questions_use_dimensions_grain_filters():
    p = normalize_parsed(json.loads(GOOD))
    (q,) = questions_for_report(p)
    assert "net revenue" in q and "month, region" in q and "monthly" in q and "last 12 months" in q


def test_report_definition_is_json_with_review_flags():
    p = normalize_parsed(json.loads(GOOD))
    d = json.loads(build_report_definition(p, [{"question": "q", "sql": "SELECT 1"}]))
    assert d["report_name"] == "Monthly Net Revenue" and d["needs_review"] == ["source_systems"]


def test_pipeline_skeleton_is_text_with_safe_name():
    s = pipeline_skeleton("Monthly Net Revenue!", "SELECT 1;", CFG)
    assert "BI_MONTHLY_NET_REVENUE AS" in s and s.count(";") == 1
