from eval.questions import QUESTIONS
from eval.scoring import rows_match, summarize
from maestro.sql_validator import validate_sql


def test_match_ignores_order_names_and_tiny_drift():
    assert rows_match([{"x": "N", "y": 1.001}, {"x": "S", "y": 2}], [{"a": "S", "b": 2}, {"a": "N", "b": 1}])


def test_mismatch_on_values_or_shape():
    assert not rows_match([{"x": 1}], [{"x": 2}])
    assert not rows_match([{"x": 1}], [{"x": 1}, {"x": 1}])
    assert not rows_match([{"x": 1, "y": 2}], [{"x": 1}])


def test_question_set_shape_and_reference_sql_is_valid():
    assert 25 <= len(QUESTIONS) <= 30
    assert {q[0] for q in QUESTIONS} == {"easy", "medium", "hard"}
    assert sum(q[1] for q in QUESTIONS) >= 3
    for _, _, _, ref in QUESTIONS:
        validate_sql(ref, frozenset({"DEVDIGITALDB.MAESTRO"}))


def test_summary_has_a_row_per_mode():
    rs = [dict(mode=m, qid=1, status="COMPLETED", exec_ok=True, match=m != "A", clarified=False,
               seconds=2.0, llm_calls=1) for m in "ABC"]
    out = summarize("r1", rs, QUESTIONS)
    assert all(f"| {m} |" in out for m in "ABC")
