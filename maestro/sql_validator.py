"""FR-5.3: validate generated SQL before it is executed."""
from __future__ import annotations

from dataclasses import dataclass

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

_FORBIDDEN = (
    exp.Insert, exp.Update, exp.Delete, exp.Merge, exp.Create, exp.Drop,
    exp.Alter, exp.Command, exp.Grant, exp.TruncateTable, exp.Use, exp.Set,
    exp.Copy, exp.Transaction, exp.Commit, exp.Rollback,
)


class SqlValidationError(ValueError):
    pass


@dataclass(frozen=True)
class ValidatedSql:
    sql: str
    tables: tuple[str, ...]


def _cte_names(tree: exp.Expression) -> set[str]:
    return {c.alias_or_name.upper() for c in tree.find_all(exp.CTE)}


def _schema_allowed(table: exp.Table, allowed: frozenset[str]) -> bool:
    db, catalog = table.db.upper(), table.catalog.upper()
    if not db:
        return False
    if catalog:
        return f"{catalog}.{db}" in allowed
    return any(a.split(".")[-1] == db for a in allowed)


def validate_sql(sql: str, allowed_schemas: frozenset[str], row_limit: int = 1000) -> ValidatedSql:
    """Return the SQL with a row limit applied, or raise SqlValidationError."""
    if not sql or not sql.strip():
        raise SqlValidationError("empty SQL")
    try:
        statements = [s for s in sqlglot.parse(sql, read="snowflake") if s is not None]
    except ParseError as e:
        raise SqlValidationError(f"cannot parse SQL: {e}") from e
    if len(statements) != 1:
        raise SqlValidationError("exactly one statement is allowed")
    tree = statements[0]
    if not isinstance(tree, exp.Query):
        raise SqlValidationError("only SELECT statements are allowed")
    bad = next(tree.find_all(*_FORBIDDEN), None)
    if bad is not None:
        raise SqlValidationError(f"forbidden statement type: {type(bad).__name__}")

    ctes = _cte_names(tree)
    names: list[str] = []
    for t in tree.find_all(exp.Table):
        if not t.name:
            continue
        if not t.db and t.name.upper() in ctes:
            continue
        if not _schema_allowed(t, allowed_schemas):
            raise SqlValidationError(f"table not in an allowed schema: {t.sql(dialect='snowflake')}")
        names.append(t.sql(dialect="snowflake"))

    limit = tree.args.get("limit")
    current = None
    if limit is not None:
        lit = limit.expression
        if isinstance(lit, exp.Literal) and lit.is_int:
            current = int(lit.name)
    if current is None or current > row_limit:
        tree = tree.limit(row_limit, copy=True) if limit is None else _replace_limit(tree, row_limit)
    return ValidatedSql(sql=tree.sql(dialect="snowflake"), tables=tuple(dict.fromkeys(names)))


def _replace_limit(tree: exp.Query, row_limit: int) -> exp.Query:
    tree = tree.copy()
    tree.set("limit", None)
    return tree.limit(row_limit)
