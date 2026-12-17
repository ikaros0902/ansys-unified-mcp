# -*- coding: utf-8 -*-
"""Unit tests for Story 04: SQLite SentinelQueue persistence, TokenBucket wiring,
CAE Path Guard, SessionRegistry cleanup/health probes, and __main__ shutdown hooks.
"""

from __future__ import annotations

import socket
import sys
import threading
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from ansys_unified_mcp.core.jobs.manager import JobManager
from ansys_unified_mcp.core.jobs.models import JobStatusEnum
from ansys_unified_mcp.core.jobs.token_bucket_scheduler import TokenBucketLicenseScheduler
from ansys_unified_mcp.core.paths import validate_cae_path
from ansys_unified_mcp.core.sentinel.queue import SentinelQueue
from ansys_unified_mcp.core.sessions import SessionRegistry


# =============================================================================
# 1. SQLite-backed SentinelQueue Persistence & Restart Recovery
# =============================================================================


class TestSentinelQueuePersistence:
    """Verify SQLite persistence and restart recovery in SentinelQueue."""

    def test_in_memory_db_isolation(self, tmp_path: Path) -> None:
        jm = JobManager(base_jobs_dir=tmp_path / "jobs")
        queue = SentinelQueue(job_manager=jm, db_path=":memory:")
        try:
            done = threading.Event()

            def runner(sandbox, cfg):
                done.set()

            res = queue.submit_simulation_job("drop_test", {"solver": "LSDYNA"}, runner_fn=runner)
            assert res["ok"] is True
            assert done.wait(timeout=3.0)
            time.sleep(0.05)
            status = queue.get_simulation_status(res["job_id"])
            assert status["ok"] is True
            assert status["status"] in (JobStatusEnum.COMPLETED.value, JobStatusEnum.SOLVED.value)
        finally:
            queue.watchdog.stop()
            queue.close()

    def test_restart_marks_dead_pid_as_failed(self, tmp_path: Path) -> None:
        jobs_dir = tmp_path / "jobs"
        db_path = tmp_path / "queue_state.db"
        jm1 = JobManager(base_jobs_dir=jobs_dir)
        q1 = SentinelQueue(job_manager=jm1, db_path=db_path)

        # Create a job and simulate an interrupted RUNNING state with a dead PID
        sandbox = jm1.create_job("mechanical_script", tag="deadpid", init_summary=True)
        summary = sandbox.get_summary()
        assert summary is not None
        summary.status = JobStatusEnum.RUNNING
        summary.execution.pid = 999999  # non-existent PID
        sandbox.save_summary(summary)

        q1._db_upsert_job(
            job_id=sandbox.job_id,
            workflow_type="mechanical_script",
            tag="deadpid",
            status=JobStatusEnum.RUNNING.value,
            sandbox_dir=str(sandbox.root_dir),
            pid=999999,
        )
        q1.watchdog.stop()
        q1.close()

        # Simulate server restart with a brand-new SentinelQueue
        jm2 = JobManager(base_jobs_dir=jobs_dir)
        q2 = SentinelQueue(job_manager=jm2, db_path=db_path)
        try:
            status = q2.get_simulation_status(sandbox.job_id)
            assert status["ok"] is True
            assert status["status"] == JobStatusEnum.FAILED.value
            assert "server_restarted_or_process_lost" in status["physical_health"]["failure_reasons"]
        finally:
            q2.watchdog.stop()
            q2.close()

    def test_restart_recovers_live_pid_and_aborts_cleanly(self, tmp_path: Path) -> None:
        jobs_dir = tmp_path / "jobs"
        db_path = tmp_path / "queue_state.db"
        jm1 = JobManager(base_jobs_dir=jobs_dir)
        q1 = SentinelQueue(job_manager=jm1, db_path=db_path)

        res = q1.submit_simulation_job(
            "mechanical_script",
            {"solver": "MAPDL"},
            solver_cmd=[sys.executable, "-c", "import time; time.sleep(15)"],
        )
        assert res["ok"] is True
        job_id = res["job_id"]

        # Wait until subprocess PID is persisted
        deadline = time.time() + 5.0
        persisted = None
        while time.time() < deadline:
            persisted = q1._db_get_job(job_id)
            if persisted and persisted.get("pid"):
                break
            time.sleep(0.05)
        assert persisted is not None and persisted.get("pid")

        # Shut down queue instance without killing the child process (simulating server crash/restart)
        q1.watchdog.stop()
        q1.close()

        jm2 = JobManager(base_jobs_dir=jobs_dir)
        q2 = SentinelQueue(job_manager=jm2, db_path=db_path)
        try:
            status = q2.get_simulation_status(job_id)
            assert status["ok"] is True
            assert status["status"] == JobStatusEnum.RUNNING.value
            assert status["pid"] == persisted["pid"]

            abort_res = q2.abort_simulation_job(job_id, reason="test_restart_abort")
            assert abort_res["ok"] is True
            assert abort_res["status"] == JobStatusEnum.ABORTED.value

            after = q2.get_simulation_status(job_id)
            assert after["status"] == JobStatusEnum.ABORTED.value
        finally:
            q2.watchdog.stop()
            q2.close()

    def test_job_store_update_fields_rejects_disallowed_column(self) -> None:
        from ansys_unified_mcp.core.sentinel.job_store import SentinelJobStore

        store = SentinelJobStore(":memory:")
        try:
            store.upsert(
                job_id="job-wl-01",
                workflow_type="mechanical_script",
                tag="default",
                status="QUEUED",
                sandbox_dir="/tmp/job-wl-01",
            )
            with pytest.raises(ValueError, match="Invalid updatable column"):
                store.update_fields("job-wl-01", evil_col="DROP TABLE sentinel_jobs")
            with pytest.raises(ValueError, match="Invalid updatable column"):
                store.update_fields("job-wl-01", created_at="2020-01-01T00:00:00Z")
        finally:
            store.close()


# =============================================================================
# 2. TokenBucketLicenseScheduler Wiring in SentinelQueue
# =============================================================================


class TestSentinelQueueLicenseWiring:
    """Verify license-busy queuing/backoff and offline safety."""

    def test_license_busy_queues_and_succeeds_after_release(self, tmp_path: Path) -> None:
        scheduler = TokenBucketLicenseScheduler(
            human_buffer=1,
            cooldown_duration=300.0,
            mock_mode=True,
        )
        scheduler.set_mock_feature_balance("ansys_mech", total=3, in_use=1)
        # Available = 2 -> 1 agent lease allowed; 2nd must wait until 1st releases
        held_lease = scheduler.acquire("ansys_mech", job_id="holder")

        jm = JobManager(base_jobs_dir=tmp_path / "jobs")
        queue = SentinelQueue(job_manager=jm, db_path=":memory:", license_scheduler=scheduler)
        try:
            ran = threading.Event()

            def runner(sandbox, cfg):
                ran.set()

            res = queue.submit_simulation_job(
                "mechanical_script",
                {"solver": "MAPDL", "license_features": ["ansys_mech"]},
                runner_fn=runner,
                license_wait_timeout=5.0,
                license_poll_interval=0.05,
            )
            assert res["ok"] is True
            assert res["status"] == JobStatusEnum.QUEUED.value

            # Should not run while holder still holds the license
            time.sleep(0.15)
            assert not ran.is_set()

            # Release holder -> queued job acquires license and runs
            scheduler.release(held_lease, normal_exit=True)
            assert ran.wait(timeout=3.0)
            time.sleep(0.05)
            assert scheduler.get_active_agent_tasks("ansys_mech") == 0
        finally:
            queue.watchdog.stop()
            queue.close()

    def test_nonblocking_license_rejection_when_wait_disabled(self, tmp_path: Path) -> None:
        scheduler = TokenBucketLicenseScheduler(human_buffer=1, mock_mode=True)
        scheduler.set_mock_feature_balance("ansys_mech", total=2, in_use=1)

        jm = JobManager(base_jobs_dir=tmp_path / "jobs")
        queue = SentinelQueue(job_manager=jm, db_path=":memory:", license_scheduler=scheduler)
        try:
            res = queue.submit_simulation_job(
                "mechanical_script",
                {"solver": "MAPDL"},
                license_features=["ansys_mech"],
                wait_for_license=False,
            )
            assert res["ok"] is False
            assert res.get("license_unavailable") is True
        finally:
            queue.watchdog.stop()
            queue.close()

    def test_offline_safe_when_lmutil_absent(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("ANSYS_MOCK_LICENSE", raising=False)
        monkeypatch.setattr(TokenBucketLicenseScheduler, "_detect_lmutil", lambda self: None)
        monkeypatch.setattr(TokenBucketLicenseScheduler, "_detect_ansyslic_admin", lambda self: None)

        jm = JobManager(base_jobs_dir=tmp_path / "jobs")
        queue = SentinelQueue(job_manager=jm, db_path=":memory:")
        try:
            ran = threading.Event()
            res = queue.submit_simulation_job(
                "mechanical_script",
                {"solver": "MAPDL", "license_features": ["ansys_mech"]},
                runner_fn=lambda sb, cfg: ran.set(),
            )
            assert res["ok"] is True
            assert ran.wait(timeout=3.0)
        finally:
            queue.watchdog.stop()
            queue.close()

    def test_wait_for_license_false_forwarded_to_run_job_async(self, tmp_path: Path) -> None:
        jm = JobManager(base_jobs_dir=tmp_path / "jobs")
        scheduler = MagicMock()
        scheduler.acquire.side_effect = RuntimeError("stop-early")
        queue = SentinelQueue(job_manager=jm, db_path=":memory:", license_scheduler=scheduler)
        try:
            sandbox = jm.create_job("mechanical_script", tag="test", solver_name="MAPDL", init_summary=True)
            from ansys_unified_mcp.core.sentinel.queue import ActiveJobRecord

            record = ActiveJobRecord(
                job_id=sandbox.job_id,
                sandbox=sandbox,
                workflow_type="mechanical_script",
                config={"solver": "MAPDL"},
            )
            with pytest.raises(RuntimeError, match="stop-early"):
                queue._run_job_async(
                    record,
                    solver_cmd=None,
                    runner_fn=None,
                    license_features=["ansys_mech"],
                    wait_for_license=False,
                    license_wait_timeout=0.0,
                )
            scheduler.acquire.assert_called_once()
            _, kwargs = scheduler.acquire.call_args
            assert kwargs["wait"] is False
        finally:
            queue.watchdog.stop()
            queue.close()


# =============================================================================
# 3. Unified CAE Path Guard (validate_cae_path)
# =============================================================================


class TestValidateCaePath:
    """Verify ASCII, Chinese/non-ASCII, and whitespace edge cases."""

    def test_valid_ascii_path(self) -> None:
        res = validate_cae_path(r"C:\ansys_work\project_01\model.stp")
        assert res["ok"] is True
        assert res["error_code"] is None
        assert res["diagnostics"]["has_non_ascii"] is False

    def test_chinese_non_ascii_rejected_by_default(self) -> None:
        res = validate_cae_path(r"D:\專案資料\測試模型.stp")
        assert res["ok"] is False
        assert res["error_code"] == "NON_ASCII_PATH"
        assert res["diagnostics"]["has_non_ascii"] is True
        assert "專" in res["diagnostics"]["non_ascii_chars"]
        assert "suggestion" in res["diagnostics"]

    def test_chinese_non_ascii_allowed_when_enabled(self) -> None:
        res = validate_cae_path(r"D:\專案資料\測試模型.stp", allow_non_ascii=True)
        assert res["ok"] is True

    def test_spaces_allowed_vs_disallowed(self) -> None:
        p = r"C:\Program Files\ANSYS Work\part 1.stp"
        assert validate_cae_path(p, allow_spaces=True)["ok"] is True

        blocked = validate_cae_path(p, allow_spaces=False)
        assert blocked["ok"] is False
        assert blocked["error_code"] == "WHITESPACE_PATH"
        assert blocked["diagnostics"]["has_whitespace"] is True
        assert len(blocked["diagnostics"]["whitespace_positions"]) == 3

    def test_leading_trailing_and_control_whitespace_rejected(self) -> None:
        for bad in (r" C:\work\a.stp", r"C:\work\a.stp ", "C:\\work\\a\tb.stp", "C:\\work\\a\nb.stp"):
            res = validate_cae_path(bad, allow_spaces=True)
            assert res["ok"] is False
            assert res["error_code"] == "WHITESPACE_PATH"

    def test_empty_traversal_and_null_byte(self) -> None:
        assert validate_cae_path("")["error_code"] == "EMPTY_PATH"
        assert validate_cae_path("   ")["error_code"] == "EMPTY_PATH"
        assert validate_cae_path("../../Windows/System32")["error_code"] == "PATH_TRAVERSAL"
        assert validate_cae_path("C:\\work\\a\x00b.stp")["error_code"] == "INVALID_CHARS"


# =============================================================================
# 4. SessionRegistry Cleanup, Health Probe & __main__ Shutdown Hooks
# =============================================================================


class TestSessionCleanupAndHealthProbe:
    """Verify cleanup_owned() resilience, probe_health() separation, and __main__ hook."""

    def test_cleanup_owned_handles_all_products_and_partial_failures(self) -> None:
        reg = SessionRegistry()
        failing = MagicMock()
        failing.exit.side_effect = RuntimeError("gRPC channel broken")
        healthy_mapdl = MagicMock()
        healthy_custom = MagicMock()
        unowned = MagicMock()

        reg.put("mechanical", "10000", failing, owned=True)
        reg.put("mapdl", "50055", healthy_mapdl, owned=True)
        reg.put("custom_solver", "default", healthy_custom, owned=True)
        reg.put("fluent", "50052", unowned, owned=False)

        results = reg.cleanup_owned()
        assert len(results) == 3
        assert any(r.get("product") == "mechanical" and r["ok"] is False for r in results)
        assert any(r.get("product") == "mapdl" and r["ok"] is True for r in results)
        assert any(r.get("product") == "custom_solver" and r["ok"] is True for r in results)
        healthy_mapdl.exit.assert_called_once()
        healthy_custom.exit.assert_called_once()
        unowned.exit.assert_not_called()

    def test_probe_health_distinguishes_mcp_transport_vs_downstream_port(self) -> None:
        reg = SessionRegistry()

        # 1. Nothing registered -> MCP transport alive, downstream not connected
        res_empty = reg.probe_health("mechanical")
        assert res_empty["mcp_transport_alive"] is True
        assert res_empty["downstream_port_reachable"] is False
        assert res_empty["downstream_status"] == "not_connected"
        assert res_empty["ok"] is False

        # 2. Registered session pointing to an unreachable port -> MCP alive, port unreachable
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            closed_port = s.getsockname()[1]

        reg.put("mechanical", str(closed_port), MagicMock())
        res_down = reg.probe_health("mechanical", str(closed_port), timeout=0.2)
        assert res_down["mcp_transport_alive"] is True
        assert res_down["session_registered"] is True
        assert res_down["downstream_port_reachable"] is False
        assert res_down["downstream_status"] == "unreachable"
        assert res_down["ok"] is False

        # 3. Real listening TCP socket -> MCP alive AND downstream port reachable
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        open_port = srv.getsockname()[1]
        try:
            reg.put("mechanical", str(open_port), MagicMock())
            res_up = reg.probe_health("mechanical", str(open_port), timeout=0.5)
            assert res_up["mcp_transport_alive"] is True
            assert res_up["downstream_port_reachable"] is True
            assert res_up["downstream_status"] == "reachable"
            assert res_up["ok"] is True
        finally:
            srv.close()

    def test_main_shutdown_hook_is_idempotent(self) -> None:
        import ansys_unified_mcp.__main__ as main_mod

        main_mod._shutdown_done = False
        with (
            patch("ansys_unified_mcp.core.sessions.registry.cleanup_owned", return_value=[{"ok": True}]) as mock_clean,
            patch("ansys_unified_mcp.core.sentinel.daemon.shutdown_sentinel") as mock_sentinel,
        ):
            r1 = main_mod._cleanup_on_shutdown()
            r2 = main_mod._cleanup_on_shutdown()
            assert r1 == [{"ok": True}]
            assert r2 == []
            mock_clean.assert_called_once()
            mock_sentinel.assert_called_once()
        main_mod._shutdown_done = False
