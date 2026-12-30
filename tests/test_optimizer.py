from maestro.sql_optimizer import extract_parts, optimize_sql

SQL = """
WITH used AS (SELECT id, amount FROM DB.S.T), unused AS (SELECT id FROM DB.S.U)
SELECT id FROM used WHERE amount > 10
"""


def test_extract_parts_names_ctes_and_main():
    names = [p.name for p in extract_parts(SQL)]
    assert names == ["used", "unused", "main"]


def test_extract_parts_names_aliased_subquery():
    parts = extract_parts("SELECT * FROM (SELECT a FROM DB.S.T) AS sub")
    assert [p.name for p in parts] == ["sub", "main"]


def test_unused_cte_removed_and_diff_reported():
    r = optimize_sql(SQL)
    assert r.applied and r.changed
    assert "unused" not in r.after.lower() and "unused" in r.before.lower()
    assert "-" in r.diff


def test_select_star_expanded_with_schema():
    schema = {"DB": {"S": {"T": {"id": "INT", "amount": "INT", "note": "TEXT"}}}}
    r = optimize_sql("SELECT id FROM (SELECT * FROM DB.S.T) AS x", schema=schema)
    assert r.applied and "*" not in r.after and "note" not in r.after.lower()


def test_unparseable_optimization_keeps_original():
    r = optimize_sql("SELECT 1")
    assert r.after.strip().upper().startswith("SELECT")
