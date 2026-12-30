import json

from maestro.analyst import AnalystAnswer
from maestro.config import Config
from maestro.pipeline import answer_question

CFG = Config()
GOOD_SQL = f"SELECT COUNT(*) AS N FROM {CFG.fq_schema}.SAMPLE_CUSTOMERS"


class FakeRunner:
    def __init__(self, chunks=True, rewrite="Count active customers.", fail_explain=False):
        self.chunks, self.rewrite, self.fail_explain = chunks, rewrite, fail_explain
        self.executed: list[str] = []

    def run(self, sql, params=None):
        self.executed.append(sql)
        if "SEARCH_PREVIEW" in sql:
            coll = json.loads(params[1])["filter"]["@eq"]["COLLECTION"]
            res = [{"TEXT": f"{coll} text", "SOURCE_FILE": "f.md"}] if self.chunks else []
            return [{"R": json.dumps({"results": res})}]
        if "CORTEX.COMPLETE" in sql:
            return [{"R": self.rewrite}]
        if sql.startswith("EXPLAIN") and self.fail_explain:
            raise RuntimeError("compile error")
        return [{"N": 5}]


def analyst_returning(sql):
    calls = []

    def fn(prompt):
        calls.append(prompt)
        return AnalystAnswer(sql, "interp", ())

    fn.calls = calls
    return fn


def test_rag_happy_path_uses_rewritten_prompt_and_caps_llm_calls():
    a = analyst_returning(GOOD_SQL)
    res = answer_question(FakeRunner(), a, "active customers?", CFG, use_rag=True)
    assert res.status == "COMPLETED" and res.rows == [{"N": 5}]
    assert a.calls == ["Count active customers."]
    assert res.llm_calls <= CFG.max_llm_calls
    assert {s["collection"] for s in res.sources} == {"BUSINESS", "TECHNICAL"}
    assert "LIMIT 1000" in res.final_sql


def test_rag_off_sends_original_question_and_skips_search():
    a, r = analyst_returning(GOOD_SQL), FakeRunner()
    res = answer_question(r, a, "active customers?", CFG, use_rag=False)
    assert a.calls == ["active customers?"] and res.llm_calls == 0
    assert not any("SEARCH_PREVIEW" in s for s in r.executed)


def test_no_retrieval_hits_skips_analyst():  # FR-3.4
    a = analyst_returning(GOOD_SQL)
    res = answer_question(FakeRunner(chunks=False), a, "q", CFG)
    assert res.status == "NEEDS_REVIEW" and res.clarification and a.calls == []


def test_needs_clarification_skips_analyst():
    a = analyst_returning(GOOD_SQL)
    res = answer_question(FakeRunner(rewrite="NEEDS_CLARIFICATION: which period?"), a, "q", CFG)
    assert res.status == "NEEDS_REVIEW" and res.clarification == "which period?" and a.calls == []


def test_invalid_sql_goes_to_review_and_is_not_executed():
    r = FakeRunner()
    res = answer_question(r, analyst_returning("DROP TABLE X"), "q", CFG, use_rag=False)
    assert res.status == "NEEDS_REVIEW" and "validation" in res.error
    assert res.needs_review and not any("DROP" in s for s in r.executed)


def test_other_schema_rejected():
    res = answer_question(FakeRunner(), analyst_returning("SELECT * FROM PROD.X.Y"), "q", CFG, use_rag=False)
    assert res.status == "NEEDS_REVIEW"


def test_explain_failure_goes_to_review():
    res = answer_question(FakeRunner(fail_explain=True), analyst_returning(GOOD_SQL), "q", CFG, use_rag=False)
    assert res.status == "NEEDS_REVIEW" and "compile" in res.error


def test_analyst_without_sql_goes_to_review():
    res = answer_question(FakeRunner(), analyst_returning(None), "q", CFG, use_rag=False)
    assert res.status == "NEEDS_REVIEW"


def test_analyst_exception_marks_failed():
    def boom(_):
        raise TimeoutError("x")

    res = answer_question(FakeRunner(), boom, "q", CFG, use_rag=False)
    assert res.status == "FAILED"
