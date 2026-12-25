"""SQLite DialectAdapter for unit tests and zero-config open-source demos."""

from __future__ import annotations

import sqlite3
from typing import Any

from slate_gateway.dialects.base import DialectAdapter, QueryResult, normalize_cell


class SqliteAdapter(DialectAdapter):
    dialect_name = "sqlite"
    sqlglot_dialect = "sqlite"
    placeholder_style = "qmark"

    def __init__(self, db_path: str = ":memory:", max_concurrency: int = 8) -> None:
        super().__init__(max_concurrency=max_concurrency)
        self._db_path = db_path
        self._memory_conn: sqlite3.Connection | None = (
            sqlite3.connect(db_path, check_same_thread=False) if db_path == ":memory:" else None
        )

    def _connect(self) -> sqlite3.Connection:
        if self._memory_conn is not None:
            return self._memory_conn
        conn = sqlite3.connect(self._db_path, check_same_thread=False)
        return conn

    def _run_sync(self, sql: str, params: list[Any]) -> tuple[list[str], list[dict[str, Any]]]:
        conn = self._connect()
        close_after = self._memory_conn is None
        try:
            cur = conn.cursor()
            cur.execute(sql, params)
            cols = [d[0] for d in cur.description] if cur.description else []
            rows = [
                {col: normalize_cell(val) for col, val in zip(cols, row, strict=False)}
                for row in cur.fetchall()
            ]
            cur.close()
            return cols, rows
        finally:
            if close_after:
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
        sql = "SELECT name FROM sqlite_master WHERE type IN ('table', 'view') AND name NOT LIKE 'sqlite_%'"
        params: list[Any] = []
        if keyword:
            sql += " AND lower(name) LIKE ?"
            params.append(f"%{keyword.lower()}%")
        sql += " ORDER BY name LIMIT ?"
        params.append(limit)
        res = await self.execute_readonly(sql, params)
        return [{"table": r["name"], "comment": ""} for r in res.rows]

    async def describe_table(self, table: str) -> list[dict[str, Any]]:
        safe = table.replace('"', '""')
        res = await self.execute_readonly(f'PRAGMA table_info("{safe}")', [])
        return [
            {
                "name": r["name"],
                "type": r["type"],
                "nullable": not bool(r["notnull"]),
                "comment": "",
            }
            for r in res.rows
        ]

    async def close(self) -> None:
        if self._memory_conn is not None:
            self._memory_conn.close()
            self._memory_conn = None
