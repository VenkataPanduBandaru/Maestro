import pytest

from maestro.sql_validator import SqlValidationError, validate_sql

ALLOWED = frozenset({"DEVDIGITALDB.MAESTRO"})


def ok(sql, **kw):
    return validate_sql(sql, ALLOWED, **kw)


def test_select_gets_row_limit():
    out = ok("SELECT * FROM DEVDIGITALDB.MAESTRO.SAMPLE_CUSTOMERS")
    assert "LIMIT 1000" in out.sql


def test_existing_small_limit_kept_large_capped():
    assert "LIMIT 5" in ok("SELECT 1 FROM DEVDIGITALDB.MAESTRO.T LIMIT 5").sql
    assert "LIMIT 1000" in ok("SELECT 1 FROM DEVDIGITALDB.MAESTRO.T LIMIT 99999").sql


def test_cte_names_are_not_treated_as_tables():
    sql = "WITH a AS (SELECT 1 AS x FROM DEVDIGITALDB.MAESTRO.T) SELECT x FROM a"
    assert ok(sql).tables == ("DEVDIGITALDB.MAESTRO.T",)


@pytest.mark.parametrize("sql", [
    "INSERT INTO DEVDIGITALDB.MAESTRO.T VALUES (1)",
    "UPDATE DEVDIGITALDB.MAESTRO.T SET a=1",
    "DELETE FROM DEVDIGITALDB.MAESTRO.T",
    "DROP TABLE DEVDIGITALDB.MAESTRO.T",
    "CREATE TABLE DEVDIGITALDB.MAESTRO.X AS SELECT 1",
    "TRUNCATE TABLE DEVDIGITALDB.MAESTRO.T",
    "ALTER TABLE DEVDIGITALDB.MAESTRO.T ADD COLUMN c INT",
    "GRANT SELECT ON TABLE DEVDIGITALDB.MAESTRO.T TO ROLE R",
])
def test_ddl_and_dml_blocked(sql):
    with pytest.raises(SqlValidationError):
        ok(sql)


def test_multi_statement_blocked():
    with pytest.raises(SqlValidationError):
        ok("SELECT 1 FROM DEVDIGITALDB.MAESTRO.T; SELECT 2 FROM DEVDIGITALDB.MAESTRO.T")


def test_select_hidden_in_dml_blocked():
    with pytest.raises(SqlValidationError):
        ok("WITH a AS (SELECT 1) INSERT INTO DEVDIGITALDB.MAESTRO.T SELECT * FROM a")


@pytest.mark.parametrize("sql", [
    "SELECT * FROM PROD.PUBLIC.SECRETS",
    "SELECT * FROM DEVDIGITALDB.OTHER.T",
    "SELECT * FROM T",
    "SELECT * FROM DEVDIGITALDB.MAESTRO.T JOIN OTHERDB.PUBLIC.U ON 1=1",
    "SELECT * FROM DEVDIGITALDB.MAESTRO.T WHERE id IN (SELECT id FROM OTHERDB.PUBLIC.U)",
])
def test_non_allowlisted_tables_blocked(sql):
    with pytest.raises(SqlValidationError):
        ok(sql)


@pytest.mark.parametrize("sql", ["", "   ", "SELEC FROM"])
def test_empty_or_unparseable_blocked(sql):
    with pytest.raises(SqlValidationError):
        ok(sql)
