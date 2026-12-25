"""Admin REST API router for SlateBI Portal & Lightweight Management Console.

Mounted under `/api/admin` inside the unified FastAPI server (`slate_server`).
All endpoints require `admin` or `developer` role and reuse `WorkspaceStore`,
`DatasetEngine`, and `sqlglot` AST guardrails.
"""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field

from slate_server.auth import AuthError, AuthProvider, RequestContext, VisibilityType
from slate_server.config import Settings
from slate_server.engine import DatasetEngine
from slate_server.store import AssetStoreError, DatasetSpec, SubjectSpec


class SubjectUpsertPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    name: str
    description: str = ""
    datasource: str = "demo_sqlite"
    allowed_tables: list[str] = Field(default_factory=list)


class DatasetUpsertPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    datasource: str | None = None
    sql: str
    params: list[str] = Field(default_factory=list)
    row_perm_field: str | None = None
    rls_target_tables: list[str] = Field(default_factory=list)
    forbid_select_star: bool = False
    max_rows: int | None = None
    export_columns: dict[str, str] = Field(default_factory=dict)


class SqlTrialPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject_code: str
    sql: str
    datasource: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    declared_params: list[str] | None = None
    row_perm_field: str | None = None
    limit: int = Field(default=50, ge=1, le=500)


class BoardMetaUpdatePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    description: str | None = None
    visibility: VisibilityType | None = None
    allowlist: list[str] | None = None


def create_admin_router(
    engine: DatasetEngine,
    auth: AuthProvider,
    cfg: Settings,
) -> APIRouter:
    router = APIRouter(prefix="/api/admin", tags=["admin"])

    def require_author(
        authorization: str | None = Header(default=None),
    ) -> RequestContext:
        token = authorization or (f"Bearer {cfg.slate_dev_token}" if cfg.slate_env == "dev" else None)
        try:
            ctx = auth.authenticate_token(token)
        except AuthError as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from None
        if ctx.role not in ("admin", "developer"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin or developer role is required",
            )
        return ctx

    @router.get("/overview")
    async def admin_overview(
        request: Request,
        ctx: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        subjects = engine.store.list_subjects()
        dataset_count = 0
        board_count = 0
        for s in subjects:
            dataset_count += len(engine.store.list_datasets(s.code))
            board_count += len(engine.store.list_boards(s.code))
        base = str(request.base_url).rstrip("/")
        return {
            "user": {"user_id": ctx.user_id, "role": ctx.role},
            "counts": {
                "datasources": len(engine.adapters),
                "subjects": len(subjects),
                "datasets": dataset_count,
                "boards": board_count,
            },
            "mcp": {
                "endpoint": f"{base}/mcp",
                "auth_hint": cfg.slate_dev_token if cfg.slate_env == "dev" else "<YOUR_SLATE_TOKEN>",
            },
        }

    # --- Datasources ---

    @router.get("/datasources")
    async def list_datasources(_: RequestContext = Depends(require_author)) -> dict[str, Any]:
        items = [
            {
                "name": name,
                "dialect": adapter.dialect_name,
                "placeholder_style": adapter.placeholder_style,
            }
            for name, adapter in sorted(engine.adapters.items())
        ]
        return {"datasources": items}

    @router.post("/datasources/{name}/test")
    async def test_datasource(
        name: str,
        _: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        adapter = engine.get_adapter(name)
        t0 = time.perf_counter()
        try:
            tables = await adapter.list_tables(limit=10)
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            return {
                "ok": True,
                "datasource": name,
                "dialect": adapter.dialect_name,
                "elapsed_ms": elapsed_ms,
                "sample_table_count": len(tables),
            }
        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            return {
                "ok": False,
                "datasource": name,
                "dialect": adapter.dialect_name,
                "elapsed_ms": elapsed_ms,
                "error": str(exc),
            }

    @router.get("/datasources/{name}/tables")
    async def list_datasource_tables(
        name: str,
        schema: str | None = Query(default=None),
        keyword: str | None = Query(default=None),
        limit: int = Query(default=100, ge=1, le=500),
        _: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        adapter = engine.get_adapter(name)
        tables = await adapter.list_tables(schema=schema, keyword=keyword, limit=limit)
        return {"datasource": name, "tables": tables}

    @router.get("/datasources/{name}/tables/{table:path}/columns")
    async def describe_datasource_table(
        name: str,
        table: str,
        _: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        adapter = engine.get_adapter(name)
        columns = await adapter.describe_table(table)
        return {"datasource": name, "table": table, "columns": columns}

    # --- Subjects ---

    @router.get("/subjects")
    async def list_admin_subjects(_: RequestContext = Depends(require_author)) -> dict[str, Any]:
        items = []
        for s in engine.store.list_subjects():
            datasets = engine.store.list_datasets(s.code)
            boards = engine.store.list_boards(s.code)
            items.append(
                {
                    **s.model_dump(),
                    "dataset_count": len(datasets),
                    "board_count": len(boards),
                }
            )
        return {"subjects": items}

    @router.post("/subjects")
    async def upsert_subject(
        payload: SubjectUpsertPayload,
        _: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        # Verify target datasource exists before saving
        engine.get_adapter(payload.datasource)
        spec = SubjectSpec(
            code=payload.code,
            name=payload.name,
            description=payload.description,
            datasource=payload.datasource,
            allowed_tables=[t.strip() for t in payload.allowed_tables if t.strip()],
        )
        engine.store.upsert_subject(spec)
        return {"saved": True, "subject": spec.model_dump()}

    @router.delete("/subjects/{subject_code}")
    async def delete_subject(
        subject_code: str,
        force: bool = Query(default=False),
        _: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        engine.store.delete_subject(subject_code, force=force)
        return {"deleted": True, "subject_code": subject_code}

    # --- Datasets ---

    @router.get("/subjects/{subject_code}/datasets")
    async def list_admin_datasets(
        subject_code: str,
        _: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        datasets = [d.model_dump() for d in engine.store.list_datasets(subject_code)]
        return {"subject_code": subject_code, "datasets": datasets}

    @router.post("/subjects/{subject_code}/datasets")
    async def upsert_admin_dataset(
        subject_code: str,
        payload: DatasetUpsertPayload,
        _: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        if payload.datasource:
            engine.get_adapter(payload.datasource)
        spec = DatasetSpec(
            id=payload.id,
            name=payload.name,
            datasource=payload.datasource or None,
            sql=payload.sql,
            params=[p.strip() for p in payload.params if p.strip()],
            row_perm_field=payload.row_perm_field or None,
            rls_target_tables=[t.strip() for t in payload.rls_target_tables if t.strip()],
            forbid_select_star=payload.forbid_select_star,
            max_rows=payload.max_rows,
            export_columns=payload.export_columns,
        )
        engine.store.upsert_dataset(subject_code, spec)
        return {"saved": True, "dataset": spec.model_dump()}

    @router.delete("/subjects/{subject_code}/datasets/{dataset_id}")
    async def delete_admin_dataset(
        subject_code: str,
        dataset_id: str,
        _: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        engine.store.delete_dataset(subject_code, dataset_id)
        return {"deleted": True, "subject_code": subject_code, "dataset_id": dataset_id}

    @router.post("/sql/trial")
    async def trial_sql(
        payload: SqlTrialPayload,
        ctx: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        res = await engine.execute_ad_hoc_readonly(
            ctx,
            payload.subject_code,
            payload.sql,
            datasource_name=payload.datasource or None,
            params=payload.params,
            declared_params=payload.declared_params,
            row_perm_field=payload.row_perm_field or None,
            limit=payload.limit,
        )
        return {
            "columns": res.columns,
            "rows": res.rows,
            "row_count": res.row_count,
            "elapsed_ms": res.elapsed_ms,
        }

    # --- Boards ---

    @router.get("/boards")
    async def list_admin_boards(_: RequestContext = Depends(require_author)) -> dict[str, Any]:
        items = []
        for s in engine.store.list_subjects():
            for b in engine.store.list_boards(s.code):
                items.append(
                    {
                        **b.model_dump(),
                        "subject_code": s.code,
                        "subject_name": s.name,
                        "board_url": f"/boards/{s.code}/{b.code}/index.html",
                    }
                )
        return {"boards": items}

    @router.patch("/subjects/{subject_code}/boards/{board_code}")
    async def update_board_meta(
        subject_code: str,
        board_code: str,
        payload: BoardMetaUpdatePayload,
        _: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        updated = engine.store.update_board_meta(
            subject_code,
            board_code,
            name=payload.name,
            description=payload.description,
            visibility=payload.visibility,
            allowlist=payload.allowlist,
        )
        return {"saved": True, "board": updated.model_dump()}

    @router.delete("/subjects/{subject_code}/boards/{board_code}")
    async def delete_board(
        subject_code: str,
        board_code: str,
        _: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        engine.store.delete_board(subject_code, board_code)
        return {"deleted": True, "subject_code": subject_code, "board_code": board_code}

    return router
