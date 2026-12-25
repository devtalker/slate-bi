"""Lightweight embedded SQLite metadata database for SlateBI.

Persists runtime-managed configurations and governance telemetry:
- `meta_datasources`: datasource definitions (managed via UI, hot-reloaded into engine)
- `meta_audit_logs`: governed query / trial / export audit trail

Defaults to a zero-config SQLite file `<workspace>/.slate_meta.db` (configurable via
`SLATE_META_DB_PATH`).
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


class MetaDatabase:
    """Thread-safe SQLite metadata store for datasources and audit logs."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._memory_conn: sqlite3.Connection | None = (
            sqlite3.connect(self.db_path, check_same_thread=False)
            if self.db_path == ":memory:"
            else None
        )
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        if self._memory_conn is not None:
            conn = self._memory_conn
        else:
            conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        conn = self._connect()
        close_after = self._memory_conn is None
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS meta_datasources (
                    name TEXT PRIMARY KEY,
                    dialect TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    config_json TEXT NOT NULL DEFAULT '{}',
                    is_builtin INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS meta_audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    subject_code TEXT NOT NULL DEFAULT '',
                    dataset_id TEXT NOT NULL DEFAULT '',
                    datasource TEXT NOT NULL DEFAULT '',
                    row_count INTEGER NOT NULL DEFAULT 0,
                    elapsed_ms INTEGER NOT NULL DEFAULT 0,
                    rls_applied INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'ok',
                    error_msg TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_audit_created_at
                    ON meta_audit_logs (created_at DESC);
                """
            )
            conn.commit()
        finally:
            if close_after:
                conn.close()

    # --- Datasources ---

    def list_datasources(self) -> list[dict[str, Any]]:
        conn = self._connect()
        close_after = self._memory_conn is None
        try:
            rows = conn.execute(
                "SELECT name, dialect, description, config_json, is_builtin, created_at, updated_at "
                "FROM meta_datasources ORDER BY is_builtin DESC, name ASC"
            ).fetchall()
            return [
                {
                    "name": r["name"],
                    "dialect": r["dialect"],
                    "description": r["description"],
                    "config": json.loads(r["config_json"] or "{}"),
                    "is_builtin": bool(r["is_builtin"]),
                    "created_at": r["created_at"],
                    "updated_at": r["updated_at"],
                }
                for r in rows
            ]
        finally:
            if close_after:
                conn.close()

    def get_datasource(self, name: str) -> dict[str, Any] | None:
        conn = self._connect()
        close_after = self._memory_conn is None
        try:
            r = conn.execute(
                "SELECT name, dialect, description, config_json, is_builtin, created_at, updated_at "
                "FROM meta_datasources WHERE name = ?",
                (name,),
            ).fetchone()
            if r is None:
                return None
            return {
                "name": r["name"],
                "dialect": r["dialect"],
                "description": r["description"],
                "config": json.loads(r["config_json"] or "{}"),
                "is_builtin": bool(r["is_builtin"]),
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
            }
        finally:
            if close_after:
                conn.close()

    def upsert_datasource(
        self,
        *,
        name: str,
        dialect: str,
        config: dict[str, Any],
        description: str = "",
        is_builtin: bool = False,
    ) -> dict[str, Any]:
        now = _utc_now()
        conn = self._connect()
        close_after = self._memory_conn is None
        try:
            existing = conn.execute(
                "SELECT created_at, is_builtin FROM meta_datasources WHERE name = ?",
                (name,),
            ).fetchone()
            created_at = existing["created_at"] if existing else now
            builtin_flag = int(existing["is_builtin"]) if existing and not is_builtin else int(is_builtin)
            conn.execute(
                """
                INSERT INTO meta_datasources (
                    name, dialect, description, config_json, is_builtin, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET
                    dialect = excluded.dialect,
                    description = excluded.description,
                    config_json = excluded.config_json,
                    is_builtin = excluded.is_builtin,
                    updated_at = excluded.updated_at
                """,
                (name, dialect, description, json.dumps(config, ensure_ascii=False), builtin_flag, created_at, now),
            )
            conn.commit()
        finally:
            if close_after:
                conn.close()
        return self.get_datasource(name) or {}

    def delete_datasource(self, name: str) -> bool:
        conn = self._connect()
        close_after = self._memory_conn is None
        try:
            cur = conn.execute("DELETE FROM meta_datasources WHERE name = ? AND is_builtin = 0", (name,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            if close_after:
                conn.close()

    # --- Audit Logs ---

    def record_audit(
        self,
        *,
        user_id: str,
        action: str,
        subject_code: str = "",
        dataset_id: str = "",
        datasource: str = "",
        row_count: int = 0,
        elapsed_ms: int = 0,
        rls_applied: bool = False,
        status: str = "ok",
        error_msg: str = "",
    ) -> None:
        conn = self._connect()
        close_after = self._memory_conn is None
        try:
            conn.execute(
                """
                INSERT INTO meta_audit_logs (
                    user_id, action, subject_code, dataset_id, datasource,
                    row_count, elapsed_ms, rls_applied, status, error_msg, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    action,
                    subject_code,
                    dataset_id,
                    datasource,
                    row_count,
                    elapsed_ms,
                    int(rls_applied),
                    status,
                    error_msg[:500],
                    _utc_now(),
                ),
            )
            conn.commit()
        finally:
            if close_after:
                conn.close()

    def list_audit_logs(self, limit: int = 50) -> list[dict[str, Any]]:
        conn = self._connect()
        close_after = self._memory_conn is None
        try:
            rows = conn.execute(
                "SELECT id, user_id, action, subject_code, dataset_id, datasource, "
                "row_count, elapsed_ms, rls_applied, status, error_msg, created_at "
                "FROM meta_audit_logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "user_id": r["user_id"],
                    "action": r["action"],
                    "subject_code": r["subject_code"],
                    "dataset_id": r["dataset_id"],
                    "datasource": r["datasource"],
                    "row_count": r["row_count"],
                    "elapsed_ms": r["elapsed_ms"],
                    "rls_applied": bool(r["rls_applied"]),
                    "status": r["status"],
                    "error_msg": r["error_msg"],
                    "created_at": r["created_at"],
                }
                for r in rows
            ]
        finally:
            if close_after:
                conn.close()

    def close(self) -> None:
        if self._memory_conn is not None:
            self._memory_conn.close()
            self._memory_conn = None
