"""DatasetEngine: governed dataset queries, batch execution, Excel export, and audit."""

from __future__ import annotations

import asyncio
import io
import logging
from typing import Any

from openpyxl import Workbook

from slate_server.ast_guard import GuardedQuery, guard_and_compile_sql
from slate_server.auth import RequestContext
from slate_server.dialects.base import DialectAdapter, QueryResult
from slate_server.meta_db import MetaDatabase
from slate_server.store import AssetStoreError, WorkspaceStore

logger = logging.getLogger("slate_server.audit")

FORMULA_PREFIXES = ("=", "+", "-", "@")


def _safe_excel_cell(value: Any) -> Any:
    """Prevent CSV/Excel formula injection on exported string cells."""
    if isinstance(value, str) and value.startswith(FORMULA_PREFIXES):
        return f"'{value}"
    return value


class DatasetEngine:
    """Central execution engine shared by REST API and /mcp tools."""

    def __init__(
        self,
        store: WorkspaceStore,
        adapters: dict[str, DialectAdapter],
        *,
        meta_db: MetaDatabase | None = None,
        default_timeout_sec: int = 30,
        default_max_rows: int = 5000,
    ) -> None:
        self.store = store
        self.adapters = adapters
        self.meta_db = meta_db
        self.default_timeout_sec = default_timeout_sec
        self.default_max_rows = default_max_rows

    def register_adapter(self, name: str, adapter: DialectAdapter) -> DialectAdapter | None:
        prev = self.adapters.get(name)
        self.adapters[name] = adapter
        return prev

    def remove_adapter(self, name: str) -> DialectAdapter | None:
        return self.adapters.pop(name, None)

    def _audit(self, **kwargs: Any) -> None:
        if self.meta_db is not None:
            try:
                self.meta_db.record_audit(**kwargs)
            except Exception:
                logger.warning("Failed to persist audit record", exc_info=True)

    def get_adapter(self, datasource_name: str) -> DialectAdapter:
        adapter = self.adapters.get(datasource_name)
        if adapter is None:
            raise AssetStoreError(
                f"Datasource '{datasource_name}' is not configured. "
                f"Available: {sorted(self.adapters.keys())}"
            )
        return adapter

    async def execute_dataset(
        self,
        ctx: RequestContext,
        subject_code: str,
        dataset_id: str,
        params: dict[str, Any] | None = None,
        *,
        max_rows_override: int | None = None,
    ) -> tuple[QueryResult, GuardedQuery]:
        subject = self.store.get_subject(subject_code)
        dataset = self.store.get_dataset(subject_code, dataset_id)
        ds_name = dataset.datasource or subject.datasource
        # Fail-Closed: datasource must be authorized on the subject, and allowlist is scoped per datasource
        allowed_tables = subject.allowed_tables_for(ds_name)
        adapter = self.get_adapter(ds_name)
        allowed_row_values = None
        if dataset.row_perm_field:
            allowed_row_values = ctx.allowed_values(subject_code, dataset.row_perm_field)

        max_rows = max_rows_override or dataset.max_rows or self.default_max_rows
        guarded = guard_and_compile_sql(
            dataset.sql,
            params=params or {},
            declared_params=dataset.params if dataset.params else None,
            dialect=adapter.sqlglot_dialect,
            placeholder_style=adapter.placeholder_style,
            allowed_tables=allowed_tables,
            row_perm_field=dataset.row_perm_field,
            allowed_row_values=allowed_row_values,
            rls_target_tables=set(dataset.rls_target_tables) if dataset.rls_target_tables else None,
            forbid_select_star=dataset.forbid_select_star,
            forbid_aggs=dataset.forbid_aggs,
            max_rows=max_rows,
        )

        result = await adapter.execute_readonly(
            guarded.sql,
            guarded.params,
            timeout_sec=self.default_timeout_sec,
        )
        logger.info(
            "audit.query user=%s subject=%s dataset=%s ds=%s rls=%s rows=%d ms=%d",
            ctx.user_id,
            subject_code,
            dataset_id,
            ds_name,
            guarded.rls_applied,
            result.row_count,
            result.elapsed_ms,
        )
        self._audit(
            user_id=ctx.user_id,
            action="dataset_query",
            subject_code=subject_code,
            dataset_id=dataset_id,
            datasource=ds_name,
            row_count=result.row_count,
            elapsed_ms=result.elapsed_ms,
            rls_applied=guarded.rls_applied,
        )
        return result, guarded

    async def execute_batch(
        self,
        ctx: RequestContext,
        subject_code: str,
        queries: list[dict[str, Any]],
    ) -> dict[str, dict[str, Any]]:
        async def _one(item: dict[str, Any]) -> tuple[str, dict[str, Any]]:
            key = str(item.get("key") or item["dataset_id"])
            res, _ = await self.execute_dataset(
                ctx,
                subject_code,
                item["dataset_id"],
                item.get("params") or {},
            )
            return key, {
                "columns": res.columns,
                "rows": res.rows,
                "row_count": res.row_count,
                "elapsed_ms": res.elapsed_ms,
            }

        pairs = await asyncio.gather(*(_one(q) for q in queries))
        return dict(pairs)

    async def export_dataset_excel(
        self,
        ctx: RequestContext,
        subject_code: str,
        dataset_id: str,
        params: dict[str, Any] | None = None,
    ) -> bytes:
        dataset = self.store.get_dataset(subject_code, dataset_id)
        result, _ = await self.execute_dataset(
            ctx,
            subject_code,
            dataset_id,
            params=params,
            max_rows_override=50_000,
        )

        wb = Workbook(write_only=True)
        ws = wb.create_sheet(title=dataset.name[:31] or "Sheet1")

        if dataset.export_columns:
            col_keys = [k for k in dataset.export_columns if k in result.columns] or result.columns
            headers = [dataset.export_columns.get(k, k) for k in col_keys]
        else:
            col_keys = result.columns
            headers = result.columns

        ws.append([_safe_excel_cell(h) for h in headers])
        for row in result.rows:
            ws.append([_safe_excel_cell(row.get(k)) for k in col_keys])

        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    async def execute_ad_hoc_readonly(
        self,
        ctx: RequestContext,
        subject_code: str,
        sql: str,
        *,
        datasource_name: str | None = None,
        params: dict[str, Any] | None = None,
        declared_params: list[str] | None = None,
        row_perm_field: str | None = None,
        limit: int = 100,
    ) -> QueryResult:
        """Developer-only ad-hoc read-only trial query, bound to a subject's allowlist & RLS."""
        if ctx.role not in ("admin", "developer"):
            raise PermissionError("Only admin/developer may run ad-hoc trial queries")
        subject = self.store.get_subject(subject_code)
        ds_name = datasource_name or subject.datasource
        # Fail-Closed: trial datasource must be authorized on the subject, using its scoped allowlist
        allowed_tables = subject.allowed_tables_for(ds_name)
        adapter = self.get_adapter(ds_name)
        allowed_row_values = (
            ctx.allowed_values(subject_code, row_perm_field) if row_perm_field else None
        )
        guarded = guard_and_compile_sql(
            sql,
            params=params or {},
            declared_params=declared_params,
            dialect=adapter.sqlglot_dialect,
            placeholder_style=adapter.placeholder_style,
            allowed_tables=allowed_tables,
            row_perm_field=row_perm_field,
            allowed_row_values=allowed_row_values,
            max_rows=min(max(limit, 1), 500),
        )
        result = await adapter.execute_readonly(
            guarded.sql,
            guarded.params,
            timeout_sec=self.default_timeout_sec,
        )
        logger.info(
            "audit.adhoc user=%s subject=%s ds=%s rls=%s rows=%d ms=%d",
            ctx.user_id,
            subject_code,
            ds_name,
            guarded.rls_applied,
            result.row_count,
            result.elapsed_ms,
        )
        self._audit(
            user_id=ctx.user_id,
            action="sql_trial",
            subject_code=subject_code,
            datasource=ds_name,
            row_count=result.row_count,
            elapsed_ms=result.elapsed_ms,
            rls_applied=guarded.rls_applied,
        )
        return result
