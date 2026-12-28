"""Admin REST API router for SlateBI Portal & Lightweight Management Console.

Mounted under `/api/admin` inside the unified FastAPI server (`slate_server`).
All endpoints require `admin` or `developer` role and reuse `WorkspaceStore`,
`MetaDatabase`, `DatasetEngine`, and `sqlglot` AST guardrails.
"""

from __future__ import annotations

import time
import uuid
from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field

from slate_server.auth import AuthError, AuthProvider, RequestContext, VisibilityType
from slate_server.config import Settings
from slate_server.dialects import (
    ClickHouseHttpAdapter,
    DialectAdapter,
    Dm8Adapter,
    InceptorAdapter,
    SqliteAdapter,
)
from slate_server.engine import DatasetEngine
from slate_server.lineage import (
    build_subject_lineage,
    extract_board_html_datasets,
    extract_sql_tables,
    slice_node_lineage,
)
from slate_server.meta_db import MetaDatabase
from slate_server.store import (
    SAFE_CODE_RE,
    AssetStoreError,
    BoardSpec,
    lint_board_html,
    DatasetSpec,
    DependencyConflictError,
    SubjectSpec,
)

DatasourceKind = Literal["sqlite", "clickhouse", "dm8", "inceptor"]
SECRET_KEYS = {"password"}


def build_adapter_from_config(
    dialect: str,
    config: dict[str, Any],
    *,
    max_concurrency: int = 8,
) -> DialectAdapter:
    """Instantiate a concrete DialectAdapter from persisted JSON config."""
    if dialect == "sqlite":
        db_path = str(config.get("db_path") or ":memory:").strip()
        return SqliteAdapter(db_path=db_path, max_concurrency=max_concurrency)
    if dialect == "clickhouse":
        url = str(config.get("url") or "").strip()
        if not url:
            raise AssetStoreError("ClickHouse HTTP datasource requires 'url'")
        return ClickHouseHttpAdapter(
            base_url=url,
            username=str(config.get("username") or ""),
            password=str(config.get("password") or ""),
            database=str(config.get("database") or "default"),
            max_concurrency=max_concurrency,
        )
    if dialect == "dm8":
        host = str(config.get("host") or "").strip()
        username = str(config.get("username") or "").strip()
        jdbc_jar = str(config.get("jdbc_jar") or "").strip()
        if not host or not username or not jdbc_jar:
            raise AssetStoreError("DM8 datasource requires 'host', 'username', and 'jdbc_jar'")
        return Dm8Adapter(
            host=host,
            port=int(config.get("port") or 15236),
            schema=str(config.get("schema") or ""),
            username=username,
            password=str(config.get("password") or ""),
            jdbc_jar=jdbc_jar,
            max_concurrency=max_concurrency,
        )
    if dialect == "inceptor":
        host = str(config.get("host") or "").strip()
        username = str(config.get("username") or "").strip()
        if not host or not username:
            raise AssetStoreError("Inceptor datasource requires 'host' and 'username'")
        return InceptorAdapter(
            host=host,
            port=int(config.get("port") or 10000),
            database=str(config.get("database") or "default"),
            username=username,
            password=str(config.get("password") or ""),
            max_concurrency=max_concurrency,
        )
    raise AssetStoreError(f"Unsupported datasource dialect: {dialect}")


def _mask_config(config: dict[str, Any]) -> dict[str, Any]:
    masked: dict[str, Any] = {}
    for k, v in config.items():
        if k in SECRET_KEYS:
            masked[k] = "******" if v else ""
        else:
            masked[k] = v
    return masked


def _summarize_config(dialect: str, config: dict[str, Any]) -> str:
    if dialect == "sqlite":
        path = str(config.get("db_path") or ":memory:")
        return "内置演示库 (:memory:)" if path == ":memory:" else path
    if dialect == "clickhouse":
        url = str(config.get("url") or "").rstrip("/")
        db = config.get("database") or "default"
        return f"{url} / {db}"
    if dialect == "dm8":
        host = config.get("host") or ""
        port = config.get("port") or 15236
        schema = config.get("schema") or ""
        return f"{host}:{port}" + (f" / {schema}" if schema else "")
    if dialect == "inceptor":
        host = config.get("host") or ""
        port = config.get("port") or 10000
        db = config.get("database") or "default"
        return f"{host}:{port} / {db}"
    return ""


def _new_uuid() -> str:
    return str(uuid.uuid4())


class DatasourceUpsertPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    dialect: DatasourceKind
    description: str = ""
    config: dict[str, Any] = Field(default_factory=dict)


class SubjectUpsertPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str | None = None
    code: str = ""
    name: str
    description: str = ""
    datasource: str = "demo_sqlite"
    allowed_tables: list[str] = Field(default_factory=list)
    extra_datasources: dict[str, list[str]] = Field(default_factory=dict)


class DatasetUpsertPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str | None = None
    code: str = ""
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


class BoardSourcePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    html: str = Field(min_length=1, pattern=r"\S")


class BoardSavePayload(BoardSourcePayload):
    id: str | None = None
    name: str = Field(min_length=1, pattern=r"\S")
    code: str = ""
    description: str = ""
    visibility: VisibilityType = "owner"
    allowlist: list[str] = Field(default_factory=list)
    datasets: list[str] = Field(default_factory=list)


class BoardMetaUpdatePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str | None = None
    name: str | None = None
    description: str | None = None
    visibility: VisibilityType | None = None
    allowlist: list[str] | None = None


def create_admin_router(
    engine: DatasetEngine,
    auth: AuthProvider,
    cfg: Settings,
    meta_db: MetaDatabase,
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
            dataset_count += len(engine.store.list_datasets(s.id))
            board_count += len(engine.store.list_boards(s.id))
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
            "meta_db": {
                "engine": "sqlite",
                "path": meta_db.db_path,
            },
        }

    @router.get("/audit-logs")
    async def list_audit_logs(
        limit: int = Query(default=30, ge=1, le=200),
        _: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        return {"logs": meta_db.list_audit_logs(limit=limit)}

    # --- Datasources (persisted in SQLite meta_db + hot-reloaded) ---

    @router.get("/datasources")
    async def list_datasources(_: RequestContext = Depends(require_author)) -> dict[str, Any]:
        meta_by_name = {d["name"]: d for d in meta_db.list_datasources()}
        items = []
        for name, adapter in sorted(engine.adapters.items()):
            rec = meta_by_name.get(name)
            cfg_dict = rec["config"] if rec else {}
            items.append(
                {
                    "name": name,
                    "dialect": adapter.dialect_name,
                    "placeholder_style": adapter.placeholder_style,
                    "description": rec["description"] if rec else "",
                    "summary": _summarize_config(adapter.dialect_name, cfg_dict),
                    "config": _mask_config(cfg_dict),
                    "is_builtin": rec["is_builtin"] if rec else True,
                    "updated_at": rec["updated_at"] if rec else "",
                }
            )
        return {"datasources": items}

    @router.get("/datasources/{name}")
    async def get_datasource_detail(
        name: str,
        _: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        adapter = engine.get_adapter(name)
        rec = meta_db.get_datasource(name)
        cfg_dict = rec["config"] if rec else {}
        return {
            "name": name,
            "dialect": adapter.dialect_name,
            "placeholder_style": adapter.placeholder_style,
            "description": rec["description"] if rec else "",
            "summary": _summarize_config(adapter.dialect_name, cfg_dict),
            "config": _mask_config(cfg_dict),
            "is_builtin": rec["is_builtin"] if rec else True,
            "updated_at": rec["updated_at"] if rec else "",
        }

    @router.post("/datasources")
    async def upsert_datasource(
        payload: DatasourceUpsertPayload,
        _: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        name = payload.name.strip()
        if not SAFE_CODE_RE.match(name):
            raise AssetStoreError(
                f"Invalid datasource name '{name}': must match {SAFE_CODE_RE.pattern}"
            )
        existing = meta_db.get_datasource(name)
        if existing and existing["is_builtin"]:
            raise AssetStoreError(f"Built-in datasource '{name}' is managed by environment config")

        merged_cfg = dict(payload.config)
        # Preserve existing password when edit form leaves it blank or masked
        if existing:
            old_pw = existing["config"].get("password", "")
            new_pw = merged_cfg.get("password")
            if new_pw in (None, "", "******"):
                merged_cfg["password"] = old_pw

        adapter = build_adapter_from_config(
            payload.dialect,
            merged_cfg,
            max_concurrency=cfg.slate_max_concurrency,
        )
        saved = meta_db.upsert_datasource(
            name=name,
            dialect=payload.dialect,
            config=merged_cfg,
            description=payload.description.strip(),
            is_builtin=False,
        )
        prev = engine.register_adapter(name, adapter)
        if prev is not None:
            await prev.close()

        return {
            "saved": True,
            "datasource": {
                "name": name,
                "dialect": adapter.dialect_name,
                "placeholder_style": adapter.placeholder_style,
                "description": saved["description"],
                "summary": _summarize_config(adapter.dialect_name, merged_cfg),
                "config": _mask_config(merged_cfg),
                "is_builtin": False,
                "updated_at": saved["updated_at"],
            },
        }

    @router.delete("/datasources/{name}")
    async def delete_datasource(
        name: str,
        _: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        rec = meta_db.get_datasource(name)
        if rec is None:
            raise AssetStoreError(f"Datasource not found: {name}")
        if rec["is_builtin"]:
            raise AssetStoreError(f"Built-in datasource '{name}' cannot be deleted")

        referencing = [s for s in engine.store.list_subjects() if s.has_datasource(name)]
        if referencing:
            names = ", ".join(s.code or s.id for s in referencing)
            raise DependencyConflictError(
                f"Cannot delete datasource '{name}': still referenced by {len(referencing)} subject(s): {names}",
                resource={"kind": "datasource", "id": name, "name": name},
                dependents=[
                    {"kind": "subject", "id": s.id, "code": s.code, "name": s.name}
                    for s in referencing
                ],
            )

        meta_db.delete_datasource(name)
        prev = engine.remove_adapter(name)
        if prev is not None:
            await prev.close()
        return {"deleted": True, "name": name}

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
            datasets = engine.store.list_datasets(s.id)
            boards = engine.store.list_boards(s.id)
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
        engine.get_adapter(payload.datasource)
        for extra_ds in payload.extra_datasources:
            engine.get_adapter(extra_ds.strip())
        subject_id = (payload.id or "").strip() or _new_uuid()
        try:
            spec = SubjectSpec(
                id=subject_id,
                code=payload.code.strip(),
                name=payload.name.strip(),
                description=payload.description.strip(),
                datasource=payload.datasource,
                allowed_tables=[t.strip() for t in payload.allowed_tables if t.strip()],
                extra_datasources={
                    ds.strip(): [t.strip() for t in tbls if t.strip()]
                    for ds, tbls in payload.extra_datasources.items()
                },
            )
        except ValueError as exc:
            raise AssetStoreError(str(exc)) from None
        engine.store.upsert_subject(spec)
        return {"saved": True, "subject": spec.model_dump()}

    @router.delete("/subjects/{subject_code}")
    async def delete_subject(
        subject_code: str,
        _: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        engine.store.delete_subject(subject_code)
        return {"deleted": True, "subject_id": subject_code, "subject_code": subject_code}

    # --- Lineage ---

    @router.get("/subjects/{subject_code}/lineage")
    async def get_subject_lineage(
        subject_code: str,
        node_id: str | None = Query(default=None),
        _: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        def _resolve_dialect(ds_name: str):
            adapter = engine.adapters.get(ds_name)
            return adapter.sqlglot_dialect if adapter else None

        graph = build_subject_lineage(
            engine.store,
            subject_code,
            dialect_resolver=_resolve_dialect,
        )
        if node_id:
            try:
                return slice_node_lineage(graph, node_id)
            except ValueError as exc:
                raise AssetStoreError(str(exc)) from None
        return graph

    # --- Datasets ---

    @router.get("/subjects/{subject_code}/datasets")
    async def list_admin_datasets(
        subject_code: str,
        _: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        subject = engine.store.get_subject(subject_code)
        boards = engine.store.list_boards(subject_code)
        usage: dict[str, list[dict[str, str]]] = {}
        for b in boards:
            try:
                _, html = engine.store.get_board(subject_code, b.id)
                html_refs = extract_board_html_datasets(html)
            except Exception:
                html_refs = []
            for ds_id in dict.fromkeys([*b.datasets, *html_refs]):
                usage.setdefault(ds_id, []).append({"id": b.id, "code": b.code, "name": b.name})

        datasets = []
        for d in engine.store.list_datasets(subject_code):
            effective_ds = d.datasource or subject.datasource
            adapter = engine.adapters.get(effective_ds)
            tables, parse_err = extract_sql_tables(
                d.sql,
                dialect=adapter.sqlglot_dialect if adapter else None,
            )
            datasets.append(
                {
                    **d.model_dump(),
                    "source_tables": tables,
                    "sql_parse_error": parse_err,
                    "used_by_boards": usage.get(d.id, []),
                }
            )
        return {"subject_id": subject_code, "subject_code": subject_code, "datasets": datasets}

    @router.post("/subjects/{subject_code}/datasets")
    async def upsert_admin_dataset(
        subject_code: str,
        payload: DatasetUpsertPayload,
        _: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        if payload.datasource:
            engine.get_adapter(payload.datasource)
        ds_id = (payload.id or "").strip() or _new_uuid()
        spec = DatasetSpec(
            id=ds_id,
            code=payload.code.strip(),
            name=payload.name.strip(),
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
    async def list_admin_boards(
        subject_code: str | None = Query(default=None),
        _: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        target_subjects = (
            [engine.store.get_subject(subject_code)]
            if subject_code
            else engine.store.list_subjects()
        )
        items = []
        for s in target_subjects:
            existing_ds_ids = {d.id for d in engine.store.list_datasets(s.id)}
            for b in engine.store.list_boards(s.id):
                try:
                    _, html = engine.store.get_board(s.id, b.id)
                    html_refs = extract_board_html_datasets(html)
                except Exception:
                    html_refs = []
                declared_set = set(b.datasets)
                effective_refs = list(dict.fromkeys([*b.datasets, *html_refs]))
                undeclared = [d for d in html_refs if d not in declared_set]
                missing = [d for d in effective_refs if d not in existing_ds_ids]
                items.append(
                    {
                        **b.model_dump(),
                        "subject_id": s.id,
                        "subject_code": s.id,
                        "subject_name": s.name,
                        "board_url": f"/boards/{s.id}/{b.id}/index.html",
                        "effective_datasets": effective_refs,
                        "undeclared_datasets": undeclared,
                        "missing_datasets": missing,
                    }
                )
        return {"boards": items}

    @router.get("/subjects/{subject_code}/boards/{board_code}")
    async def get_board_source(
        subject_code: str,
        board_code: str,
        _: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        board, html = engine.store.get_board(subject_code, board_code)
        return {"board": board.model_dump(), "html": html}

    @router.post("/boards/preview")
    async def check_board_preview(
        payload: BoardSourcePayload,
        _: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        violations = lint_board_html(payload.html)
        if violations:
            raise AssetStoreError("; ".join(violations))
        return {"datasets": extract_board_html_datasets(payload.html)}

    @router.post("/subjects/{subject_code}/boards")
    async def save_board(
        subject_code: str,
        payload: BoardSavePayload,
        ctx: RequestContext = Depends(require_author),
    ) -> dict[str, Any]:
        owner = ctx.user_id
        if payload.id is not None:
            existing, _ = engine.store.get_board(subject_code, payload.id)
            owner = existing.owner_id

        refs = extract_board_html_datasets(payload.html)
        datasets = list(dict.fromkeys([*payload.datasets, *refs]))
        for dataset_id in datasets:
            engine.store.get_dataset(subject_code, dataset_id)

        board = BoardSpec(
            id=payload.id or _new_uuid(),
            owner_id=owner,
            code=payload.code.strip(),
            name=payload.name.strip(),
            description=payload.description,
            visibility=payload.visibility,
            allowlist=payload.allowlist,
            datasets=datasets,
        )
        engine.store.put_board(subject_code, board, payload.html)
        return {"saved": True, "board": board.model_dump()}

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
            code=payload.code,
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
