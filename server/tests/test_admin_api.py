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

        # 3. Non-empty subject cannot be deleted without force=true
        del_blocked = client.delete("/api/admin/subjects/sales_test", headers=hdr)
        assert del_blocked.status_code == 400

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
