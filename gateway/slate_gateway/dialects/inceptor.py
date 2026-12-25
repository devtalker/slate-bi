"""Transwarp Inceptor DialectAdapter (pure-Python HiveServer2 / LDAP via PyHive).

Design choices derived from production lessons:
- Uses pure-Python Thrift/SASL transport to avoid VPN process-level JVM blocks.
- Does NOT run `SELECT 1` liveness probes (unstable on Inceptor).
- Enforces conservative concurrency limit (`max_concurrency`, default 8).
- Creates short-lived per-query connections rather than long-idle pooled sessions
  because HiveServer2 proactively drops idle connections.
"""

from __future__ import annotations

from typing import Any

from slate_gateway.dialects.base import DialectAdapter, QueryResult, normalize_cell


class InceptorAdapter(DialectAdapter):
    """Transwarp Inceptor adapter (HiveServer2 protocol)."""

    dialect_name = "inceptor"
    sqlglot_dialect = "hive"
    placeholder_style = "pyformat"

    def __init__(
        self,
        *,
        host: str,
        port: int = 10000,
        database: str = "default",
        username: str,
        password: str,
        max_concurrency: int = 8,
    ) -> None:
        super().__init__(max_concurrency=max_concurrency)
        self._host = host
        self._port = port
        self._database = database
        self._username = username
        self._password = password

    def _run_sync(self, sql: str, params: list[Any]) -> tuple[list[str], list[dict[str, Any]]]:
        from pyhive import hive

        conn = hive.Connection(
            host=self._host,
            port=self._port,
            username=self._username,
            password=self._password,
            auth="LDAP",
            database=self._database,
        )
        try:
            cur = conn.cursor()
            try:
                # Pass None when params is empty so literal `%` in LIKE clauses is not interpreted
                cur.execute(sql, tuple(params) if params else None)
                cols = [d[0].split(".")[-1] for d in cur.description] if cur.description else []
                rows = [
                    {col: normalize_cell(val) for col, val in zip(cols, row, strict=False)}
                    for row in cur.fetchall()
                ]
                return cols, rows
            finally:
                cur.close()
        finally:
            conn.close()

    async def execute_readonly(
        self,
        sql: str,
        params: list[Any],
        timeout_sec: int = 30,
    ) -> QueryResult:
        return await self._execute_timed(self._run_sync, sql, params, timeout_sec=timeout_sec)

    async def list_tables(
        self,
        schema: str | None = None,
        keyword: str | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        db = schema or self._database
        safe_db = db.replace("`", "")
        res = await self.execute_readonly(f"SHOW TABLES IN `{safe_db}`", [])
        tables: list[dict[str, Any]] = []
        for r in res.rows:
            tname = str(next(iter(r.values())))
            if keyword and keyword.lower() not in tname.lower():
                continue
            tables.append({"table": f"{safe_db}.{tname}", "comment": ""})
            if len(tables) >= limit:
                break
        return tables

    async def describe_table(self, table: str) -> list[dict[str, Any]]:
        if "." in table:
            db, tbl = table.split(".", 1)
            target = f"`{db.replace('`', '')}`.`{tbl.replace('`', '')}`"
        else:
            target = f"`{table.replace('`', '')}`"
        res = await self.execute_readonly(f"DESCRIBE {target}", [])
        cols: list[dict[str, Any]] = []
        for r in res.rows:
            vals = list(r.values())
            if not vals or not vals[0] or str(vals[0]).startswith("#"):
                break
            cols.append(
                {
                    "name": str(vals[0]).strip(),
                    "type": str(vals[1]).strip() if len(vals) > 1 and vals[1] else "",
                    "nullable": True,
                    "comment": str(vals[2]).strip() if len(vals) > 2 and vals[2] else "",
                }
            )
        return cols
