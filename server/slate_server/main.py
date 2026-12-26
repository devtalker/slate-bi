"""SlateBI Data Gateway FastAPI application."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from slate_server.admin_api import build_adapter_from_config, create_admin_router
from slate_server.ast_guard import GuardrailError
from slate_server.auth import AuthError, AuthProvider, LocalAuthProvider, RequestContext
from slate_server.config import Settings, get_settings
from slate_server.demo_seed import create_demo_sqlite_adapter
from slate_server.dialects import (
    ClickHouseHttpAdapter,
    DialectAdapter,
    Dm8Adapter,
    InceptorAdapter,
    SqliteAdapter,
)
from slate_server.engine import DatasetEngine
from slate_server.mcp_endpoint import mount_slate_mcp
from slate_server.meta_db import MetaDatabase
from slate_server.store import AssetStoreError, DependencyConflictError, WorkspaceStore
from slate_server.template_engine import TemplateRenderError

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
WEB_DIST_DIR = Path(__file__).resolve().parent.parent.parent / "web" / "dist"


class DatasetQueryRequest(BaseModel):
    """Strict request contract: raw SQL or extra keys are rejected."""

    model_config = ConfigDict(extra="forbid")

    subject_code: str
    dataset_id: str
    params: dict[str, Any] = Field(default_factory=dict)


class BatchQueryItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str | None = None
    dataset_id: str
    params: dict[str, Any] = Field(default_factory=dict)


class BatchQueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject_code: str
    queries: list[BatchQueryItem] = Field(min_length=1, max_length=20)


class ExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject_code: str
    dataset_id: str
    params: dict[str, Any] = Field(default_factory=dict)
    filename: str | None = None


def build_default_adapters(settings: Settings) -> dict[str, DialectAdapter]:
    adapters: dict[str, DialectAdapter] = {}
    if settings.dm8_host and settings.dm8_user and settings.dm8_jdbc_jar:
        adapters["dm8"] = Dm8Adapter(
            host=settings.dm8_host,
            port=settings.dm8_port,
            schema=settings.dm8_schema,
            username=settings.dm8_user,
            password=settings.dm8_password,
            jdbc_jar=settings.dm8_jdbc_jar,
            max_concurrency=settings.slate_max_concurrency,
        )
    if settings.inceptor_host and settings.inceptor_user and settings.inceptor_password:
        adapters["inceptor"] = InceptorAdapter(
            host=settings.inceptor_host,
            port=settings.inceptor_port,
            database=settings.inceptor_db,
            username=settings.inceptor_user,
            password=settings.inceptor_password,
            max_concurrency=settings.slate_max_concurrency,
        )
    if settings.clickhouse_http_enabled and settings.clickhouse_http_url:
        adapters["clickhouse_play"] = ClickHouseHttpAdapter(
            base_url=settings.clickhouse_http_url,
            username=settings.clickhouse_http_user,
            password=settings.clickhouse_http_password,
            database=settings.clickhouse_http_database,
            max_concurrency=settings.slate_max_concurrency,
        )
    # Zero-config local SQLite adapter pre-seeded with offline demo sales data
    adapters.setdefault(
        "demo_sqlite",
        create_demo_sqlite_adapter(max_concurrency=settings.slate_max_concurrency),
    )
    return adapters


def _seed_builtin_datasources_meta(
    meta_db: MetaDatabase,
    settings: Settings,
    adapters: dict[str, DialectAdapter],
) -> None:
    """Register environment/built-in adapters in meta_db and hydrate user-created ones."""
    builtin_configs: dict[str, tuple[str, dict[str, Any], str]] = {}
    if "dm8" in adapters:
        builtin_configs["dm8"] = (
            "dm8",
            {
                "host": settings.dm8_host,
                "port": settings.dm8_port,
                "schema": settings.dm8_schema,
                "username": settings.dm8_user,
                "password": settings.dm8_password,
                "jdbc_jar": settings.dm8_jdbc_jar,
            },
            "达梦 DM8（环境变量配置）",
        )
    if "inceptor" in adapters:
        builtin_configs["inceptor"] = (
            "inceptor",
            {
                "host": settings.inceptor_host,
                "port": settings.inceptor_port,
                "database": settings.inceptor_db,
                "username": settings.inceptor_user,
                "password": settings.inceptor_password,
            },
            "星环 Inceptor（环境变量配置）",
        )
    if "clickhouse_play" in adapters:
        builtin_configs["clickhouse_play"] = (
            "clickhouse",
            {
                "url": settings.clickhouse_http_url,
                "username": settings.clickhouse_http_user,
                "password": settings.clickhouse_http_password,
                "database": settings.clickhouse_http_database,
            },
            "ClickHouse Play 公开只读大数据集（37M+ 行）",
        )
    if "demo_sqlite" in adapters:
        builtin_configs["demo_sqlite"] = (
            "sqlite",
            {"db_path": ":memory:"},
            "内置零配置离线演示库（销售订单与区域目标）",
        )

    for name, (dialect, cfg_dict, desc) in builtin_configs.items():
        meta_db.upsert_datasource(
            name=name,
            dialect=dialect,
            config=cfg_dict,
            description=desc,
            is_builtin=True,
        )

    # Hydrate custom datasources persisted in SQLite meta_db
    for rec in meta_db.list_datasources():
        if rec["is_builtin"] or rec["name"] in adapters:
            continue
        try:
            adapters[rec["name"]] = build_adapter_from_config(
                rec["dialect"],
                rec["config"],
                max_concurrency=settings.slate_max_concurrency,
            )
        except Exception:
            continue


def create_app(
    *,
    settings: Settings | None = None,
    store: WorkspaceStore | None = None,
    adapters: dict[str, DialectAdapter] | None = None,
    auth: AuthProvider | None = None,
    meta_db: MetaDatabase | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    ws_store = store or WorkspaceStore(cfg.workspace_path)
    ds_adapters = adapters if adapters is not None else build_default_adapters(cfg)
    mdb = meta_db or MetaDatabase(cfg.meta_db_path if store is None else ws_store.root / ".slate_meta.db")
    _seed_builtin_datasources_meta(mdb, cfg, ds_adapters)
    auth_provider = auth or LocalAuthProvider(default_dev_token=cfg.slate_dev_token)
    engine = DatasetEngine(
        ws_store,
        ds_adapters,
        meta_db=mdb,
        default_timeout_sec=cfg.slate_query_timeout_sec,
        default_max_rows=cfg.slate_max_rows,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with app.state.mcp_session_manager.run():
            yield
        for adapter in ds_adapters.values():
            await adapter.close()
        mdb.close()

    app = FastAPI(
        title="SlateBI Data Gateway",
        version="0.1.0",
        description="A clean slate for AI-native BI: governed queries, AST RLS, and MCP authoring.",
        lifespan=lifespan,
    )

    origins = [o.strip() for o in cfg.slate_allowed_origins.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    if (WEB_DIST_DIR / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=str(WEB_DIST_DIR / "assets")), name="web_assets")

    app.include_router(create_admin_router(engine, auth_provider, cfg, mdb))

    @app.exception_handler(DependencyConflictError)
    async def _conflict_handler(_: Request, exc: DependencyConflictError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "detail": str(exc),
                "code": "DEPENDENCY_CONFLICT",
                "resource": exc.resource,
                "dependents": exc.dependents,
            },
        )

    @app.exception_handler(AssetStoreError)
    @app.exception_handler(TemplateRenderError)
    @app.exception_handler(GuardrailError)
    async def _bad_request_handler(_: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content={"detail": str(exc)})

    @app.exception_handler(PermissionError)
    async def _forbidden_handler(_: Request, exc: PermissionError) -> JSONResponse:
        return JSONResponse(status_code=status.HTTP_403_FORBIDDEN, content={"detail": str(exc)})

    def require_context(
        authorization: str | None = Header(default=None),
    ) -> RequestContext:
        # In dev mode, allow seamless same-origin board viewing with configured dev token
        token = authorization or (f"Bearer {cfg.slate_dev_token}" if cfg.slate_env == "dev" else None)
        try:
            return auth_provider.authenticate_token(token)
        except AuthError as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from None

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "app": "SlateBI",
            "datasources": sorted(ds_adapters.keys()),
        }

    @app.get("/api/subjects")
    async def list_subjects(ctx: RequestContext = Depends(require_context)) -> dict[str, Any]:
        items = []
        for s in ws_store.list_subjects():
            boards = [
                b.model_dump()
                for b in ws_store.list_boards(s.id)
                if auth_provider.can_access_board(ctx, b.visibility, b.owner_id, b.allowlist)
            ]
            items.append({**s.model_dump(), "boards": boards})
        return {"subjects": items}

    @app.post("/api/datasets/query")
    async def query_dataset(
        payload: DatasetQueryRequest,
        ctx: RequestContext = Depends(require_context),
    ) -> dict[str, Any]:
        res, guarded = await engine.execute_dataset(
            ctx, payload.subject_code, payload.dataset_id, payload.params
        )
        return {
            "columns": res.columns,
            "rows": res.rows,
            "row_count": res.row_count,
            "elapsed_ms": res.elapsed_ms,
            "rls_applied": guarded.rls_applied,
        }

    @app.post("/api/datasets/batch-query")
    async def batch_query(
        payload: BatchQueryRequest,
        ctx: RequestContext = Depends(require_context),
    ) -> dict[str, Any]:
        results = await engine.execute_batch(
            ctx,
            payload.subject_code,
            [item.model_dump() for item in payload.queries],
        )
        return {"results": results}

    @app.post("/api/datasets/export")
    async def export_dataset(
        payload: ExportRequest,
        ctx: RequestContext = Depends(require_context),
    ) -> Response:
        xlsx = await engine.export_dataset_excel(
            ctx, payload.subject_code, payload.dataset_id, payload.params
        )
        fname = (payload.filename or f"{payload.dataset_id}.xlsx").strip()
        if not fname.lower().endswith(".xlsx"):
            fname += ".xlsx"
        encoded = quote(fname)
        return Response(
            content=xlsx,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename*=UTF-8''{encoded}"},
        )

    @app.get("/boards/{subject_code}/{board_code}/index.html", response_class=HTMLResponse)
    async def serve_board_page(
        subject_code: str,
        board_code: str,
        ctx: RequestContext = Depends(require_context),
    ) -> HTMLResponse:
        try:
            spec, html = ws_store.get_board(subject_code, board_code)
        except AssetStoreError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from None
        if not auth_provider.can_access_board(ctx, spec.visibility, spec.owner_id, spec.allowlist):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Board access denied")
        return HTMLResponse(content=html)

    @app.get("/", response_class=HTMLResponse)
    async def portal_home(ctx: RequestContext = Depends(require_context)) -> Response:
        """Serve built Vue SPA when web/dist exists; otherwise fallback to minimal built-in shell."""
        spa_index = WEB_DIST_DIR / "index.html"
        if spa_index.is_file():
            return FileResponse(
                spa_index,
                headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
            )
        subjects = ws_store.list_subjects()
        links = []
        first_src = ""
        for s in subjects:
            for b in ws_store.list_boards(s.id):
                if not auth_provider.can_access_board(ctx, b.visibility, b.owner_id, b.allowlist):
                    continue
                url = f"/boards/{s.id}/{b.id}/index.html"
                if not first_src:
                    first_src = url
                links.append(
                    f'<a class="nav-item" href="#" data-src="{url}">{s.name} / {b.name}</a>'
                )
        nav_html = "".join(links) or '<span class="muted">No boards published yet</span>'
        html = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>SlateBI</title>
<style>
  body {{ margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; background:#f5f7fa; color:#1f2937; }}
  .topbar {{ height:48px; background:#fff; border-bottom:1px solid #e5e7eb; display:flex; align-items:center; padding:0 16px; gap:16px; }}
  .brand {{ font-weight:700; font-size:15px; color:#0f172a; letter-spacing:.2px; }}
  .nav {{ display:flex; gap:8px; overflow:auto; }}
  .nav-item {{ text-decoration:none; color:#334155; font-size:13px; padding:6px 10px; border-radius:6px; }}
  .nav-item:hover,.nav-item.active {{ background:#eff6ff; color:#1d4ed8; }}
  .muted {{ color:#94a3b8; font-size:13px; }}
  iframe {{ width:100%; border:0; min-height:calc(100vh - 48px); display:block; background:#f5f7fa; }}
</style>
</head>
<body>
  <header class="topbar">
    <div class="brand">SlateBI</div>
    <nav class="nav">{nav_html}</nav>
  </header>
  <iframe id="board-frame" sandbox="allow-scripts allow-same-origin allow-downloads" src="{first_src}"></iframe>
  <script>
    const frame = document.getElementById("board-frame");
    document.querySelectorAll(".nav-item").forEach((el, idx) => {{
      if (idx === 0) el.classList.add("active");
      el.addEventListener("click", (e) => {{
        e.preventDefault();
        document.querySelectorAll(".nav-item").forEach((n) => n.classList.remove("active"));
        el.classList.add("active");
        frame.style.height = "";
        frame.src = el.dataset.src;
      }});
    }});
    window.addEventListener("message", (e) => {{
      if (e.data && e.data.source === "slate-sdk" && e.data.type === "resize" && e.data.height) {{
        frame.style.height = Math.max(e.data.height, window.innerHeight - 48) + "px";
      }}
    }});
  </script>
</body>
</html>"""
        return HTMLResponse(content=html)

    mount_slate_mcp(app, engine, auth_provider)
    return app


app = create_app()
