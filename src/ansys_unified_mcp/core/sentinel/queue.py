"""ANSYS Unified MCP 2.0 - 非同步作業排程隊列 (SentinelQueue).

管理模擬作業之非同步生命週期 (QUEUED -> RUNNING -> SOLVED / FAILED / ABORTED)：
- 接收作業提交並立即建立沙盒與返回 job_id，防止 MCP 客戶端逾時 (< 500ms)
- 在背景安全啟動求解器子進程或工作流調用
- 整合 WatchdogDaemon 實時物理守護與熔斷
- 支援狀態輪詢 (get_simulation_status)、串流日誌獲取 (tail_simulation_log) 與優雅終止 (abort_simulation_job)
"""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Union

import psutil

from ansys_unified_mcp.core.sentinel.circuit_breaker import BreakerVerdict
from ansys_unified_mcp.core.sentinel.job_store import SentinelJobStore
from ansys_unified_mcp.core.sentinel.watchdog import WatchdogDaemon
from ansys_unified_mcp.core.jobs.manager import JobManager
from ansys_unified_mcp.core.jobs.models import (
    ExecutionMetadata,
    JobStatusEnum,
    PhysicalMetrics,
    SimulationSummary,
    VerdictEnum,
)
from ansys_unified_mcp.core.jobs.sandbox import JobSandbox
from ansys_unified_mcp.core.jobs.token_bucket_scheduler import (
    FeatureInCooldownError,
    LicenseAcquisitionTimeoutError,
    LicenseLease,
    LicenseUnavailableError,
    TokenBucketLicenseScheduler,
)

logger = logging.getLogger("ansys-unified-mcp.sentinel.queue")


class ActiveJobRecord:
    """活動作業運行記錄。"""

    def __init__(
        self,
        job_id: str,
        sandbox: JobSandbox,
        workflow_type: str,
        config: Dict[str, Any],
    ) -> None:
        self.job_id = job_id
        self.sandbox = sandbox
        self.workflow_type = workflow_type
        self.config = config
        self.status = JobStatusEnum.QUEUED
        self.process: Optional[subprocess.Popen] = None
        self.thread: Optional[threading.Thread] = None
        self.start_time: Optional[float] = None
        self.end_time: Optional[float] = None
        self.exit_code: Optional[int] = None
        self.abort_reason: Optional[str] = None
        self.error_messages: List[str] = []


class SentinelQueue:
    """非同步作業排程與進程生命週期管理器。"""

    def __init__(
        self,
        job_manager: Optional[JobManager] = None,
        watchdog: Optional[WatchdogDaemon] = None,
        db_path: Optional[Union[str, Path]] = None,
        license_scheduler: Optional[TokenBucketLicenseScheduler] = None,
    ) -> None:
        self.job_manager = job_manager or JobManager()
        self.watchdog = watchdog or WatchdogDaemon()
        self.watchdog.start()
        self.license_scheduler = license_scheduler

        resolved_db_path = (
            self.job_manager.base_jobs_dir / "queue_state.db"
            if db_path is None
            else db_path
        )

        self._jobs: Dict[str, ActiveJobRecord] = {}
        self._lock = threading.Lock()
        self._job_store = SentinelJobStore(resolved_db_path)

        self._recover_persisted_jobs()

    def close(self) -> None:
        """Close the SQLite persistence connection cleanly."""
        self._job_store.close()

    @staticmethod
    def _is_pid_alive(pid: Optional[int]) -> bool:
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

    def _db_upsert_job(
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
        self._job_store.upsert(
            job_id=job_id,
            workflow_type=workflow_type,
            tag=tag,
            status=status,
            sandbox_dir=sandbox_dir,
            config=config,
            license_features=license_features,
            pid=pid,
            started_at=started_at,
            finished_at=finished_at,
            exit_code=exit_code,
            abort_reason=abort_reason,
            error_messages=error_messages,
        )

    def _db_update_fields(self, job_id: str, **fields: Any) -> None:
        self._job_store.update_fields(job_id, **fields)

    def _db_get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        return self._job_store.get_job(job_id)

    def _mark_job_lost(self, job_id: str, reason: str = "server_restarted_or_process_lost") -> None:
        now_iso = datetime.now(timezone.utc).isoformat()
        self._db_update_fields(
            job_id,
            status=JobStatusEnum.FAILED.value,
            finished_at=now_iso,
            abort_reason=reason,
            error_messages_json=json.dumps([reason], ensure_ascii=False),
        )
        try:
            sandbox = self.job_manager.get_job(job_id)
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

    def _recover_persisted_jobs(self) -> None:
        """Scan SQLite and disk sandboxes on startup to mark lost/interrupted jobs."""
        rows = self._job_store.list_jobs(
            statuses=(JobStatusEnum.QUEUED.value, JobStatusEnum.RUNNING.value)
        )

        seen_ids = set()
        for row in rows:
            job_id = row["job_id"]
            seen_ids.add(job_id)
            pid = row["pid"]
            if not self._is_pid_alive(pid):
                self._mark_job_lost(job_id)

        # Also inspect disk sandboxes for any unrecorded QUEUED/RUNNING jobs
        try:
            for sandbox in self.job_manager.list_jobs():
                if sandbox.job_id in seen_ids:
                    continue
                summary = sandbox.get_summary()
                if summary and summary.status in (JobStatusEnum.QUEUED, JobStatusEnum.RUNNING):
                    pid = summary.execution.pid
                    if self._is_pid_alive(pid):
                        self._db_upsert_job(
                            job_id=sandbox.job_id,
                            workflow_type=sandbox.workflow_type,
                            tag=sandbox.tag,
                            status=summary.status.value,
                            sandbox_dir=str(sandbox.root_dir),
                            pid=pid,
                            started_at=summary.execution.started_at,
                        )
                    else:
                        self._db_upsert_job(
                            job_id=sandbox.job_id,
                            workflow_type=sandbox.workflow_type,
                            tag=sandbox.tag,
                            status=summary.status.value,
                            sandbox_dir=str(sandbox.root_dir),
                            pid=pid,
                            started_at=summary.execution.started_at,
                        )
                        self._mark_job_lost(sandbox.job_id)
        except Exception as exc:
            logger.debug("Sandbox recovery scan skipped/partial: %s", exc)

    def _resolve_active_scheduler(self) -> Optional[TokenBucketLicenseScheduler]:
        """Return an active license scheduler, or None when licensing is absent offline."""
        if self.license_scheduler is not None:
            return self.license_scheduler
        default_sched = TokenBucketLicenseScheduler()
        if default_sched.is_backend_configured():
            self.license_scheduler = default_sched
            return default_sched
        return None

    def submit_simulation_job(
        self,
        workflow_type: str,
        config: Dict[str, Any],
        tag: str = "default",
        solver_cmd: Optional[List[str]] = None,
        runner_fn: Optional[Callable[[JobSandbox, Dict[str, Any]], None]] = None,
        target_duration: float = 1.0,
        license_features: Optional[Any] = None,
        wait_for_license: bool = True,
        license_wait_timeout: float = 30.0,
        license_poll_interval: float = 0.5,
    ) -> Dict[str, Any]:
        """立即建立作業沙盒並送入非同步執行隊列，500ms 內返回。"""
        try:
            resolved_features = license_features if license_features is not None else config.get("license_features")
            scheduler = self._resolve_active_scheduler() if resolved_features else None
            if scheduler is not None and resolved_features:
                if not wait_for_license or license_wait_timeout <= 0:
                    check = scheduler.preflight_check(resolved_features)
                    if not check.can_proceed:
                        return {
                            "ok": False,
                            "license_unavailable": True,
                            "error": f"License unavailable: {check.reason}",
                        }

            # 1. 建立獨立作業沙盒
            solver_name = config.get("solver", "ANSYS")
            trace_id = str(config.get("trace_id") or uuid.uuid4().hex)
            execution_mode = config.get("execution_mode")
            initial_result_source = config.get("result_source")
            sandbox = self.job_manager.create_job(
                workflow_type=workflow_type,
                tag=tag,
                solver_name=solver_name,
                init_summary=True,
                trace_id=trace_id,
                execution_mode=execution_mode,
                result_source=initial_result_source,
            )
            job_id = sandbox.job_id

            # 2. 將配置直接安全寫入 inputs/ (避免路徑穿越檢查誤判)
            job_config_path = sandbox.inputs_dir / "job_config.json"
            job_config_path.write_text(
                json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8"
            )

            # 3. 註冊活動記錄與 SQLite 持久化
            record = ActiveJobRecord(
                job_id=job_id,
                sandbox=sandbox,
                workflow_type=workflow_type,
                config=config,
            )

            with self._lock:
                self._jobs[job_id] = record

            self._db_upsert_job(
                job_id=job_id,
                workflow_type=workflow_type,
                tag=tag,
                status=JobStatusEnum.QUEUED.value,
                sandbox_dir=str(sandbox.root_dir),
                config=config,
                license_features=resolved_features,
            )

            # 4. 註冊 Watchdog 守護
            def on_circuit_breaker(triggered_job_id: str, verdict: BreakerVerdict) -> None:
                self._handle_watchdog_abort(triggered_job_id, verdict)

            self.watchdog.register_job(
                job_id=job_id,
                sandbox=sandbox,
                workflow_type=workflow_type,
                target_duration=target_duration,
                abort_callback=on_circuit_breaker,
            )

            # 5. 非同步背景線程啟動求解
            t = threading.Thread(
                target=self._run_job_async,
                args=(
                    record,
                    solver_cmd,
                    runner_fn,
                    resolved_features,
                    wait_for_license,
                    license_wait_timeout,
                    license_poll_interval,
                ),
                name=f"JobRunner-{job_id}",
                daemon=True,
            )
            record.thread = t
            t.start()

            resp: Dict[str, Any] = {
                "ok": True,
                "job_id": job_id,
                "trace_id": trace_id,
                "sandbox_dir": str(sandbox.root_dir),
                "status": JobStatusEnum.QUEUED.value,
                "message": f"模擬作業 [{job_id}] 已送入非同步執行隊列。",
            }
            if execution_mode:
                resp["execution_mode"] = execution_mode
            if initial_result_source:
                resp["result_source"] = initial_result_source
            return resp

        except Exception as e:
            logger.error(f"提交模擬作業失敗: {e}", exc_info=True)
            return {
                "ok": False,
                "error": f"作業提交失敗: {str(e)}",
            }

    def get_simulation_status(self, job_id: str) -> Dict[str, Any]:
        """查詢作業即時狀態、進度百分比、時間步、殘差與物理守護健康度。"""
        # 1. 先從記憶體活動隊列查詢
        with self._lock:
            record = self._jobs.get(job_id)

        if record:
            snapshot = self.watchdog.get_snapshot(job_id)
            elapsed = 0.0
            if record.start_time:
                elapsed = time.time() - record.start_time

            progress = snapshot.get("progress_pct", 0.0)
            if record.status in (JobStatusEnum.SOLVED, JobStatusEnum.COMPLETED):
                progress = 100.0

            return {
                "ok": True,
                "job_id": job_id,
                "status": record.status.value,
                "progress_pct": progress,
                "current_step": snapshot.get("current_step", "WAITING"),
                "physical_health": snapshot.get("physical_health", {}),
                "elapsed_seconds": round(elapsed, 2),
            }

        # 2. 若不在活動隊列，先查詢 SQLite 持久化記錄，再回退沙盒 summary.json
        persisted = self._db_get_job(job_id)
        if persisted:
            persisted_status = persisted["status"]
            pid = persisted.get("pid")
            if persisted_status in (JobStatusEnum.QUEUED.value, JobStatusEnum.RUNNING.value):
                if not self._is_pid_alive(pid):
                    self._mark_job_lost(job_id)
                    persisted = self._db_get_job(job_id) or persisted
                    persisted_status = persisted["status"]

            error_msgs = []
            if persisted.get("error_messages_json"):
                try:
                    error_msgs = json.loads(persisted["error_messages_json"])
                except Exception:
                    pass
            return {
                "ok": True,
                "job_id": job_id,
                "status": persisted_status,
                "pid": pid,
                "progress_pct": 100.0 if persisted_status in (JobStatusEnum.SOLVED.value, JobStatusEnum.COMPLETED.value) else 0.0,
                "current_step": "RUNNING_PERSISTED" if persisted_status == JobStatusEnum.RUNNING.value else "FINISHED",
                "physical_health": {
                    "failure_reasons": error_msgs,
                    "abort_reason": persisted.get("abort_reason"),
                },
                "elapsed_seconds": 0.0,
                "persisted": True,
            }

        sandbox = self.job_manager.get_job(job_id)
        if not sandbox:
            return {
                "ok": False,
                "job_id": job_id,
                "status": "NOT_FOUND",
                "error": f"找不到作業 ID: {job_id}",
            }

        summary = sandbox.get_summary()
        if summary:
            return {
                "ok": True,
                "job_id": job_id,
                "status": summary.status.value,
                "progress_pct": 100.0 if summary.status in (JobStatusEnum.SOLVED, JobStatusEnum.COMPLETED) else 0.0,
                "current_step": "FINISHED",
                "physical_health": {
                    "verdict": summary.verdict.value,
                    "circuit_breaker_triggered": summary.execution.circuit_breaker_triggered,
                    "circuit_breaker_reason": summary.execution.circuit_breaker_reason,
                    "failure_reasons": summary.failure_reasons,
                },
                "elapsed_seconds": summary.execution.duration_seconds or 0.0,
            }

        return {
            "ok": True,
            "job_id": job_id,
            "status": "UNKNOWN",
            "progress_pct": 0.0,
            "current_step": "UNKNOWN",
            "physical_health": {},
            "elapsed_seconds": 0.0,
        }

    def tail_simulation_log(
        self,
        job_id: str,
        lines: int = 100,
        log_type: str = "solve_out",
    ) -> Dict[str, Any]:
        """串流獲取即時日誌尾端行數。"""
        sandbox = self.job_manager.get_job(job_id)
        if not sandbox:
            return {
                "ok": False,
                "job_id": job_id,
                "error": f"找不到作業沙盒: {job_id}",
            }

        type_mapping = {
            "solve_out": "solve.out",
            "glstat": "glstat",
            "matter": "matter.out",
            "fluent": "fluent.log",
            "stdout": "stdout.log",
            "stderr": "stderr.log",
            "run": "run.log",
            "solver": "solver.log",
        }

        target_file_name = type_mapping.get(log_type.lower(), log_type)
        workspace = sandbox.workspace_dir
        log_path = (workspace / target_file_name).resolve()

        # 邊界保護：嚴防透過 log_type 穿越超出 workspace_dir
        if not log_path.is_relative_to(workspace.resolve()):
            return {
                "ok": False,
                "job_id": job_id,
                "error": f"安全阻斷：log_type 包含非法路徑穿越字元: {log_type}",
            }

        if not log_path.exists():
            return {
                "ok": True,
                "job_id": job_id,
                "log_type": log_type,
                "lines": [],
                "total_lines": 0,
                "message": f"日誌檔案尚未生成 ({target_file_name})",
            }

        try:
            tail_lines = self._read_tail_lines(log_path, lines=lines)
            return {
                "ok": True,
                "job_id": job_id,
                "log_type": log_type,
                "file_name": log_path.name,
                "lines": tail_lines,
                "total_lines": len(tail_lines),
            }
        except Exception as e:
            return {
                "ok": False,
                "job_id": job_id,
                "error": f"讀取日誌失敗: {str(e)}",
            }

    def abort_simulation_job(
        self,
        job_id: str,
        reason: str = "user_requested",
    ) -> Dict[str, Any]:
        """優雅終止底層求解進程，釋放授權，並將狀態標記為 ABORTED。"""
        with self._lock:
            record = self._jobs.get(job_id)
            if record:
                record.abort_reason = reason
                record.status = JobStatusEnum.ABORTED
                proc_to_kill = record.process
            else:
                proc_to_kill = None

        if not record:
            persisted = self._db_get_job(job_id)
            if persisted and persisted.get("pid") and self._is_pid_alive(persisted["pid"]):
                try:
                    parent = psutil.Process(persisted["pid"])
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
                except (psutil.NoSuchProcess, psutil.AccessDenied) as exc:
                    logger.warning("Failed to terminate persisted PID %s: %s", persisted.get("pid"), exc)

            if persisted:
                self._db_update_fields(
                    job_id,
                    status=JobStatusEnum.ABORTED.value,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    abort_reason=reason,
                )

            sandbox = self.job_manager.get_job(job_id)
            if sandbox:
                try:
                    summary = sandbox.get_summary()
                    if summary and summary.status in (JobStatusEnum.RUNNING, JobStatusEnum.QUEUED):
                        summary.status = JobStatusEnum.ABORTED
                        summary.execution.finished_at = datetime.now(timezone.utc).isoformat()
                        summary.failure_reasons.append(f"作業終止: {reason}")
                        sandbox.save_summary(summary)
                except Exception as exc:
                    logger.warning("Failed to update ABORTED summary.json for %s: %s", job_id, exc)
            return {
                "ok": True,
                "job_id": job_id,
                "status": JobStatusEnum.ABORTED.value,
                "reason": reason,
                "message": "作業已標記為 ABORTED (不在活動內存中)。",
            }

        # 終止進程樹
        if proc_to_kill:
            self._terminate_process_tree(proc_to_kill)

        # 取消 Watchdog 守護
        self.watchdog.unregister_job(job_id)

        self._db_update_fields(
            job_id,
            status=JobStatusEnum.ABORTED.value,
            finished_at=datetime.now(timezone.utc).isoformat(),
            abort_reason=reason,
        )

        # 更新 summary.json
        try:
            summary = record.sandbox.get_summary()
            if summary:
                summary.status = JobStatusEnum.ABORTED
                summary.execution.finished_at = datetime.now(timezone.utc).isoformat()
                if record.start_time:
                    summary.execution.duration_seconds = round(time.time() - record.start_time, 2)
                summary.failure_reasons.append(f"作業終止: {reason}")
                record.sandbox.save_summary(summary)
        except Exception as e:
            logger.error(f"更新 ABORTED summary.json 失敗: {e}")

        return {
            "ok": True,
            "job_id": job_id,
            "status": JobStatusEnum.ABORTED.value,
            "reason": reason,
        }

    @staticmethod
    def _verify_solver_artifacts(sandbox: JobSandbox) -> Dict[str, Any]:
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

    def _run_job_async(
        self,
        record: ActiveJobRecord,
        solver_cmd: Optional[List[str]],
        runner_fn: Optional[Callable[[JobSandbox, Dict[str, Any]], None]],
        license_features: Optional[Any] = None,
        wait_for_license: bool = True,
        license_wait_timeout: float = 30.0,
        license_poll_interval: float = 0.5,
    ) -> None:
        """非同步作業執行器主迴圈。"""
        lease: Optional[LicenseLease] = None
        scheduler = self._resolve_active_scheduler() if license_features else None
        if scheduler is not None and license_features:
            try:
                acquired = scheduler.acquire(
                    license_features,
                    job_id=record.job_id,
                    wait=wait_for_license,
                    timeout=license_wait_timeout,
                    poll_interval=license_poll_interval,
                )
                if isinstance(acquired, LicenseLease):
                    lease = acquired
            except (LicenseUnavailableError, LicenseAcquisitionTimeoutError, FeatureInCooldownError) as exc:
                with self._lock:
                    if record.status == JobStatusEnum.ABORTED:
                        return
                    record.status = JobStatusEnum.FAILED
                    record.error_messages.append(str(exc))
                now_iso = datetime.now(timezone.utc).isoformat()
                self._db_update_fields(
                    record.job_id,
                    status=JobStatusEnum.FAILED.value,
                    finished_at=now_iso,
                    error_messages_json=json.dumps(record.error_messages, ensure_ascii=False),
                )
                summary = record.sandbox.get_summary()
                if summary:
                    summary.status = JobStatusEnum.FAILED
                    summary.verdict = VerdictEnum.FAIL
                    summary.execution.finished_at = now_iso
                    summary.failure_reasons.append(str(exc))
                    record.sandbox.save_summary(summary)
                self.watchdog.unregister_job(record.job_id)
                return

        with self._lock:
            if record.status == JobStatusEnum.ABORTED:
                logger.info(f"作業 [{record.job_id}] 已在啟動前被取消 (ABORTED)，終止背景執行。")
                if lease is not None and scheduler is not None:
                    scheduler.release(lease, abnormal=False)
                return
            record.start_time = time.time()
            record.status = JobStatusEnum.RUNNING

        started_iso = datetime.now(timezone.utc).isoformat()
        self._db_update_fields(
            record.job_id,
            status=JobStatusEnum.RUNNING.value,
            started_at=started_iso,
        )

        summary = record.sandbox.get_summary()
        if summary:
            with self._lock:
                if record.status == JobStatusEnum.ABORTED:
                    if lease is not None and scheduler is not None:
                        scheduler.release(lease, abnormal=False)
                    return
                summary.status = JobStatusEnum.RUNNING
                summary.execution.started_at = started_iso
            record.sandbox.save_summary(summary)

        workspace = record.sandbox.workspace_dir
        stdout_log_path = workspace / "stdout.log"
        stderr_log_path = workspace / "stderr.log"

        try:
            with self._lock:
                if record.status == JobStatusEnum.ABORTED:
                    return

            if runner_fn:
                logger.info(f"作業 [{record.job_id}] 透過 Python Runner 函數執行。")
                runner_fn(record.sandbox, record.config)
                record.exit_code = 0
            elif solver_cmd:
                with self._lock:
                    if record.status == JobStatusEnum.ABORTED:
                        return
                logger.info(f"作業 [{record.job_id}] 啟動子進程: {' '.join(solver_cmd)}")
                with open(stdout_log_path, "wb") as out_f, open(stderr_log_path, "wb") as err_f:
                    with self._lock:
                        if record.status == JobStatusEnum.ABORTED:
                            return
                        proc = subprocess.Popen(
                            solver_cmd,
                            cwd=str(workspace),
                            stdout=out_f,
                            stderr=err_f,
                            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
                        )
                        record.process = proc
                        if summary:
                            summary.execution.pid = proc.pid
                    self._db_update_fields(record.job_id, pid=proc.pid)
                    if summary:
                        record.sandbox.save_summary(summary)

                    proc.wait()
                    record.exit_code = proc.returncode
            else:
                logger.info(f"作業 [{record.job_id}] 以監控模式運行。")
                while True:
                    with self._lock:
                        if record.status != JobStatusEnum.RUNNING:
                            break
                    time.sleep(0.5)

            record.end_time = time.time()

            # 若未被 abort，判定成功或失敗
            with self._lock:
                if record.status == JobStatusEnum.ABORTED:
                    return
                final_summary = record.sandbox.get_summary()
                declared_source = (
                    final_summary.execution.result_source
                    if final_summary and final_summary.execution.result_source
                    else str(record.config.get("result_source", "unverified")).lower()
                )
                if declared_source == "solver_result":
                    result_evidence = self._verify_solver_artifacts(record.sandbox)
                    solver_verified = record.exit_code == 0 and result_evidence["verified"]
                    result_source = "solver_result" if solver_verified else "unverified"
                    resolved_mode = (
                        "native_solver"
                        if solver_verified
                        else (record.config.get("execution_mode") or "benchmark_fallback")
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
                        resolved_mode = record.config.get("execution_mode") or "benchmark_fallback"
                    result_evidence = {
                        "verified": False,
                        "reason": "尚未執行 solver 輸出與結果檔交叉驗證",
                    }
                successful_status = (
                    JobStatusEnum.SOLVED
                    if solver_verified
                    else JobStatusEnum.COMPLETED
                )
                next_status = successful_status if record.exit_code == 0 else JobStatusEnum.FAILED

            final_summary = record.sandbox.get_summary()
            if final_summary:
                with self._lock:
                    if record.status == JobStatusEnum.ABORTED:
                        return
                    final_summary.status = next_status
                    final_summary.execution.finished_at = datetime.now(timezone.utc).isoformat()
                    final_summary.execution.duration_seconds = round(
                        record.end_time - record.start_time, 2
                    )
                    final_summary.execution.exit_code = record.exit_code
                    final_summary.execution.result_source = result_source
                    final_summary.execution.execution_mode = resolved_mode
                    if record.config.get("trace_id"):
                        final_summary.execution.trace_id = str(record.config["trace_id"])
                    final_summary.execution.result_evidence = result_evidence
                    if next_status == JobStatusEnum.SOLVED:
                        # 求解成功不等於工程合格；保留工作流已做出的物理判定。
                        pass
                    elif next_status == JobStatusEnum.COMPLETED:
                        final_summary.verdict = VerdictEnum.INCONCLUSIVE
                    else:
                        final_summary.verdict = VerdictEnum.FAIL
                        final_summary.failure_reasons.append(
                            f"求解進程異常退出 (Exit code: {record.exit_code})"
                        )
                # 先完成 summary 原子寫入，再更新記憶體中的終態。
                record.sandbox.save_summary(final_summary)
                if final_summary.execution.result_source != "solver_result":
                    try:
                        from ansys_unified_mcp.analytics.reporting.generator import ReportGenerator

                        reporter = ReportGenerator()
                        reporter.build_overview_html(record.sandbox, summary=final_summary)
                        reporter.generate_dialog_summary(final_summary, sandbox=record.sandbox)
                    except Exception as report_error:
                        logger.warning(
                            "作業 [%s] 已完成，但最終來源標記報告更新失敗: %s",
                            record.job_id,
                            report_error,
                        )

            with self._lock:
                if record.status != JobStatusEnum.ABORTED:
                    record.status = next_status
                    self._db_update_fields(
                        record.job_id,
                        status=next_status.value,
                        finished_at=datetime.now(timezone.utc).isoformat(),
                        exit_code=record.exit_code,
                    )

        except Exception as e:
            with self._lock:
                if record.status == JobStatusEnum.ABORTED:
                    return
                logger.error(f"作業 [{record.job_id}] 運行崩潰: {e}", exc_info=True)
                record.status = JobStatusEnum.FAILED
                record.error_messages.append(str(e))
            self._db_update_fields(
                record.job_id,
                status=JobStatusEnum.FAILED.value,
                finished_at=datetime.now(timezone.utc).isoformat(),
                error_messages_json=json.dumps(record.error_messages, ensure_ascii=False),
            )
            final_summary = record.sandbox.get_summary()
            if final_summary:
                final_summary.status = JobStatusEnum.FAILED
                final_summary.verdict = VerdictEnum.FAIL
                final_summary.failure_reasons.append(f"執行拋出異常: {str(e)}")
                record.sandbox.save_summary(final_summary)

        finally:
            if lease is not None and scheduler is not None:
                scheduler.release(lease, abnormal=(record.status == JobStatusEnum.FAILED))
            self.watchdog.unregister_job(record.job_id)

    def _handle_watchdog_abort(self, job_id: str, verdict: BreakerVerdict) -> None:
        """處理 Watchdog 早期發散熔斷回呼。"""
        logger.warning(f"Watchdog 觸發熔斷作業: {job_id}, 原因: {verdict.reason}")
        self.abort_simulation_job(
            job_id=job_id,
            reason=f"早期物理發散熔斷 [{verdict.rule_id}]: {verdict.reason}",
        )

    def _terminate_process_tree(self, proc: Optional[subprocess.Popen]) -> None:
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

    @staticmethod
    def _read_tail_lines(file_path: Path, lines: int = 100) -> List[str]:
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
