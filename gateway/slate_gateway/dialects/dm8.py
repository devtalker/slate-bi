"""Dameng DM8 DialectAdapter (via JPype + DmJdbcDriver18 JDBC driver)."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from sqlglot import exp
from sqlglot.dialects.oracle import Oracle

from slate_gateway.dialects.base import DialectAdapter, QueryResult, normalize_cell


class Dm8Dialect(Oracle):
    """Custom sqlglot dialect for Dameng DM8 (Oracle-compatible with DM8 function mappings)."""

    class Generator(Oracle.Generator):
        TRANSFORMS = {
            **Oracle.Generator.TRANSFORMS,
            exp.DayOfWeek: lambda self, e: self.func("DAYOFWEEK", e.this),
        }

_JVM_LOCK = threading.Lock()


def _ensure_jvm(jar_path: str) -> None:
    import jpype

    if jpype.isJVMStarted():
        return
    with _JVM_LOCK:
        if jpype.isJVMStarted():
            return
        jar = Path(jar_path).expanduser().resolve()
        if not jar.is_file():
            raise FileNotFoundError(f"DM8 JDBC jar not found: {jar}")
        jpype.startJVM(classpath=[str(jar)], convertStrings=True)


class Dm8Adapter(DialectAdapter):
    """Dameng DM8 adapter using Oracle-compatible sqlglot dialect."""

    dialect_name = "dm8"
    sqlglot_dialect = Dm8Dialect
    placeholder_style = "qmark"

    def __init__(
        self,
        *,
        host: str,
        port: int = 15236,
        schema: str = "",
        username: str,
        password: str,
        jdbc_jar: str,
        max_concurrency: int = 8,
    ) -> None:
        super().__init__(max_concurrency=max_concurrency)
        self._host = host
        self._port = port
        self._schema = schema
        self._username = username
        self._password = password
        self._jdbc_jar = jdbc_jar

    @property
    def jdbc_url(self) -> str:
        base = f"jdbc:dm://{self._host}:{self._port}"
        params = [
            "useUnicode=true",
            "characterEncoding=UTF-8",
            "serverTimezone=Asia/Shanghai",
        ]
        if self._schema:
            params.insert(0, f"SCHEMA={self._schema}")
        return f"{base}?{'&'.join(params)}"

    def _run_sync(
        self, sql: str, params: list[Any], timeout_sec: int
    ) -> tuple[list[str], list[dict[str, Any]]]:
        import jpype

        _ensure_jvm(self._jdbc_jar)
        if not jpype.java.lang.Thread.isAttached():
            jpype.java.lang.Thread.attach()

        DriverManager = jpype.JClass("java.sql.DriverManager")
        jpype.JClass("dm.jdbc.driver.DmDriver")

        conn = DriverManager.getConnection(self.jdbc_url, self._username, self._password)
        try:
            conn.setReadOnly(True)
            stmt = conn.prepareStatement(sql)
            try:
                stmt.setQueryTimeout(timeout_sec)
                for idx, val in enumerate(params, start=1):
                    stmt.setObject(idx, val)
                rs = stmt.executeQuery()
                try:
                    meta = rs.getMetaData()
                    col_count = meta.getColumnCount()
                    cols = [str(meta.getColumnLabel(i)) for i in range(1, col_count + 1)]
                    rows: list[dict[str, Any]] = []
                    while rs.next():
                        row = {}
                        for i, col in enumerate(cols, start=1):
                            raw = rs.getObject(i)
                            if raw is not None and hasattr(raw, "getClass"):
                                cls_name = str(raw.getClass().getName())
                                if cls_name == "java.math.BigDecimal":
                                    raw = float(raw.doubleValue())
                                elif cls_name in (
                                    "java.lang.Integer",
                                    "java.lang.Long",
                                    "java.lang.Short",
                                    "java.lang.Byte",
                                ):
                                    raw = int(raw.longValue())
                                elif cls_name in ("java.lang.Double", "java.lang.Float"):
                                    raw = float(raw.doubleValue())
                                elif cls_name == "java.lang.Boolean":
                                    raw = bool(raw.booleanValue())
                                else:
                                    raw = str(raw.toString())
                            row[col] = normalize_cell(raw)
                        rows.append(row)
                    return cols, rows
                finally:
                    rs.close()
            finally:
                stmt.close()
        finally:
            conn.close()

    async def execute_readonly(
        self,
        sql: str,
        params: list[Any],
        timeout_sec: int = 30,
    ) -> QueryResult:
        return await self._execute_timed(
            self._run_sync, sql, params, timeout_sec, timeout_sec=timeout_sec + 5
        )

    async def list_tables(
        self,
        schema: str | None = None,
        keyword: str | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        owner = (schema or self._schema or self._username).upper()
        sql = (
            "SELECT OWNER, TABLE_NAME, COMMENTS "
            "FROM ALL_TAB_COMMENTS "
            "WHERE OWNER = ? AND TABLE_TYPE IN ('TABLE', 'VIEW')"
        )
        params: list[Any] = [owner]
        if keyword:
            sql += " AND UPPER(TABLE_NAME) LIKE ?"
            params.append(f"%{keyword.upper()}%")
        sql += f" ORDER BY TABLE_NAME FETCH FIRST {int(limit)} ROWS ONLY"
        res = await self.execute_readonly(sql, params)
        return [
            {
                "table": f"{r['OWNER']}.{r['TABLE_NAME']}",
                "comment": r.get("COMMENTS") or "",
            }
            for r in res.rows
        ]

    async def describe_table(self, table: str) -> list[dict[str, Any]]:
        if "." in table:
            owner, tbl = table.split(".", 1)
        else:
            owner, tbl = (self._schema or self._username), table
        sql = (
            "SELECT c.COLUMN_NAME, c.DATA_TYPE, c.NULLABLE, m.COMMENTS "
            "FROM ALL_TAB_COLUMNS c "
            "LEFT JOIN ALL_COL_COMMENTS m "
            "  ON c.OWNER = m.OWNER AND c.TABLE_NAME = m.TABLE_NAME AND c.COLUMN_NAME = m.COLUMN_NAME "
            "WHERE c.OWNER = ? AND c.TABLE_NAME = ? "
            "ORDER BY c.COLUMN_ID"
        )
        res = await self.execute_readonly(sql, [owner.upper(), tbl.upper()])
        return [
            {
                "name": r["COLUMN_NAME"],
                "type": r["DATA_TYPE"],
                "nullable": r["NULLABLE"] == "Y",
                "comment": r.get("COMMENTS") or "",
            }
            for r in res.rows
        ]
