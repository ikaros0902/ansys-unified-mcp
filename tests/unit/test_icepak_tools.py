# -*- coding: utf-8 -*-
"""Unit tests for Icepak tools/driver contract, Workbench tools cleanup, and ACT UTF-8 writes."""

from __future__ import annotations

import ast
import inspect
import json
import sys
from pathlib import Path

import pytest

from ansys_unified_mcp.core import script_guard
from ansys_unified_mcp.products.icepak.driver import IcepakDriver
from ansys_unified_mcp.products.icepak.tools import icepak_solve
from ansys_unified_mcp.products.workbench import tools as workbench_tools


def test_icepak_solve_contract_and_dry_run_bdd_scenario_1(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """BDD Scenario 1: ambient_temp_c & h_coeff propagate cleanly into icepak_batch.py and command."""
    monkeypatch.setattr(IcepakDriver, "validate_prerequisites", lambda self: (False, "not installed"))

    res = icepak_solve(
        job_dir=str(tmp_path),
        power_w=60.0,
        ambient_temp_c=35.0,
        h_coeff=25.0,
        dry_run=True,
        allow_synthetic=True,
    )
    assert res["ok"] is True
    assert res["dry_run"] is True

    script_path = Path(res["script_path"])
    assert script_path.is_file()
    script_text = script_path.read_text(encoding="utf-8")
    assert "Ambient: 35.0 C" in script_text
    assert "Chip Power: 60.0 W" in script_text
    assert "h: 25.0 W/m^2-K" in script_text

    assert res["command"][0] == sys.executable
    assert res["command"][1] == str(script_path)

    cfg_path = tmp_path / "inputs" / "job_config.json"
    assert cfg_path.is_file()
    saved_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    assert saved_cfg["ambient_temperature_c"] == 35.0
    assert saved_cfg["convection_coeff_w_m2k"] == 25.0
    assert saved_cfg["chip_power_w"] == 60.0
    assert saved_cfg["allow_synthetic"] is True


def test_icepak_solve_rejects_unlicensed_when_allow_synthetic_false(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """BDD Scenario 1: allow_synthetic=False without real solver returns ok=False envelope without raising."""
    monkeypatch.setattr(IcepakDriver, "validate_prerequisites", lambda self: (False, "not installed"))

    res = icepak_solve(
        job_dir=str(tmp_path),
        ambient_temp_c=35.0,
        h_coeff=25.0,
        dry_run=False,
        allow_synthetic=False,
    )
    assert isinstance(res, dict)
    assert res["ok"] is False
    assert "error" in res
    assert "allow_synthetic" in res["error"]


def test_icepak_solve_executes_synthetic_when_explicitly_allowed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """allow_synthetic=True executes generated Python script and extracts artifacts."""
    monkeypatch.setattr(IcepakDriver, "validate_prerequisites", lambda self: (False, "not installed"))

    res = icepak_solve(
        job_dir=str(tmp_path),
        power_w=50.0,
        ambient_temp_c=30.0,
        h_coeff=22.0,
        dry_run=False,
        allow_synthetic=True,
    )
    assert res["ok"] is True
    assert res["return_code"] == 0
    assert res["artifacts"]["max_temperature_c"] == 107.5
    assert "temperature_contour" in res["artifacts"]["artifacts"]
    assert "temperature_field_csv" in res["artifacts"]["artifacts"]


def test_workbench_tools_no_hardcoded_paths_no_main_and_ascii_spaceclaim(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify Workbench tools removed D:\\ansys-workbench-mcp, __main__, and emits ASCII SendCommand."""
    src_path = Path(workbench_tools.__file__)
    src_text = src_path.read_text(encoding="utf-8")
    assert r"D:\ansys-workbench-mcp" not in src_text
    assert 'if __name__ == "__main__":' not in src_text

    sig1 = inspect.signature(workbench_tools.create_thermal_bar_demo_live)
    sig2 = inspect.signature(workbench_tools.create_and_run_thermal_bar_demo)
    assert sig1.parameters["project_dir"].default == ""
    assert sig2.parameters["project_dir"].default == ""

    sent_payloads: list[dict] = []

    def fake_send_command(cmd: str, **kwargs):
        sent_payloads.append({"cmd": cmd, **kwargs})
        return {"success": True, "data": {"output": "SUCCESS"}}

    monkeypatch.setattr(workbench_tools, "_send_command", fake_send_command)
    monkeypatch.setattr(script_guard, "_MODE", "warn")

    res = workbench_tools.execute_spaceclaim_script_live("print('中文測試')", system_name="SYS中文")
    assert res["ok"] is True
    assert len(sent_payloads) == 1
    sent_script = sent_payloads[0]["script"]
    assert all(ord(ch) < 128 for ch in sent_script)
    assert "No system with a Geometry component was found" in sent_script
    assert "Command=u" in sent_script
    assert r"\u4e2d\u6587" in sent_script


def test_act_plugins_utf8_file_writes_cp950_safe(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ACT plugin scripts specify encoding='utf-8' and write CJK payloads cleanly."""
    repo_root = Path(__file__).resolve().parents[2]
    main_py = repo_root / "scripts" / "deploy" / "act_plugins" / "main.py"
    listener_py = repo_root / "scripts" / "deploy" / "act_plugins" / "wb_event_listener.py"

    for p in (main_py, listener_py):
        text = p.read_text(encoding="utf-8")
        tree = ast.parse(text)
        open_calls = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and (
                (isinstance(node.func, ast.Name) and node.func.id == "open")
                or (isinstance(node.func, ast.Attribute) and node.func.attr == "open")
            )
        ]
        assert open_calls, f"No open() calls inspected in {p.name}"
        for call in open_calls:
            enc_kws = [
                kw for kw in call.keywords
                if kw.arg == "encoding"
                and isinstance(kw.value, ast.Constant)
                and kw.value.value == "utf-8"
            ]
            assert enc_kws, f"Missing encoding='utf-8' in {p.name}:{call.lineno}"

    # Verify runtime _debug_log and _write_result handle Traditional Chinese without UnicodeEncodeError
    import builtins
    import importlib.util
    import os
    import types

    monkeypatch.setenv("ANSYS_WORKBENCH_MCP_HOME", str(tmp_path))

    fake_proc = types.SimpleNamespace(Id=4242, ProcessName="python", MainWindowTitle="中文視窗標題")
    fake_system = types.ModuleType("System")
    fake_system.Diagnostics = types.SimpleNamespace(
        Process=types.SimpleNamespace(GetCurrentProcess=lambda: fake_proc)
    )
    fake_system_io = types.ModuleType("System.IO")
    fake_system_io.FileSystemWatcher = object
    fake_system_io.NotifyFilters = object
    fake_system.IO = fake_system_io

    fake_wb_listener = types.ModuleType("wb_event_listener")
    fake_wb_listener.start_listener = lambda *a, **kw: None

    monkeypatch.setitem(sys.modules, "System", fake_system)
    monkeypatch.setitem(sys.modules, "System.Diagnostics", fake_system.Diagnostics)
    monkeypatch.setitem(sys.modules, "System.IO", fake_system_io)
    monkeypatch.setitem(sys.modules, "wb_event_listener", fake_wb_listener)
    monkeypatch.setattr(builtins, "_WORKBENCH_MCP_LISTENER_STARTED", True, raising=False)

    spec_main = importlib.util.spec_from_file_location("act_main_test_mod", str(main_py))
    assert spec_main and spec_main.loader
    mod_main = importlib.util.module_from_spec(spec_main)
    spec_main.loader.exec_module(mod_main)
    mod_main._debug_log("繁體中文測試訊息 ✅")
    log_content = (tmp_path / "act_main_debug.log").read_text(encoding="utf-8")
    assert "繁體中文測試訊息 ✅" in log_content
    reg_content = json.loads((tmp_path / "registry" / f"{os.getpid()}.json").read_text(encoding="utf-8"))
    assert reg_content["app_title"] == "中文視窗標題"

    spec_listener = importlib.util.spec_from_file_location("act_listener_test_mod", str(listener_py))
    assert spec_listener and spec_listener.loader
    mod_listener = importlib.util.module_from_spec(spec_listener)
    spec_listener.loader.exec_module(mod_listener)
    mod_listener._write_result("cmd_utf8", {"ok": True, "msg": "繁體中文結果 ✅"})
    written = json.loads((tmp_path / "results" / "result_cmd_utf8.json").read_text(encoding="utf-8"))
    assert written["msg"] == "繁體中文結果 ✅"
    mod_listener._write_status("ready", "繁體中文狀態 ✅")
    status_written = json.loads((tmp_path / "status.json").read_text(encoding="utf-8"))
    assert status_written["message"] == "繁體中文狀態 ✅"
