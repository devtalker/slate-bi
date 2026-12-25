"""AST-based SQL Guardrail (Fail-Closed).

Responsibilities:
1. Parse SQL with sqlglot using the target dialect; any parse error rejects execution.
2. Enforce single read-only statement (SELECT / UNION / Subquery root; zero DML/DDL).
3. Recursively extract all physical tables (excluding CTE aliases) and enforce allowlist.
4. Optionally reject `SELECT *` and forbidden aggregations (e.g., `SUM(CAP)`).
5. Inject row-level security (RLS) by wrapping physical tables in inner subqueries:
       FROM (SELECT * FROM db.tbl WHERE perm_col IN (...)) AS __secured_t0
   with strict Fail-Closed semantics (empty or missing permission -> reject).
6. Enforce maximum row limit on all query roots (including Subquery) and bind parameters safely.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Literal

import sqlglot
from sqlglot import exp
from sqlglot.dialects.dialect import Dialect

from slate_server.template_engine import render_sql_template

PlaceholderStyle = Literal["qmark", "pyformat", "clickhouse"]
DialectRef = str | type[Dialect]

IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
SENTINEL_RE = re.compile(r"'(__SLATE_P_\d+__)'")

FORBIDDEN_NODE_TYPES = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Create,
    exp.Alter,
    exp.Merge,
    exp.Command,
    exp.Commit,
    exp.Rollback,
    exp.Grant,
    exp.Revoke,
)


class GuardrailError(ValueError):
    """Raised when a query violates any SQL Guardrail rule."""


@dataclass(frozen=True)
class GuardedQuery:
    sql: str
    params: list[Any]
    tables: list[str]
    rls_applied: bool


def _full_table_name(table: exp.Table) -> str:
    return ".".join(p for p in [table.catalog, table.db, table.name] if p)


def _cte_names(tree: exp.Expression) -> set[str]:
    return {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE) if cte.alias_or_name}


def extract_physical_tables(tree: exp.Expression) -> list[str]:
    ctes = _cte_names(tree)
    tables: list[str] = []
    for tbl in tree.find_all(exp.Table):
        if not tbl.name:
            continue
        if not tbl.db and tbl.name.lower() in ctes:
            continue
        full = _full_table_name(tbl)
        if full not in tables:
            tables.append(full)
    return tables


def _check_forbidden_aggs(tree: exp.Expression, forbid_aggs: list[tuple[str, str]]) -> None:
    """Check forbidden aggregations such as ('SUM', 'CAP')."""
    if not forbid_aggs:
        return
    normalized = {(fn.upper(), col.upper()) for fn, col in forbid_aggs}
    for agg in tree.find_all(exp.AggFunc):
        fn_name = agg.sql_name().upper()
        for col in agg.find_all(exp.Column):
            if (fn_name, col.name.upper()) in normalized:
                raise GuardrailError(f"Forbidden aggregation detected: {fn_name}({col.name})")


def _enforce_row_limit(tree: exp.Expression, max_rows: int) -> exp.Expression:
    """Cap or append outer row limit on SELECT, UNION, or Subquery roots."""
    if max_rows <= 0:
        return tree
    if isinstance(tree, exp.Subquery):
        tree.set("this", _enforce_row_limit(tree.this, max_rows))
        return tree
    existing = tree.args.get("limit")
    if isinstance(existing, exp.Limit) and isinstance(existing.expression, exp.Literal):
        try:
            current = int(existing.expression.this)
            if current <= max_rows:
                return tree
        except ValueError:
            pass
    if isinstance(tree, (exp.Select, exp.Union)):
        return tree.limit(max_rows)
    return tree


def _clickhouse_param_type(value: Any) -> str:
    if isinstance(value, bool):
        return "UInt8"
    if isinstance(value, int):
        return "Int64"
    if isinstance(value, float):
        return "Float64"
    return "String"


def _bind_sentinels(
    sql: str, token_map: dict[str, Any], placeholder_style: PlaceholderStyle
) -> tuple[str, list[Any]]:
    """Replace `'__SLATE_P_N__'` sentinels with dialect bind placeholders in exact SQL order."""
    bound_values: list[Any] = []

    def _sub(match: re.Match[str]) -> str:
        sentinel = match.group(1)
        if sentinel not in token_map:
            raise GuardrailError(f"Unknown parameter sentinel: {sentinel}")
        val = token_map[sentinel]
        idx = len(bound_values)
        bound_values.append(val)
        if placeholder_style == "qmark":
            return "?"
        if placeholder_style == "pyformat":
            return "%s"
        if placeholder_style == "clickhouse":
            return f"{{p{idx}:{_clickhouse_param_type(val)}}}"
        raise GuardrailError(f"Unsupported placeholder style: {placeholder_style}")

    final_sql = SENTINEL_RE.sub(_sub, sql)
    return final_sql, bound_values


def guard_and_compile_sql(
    sql_template: str,
    *,
    params: dict[str, Any] | None = None,
    declared_params: list[str] | None = None,
    dialect: DialectRef = "oracle",
    placeholder_style: PlaceholderStyle = "qmark",
    allowed_tables: set[str] | None = None,
    row_perm_field: str | None = None,
    allowed_row_values: list[str] | None = None,
    rls_target_tables: set[str] | None = None,
    forbid_select_star: bool = False,
    forbid_aggs: list[tuple[str, str]] | None = None,
    max_rows: int = 5000,
) -> GuardedQuery:
    """Full Fail-Closed pipeline: render -> AST parse -> validate -> RLS wrap -> bind."""
    rendered = render_sql_template(
        sql_template,
        params=params or {},
        declared_params=declared_params,
    )

    try:
        statements = [s for s in sqlglot.parse(rendered.sql_for_ast, read=dialect) if s is not None]
    except Exception as exc:
        raise GuardrailError(f"SQL AST parse failed ({dialect}): {exc}") from exc

    if len(statements) != 1:
        raise GuardrailError(f"Exactly one SELECT statement is required, got {len(statements)}")

    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union, exp.Subquery)):
        raise GuardrailError(f"Only read-only SELECT queries are permitted, got {type(tree).__name__}")

    for forbidden_cls in FORBIDDEN_NODE_TYPES:
        if tree.find(forbidden_cls) is not None:
            raise GuardrailError(f"Forbidden SQL operation detected: {forbidden_cls.__name__}")

    if forbid_select_star:
        for star in tree.find_all(exp.Star):
            if not isinstance(star.parent, exp.Count):
                raise GuardrailError("SELECT * is forbidden by policy")

    _check_forbidden_aggs(tree, forbid_aggs or [])

    tables = extract_physical_tables(tree)
    if allowed_tables is not None:
        if len(allowed_tables) == 0:
            raise GuardrailError("Access denied (Fail-Closed): subject allowed_tables is empty")
        allow_lower = {t.lower() for t in allowed_tables}
        for tbl in tables:
            if tbl.lower() not in allow_lower:
                raise GuardrailError(f"Table is not in subject allowlist: {tbl}")

    # Row-Level Security (Fail-Closed)
    token_map = dict(rendered.token_map)
    rls_applied = False
    if row_perm_field:
        if not IDENTIFIER_RE.match(row_perm_field):
            raise GuardrailError(f"Invalid row_perm_field identifier: {row_perm_field}")
        if allowed_row_values is None or len(allowed_row_values) == 0:
            raise GuardrailError(
                f"Access denied (Fail-Closed): no allowed row values for field '{row_perm_field}'"
            )
        if allowed_row_values != ["*"]:
            rls_applied = True
            target_lower = {t.lower() for t in rls_target_tables} if rls_target_tables else None
            ctes = _cte_names(tree)
            wrapped_count = 0

            for idx, tbl in enumerate(list(tree.find_all(exp.Table))):
                if not tbl.name:
                    continue
                if not tbl.db and tbl.name.lower() in ctes:
                    continue
                if not isinstance(tbl.parent, (exp.From, exp.Join)):
                    continue
                full = _full_table_name(tbl)
                if target_lower is not None and full.lower() not in target_lower:
                    continue

                in_tokens = []
                for val in allowed_row_values:
                    sentinel = f"__SLATE_P_{len(token_map)}__"
                    token_map[sentinel] = val
                    in_tokens.append(f"'{sentinel}'")

                alias = tbl.alias or tbl.name or f"__secured_t{idx}"
                sub_sql = f"SELECT * FROM {full} WHERE {row_perm_field} IN ({', '.join(in_tokens)})"
                sub_ast = sqlglot.parse_one(sub_sql, read=dialect)
                subquery = exp.Subquery(
                    this=sub_ast,
                    alias=exp.TableAlias(this=exp.to_identifier(alias)),
                )
                tbl.replace(subquery)
                wrapped_count += 1

            if wrapped_count == 0:
                raise GuardrailError(
                    "Access denied (Fail-Closed): RLS enabled but no target table was wrapped"
                )

    tree = _enforce_row_limit(tree, max_rows=max_rows)
    rewritten_sql = tree.sql(dialect=dialect, comments=False)

    try:
        sqlglot.parse_one(rewritten_sql, read=dialect)
    except Exception as exc:
        raise GuardrailError(f"Rewritten SQL failed round-trip validation: {exc}") from exc

    final_sql, bound_values = _bind_sentinels(rewritten_sql, token_map, placeholder_style)
    return GuardedQuery(
        sql=final_sql,
        params=bound_values,
        tables=tables,
        rls_applied=rls_applied,
    )
