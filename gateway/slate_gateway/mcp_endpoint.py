"""Stateless Streamable HTTP /mcp endpoint for SlateBI.

Original SlateBI domain tools (Subject -> Dataset -> Board):
- list_subjects / list_datasets / upsert_dataset
- inspect_schema / execute_readonly_sql
- read_board_page / put_board_page
"""

from __future__ import annotations

import contextlib
from typing import Any

from fastapi import FastAPI
from mcp.server.mcpserver import Context, MCPServer
from starlette.routing import Route
from starlette.types import ASGIApp, Receive, Scope, Send

from slate_gateway.auth import AuthProvider, RequestContext
from slate_gateway.engine import DatasetEngine
from slate_gateway.store import BoardSpec, DatasetSpec

MCP_PATH = "/mcp"


class _ExactPathWrapper:
    """Avoid 307 redirects when MCP clients connect to `/mcp` without trailing slash."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        scope = dict(scope)
        scope["path"] = "/"
        scope["raw_path"] = b"/"
        await self._app(scope, receive, send)


def _extract_auth_header(ctx: Context | None) -> str | None:
    if ctx is None:
        return None
    with contextlib.suppress(Exception):
        request = ctx.request_context.request
        if request is not None:
            return request.headers.get("authorization")
    return None


def mount_slate_mcp(app: FastAPI, engine: DatasetEngine, auth: AuthProvider) -> MCPServer:
    mcp = MCPServer(name="SlateBI")

    def _require_author(ctx: Context | None) -> RequestContext:
        rctx = auth.authenticate_token(_extract_auth_header(ctx))
        if rctx.role not in ("admin", "developer"):
            raise PermissionError("Developer or admin role is required")
        return rctx

    @mcp.tool()
    def list_subjects(ctx: Context) -> list[dict[str, Any]]:
        """List all SlateBI analysis subjects."""
        _require_author(ctx)
        return [s.model_dump() for s in engine.store.list_subjects()]

    @mcp.tool()
    def list_datasets(ctx: Context, subject_code: str) -> list[dict[str, Any]]:
        """List reusable datasets defined under a subject."""
        _require_author(ctx)
        return [d.model_dump() for d in engine.store.list_datasets(subject_code)]

    @mcp.tool()
    def upsert_dataset(
        ctx: Context,
        subject_code: str,
        dataset_id: str,
        name: str,
        sql: str,
        params: list[str] | None = None,
        datasource: str | None = None,
        row_perm_field: str | None = None,
    ) -> dict[str, Any]:
        """Create or update a reusable SQL dataset under a subject."""
        _require_author(ctx)
        spec = DatasetSpec(
            id=dataset_id,
            name=name,
            sql=sql,
            params=params or [],
            datasource=datasource,
            row_perm_field=row_perm_field,
        )
        path = engine.store.upsert_dataset(subject_code, spec)
        return {"saved": True, "subject_code": subject_code, "dataset_id": dataset_id, "path": str(path)}

    @mcp.tool()
    async def inspect_schema(
        ctx: Context,
        datasource: str,
        table: str | None = None,
        schema: str | None = None,
        keyword: str | None = None,
    ) -> dict[str, Any]:
        """List tables or describe columns for a configured datasource."""
        _require_author(ctx)
        adapter = engine.get_adapter(datasource)
        if table:
            return {"datasource": datasource, "table": table, "columns": await adapter.describe_table(table)}
        return {
            "datasource": datasource,
            "tables": await adapter.list_tables(schema=schema, keyword=keyword),
        }

    @mcp.tool()
    async def execute_readonly_sql(
        ctx: Context,
        subject_code: str,
        sql: str,
        datasource: str | None = None,
        row_perm_field: str | None = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        """Run a governed read-only trial SQL query scoped to a subject's allowlist and RLS."""
        rctx = _require_author(ctx)
        res = await engine.execute_ad_hoc_readonly(
            rctx,
            subject_code,
            sql,
            datasource_name=datasource,
            row_perm_field=row_perm_field,
            limit=limit,
        )
        return {
            "columns": res.columns,
            "rows": res.rows,
            "row_count": res.row_count,
            "elapsed_ms": res.elapsed_ms,
        }

    @mcp.tool()
    def read_board_page(ctx: Context, subject_code: str, board_code: str) -> dict[str, Any]:
        """Read a board's metadata and HTML page."""
        _require_author(ctx)
        spec, html = engine.store.get_board(subject_code, board_code)
        return {"board": spec.model_dump(), "html": html}

    @mcp.tool()
    def put_board_page(
        ctx: Context,
        subject_code: str,
        board_code: str,
        name: str,
        datasets: list[str],
        html: str,
        description: str = "",
        visibility: str = "owner",
    ) -> dict[str, Any]:
        """Save a board's board.yaml + index.html after running SlateBI static security checks."""
        rctx = _require_author(ctx)
        spec = BoardSpec(
            code=board_code,
            name=name,
            description=description,
            owner_id=rctx.user_id,
            visibility=visibility,  # type: ignore[arg-type]
            datasets=datasets,
        )
        path = engine.store.put_board(subject_code, spec, html)
        return {"saved": True, "subject_code": subject_code, "board_code": board_code, "path": str(path)}

    mcp_app = mcp.streamable_http_app(
        streamable_http_path="/",
        stateless_http=True,
        json_response=True,
    )
    app.mount(MCP_PATH, mcp_app)
    app.router.routes.append(
        Route(MCP_PATH, endpoint=_ExactPathWrapper(mcp_app), include_in_schema=False)
    )
    app.state.mcp_session_manager = mcp.session_manager
    return mcp
