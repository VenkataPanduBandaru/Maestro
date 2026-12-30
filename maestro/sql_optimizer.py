"""FR-5.1 and FR-5.2: split SQL into named parts and apply safe optimizations."""
from __future__ import annotations

import difflib
from dataclasses import dataclass

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.eliminate_ctes import eliminate_ctes
from sqlglot.optimizer.pushdown_projections import pushdown_projections
from sqlglot.optimizer.pushdown_predicates import pushdown_predicates
from sqlglot.optimizer.qualify import qualify

DIALECT = "snowflake"


@dataclass(frozen=True)
class SqlPart:
    name: str
    sql: str


def extract_parts(sql: str) -> list[SqlPart]:
    """Return each CTE and aliased FROM-subquery, followed by the main query."""
    tree = sqlglot.parse_one(sql, read=DIALECT)
    parts: list[SqlPart] = []
    for cte in tree.find_all(exp.CTE):
        parts.append(SqlPart(cte.alias_or_name, cte.this.sql(dialect=DIALECT, pretty=True)))
    for i, sub in enumerate(s for s in tree.find_all(exp.Subquery) if s.alias and not isinstance(s.parent, exp.CTE)):
        parts.append(SqlPart(sub.alias or f"subquery_{i}", sub.this.sql(dialect=DIALECT, pretty=True)))
    main = tree.copy()
    if main.args.get("with"):
        main.set("with", None)
    parts.append(SqlPart("main", main.sql(dialect=DIALECT, pretty=True)))
    return parts


@dataclass(frozen=True)
class OptimizeResult:
    before: str
    after: str
    changed: bool
    diff: str
    applied: bool  # False when optimization failed and the original was kept


def optimize_sql(sql: str, schema: dict | None = None) -> OptimizeResult:
    """Apply safe rewrites. With a schema, SELECT * is expanded and unused columns pruned.

    On any failure the original SQL is returned unchanged (applied=False).
    """
    before = sqlglot.parse_one(sql, read=DIALECT).sql(dialect=DIALECT, pretty=True)
    try:
        tree = sqlglot.parse_one(sql, read=DIALECT)
        if schema:
            tree = qualify(tree, schema=schema, dialect=DIALECT, validate_qualify_columns=False)
            tree = pushdown_projections(tree)
        tree = pushdown_predicates(tree)
        tree = eliminate_ctes(tree)
        after = tree.sql(dialect=DIALECT, pretty=True)
    except Exception:  # sqlglot raises many types; keep the original on any failure
        return OptimizeResult(before, before, False, "", False)
    diff = "\n".join(
        difflib.unified_diff(before.splitlines(), after.splitlines(), "before", "after", lineterm="")
    )
    return OptimizeResult(before, after, before != after, diff, True)

