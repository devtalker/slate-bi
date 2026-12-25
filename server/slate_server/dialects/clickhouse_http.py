"""ClickHouse HTTP DialectAdapter (zero heavy driver, powered by httpx).

Supports public ClickHouse Play (`https://play.clickhouse.com/?user=play`) as well as
self-hosted ClickHouse HTTP interfaces with server-side parameterized queries (`{p0:String}`).
"""

from __future__ import annotations

import time
from typing import Any

import httpx

from slate_server.dialects.base import DialectAdapter, QueryResult, normalize_cell


class ClickHouseHttpAdapter(DialectAdapter):
    dialect_name = "clickhouse"
    sqlglot_dialect = "clickhouse"
    placeholder_style = "clickhouse"

    def __init__(
        self,
        *,
        base_url: str = "https://play.clickhouse.com/",
        username: str = "play",
        password: str = "",
        database: str = "default",
        max_concurrency: int = 8,
    ) -> None:
        super().__init__(max_concurrency=max_concurrency)
        self._base_url = base_url.rstrip("/") + "/"
        self._username = username
        self._password = password
        self._database = database
        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            follow_redirects=True,
        )

    def _build_query_params(self, params: list[Any]) -> dict[str, str]:
        qp: dict[str, str] = {
            "database": self._database,
            "default_format": "JSON",
        }
        if self._username:
            qp["user"] = self._username
        if self._password:
            qp["password"] = self._password
        for idx, val in enumerate(params):
            if isinstance(val, bool):
                qp[f"param_p{idx}"] = "1" if val else "0"
            else:
                qp[f"param_p{idx}"] = str(val)
        return qp

    async def execute_readonly(
        self,
        sql: str,
        params: list[Any],
        timeout_sec: int = 30,
    ) -> QueryResult:
        t0 = time.perf_counter()
        qp = self._build_query_params(params)
        async with self._sem:
            resp = await self._client.post(
                "",
                params=qp,
                content=sql.encode("utf-8"),
                headers={"Content-Type": "text/plain; charset=utf-8"},
                timeout=timeout_sec,
            )
        if resp.status_code >= 400:
            detail = resp.text.strip()[:500]
            raise RuntimeError(f"ClickHouse HTTP error ({resp.status_code}): {detail}")

        payload = resp.json()
        cols = [m["name"] for m in payload.get("meta", [])]
        raw_rows = payload.get("data", [])
        rows = [
            {col: normalize_cell(r.get(col)) for col in cols}
            for r in raw_rows
        ]
        return QueryResult(
            columns=cols,
            rows=rows,
            row_count=len(rows),
            elapsed_ms=int((time.perf_counter() - t0) * 1000),
        )

    async def list_tables(
        self,
        schema: str | None = None,
        keyword: str | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        db = schema or self._database
        sql = "SELECT name, engine, comment FROM system.tables WHERE database = {p0:String}"
        params: list[Any] = [db]
        if keyword:
            sql += " AND positionCaseInsensitive(name, {p1:String}) > 0"
            params.append(keyword)
        sql += f" ORDER BY name LIMIT {int(limit)}"
        res = await self.execute_readonly(sql, params)
        return [
            {
                "table": r["name"],
                "engine": r.get("engine", ""),
                "comment": r.get("comment", ""),
            }
            for r in res.rows
        ]

    async def describe_table(self, table: str) -> list[dict[str, Any]]:
        if "." in table:
            db, tbl = table.split(".", 1)
        else:
            db, tbl = self._database, table
        sql = (
            "SELECT name, type, comment FROM system.columns "
            "WHERE database = {p0:String} AND table = {p1:String} ORDER BY position"
        )
        res = await self.execute_readonly(sql, [db, tbl])
        return [
            {
                "name": r["name"],
                "type": r["type"],
                "nullable": str(r["type"]).startswith("Nullable("),
                "comment": r.get("comment", ""),
            }
            for r in res.rows
        ]

    async def close(self) -> None:
        await self._client.aclose()
