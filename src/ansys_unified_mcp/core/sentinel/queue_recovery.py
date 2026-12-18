"""ANSYS Unified MCP 2.0 - SentinelQueue restart recovery, artifact verification & process helpers."""

from __future__ import annotations

import json
import logging
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import psutil

from ansys_unified_mcp.core.jobs.manager import JobManager
from ansys_unified_mcp.core.jobs.models import JobStatusEnum, VerdictEnum
from ansys_unified_mcp.core.jobs.sandbox import JobSandbox
from ansys_unified_mcp.core.sentinel.job_store import SentinelJobStore

logger = logging.getLogger("ansys-unified-mcp.sentinel.queue")


def is_pid_alive(pid: Optional[int]) -> bool:
    """Check whether an OS process with ``pid`` is currently alive."""
    if pid is None or pid <= 0:
        return False
    try:
        if not psutil.pid_exists(pid):
            return False
        proc = psutil.Process(pid)
        return proc.is_running() and proc.status() != psutil.STATUS_ZOMBIE
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
        return False


def mark_job_lost(
    job_store: SentinelJobStore,
    job_manager: JobManager,
    job_id: str,
    reason: str = "server_restarted_or_process_lost",
) -> None:
    """Mark an interrupted/lost job as FAILED in both SQLite and summary.json."""
    now_iso = datetime.now(timezone.utc).isoformat()
    job_store.update_fields(
        job_id,
        status=JobStatusEnum.FAILED.value,
        finished_at=now_iso,
        abort_reason=reason,
        error_messages_json=json.dumps([reason], ensure_ascii=False),
    )
    try:
        sandbox = job_manager.get_job(job_id)
        if sandbox:
            summary = sandbox.get_summary()
            if summary and summary.status in (JobStatusEnum.QUEUED, JobStatusEnum.RUNNING):
                summary.status = JobStatusEnum.FAILED
                summary.verdict = VerdictEnum.FAIL
                summary.execution.finished_at = now_iso
                if reason not in summary.failure_reasons:
                    summary.failure_reasons.append(reason)
                sandbox.save_summary(summary)
    except Exception as exc:
        logger.warning("Failed to update summary.json for lost job %s: %s", job_id, exc)


def recover_persisted_jobs(job_store: SentinelJobStore, job_manager: JobManager) -> None:
    """Scan SQLite and disk sandboxes on startup to mark lost/interrupted jobs."""
    rows = job_store.list_jobs(
        statuses=(JobStatusEnum.QUEUED.value, JobStatusEnum.RUNNING.value)
    )

    seen_ids = set()
    for row in rows:
        job_id = row["job_id"]
        seen_ids.add(job_id)
        pid = row["pid"]
        if not is_pid_alive(pid):
            mark_job_lost(job_store, job_manager, job_id)

    # Also inspect disk sandboxes for any unrecorded QUEUED/RUNNING jobs
    try:
        for sandbox in job_manager.list_jobs():
            if sandbox.job_id in seen_ids:
                continue
            summary = sandbox.get_summary()
            if summary and summary.status in (JobStatusEnum.QUEUED, JobStatusEnum.RUNNING):
                pid = summary.execution.pid
                job_store.upsert(
                    job_id=sandbox.job_id,
                    workflow_type=sandbox.workflow_type,
                    tag=sandbox.tag,
                    status=summary.status.value,
                    sandbox_dir=str(sandbox.root_dir),
                    pid=pid,
                    started_at=summary.execution.started_at,
                )
                if not is_pid_alive(pid):
                    mark_job_lost(job_store, job_manager, sandbox.job_id)
    except Exception as exc:
        logger.debug("Sandbox recovery scan skipped/partial: %s", exc)


def verify_solver_artifacts(sandbox: JobSandbox) -> Dict[str, Any]:
    """收集候選日誌與結果檔；通用檔案掃描不能取代產品專屬讀回驗證。"""
    success_markers = (
        "solution is converged", "solution converged", "solver run completed",
        "normal termination", "terminated normally", "finished successfully",
        "completed successfully",
    )
    matched_log = None
    matched_marker = None
    for path in sandbox.workspace_dir.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in {".out", ".log", ".txt"}:
            continue
        if path.stat().st_size > 5 * 1024 * 1024:
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="ignore").lower()
        except OSError:
            continue
        marker = next((item for item in success_markers if item in content), None)
        if marker:
            matched_log = str(path.relative_to(sandbox.sandbox_dir))
            matched_marker = marker
            break

    result_suffixes = {
        ".rst", ".rth", ".mode", ".d3plot", ".h3d", ".res", ".odb", ".op2", ".vtu"
    }
    result_names = {"d3plot", "binout", "dynain", "mes0000"}
    result_files = [
        str(path.relative_to(sandbox.sandbox_dir))
        for path in sandbox.workspace_dir.rglob("*")
        if path.is_file()
        and path.stat().st_size > 0
        and (
            path.suffix.lower() in result_suffixes
            or path.name.lower() in result_names
            or (path.name.lower().startswith("d3plot") and path.suffix.lower() not in {".txt", ".log"})
        )
    ]
    return {
        "status_log": matched_log,
        "success_marker": matched_marker,
        "result_files": [Path(item).as_posix() for item in result_files],
        "verified": False,
        "verification_level": "partial",
        "reason": (
            "已找到候選狀態文字或結果檔；需產品專屬 parser/reader 確認最終求解狀態、"
            "結果集與本作業輸入相符後，才能標記 solver_result。"
        ),
    }


def resolve_result_outcome(
    sandbox: JobSandbox,
    config: Dict[str, Any],
    exit_code: Optional[int],
) -> Tuple[str, str, Dict[str, Any], JobStatusEnum]:
    """Resolve result_source, execution_mode, evidence, and terminal JobStatusEnum."""
    final_summary = sandbox.get_summary()
    declared_source = (
        final_summary.execution.result_source
        if final_summary and final_summary.execution.result_source
        else str(config.get("result_source", "unverified")).lower()
    )
    if declared_source == "solver_result":
        result_evidence = verify_solver_artifacts(sandbox)
        solver_verified = exit_code == 0 and result_evidence["verified"]
        result_source = "solver_result" if solver_verified else "unverified"
        resolved_mode = (
            "native_solver"
            if solver_verified
            else (config.get("execution_mode") or "benchmark_fallback")
        )
    else:
        solver_verified = False
        allowed_non_solver_sources = {
            "synthetic",
            "estimated",
            "analytical_benchmark",
            "estimated_analytical",
            "internal_benchmark",
            "unverified",
        }
        result_source = (
            declared_source if declared_source in allowed_non_solver_sources
            else "unverified"
        )
        if result_source == "synthetic":
            resolved_mode = "synthetic_mock"
        elif result_source in {
            "analytical_benchmark",
            "estimated_analytical",
            "internal_benchmark",
            "estimated",
        }:
            resolved_mode = "benchmark_fallback"
        else:
            resolved_mode = config.get("execution_mode") or "benchmark_fallback"
        result_evidence = {
            "verified": False,
            "reason": "尚未執行 solver 輸出與結果檔交叉驗證",
        }
    successful_status = JobStatusEnum.SOLVED if solver_verified else JobStatusEnum.COMPLETED
    next_status = successful_status if exit_code == 0 else JobStatusEnum.FAILED
    return result_source, resolved_mode, result_evidence, next_status


def terminate_process_tree(proc: Optional[subprocess.Popen]) -> None:
    """優雅終止進程樹。"""
    if not proc or proc.poll() is not None:
        return

    try:
        parent = psutil.Process(proc.pid)
        children = parent.children(recursive=True)

        for child in children:
            try:
                child.terminate()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        parent.terminate()

        _, alive = psutil.wait_procs(children + [parent], timeout=2.0)

        for p in alive:
            try:
                p.kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

    except Exception as e:
        logger.warning(f"終止進程樹失敗: {e}，改用 proc.kill()")
        try:
            proc.kill()
        except Exception:
            pass


def read_tail_lines(file_path: Path, lines: int = 100) -> List[str]:
    """以二進位從檔尾分塊尋址讀取指定行數，避免載入超大日誌。"""
    if lines <= 0 or not file_path.exists():
        return []

    chunk_size = 8192
    try:
        with open(file_path, "rb") as f:
            f.seek(0, os.SEEK_END)
            pos = f.tell()
            if pos <= 0:
                return []

            chunks: List[bytes] = []
            nl_count = 0
            while pos > 0 and nl_count <= lines:
                read_size = min(chunk_size, pos)
                pos -= read_size
                f.seek(pos)
                chunk = f.read(read_size)
                chunks.append(chunk)
                nl_count += chunk.count(b"\n")

        raw = b"".join(reversed(chunks))
        return raw.decode("utf-8", errors="ignore").splitlines()[-lines:]
    except Exception:
        return []
