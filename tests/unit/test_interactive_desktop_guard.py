# -*- coding: utf-8 -*-
"""Unit tests for InteractiveDesktopGuard and ExecutionSecurityMiddleware wiring (Story 02)."""

from __future__ import annotations

import pytest

from ansys_unified_mcp.core import script_guard
from ansys_unified_mcp.core.jobs.interactive_desktop_guard import (
    InteractiveDesktopGuard,
    SessionZeroExecutionError,
)
from ansys_unified_mcp.core.permission_gate import SecurityGatePermissionError
from ansys_unified_mcp.core.security_middleware import security_middleware
from ansys_unified_mcp.products.geometry.facade import controller as geometry_controller
from ansys_unified_mcp.products.mechanical.facade import MechanicalController
from ansys_unified_mcp.products.workbench.facade import WorkbenchController
from ansys_unified_mcp.products.workbench import tools as workbench_tools


def test_no_disable_nodelock_check_in_desktop_guard() -> None:
    """Verify ANS_DISABLE_NODELOCK_CHECK is removed from InteractiveDesktopGuard defaults."""
    assert "ANS_DISABLE_NODELOCK_CHECK" not in InteractiveDesktopGuard.MANDATORY_ENV_VARS

    guard = InteractiveDesktopGuard()
    env = guard.inject_environment({"PATH": "C:\\Windows"})
    assert "ANS_DISABLE_NODELOCK_CHECK" not in env
    assert env["ANSYSEM_DONT_SHOW_MESSAGEBOX"] == "1"
    assert env["ANSYS_BATCH"] == "1"
    assert env["ANS_NODIAG"] == "1"

    args, silent_env = InteractiveDesktopGuard.inject_silent_flags("ansysedt.exe", ["-run"])
    assert "-ng" in args
    assert "ANS_DISABLE_NODELOCK_CHECK" not in silent_env


def test_security_middleware_blocks_session_zero_gui_and_allows_headless(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """BDD Scenario 3: Session 0 blocks GUI binaries without headless permissions and injects env when allowed."""
    monkeypatch.setenv("ANSYS_MOCK_SESSION_ID", "0")

    with pytest.raises(SessionZeroExecutionError) as exc_info:
        security_middleware.guard_command(["ansysedt.exe", "model.aedt"], inject_headless=False)
    err_env = security_middleware.format_security_error(exc_info.value)
    assert err_env["ok"] is False
    assert err_env["security_block"] == "session_zero"
    assert err_env["suggested_actions"]

    # Workbench GUI facade launch blocked in Session 0
    wb_res = WorkbenchController().launch(show_gui=True)
    assert wb_res["ok"] is False
    assert wb_res["security_block"] == "session_zero"

    # Mechanical GUI facade launch blocked in Session 0
    mech_res = MechanicalController().launch(batch=False)
    assert mech_res["ok"] is False
    assert mech_res["security_block"] == "session_zero"

    # Non-GUI / headless execution succeeds in Session 0 and injects MANDATORY_ENV_VARS
    cmd, env = security_middleware.guard_command(["python.exe", "solver.py"], inject_headless=False)
    assert cmd == ["python.exe", "solver.py"]
    assert env["ANSYS_BATCH"] == "1"
    assert env["ANS_NODIAG"] == "1"
    assert env["ANSYSEM_DONT_SHOW_MESSAGEBOX"] == "1"
    assert "ANS_DISABLE_NODELOCK_CHECK" not in env


def test_security_middleware_workbench_bridge_blocks_gui_session_zero(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    """start_workbench_bridge(batch=False) is blocked cleanly in Session 0."""
    fake_wb = tmp_path / "RunWB2.exe"
    fake_wb.write_text("", encoding="utf-8")
    fake_journal = tmp_path / "bridge.wbjn"
    fake_journal.write_text("", encoding="utf-8")

    monkeypatch.setattr(workbench_tools, "RUNWB2", fake_wb)
    monkeypatch.setattr(workbench_tools, "BRIDGE_JOURNAL", fake_journal)
    monkeypatch.setattr(workbench_tools, "_read_status", lambda: {})
    monkeypatch.setenv("ANSYS_MOCK_SESSION_ID", "0")

    res = workbench_tools.start_workbench_bridge(batch=False, wait_seconds=1)
    assert res["ok"] is False
    assert res["security_block"] == "session_zero"


def test_security_middleware_lmutil_lmstat_vs_lmdown() -> None:
    """PermissionGate allows read-only lmutil lmstat through SecurityMiddleware while blocking lmdown."""
    cmd, env = security_middleware.guard_command(
        ["lmutil.exe", "lmstat", "-f", "ane3fl", "-c", "1055@lic"],
        inject_headless=False,
    )
    assert cmd[1] == "lmstat"
    assert env["ANSYS_BATCH"] == "1"

    with pytest.raises(SecurityGatePermissionError):
        security_middleware.guard_command(["lmutil.exe", "lmdown", "-q"])


def test_facades_block_strict_non_ascii_scripts(monkeypatch: pytest.MonkeyPatch) -> None:
    """Mechanical and Geometry run_script reject non-ASCII scripts under strict mode."""
    monkeypatch.setattr(script_guard, "_MODE", "strict")

    mech_out = MechanicalController().run_script("print('中文')", key="missing")
    assert mech_out.status == "error"
    assert "Script blocked by security guard" in str(mech_out)

    sc_out = geometry_controller.run_spaceclaim_headless(script_content="# 中文註解\n", dry_run=True)
    assert sc_out["ok"] is False
    assert "Script blocked by security guard" in sc_out["error"]


def test_workbench_batch_guards_paths_scripts_and_session_zero(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    """Verify workbench_batch enforces guard_path, guard_script, and Session 0 checks."""
    from ansys_unified_mcp.bridges import workbench_batch

    monkeypatch.setattr(workbench_batch, "WORKBENCH_JOBS_DIR", tmp_path / "jobs")
    monkeypatch.setattr(script_guard, "_MODE", "strict")

    # 1. .env 路徑應直接遭 guard_path 攔截
    env_wb = workbench_batch.launch_workbench_journal(str(tmp_path / ".env"))
    assert env_wb["ok"] is False
    assert env_wb["status"] == "error"
    assert env_wb["security_block"] == "restricted"

    env_mech = workbench_batch.launch_mechanical_script(str(tmp_path / ".env.local"))
    assert env_mech["ok"] is False
    assert env_mech["status"] == "error"
    assert env_mech["security_block"] == "restricted"

    # 2. 惡意腳本內容（含 bare exec）應遭 guard_script 攔截
    bad_journal = tmp_path / "bad.wbjn"
    bad_journal.write_text('exec("im" + "port os")', encoding="utf-8")
    bad_wb = workbench_batch.launch_workbench_journal(str(bad_journal))
    assert bad_wb["ok"] is False
    assert bad_wb["status"] == "error"
    assert "Script blocked by security guard" in bad_wb["error"]

    bad_mech_script = tmp_path / "bad_mech.py"
    bad_mech_script.write_text('exec("im" + "port os")', encoding="utf-8")
    bad_mech = workbench_batch.launch_mechanical_script(str(bad_mech_script))
    assert bad_mech["ok"] is False
    assert bad_mech["status"] == "error"
    assert "Script blocked by security guard" in bad_mech["error"]

    # 3. Session 0 下非無頭啟動（RunWB2 batch=False、ansys-mechanical graphical=True）必須阻斷
    fake_wb = tmp_path / "RunWB2.exe"
    fake_wb.write_text("", encoding="utf-8")
    fake_cli = tmp_path / "ansys-mechanical.exe"
    fake_cli.write_text("", encoding="utf-8")
    ok_journal = tmp_path / "ok.wbjn"
    ok_journal.write_text("x = 1\n", encoding="utf-8")
    ok_mech = tmp_path / "ok_mech.py"
    ok_mech.write_text("x = 1\n", encoding="utf-8")

    monkeypatch.setattr(workbench_batch, "find_workbench_exe", lambda: fake_wb)
    monkeypatch.setattr(workbench_batch, "find_mechanical_cli", lambda: fake_cli)
    monkeypatch.setenv("ANSYS_MOCK_SESSION_ID", "0")

    wb_gui = workbench_batch.launch_workbench_journal(str(ok_journal), batch=False)
    assert wb_gui["ok"] is False
    assert wb_gui["status"] == "error"
    assert wb_gui["security_block"] == "session_zero"

    mech_gui = workbench_batch.launch_mechanical_script(str(ok_mech), graphical=True)
    assert mech_gui["ok"] is False
    assert mech_gui["status"] == "error"
    assert mech_gui["security_block"] == "session_zero"

    # 4. 無頭模式在 Session 0 可通過並注入強制環境變數
    popen_calls = []

    class _DummyProc:
        pid = 43210

    def fake_popen(cmd, **kwargs):
        popen_calls.append((cmd, kwargs))
        return _DummyProc()

    monkeypatch.setattr(workbench_batch.subprocess, "Popen", fake_popen)
    wb_headless = workbench_batch.launch_workbench_journal(str(ok_journal), batch=True)
    assert wb_headless["status"] == "running"
    assert popen_calls[-1][1]["env"]["ANSYS_BATCH"] == "1"

    mech_headless = workbench_batch.launch_mechanical_script(str(ok_mech), graphical=False)
    assert mech_headless["status"] == "running"
    assert popen_calls[-1][1]["env"]["ANSYS_BATCH"] == "1"


def test_optislang_and_workbench_tools_guard_paths_and_scripts(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    """Verify optislang connect/run_script and workbench open_project/save_project block unsafe inputs."""
    from ansys_unified_mcp.products.optislang.facade import OptislangController

    monkeypatch.setattr(script_guard, "_MODE", "strict")
    osl = OptislangController()

    conn_env = osl.connect(project_path=str(tmp_path / ".env"))
    assert conn_env["ok"] is False
    assert conn_env["security_block"] == "restricted"

    script_blk = osl.run_script('exec("im" + "port os")')
    assert script_blk["ok"] is False
    assert "Script blocked by security guard" in script_blk["error"]

    open_env = workbench_tools.open_project(str(tmp_path / ".env"))
    assert open_env["ok"] is False
    assert open_env["security_block"] == "restricted"

    save_env = workbench_tools.save_project(str(tmp_path / ".env.local"))
    assert save_env["ok"] is False
    assert save_env["security_block"] == "restricted"
