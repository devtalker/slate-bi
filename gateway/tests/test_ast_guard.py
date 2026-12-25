"""Tests for SQL template rendering and AST Guardrail (including Fail-Closed RLS & red-team)."""

from __future__ import annotations

import pytest

from slate_gateway.ast_guard import GuardrailError, guard_and_compile_sql
from slate_gateway.template_engine import TemplateRenderError, render_sql_template


def test_template_conditional_blocks_and_params() -> None:
    sql = """
    SELECT comp_nm, m_sq
    FROM yxuser.ads_sale_mkt_comp_ent_m
    WHERE biz_mon = ${p_biz_mon}
      /*% if p_area %*/
      AND comp_locate_area = '${p_area}'
      /*% end %*/
      AND {[ comp_nm = '${p_comp}' ]}
    """
    r1 = render_sql_template(sql, {"p_biz_mon": 202611, "p_area": "内蒙乌海区域", "p_comp": ""})
    assert "comp_locate_area" in r1.sql_for_ast
    assert "1=1" in r1.sql_for_ast
    assert len(r1.ordered_params) == 2

    r2 = render_sql_template(sql, {"p_biz_mon": 202611})
    assert "comp_locate_area" not in r2.sql_for_ast
    assert len(r2.ordered_params) == 1


def test_template_missing_required_param_raises() -> None:
    with pytest.raises(TemplateRenderError):
        render_sql_template("SELECT 1 FROM t WHERE a = ${p_a}", {})


def test_rls_inner_subquery_wrap_and_fail_closed() -> None:
    sql = """
    SELECT e.COMP_NM, e.M_SQ
    FROM YXUSER.ADS_SALE_MKT_COMP_ENT_M e
    WHERE e.BIZ_MON = ${p_biz_mon}
    """
    # Fail-Closed when allowed_row_values is None or empty
    with pytest.raises(GuardrailError, match="Fail-Closed"):
        guard_and_compile_sql(
            sql,
            params={"p_biz_mon": 202611},
            dialect="oracle",
            row_perm_field="COMP_LOCATE_AREA",
            allowed_row_values=None,
        )

    with pytest.raises(GuardrailError, match="Fail-Closed"):
        guard_and_compile_sql(
            sql,
            params={"p_biz_mon": 202611},
            dialect="oracle",
            row_perm_field="COMP_LOCATE_AREA",
            allowed_row_values=[],
        )

    # Normal RLS wrap with inner subquery and parameterized values
    guarded = guard_and_compile_sql(
        sql,
        params={"p_biz_mon": 202611},
        dialect="oracle",
        placeholder_style="qmark",
        allowed_tables={"YXUSER.ADS_SALE_MKT_COMP_ENT_M"},
        row_perm_field="COMP_LOCATE_AREA",
        allowed_row_values=["宁夏银川区域", "宁夏吴忠区域"],
    )
    assert guarded.rls_applied is True
    assert "COMP_LOCATE_AREA IN (?, ?)" in guarded.sql
    assert guarded.params == ["宁夏银川区域", "宁夏吴忠区域", 202611]


def test_rls_wildcard_grants_unrestricted() -> None:
    guarded = guard_and_compile_sql(
        "SELECT comp_nm FROM yxuser.t1 WHERE biz_mon = ${p_mon}",
        params={"p_mon": 202611},
        dialect="oracle",
        row_perm_field="COMP_LOCATE_AREA",
        allowed_row_values=["*"],
    )
    assert guarded.rls_applied is False
    assert "COMP_LOCATE_AREA" not in guarded.sql


@pytest.mark.parametrize(
    "bad_sql",
    [
        "DELETE FROM yxuser.t1",
        "DROP TABLE yxuser.t1",
        "SELECT 1 FROM yxuser.t1; DROP TABLE yxuser.t1",
        "INSERT INTO yxuser.t1 VALUES (1)",
        "UPDATE yxuser.t1 SET a = 1",
    ],
)
def test_red_team_blocks_dml_ddl_and_multi_stmt(bad_sql: str) -> None:
    with pytest.raises(GuardrailError):
        guard_and_compile_sql(bad_sql, dialect="oracle")


def test_red_team_table_allowlist_blocks_union_steal() -> None:
    sql = """
    SELECT comp_nm FROM yxuser.allowed_tbl
    UNION ALL
    SELECT password FROM sys.secret_users
    """
    with pytest.raises(GuardrailError, match="allowlist"):
        guard_and_compile_sql(
            sql,
            dialect="oracle",
            allowed_tables={"yxuser.allowed_tbl"},
        )


def test_red_team_forbid_agg_and_select_star() -> None:
    with pytest.raises(GuardrailError, match="Forbidden aggregation"):
        guard_and_compile_sql(
            "SELECT SUM(CAP) FROM yxuser.t1",
            dialect="oracle",
            forbid_aggs=[("SUM", "CAP")],
        )

    with pytest.raises(GuardrailError, match="SELECT \\*"):
        guard_and_compile_sql(
            "SELECT * FROM yxuser.t1",
            dialect="oracle",
            forbid_select_star=True,
        )


def test_dm8_custom_dialect_preserves_dayofweek() -> None:
    from slate_gateway.dialects.dm8 import Dm8Dialect

    guarded = guard_and_compile_sql(
        "SELECT DAYOFWEEK(TO_DATE(CAST(${p_dt} AS VARCHAR(8)), 'YYYYMMDD')) FROM yxuser.t1",
        params={"p_dt": "20261221"},
        dialect=Dm8Dialect,
    )
    assert "DAYOFWEEK(" in guarded.sql
    assert "DAY_OF_WEEK(" not in guarded.sql


def test_comment_strip_preserves_string_literals() -> None:
    sql = """
    -- doc comment with ${p_fake}
    SELECT '--not-a-comment' AS a, '/*also-literal*/' AS b
    FROM yxuser.t1
    WHERE biz_mon = ${p_mon}
    """
    rendered = render_sql_template(sql, {"p_mon": 202611})
    assert "'--not-a-comment'" in rendered.sql_for_ast
    assert "'/*also-literal*/'" in rendered.sql_for_ast
    assert len(rendered.ordered_params) == 1


def test_subquery_root_enforces_limit_and_empty_allowlist_fails_closed() -> None:
    guarded = guard_and_compile_sql(
        "(SELECT a FROM yxuser.t1)",
        dialect="oracle",
        allowed_tables={"yxuser.t1"},
        max_rows=100,
    )
    assert "100" in guarded.sql

    with pytest.raises(GuardrailError, match="allowed_tables is empty"):
        guard_and_compile_sql("SELECT a FROM yxuser.t1", dialect="oracle", allowed_tables=set())
