"""Pluggable DialectAdapter abstraction for SlateBI Data Gateway."""

from __future__ import annotations

import asyncio
import time
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time as dt_time
from decimal import Decimal
from typing import Any

from slate_gateway.ast_guard import DialectRef, PlaceholderStyle


@dataclass(frozen=True)
class QueryResult:
    columns: list[str]
    rows: list[dict[str, Any]]
    row_count: int
    elapsed_ms: int


def normalize_cell(value: Any) -> Any:
    """Convert database driver types (Decimal, date/datetime, bytes) to JSON-safe values."""
    if value is None:
        return None
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date, dt_time)):
        return value.isoformat()
    if isinstance(value, (bytes, bytearray, memoryview)):
        raw = bytes(value)
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            return raw.hex()
    return value


class DialectAdapter(ABC):
    """Abstract base for database adapters (DM8, Inceptor, SQLite, etc.)."""

    dialect_name: str
    sqlglot_dialect: DialectRef
    placeholder_style: PlaceholderStyle

    def __init__(self, max_concurrency: int = 8) -> None:
        self._sem = asyncio.Semaphore(max_concurrency)

    async def _execute_timed(
        self,
        fn: Callable[..., tuple[list[str], list[dict[str, Any]]]],
        *args: Any,
        timeout_sec: int = 30,
    ) -> QueryResult:
        """Shared template method: semaphore concurrency cap + thread offload + timeout + timing."""
        t0 = time.perf_counter()
        async with self._sem:
            cols, rows = await asyncio.wait_for(
                asyncio.to_thread(fn, *args),
                timeout=timeout_sec,
            )
        return QueryResult(
            columns=cols,
            rows=rows,
            row_count=len(rows),
            elapsed_ms=int((time.perf_counter() - t0) * 1000),
        )

    @abstractmethod
    async def execute_readonly(
        self,
        sql: str,
        params: list[Any],
        timeout_sec: int = 30,
    ) -> QueryResult:
        """Execute a single read-only SQL statement with parameter binding."""

    @abstractmethod
    async def list_tables(
        self,
        schema: str | None = None,
        keyword: str | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        """List accessible tables and comments."""

    @abstractmethod
    async def describe_table(self, table: str) -> list[dict[str, Any]]:
        """Return column metadata for a table."""

    async def close(self) -> None:
        """Release underlying connections/pools if any."""
        return None
