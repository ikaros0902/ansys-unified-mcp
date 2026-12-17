"""ANSYS Unified MCP 2.0 - SQLite 持久化作業狀態儲存層 (SentinelJobStore).

負責管理 `sentinel_jobs` 資料表之連線、結構初始化、寫入、部分欄位更新（含欄位白名單檢核）、
單筆查詢與狀態篩選列表，將 SQLite 持久化邏輯與 `SentinelQueue` 排程器解耦。
"""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Union

_UPDATABLE_COLUMNS: frozenset[str] = frozenset(
    {
        "workflow_type",
        "tag",
        "status",
        "pid",
        "sandbox_dir",
        "config_json",
        "license_features_json",
        "updated_at",
        "started_at",
        "finished_at",
        "exit_code",
        "abort_reason",
        "error_messages_json",
    }
)


class SentinelJobStore:
    """Thread-safe SQLite persistence store for SentinelQueue job records."""

    def __init__(self, db_path: Union[str, Path]) -> None:
        self._db_path = str(db_path)
        self._lock = threading.Lock()
        self._conn: Optional[sqlite3.Connection] = None
        self._init_db()

    def _init_db(self) -> None:
        """Initialize lightweight SQLite persistence for job state."""
        if self._db_path != ":memory:":
            Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            if self._db_path != ":memory:":
                try:
                    self._conn.execute("PRAGMA journal_mode=WAL;")
                except sqlite3.Error:
                    pass
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sentinel_jobs (
                    job_id TEXT PRIMARY KEY,
                    workflow_type TEXT NOT NULL,
                    tag TEXT NOT NULL DEFAULT 'default',
                    status TEXT NOT NULL,
                    pid INTEGER,
                    sandbox_dir TEXT NOT NULL,
                    config_json TEXT,
                    license_features_json TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    started_at TEXT,
                    finished_at TEXT,
                    exit_code INTEGER,
                    abort_reason TEXT,
                    error_messages_json TEXT
                )
                """
            )
            self._conn.commit()

    def close(self) -> None:
        """Close the SQLite persistence connection cleanly."""
        with self._lock:
            if self._conn is not None:
                try:
                    self._conn.close()
                except sqlite3.Error:
                    pass
                self._conn = None

    def upsert(
        self,
        job_id: str,
        workflow_type: str,
        tag: str,
        status: str,
        sandbox_dir: str,
        config: Optional[Dict[str, Any]] = None,
        license_features: Optional[Any] = None,
        pid: Optional[int] = None,
        started_at: Optional[str] = None,
        finished_at: Optional[str] = None,
        exit_code: Optional[int] = None,
        abort_reason: Optional[str] = None,
        error_messages: Optional[List[str]] = None,
    ) -> None:
        """Insert or update a persisted job record."""
        if self._conn is None:
            return
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO sentinel_jobs (
                    job_id, workflow_type, tag, status, pid, sandbox_dir,
                    config_json, license_features_json, created_at, updated_at,
                    started_at, finished_at, exit_code, abort_reason, error_messages_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(job_id) DO UPDATE SET
                    status=excluded.status,
                    pid=COALESCE(excluded.pid, sentinel_jobs.pid),
                    updated_at=excluded.updated_at,
                    started_at=COALESCE(excluded.started_at, sentinel_jobs.started_at),
                    finished_at=COALESCE(excluded.finished_at, sentinel_jobs.finished_at),
                    exit_code=COALESCE(excluded.exit_code, sentinel_jobs.exit_code),
                    abort_reason=COALESCE(excluded.abort_reason, sentinel_jobs.abort_reason),
                    error_messages_json=COALESCE(excluded.error_messages_json, sentinel_jobs.error_messages_json)
                """,
                (
                    job_id,
                    workflow_type,
                    tag,
                    status,
                    pid,
                    sandbox_dir,
                    json.dumps(config or {}, ensure_ascii=False),
                    json.dumps(license_features, ensure_ascii=False) if license_features is not None else None,
                    now_iso,
                    now_iso,
                    started_at,
                    finished_at,
                    exit_code,
                    abort_reason,
                    json.dumps(error_messages or [], ensure_ascii=False),
                ),
            )
            self._conn.commit()

    def update_fields(self, job_id: str, **fields: Any) -> None:
        """Update whitelisted columns on an existing job record."""
        if self._conn is None or not fields:
            return
        invalid_columns = set(fields.keys()) - _UPDATABLE_COLUMNS
        if invalid_columns:
            raise ValueError(f"Invalid updatable column(s): {sorted(invalid_columns)}")
        fields["updated_at"] = datetime.now(timezone.utc).isoformat()
        columns = ", ".join(f"{k} = ?" for k in fields)
        values = list(fields.values()) + [job_id]
        with self._lock:
            self._conn.execute(
                f"UPDATE sentinel_jobs SET {columns} WHERE job_id = ?",
                values,
            )
            self._conn.commit()

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Fetch a single persisted job row as a dictionary."""
        if self._conn is None:
            return None
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM sentinel_jobs WHERE job_id = ?",
                (job_id,),
            ).fetchone()
            return dict(row) if row is not None else None

    def list_jobs(self, statuses: Optional[Sequence[str]] = None) -> List[Dict[str, Any]]:
        """List persisted job rows, optionally filtered by status values."""
        if self._conn is None:
            return []
        if statuses is not None and len(statuses) == 0:
            return []
        with self._lock:
            if statuses is None:
                rows = self._conn.execute("SELECT * FROM sentinel_jobs").fetchall()
            else:
                placeholders = ", ".join("?" for _ in statuses)
                rows = self._conn.execute(
                    f"SELECT * FROM sentinel_jobs WHERE status IN ({placeholders})",
                    tuple(statuses),
                ).fetchall()
            return [dict(row) for row in rows]
