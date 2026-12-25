"""End-to-end API tests for SlateBI Data Gateway (SQLite adapter, RLS, Excel export, lint)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from slate_server.auth import LocalAuthProvider, RequestContext
from slate_server.config import Settings
from slate_server.dialects.sqlite import SqliteAdapter
from slate_server.main import create_app
from slate_server.store import BoardSpec, DatasetSpec, SubjectSpec, WorkspaceStore, lint_board_html


def _build_test_client(tmp_path: Path) -> TestClient:
    adapter = SqliteAdapter(":memory:")
    conn = adapter._connect()
    conn.execute(
        """
        CREATE TABLE sales (
            biz_mon INTEGER,
            area TEXT,
            comp_nm TEXT,
            qty REAL
        )
        """
    )
    conn.executemany(
        "INSERT INTO sales VALUES (?, ?, ?, ?)",
        [
            (202611, "A区", "企业甲", 120.5),
            (202611, "B区", "企业乙", 88.0),
            (202611, "A区", "=HYPERLINK(\"http://evil\")", 10.0),
        ],
    )
    conn.commit()

    store = WorkspaceStore(tmp_path)
    subj_dir = tmp_path / "market"
    subj_dir.mkdir(parents=True)
    (subj_dir / "subject.yaml").write_text(
        "code: market\nname: 市场分析\ndatasource: sqlite_test\nallowed_tables:\n  - sales\n",
        encoding="utf-8",
    )
    store.upsert_dataset(
        "market",
        DatasetSpec(
            id="sales_by_mon",
            name="月度销量",
            sql="SELECT area, comp_nm, qty FROM sales WHERE biz_mon = ${p_mon}",
            params=["p_mon"],
            row_perm_field="area",
            export_columns={"area": "区域", "comp_nm": "企业名称", "qty": "销量"},
        ),
    )
    store.put_board(
        "market",
        BoardSpec(code="overview", name="概览", datasets=["sales_by_mon"]),
        "<!doctype html><html><body><script src='/static/slate-sdk.js'></script></body></html>",
    )

    auth = LocalAuthProvider(
        tokens={
            "tok_area_a": RequestContext(
                user_id="u_a",
                role="viewer",
                row_perms={"market": {"area": ["A区"]}},
            ),
            "tok_no_perm": RequestContext(
                user_id="u_none",
                role="viewer",
                row_perms={},
            ),
        },
        default_dev_token="tok_admin",
    )
    settings = Settings(slate_env="prod", slate_dev_token="tok_admin", slate_workspace_dir=str(tmp_path))
    app = create_app(
        settings=settings,
        store=store,
        adapters={"sqlite_test": adapter},
        auth=auth,
    )
    return TestClient(app)


def test_query_rls_isolation_and_fail_closed(tmp_path: Path) -> None:
    with _build_test_client(tmp_path) as client:
        # User restricted to A区 sees only A区 rows
        resp = client.post(
            "/api/datasets/query",
            headers={"Authorization": "Bearer tok_area_a"},
            json={"subject_code": "market", "dataset_id": "sales_by_mon", "params": {"p_mon": 202611}},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["rls_applied"] is True
        assert body["row_count"] == 2
        assert all(r["area"] == "A区" for r in body["rows"])

        # User with no row_perms is rejected (Fail-Closed)
        denied = client.post(
            "/api/datasets/query",
            headers={"Authorization": "Bearer tok_no_perm"},
            json={"subject_code": "market", "dataset_id": "sales_by_mon", "params": {"p_mon": 202611}},
        )
        assert denied.status_code == 400
        assert "Fail-Closed" in denied.json()["detail"]

        # Extra field (like raw SQL) is rejected by Pydantic extra="forbid"
        extra = client.post(
            "/api/datasets/query",
            headers={"Authorization": "Bearer tok_admin"},
            json={
                "subject_code": "market",
                "dataset_id": "sales_by_mon",
                "params": {"p_mon": 202611},
                "sql": "SELECT 1",
            },
        )
        assert extra.status_code == 422


def test_batch_query_and_excel_export(tmp_path: Path) -> None:
    with _build_test_client(tmp_path) as client:
        batch = client.post(
            "/api/datasets/batch-query",
            headers={"Authorization": "Bearer tok_area_a"},
            json={
                "subject_code": "market",
                "queries": [{"key": "q1", "dataset_id": "sales_by_mon", "params": {"p_mon": 202611}}],
            },
        )
        assert batch.status_code == 200
        assert batch.json()["results"]["q1"]["row_count"] == 2

        exp_resp = client.post(
            "/api/datasets/export",
            headers={"Authorization": "Bearer tok_area_a"},
            json={"subject_code": "market", "dataset_id": "sales_by_mon", "params": {"p_mon": 202611}},
        )
        assert exp_resp.status_code == 200
        assert exp_resp.content[:2] == b"PK"  # Valid xlsx zip header


def test_board_html_static_lint() -> None:
    ok_html = "<html><body><script src='/static/slate-sdk.js'></script><script>const x = [0,10,20,30,40];</script></body></html>"
    assert lint_board_html(ok_html) == []

    cdn_html = "<html><body><script src='https://cdn.jsdelivr.net/npm/dayjs@1/dayjs.min.js'></script><script>slate.query('ds1')</script></body></html>"
    assert lint_board_html(cdn_html) == []

    bad_html = "<html><body><script>fetch('/api'); window.parent.alert(1); setInterval(() => {}, 1000);</script></body></html>"
    violations = lint_board_html(bad_html)
    assert len(violations) == 3


def test_admin_wildcard_rls_and_token_revocation(tmp_path: Path) -> None:
    with _build_test_client(tmp_path) as client:
        # dev_admin with {"*": {"*": ["*"]}} must pass RLS check without Fail-Closed false deny
        resp = client.post(
            "/api/datasets/query",
            headers={"Authorization": "Bearer tok_admin"},
            json={"subject_code": "market", "dataset_id": "sales_by_mon", "params": {"p_mon": 202611}},
        )
        assert resp.status_code == 200
        assert resp.json()["rls_applied"] is False
        assert resp.json()["row_count"] == 3


def test_board_default_visibility_is_owner_and_adhoc_enforces_allowlist(tmp_path: Path) -> None:
    import asyncio
    from slate_server.ast_guard import GuardrailError
    from slate_server.engine import DatasetEngine

    spec = BoardSpec(code="draft_board", name="Draft")
    assert spec.visibility == "owner"

    auth = LocalAuthProvider(default_dev_token="tok_admin")
    assert auth.revoke_token("tok_admin") is True
    assert auth.revoke_token("tok_admin") is False

    adapter = SqliteAdapter(":memory:")
    conn = adapter._connect()
    conn.execute("CREATE TABLE sales (area TEXT, qty REAL)")
    conn.execute("CREATE TABLE secret (pw TEXT)")
    conn.execute("INSERT INTO sales VALUES ('A区', 10), ('B区', 20)")
    conn.execute("INSERT INTO secret VALUES ('topsecret')")
    conn.commit()

    store = WorkspaceStore(tmp_path)
    (tmp_path / "market").mkdir(parents=True, exist_ok=True)
    (tmp_path / "market" / "subject.yaml").write_text(
        "code: market\nname: Market\ndatasource: sqlite_test\nallowed_tables:\n  - sales\n",
        encoding="utf-8",
    )
    engine = DatasetEngine(store, {"sqlite_test": adapter})
    dev_ctx = RequestContext(user_id="dev1", role="developer", row_perms={"market": {"area": ["A区"]}})

    # Ad-hoc query to disallowed table must be rejected
    try:
        asyncio.run(engine.execute_ad_hoc_readonly(dev_ctx, "market", "SELECT pw FROM secret"))
        raise AssertionError("Expected GuardrailError for secret table")
    except GuardrailError as exc:
        assert "allowlist" in str(exc)

    # Ad-hoc query with row_perm_field must enforce developer's RLS
    res = asyncio.run(
        engine.execute_ad_hoc_readonly(
            dev_ctx, "market", "SELECT area, qty FROM sales", row_perm_field="area"
        )
    )
    assert res.row_count == 1
    assert res.rows[0]["area"] == "A区"


def test_bundled_demo_workspace_and_board_lint() -> None:
    from slate_server.demo_seed import create_demo_sqlite_adapter

    workspace_root = Path(__file__).resolve().parent.parent / "workspace"
    store = WorkspaceStore(workspace_root)

    # All shipped boards must pass static security lint with zero violations
    for subject in store.list_subjects():
        for board in store.list_boards(subject.code):
            _, html = store.get_board(subject.code, board.code)
            assert lint_board_html(html) == [], f"Board {subject.code}/{board.code} failed lint"

    # Offline retail_demo must execute end-to-end against seeded SQLite
    app = create_app(
        settings=Settings(slate_env="dev", slate_dev_token="tok_demo", clickhouse_http_enabled=False),
        store=store,
        adapters={"demo_sqlite": create_demo_sqlite_adapter()},
        auth=LocalAuthProvider(default_dev_token="tok_demo"),
    )
    with TestClient(app) as client:
        batch = client.post(
            "/api/datasets/batch-query",
            headers={"Authorization": "Bearer tok_demo"},
            json={
                "subject_code": "retail_demo",
                "queries": [
                    {"key": "opts", "dataset_id": "filter_options", "params": {}},
                    {
                        "key": "kpi",
                        "dataset_id": "kpi_summary",
                        "params": {"p_start_date": "2026-04-01", "p_end_date": "2026-06-30", "p_region": "East"},
                    },
                    {
                        "key": "trend",
                        "dataset_id": "monthly_trend",
                        "params": {"p_start_date": "2026-01-01", "p_end_date": "2026-12-31", "p_region": "East"},
                    },
                    {
                        "key": "mix",
                        "dataset_id": "region_product_mix",
                        "params": {"p_start_date": "2026-04-01", "p_end_date": "2026-06-30", "p_channel": "直销"},
                    },
                    {
                        "key": "customers",
                        "dataset_id": "top_customers",
                        "params": {"p_start_date": "2026-01-01", "p_end_date": "2026-12-31"},
                    },
                    {
                        "key": "orders",
                        "dataset_id": "order_details",
                        "params": {"p_start_date": "2026-04-01", "p_end_date": "2026-06-30", "p_region": "East"},
                    },
                ],
            },
        )
        assert batch.status_code == 200
        results = batch.json()["results"]
        assert results["opts"]["row_count"] == 48
        assert results["kpi"]["rows"][0]["total_revenue"] > 0
        assert results["kpi"]["rows"][0]["active_customers"] > 0
        assert results["trend"]["row_count"] == 12
        assert results["mix"]["row_count"] > 0
        assert results["customers"]["row_count"] == 10
        assert results["orders"]["row_count"] > 0

        exp_resp = client.post(
            "/api/datasets/export",
            headers={"Authorization": "Bearer tok_demo"},
            json={
                "subject_code": "retail_demo",
                "dataset_id": "order_details",
                "params": {"p_start_date": "2026-06-01", "p_end_date": "2026-06-30"},
            },
        )
        assert exp_resp.status_code == 200
        assert exp_resp.content[:2] == b"PK"


def test_clickhouse_demo_datasets_compile_with_typed_params() -> None:
    from slate_server.ast_guard import guard_and_compile_sql

    workspace_root = Path(__file__).resolve().parent.parent / "workspace"
    store = WorkspaceStore(workspace_root)
    subj = store.get_subject("hackernews_demo")

    sample_params = {
        "p_start_date": "2022-01-01",
        "p_end_date": "2022-12-31",
        "p_min_score": 50,
        "p_keyword": "AI",
    }
    for ds in store.list_datasets("hackernews_demo"):
        params = {k: v for k, v in sample_params.items() if k in ds.params}
        guarded = guard_and_compile_sql(
            ds.sql,
            params=params,
            declared_params=ds.params,
            dialect="clickhouse",
            placeholder_style="clickhouse",
            allowed_tables=set(subj.allowed_tables),
        )
        assert guarded.tables == ["hackernews"]
        if "p_start_date" in ds.params:
            assert "{p0:String}" in guarded.sql
            assert guarded.params[0] == "2022-01-01"
