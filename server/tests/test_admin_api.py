"""Tests for SlateBI Admin REST API (`/api/admin/*`)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from slate_server.auth import LocalAuthProvider, RequestContext
from slate_server.config import Settings
from slate_server.demo_seed import create_demo_sqlite_adapter
from slate_server.main import create_app
from slate_server.store import BoardSpec, WorkspaceStore


def _build_admin_client(tmp_path: Path) -> TestClient:
    adapter = create_demo_sqlite_adapter()
    store = WorkspaceStore(tmp_path)
    auth = LocalAuthProvider(default_dev_token="tok_admin")
    auth.register_token(
        "tok_viewer",
        RequestContext(user_id="viewer_1", role="viewer", row_perms={}),
    )
    app = create_app(
        settings=Settings(slate_env="prod", slate_dev_token="tok_admin", clickhouse_http_enabled=False),
        store=store,
        adapters={"demo_sqlite": adapter},
        auth=auth,
    )
    return TestClient(app)


def test_admin_api_requires_author_role(tmp_path: Path) -> None:
    with _build_admin_client(tmp_path) as client:
        assert client.get("/api/admin/overview").status_code == 401
        assert (
            client.get("/api/admin/overview", headers={"Authorization": "Bearer tok_viewer"}).status_code
            == 403
        )
        ok = client.get("/api/admin/overview", headers={"Authorization": "Bearer tok_admin"})
        assert ok.status_code == 200
        assert ok.json()["counts"]["datasources"] == 1


def test_admin_datasources_and_schema_introspection(tmp_path: Path) -> None:
    hdr = {"Authorization": "Bearer tok_admin"}
    with _build_admin_client(tmp_path) as client:
        ds_list = client.get("/api/admin/datasources", headers=hdr)
        assert ds_list.status_code == 200
        assert ds_list.json()["datasources"][0]["name"] == "demo_sqlite"

        test_res = client.post("/api/admin/datasources/demo_sqlite/test", headers=hdr)
        assert test_res.status_code == 200
        assert test_res.json()["ok"] is True
        assert test_res.json()["sample_table_count"] >= 2

        tables = client.get("/api/admin/datasources/demo_sqlite/tables", headers=hdr)
        assert tables.status_code == 200
        names = [t["table"] for t in tables.json()["tables"]]
        assert "sales_orders" in names

        cols = client.get("/api/admin/datasources/demo_sqlite/tables/sales_orders/columns", headers=hdr)
        assert cols.status_code == 200
        col_names = [c["name"] for c in cols.json()["columns"]]
        assert "revenue" in col_names


def test_admin_subject_dataset_trial_and_board_lifecycle(tmp_path: Path) -> None:
    hdr = {"Authorization": "Bearer tok_admin"}
    with _build_admin_client(tmp_path) as client:
        # 1. Create subject
        s_resp = client.post(
            "/api/admin/subjects",
            headers=hdr,
            json={
                "id": "sales_test",
                "code": "sales_test",
                "name": "销售测试主题",
                "description": "自动化测试主题",
                "datasource": "demo_sqlite",
                "allowed_tables": ["sales_orders"],
            },
        )
        assert s_resp.status_code == 200
        assert s_resp.json()["saved"] is True

        # 2. Upsert dataset & trial SQL with template params
        d_resp = client.post(
            "/api/admin/subjects/sales_test/datasets",
            headers=hdr,
            json={
                "id": "region_rev",
                "name": "大区营收",
                "sql": "SELECT region_name, ROUND(SUM(revenue), 2) AS rev FROM sales_orders WHERE {[ region_code = '${p_region}' ]} GROUP BY region_name",
                "params": ["p_region"],
            },
        )
        assert d_resp.status_code == 200

        trial_ok = client.post(
            "/api/admin/sql/trial",
            headers=hdr,
            json={
                "subject_code": "sales_test",
                "sql": "SELECT region_name, ROUND(SUM(revenue), 2) AS rev FROM sales_orders WHERE {[ region_code = '${p_region}' ]} GROUP BY region_name",
                "params": {"p_region": "East"},
                "declared_params": ["p_region"],
                "limit": 10,
            },
        )
        assert trial_ok.status_code == 200
        assert trial_ok.json()["row_count"] == 1
        assert trial_ok.json()["rows"][0]["region_name"] == "华东区"

        # Disallowed table & DML must be blocked by AST guardrail
        trial_denied = client.post(
            "/api/admin/sql/trial",
            headers=hdr,
            json={
                "subject_code": "sales_test",
                "sql": "SELECT * FROM regional_targets",
            },
        )
        assert trial_denied.status_code == 400
        assert "allowlist" in trial_denied.json()["detail"]

        # 3. Non-empty subject cannot be deleted (409 Conflict)
        del_blocked = client.delete("/api/admin/subjects/sales_test", headers=hdr)
        assert del_blocked.status_code == 409
        assert del_blocked.json()["code"] == "DEPENDENCY_CONFLICT"
        assert len(del_blocked.json()["dependents"]) == 1

        path = "/api/admin/subjects/sales_test/boards"
        draft = {"name": "销售", "html": '<script>slate.query("region_rev")</script>'}
        assert client.post(path, json=draft).status_code == 401
        created = client.post(path, headers=hdr, json=draft).json()["board"]
        assert created["datasets"] == ["region_rev"]
        url = f"{path}/{created['id']}"
        assert client.get(url, headers={"Authorization": "Bearer tok_viewer"}).status_code == 403
        draft["id"] = created["id"]
        unsafe = "<script>fetch('/')</script>"
        assert client.post("/api/admin/boards/preview", headers=hdr, json={"html": unsafe}).is_error
        assert client.post(path, headers=hdr, json={**draft, "html": unsafe}).is_error
        assert client.post(path, headers=hdr, json={**draft, "datasets": ["missing"]}).is_error
        assert client.get(url, headers=hdr).json()["html"] == draft["html"]
        draft["html"] = "<h1>修改</h1>"
        assert client.post(path, headers=hdr, json=draft).is_success
        assert client.get(url, headers=hdr).json()["html"] == draft["html"]
        assert client.delete(url, headers=hdr).is_success

        # 4. Put a board via store, list, update meta, and delete
        store = WorkspaceStore(tmp_path)
        store.put_board(
            "sales_test",
            BoardSpec(code="b1", name="原看板名", visibility="owner", datasets=["region_rev"]),
            "<html><body><script>slate.query('region_rev')</script></body></html>",
        )
        boards = client.get("/api/admin/boards", headers=hdr).json()["boards"]
        assert len(boards) == 1 and boards[0]["code"] == "b1"

        upd = client.patch(
            "/api/admin/subjects/sales_test/boards/b1",
            headers=hdr,
            json={"name": "新看板名", "visibility": "authenticated", "description": "已公开"},
        )
        assert upd.status_code == 200
        assert upd.json()["board"]["name"] == "新看板名"
        assert upd.json()["board"]["visibility"] == "authenticated"

        assert client.delete("/api/admin/subjects/sales_test/boards/b1", headers=hdr).status_code == 200
        assert client.delete("/api/admin/subjects/sales_test/datasets/region_rev", headers=hdr).status_code == 200
        assert client.delete("/api/admin/subjects/sales_test", headers=hdr).status_code == 200


def test_admin_meta_db_datasource_crud_auto_ids_and_audit(tmp_path: Path) -> None:
    hdr = {"Authorization": "Bearer tok_admin"}
    custom_db = tmp_path / "custom_biz.db"
    with _build_admin_client(tmp_path) as client:
        # 1. Create custom SQLite datasource via API & verify persistence + config masking
        create_ds = client.post(
            "/api/admin/datasources",
            headers=hdr,
            json={
                "name": "local_biz",
                "dialect": "sqlite",
                "description": "自定义本地业务库",
                "config": {"db_path": str(custom_db)},
            },
        )
        assert create_ds.status_code == 200
        assert create_ds.json()["datasource"]["is_builtin"] is False

        detail = client.get("/api/admin/datasources/local_biz", headers=hdr)
        assert detail.status_code == 200
        assert detail.json()["config"]["db_path"] == str(custom_db)

        # Built-in datasource cannot be deleted
        assert client.delete("/api/admin/datasources/demo_sqlite", headers=hdr).status_code == 400

        # 2. Auto-generated standard UUIDs + optional semantic code uniqueness
        import uuid

        subj_resp = client.post(
            "/api/admin/subjects",
            headers=hdr,
            json={
                "name": "自动UUID主题",
                "code": "auto_sales",
                "datasource": "demo_sqlite",
                "allowed_tables": ["sales_orders"],
            },
        )
        assert subj_resp.status_code == 200
        subj_id = subj_resp.json()["subject"]["id"]
        assert str(uuid.UUID(subj_id)) == subj_id
        assert subj_resp.json()["subject"]["code"] == "auto_sales"

        # Duplicate subject semantic code must be rejected
        dup_subj = client.post(
            "/api/admin/subjects",
            headers=hdr,
            json={
                "name": "重复编码主题",
                "code": "auto_sales",
                "datasource": "demo_sqlite",
                "allowed_tables": ["sales_orders"],
            },
        )
        assert dup_subj.status_code == 400
        assert "already exists" in dup_subj.json()["detail"]

        ds_resp = client.post(
            f"/api/admin/subjects/{subj_id}/datasets",
            headers=hdr,
            json={
                "name": "自动UUID数据集",
                "code": "order_cnt",
                "sql": "SELECT COUNT(1) AS cnt FROM sales_orders",
            },
        )
        assert ds_resp.status_code == 200
        ds_id = ds_resp.json()["dataset"]["id"]
        assert str(uuid.UUID(ds_id)) == ds_id
        assert ds_resp.json()["dataset"]["code"] == "order_cnt"

        # Duplicate dataset semantic code in same subject must be rejected
        dup_ds = client.post(
            f"/api/admin/subjects/{subj_id}/datasets",
            headers=hdr,
            json={
                "name": "重复数据集",
                "code": "order_cnt",
                "sql": "SELECT COUNT(1) AS cnt FROM sales_orders",
            },
        )
        assert dup_ds.status_code == 400
        assert "already exists" in dup_ds.json()["detail"]

        # Updating same dataset keeping its own code must succeed
        upd_ds = client.post(
            f"/api/admin/subjects/{subj_id}/datasets",
            headers=hdr,
            json={
                "id": ds_id,
                "name": "自动UUID数据集-改名",
                "code": "order_cnt",
                "sql": "SELECT COUNT(1) AS cnt FROM sales_orders",
            },
        )
        assert upd_ds.status_code == 200

        # 3. Trial query writes to SQLite audit log
        trial = client.post(
            "/api/admin/sql/trial",
            headers=hdr,
            json={"subject_code": subj_id, "sql": "SELECT COUNT(1) AS cnt FROM sales_orders"},
        )
        assert trial.status_code == 200

        logs = client.get("/api/admin/audit-logs?limit=10", headers=hdr)
        assert logs.status_code == 200
        assert len(logs.json()["logs"]) >= 1
        assert logs.json()["logs"][0]["action"] == "sql_trial"

        # 4. Delete custom datasource
        assert client.delete("/api/admin/datasources/local_biz", headers=hdr).status_code == 200
        assert client.get("/api/admin/datasources/local_biz", headers=hdr).status_code == 400


def test_subject_multi_datasource_and_scoped_allowlist(tmp_path: Path) -> None:
    """Subject supports 1 default datasource + optional extra_datasources with per-source allowlists."""
    import sqlite3

    hdr = {"Authorization": "Bearer tok_admin"}
    extra_db = tmp_path / "extra_finance.db"
    conn = sqlite3.connect(extra_db)
    conn.execute("CREATE TABLE budget_targets (region TEXT, target_amt REAL)")
    conn.execute("INSERT INTO budget_targets VALUES ('East', 999.5)")
    # Intentionally create a table with the SAME name as primary datasource to verify scoped allowlist isolation
    conn.execute("CREATE TABLE sales_orders (secret_note TEXT)")
    conn.execute("INSERT INTO sales_orders VALUES ('should_be_blocked_on_extra_ds')")
    conn.commit()
    conn.close()

    with _build_admin_client(tmp_path) as client:
        # Register an extra datasource
        assert (
            client.post(
                "/api/admin/datasources",
                headers=hdr,
                json={
                    "name": "finance_db",
                    "dialect": "sqlite",
                    "description": "财务附加库",
                    "config": {"db_path": str(extra_db)},
                },
            ).status_code
            == 200
        )

        # Duplicate primary datasource inside extra_datasources must be rejected
        dup_resp = client.post(
            "/api/admin/subjects",
            headers=hdr,
            json={
                "id": "multi_subj",
                "name": "多源经营主题",
                "datasource": "demo_sqlite",
                "allowed_tables": ["sales_orders"],
                "extra_datasources": {"demo_sqlite": ["regional_targets"]},
            },
        )
        assert dup_resp.status_code == 400

        # Create subject with 1 primary datasource + 1 extra datasource
        subj_resp = client.post(
            "/api/admin/subjects",
            headers=hdr,
            json={
                "id": "multi_subj",
                "code": "multi_subj",
                "name": "多源经营主题",
                "datasource": "demo_sqlite",
                "allowed_tables": ["sales_orders"],
                "extra_datasources": {"finance_db": ["budget_targets"]},
            },
        )
        assert subj_resp.status_code == 200
        assert subj_resp.json()["subject"]["extra_datasources"] == {"finance_db": ["budget_targets"]}

        # Datasource referenced as extra_datasource cannot be deleted
        del_ds_blocked = client.delete("/api/admin/datasources/finance_db", headers=hdr)
        assert del_ds_blocked.status_code == 409
        assert del_ds_blocked.json()["code"] == "DEPENDENCY_CONFLICT"

        # Querying extra datasource's allowed table succeeds
        trial_extra_ok = client.post(
            "/api/admin/sql/trial",
            headers=hdr,
            json={
                "subject_code": "multi_subj",
                "datasource": "finance_db",
                "sql": "SELECT region, target_amt FROM budget_targets",
            },
        )
        assert trial_extra_ok.status_code == 200
        assert trial_extra_ok.json()["rows"] == [{"region": "East", "target_amt": 999.5}]

        # Table allowed on primary datasource (`sales_orders`) MUST be denied on extra datasource
        trial_cross_table = client.post(
            "/api/admin/sql/trial",
            headers=hdr,
            json={
                "subject_code": "multi_subj",
                "datasource": "finance_db",
                "sql": "SELECT secret_note FROM sales_orders",
            },
        )
        assert trial_cross_table.status_code == 400
        assert "allowlist" in trial_cross_table.json()["detail"]

        # Unrelated/unauthorized datasource must be denied on trial and dataset upsert
        assert (
            client.post(
                "/api/admin/datasources",
                headers=hdr,
                json={
                    "name": "other_db",
                    "dialect": "sqlite",
                    "description": "未授权库",
                    "config": {"db_path": ":memory:"},
                },
            ).status_code
            == 200
        )
        unauth_trial = client.post(
            "/api/admin/sql/trial",
            headers=hdr,
            json={
                "subject_code": "multi_subj",
                "datasource": "other_db",
                "sql": "SELECT 1",
            },
        )
        assert unauth_trial.status_code == 400
        assert "not authorized" in unauth_trial.json()["detail"]

        unauth_ds = client.post(
            "/api/admin/subjects/multi_subj/datasets",
            headers=hdr,
            json={
                "id": "bad_ds",
                "name": "越权数据源数据集",
                "datasource": "other_db",
                "sql": "SELECT 1",
            },
        )
        assert unauth_ds.status_code == 400
        assert "not authorized" in unauth_ds.json()["detail"]

        # Save dataset bound to extra datasource & execute via public POST /api/datasets/query
        ok_ds = client.post(
            "/api/admin/subjects/multi_subj/datasets",
            headers=hdr,
            json={
                "id": "budget_kpi",
                "name": "预算目标",
                "datasource": "finance_db",
                "sql": "SELECT region, target_amt FROM budget_targets",
            },
        )
        assert ok_ds.status_code == 200
        assert ok_ds.json()["dataset"]["datasource"] == "finance_db"

        q_res = client.post(
            "/api/datasets/query",
            headers=hdr,
            json={"subject_code": "multi_subj", "dataset_id": "budget_kpi", "params": {}},
        )
        assert q_res.status_code == 200
        assert q_res.json()["rows"] == [{"region": "East", "target_amt": 999.5}]

        # Removing extra_datasource still referenced by dataset must be blocked
        remove_blocked = client.post(
            "/api/admin/subjects",
            headers=hdr,
            json={
                "id": "multi_subj",
                "code": "multi_subj",
                "name": "多源经营主题",
                "datasource": "demo_sqlite",
                "allowed_tables": ["sales_orders"],
                "extra_datasources": {},
            },
        )
        assert remove_blocked.status_code == 409
        assert remove_blocked.json()["code"] == "DEPENDENCY_CONFLICT"
        assert "still referenced" in remove_blocked.json()["detail"]


def test_lineage_and_fail_closed_dependency_guards(tmp_path: Path) -> None:
    """Verify 4-layer lineage, focus-node slicing, and strict delete/edit dependency blocking."""
    hdr = {"Authorization": "Bearer tok_admin"}
    with _build_admin_client(tmp_path) as client:
        # 1. Create subject with two tables
        assert (
            client.post(
                "/api/admin/subjects",
                headers=hdr,
                json={
                    "id": "biz_lineage",
                    "code": "biz_lineage",
                    "name": "血缘测试主题",
                    "datasource": "demo_sqlite",
                    "allowed_tables": ["sales_orders", "regional_targets"],
                },
            ).status_code
            == 200
        )

        # 2. Create two datasets (one uses CTE + optional conditional block referencing regional_targets)
        assert (
            client.post(
                "/api/admin/subjects/biz_lineage/datasets",
                headers=hdr,
                json={
                    "id": "rev_kpi",
                    "name": "营收指标",
                    "sql": (
                        "WITH o AS (SELECT region_code, SUM(revenue) AS rev FROM sales_orders GROUP BY region_code) "
                        "SELECT o.region_code, o.rev FROM o "
                        "/*% if p_with_target %*/ LEFT JOIN regional_targets t ON o.region_code = t.region_code /*% end %*/"
                    ),
                    "params": ["p_with_target"],
                },
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/admin/subjects/biz_lineage/datasets",
                headers=hdr,
                json={
                    "id": "orphan_ds",
                    "name": "未引用数据集",
                    "sql": "SELECT COUNT(1) AS cnt FROM sales_orders",
                },
            ).status_code
            == 200
        )

        # 3. Create a board declaring rev_kpi in YAML and also calling another dataset in HTML
        store = WorkspaceStore(tmp_path)
        store.put_board(
            "biz_lineage",
            BoardSpec(id="exec_board", code="exec_board", name="经营看板", datasets=["rev_kpi"]),
            (
                "<html><body><script>"
                "slate.query('rev_kpi', {});"
                "slate.batchQuery([{ dataset_id: 'orphan_ds', params: {} }]);"
                "</script></body></html>"
            ),
        )

        # 4. Deleting a dataset referenced in board.yaml MUST be blocked (409)
        del_rev = client.delete("/api/admin/subjects/biz_lineage/datasets/rev_kpi", headers=hdr)
        assert del_rev.status_code == 409
        assert del_rev.json()["code"] == "DEPENDENCY_CONFLICT"
        assert del_rev.json()["dependents"][0]["id"] == "exec_board"

        # 5. Deleting a dataset referenced ONLY in board HTML (undeclared) MUST also be blocked (409)
        del_orphan = client.delete("/api/admin/subjects/biz_lineage/datasets/orphan_ds", headers=hdr)
        assert del_orphan.status_code == 409
        assert del_orphan.json()["dependents"][0]["source"] == "html"

        # 6. Removing a table from Subject allowlist that is still referenced by Dataset SQL MUST be blocked (409)
        shrink_tables = client.post(
            "/api/admin/subjects",
            headers=hdr,
            json={
                "id": "biz_lineage",
                "code": "biz_lineage",
                "name": "血缘测试主题",
                "datasource": "demo_sqlite",
                "allowed_tables": ["sales_orders"],
            },
        )
        assert shrink_tables.status_code == 409
        assert shrink_tables.json()["code"] == "DEPENDENCY_CONFLICT"
        assert any(d["table"] == "regional_targets" for d in shrink_tables.json()["dependents"])

        # 7. Full subject lineage graph & focus-node slicing for modal display
        full_lin = client.get("/api/admin/subjects/biz_lineage/lineage", headers=hdr)
        assert full_lin.status_code == 200
        g = full_lin.json()
        assert g["summary"]["table_count"] == 2
        assert g["summary"]["dataset_count"] == 2
        assert g["summary"]["board_count"] == 1
        assert g["summary"]["warning_count"] >= 1  # undeclared HTML reference on exec_board

        ds_lin = client.get(
            "/api/admin/subjects/biz_lineage/lineage?node_id=dataset:rev_kpi",
            headers=hdr,
        )
        assert ds_lin.status_code == 200
        sub = ds_lin.json()
        assert sub["focus_node_id"] == "dataset:rev_kpi"
        upstream_ids = {n["id"] for n in sub["upstream"]}
        downstream_ids = {n["id"] for n in sub["downstream"]}
        assert "table:demo_sqlite::sales_orders" in upstream_ids
        assert "table:demo_sqlite::regional_targets" in upstream_ids
        assert "datasource:demo_sqlite" in upstream_ids
        assert "board:exec_board" in downstream_ids
        assert "dataset:orphan_ds" not in upstream_ids | downstream_ids

        # 8. Board-focused lineage slice includes both datasets and upstream tables
        board_lin = client.get(
            "/api/admin/subjects/biz_lineage/lineage?node_id=board:exec_board",
            headers=hdr,
        )
        assert board_lin.status_code == 200
        b_up = {n["id"] for n in board_lin.json()["upstream"]}
        assert {"dataset:rev_kpi", "dataset:orphan_ds", "table:demo_sqlite::sales_orders"} <= b_up

        # 9. After deleting the board, datasets and subject can be deleted cleanly
        assert client.delete("/api/admin/subjects/biz_lineage/boards/exec_board", headers=hdr).status_code == 200
        assert client.delete("/api/admin/subjects/biz_lineage/datasets/rev_kpi", headers=hdr).status_code == 200
        assert client.delete("/api/admin/subjects/biz_lineage/datasets/orphan_ds", headers=hdr).status_code == 200
        assert client.delete("/api/admin/subjects/biz_lineage", headers=hdr).status_code == 200
