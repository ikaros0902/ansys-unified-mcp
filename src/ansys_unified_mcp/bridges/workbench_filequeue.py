#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MCP bridge for Ansys Workbench automation.

The server supports two modes:

1. File-IPC bridge mode, similar to Abaqus MCP:
   mcp_server.py writes command JSON files and ansys_workbench_bridge.wbjn
   runs inside Workbench to execute them.
2. Direct batch mode:
   mcp_server.py invokes RunWB2/MAPDL directly for one-shot jobs.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any, Optional

from ansys_unified_mcp import __version__
from ansys_unified_mcp.shared import mcp, as_envelope as _envelope

SERVER_ROOT = Path(__file__).resolve().parent
DEFAULT_MCP_HOME = Path.home() / ".ansys-workbench-mcp"
MCP_HOME = Path(os.environ.get("ANSYS_WORKBENCH_MCP_HOME", DEFAULT_MCP_HOME)).expanduser().resolve()

COMMANDS_DIR = MCP_HOME / "commands"
RESULTS_DIR = MCP_HOME / "results"
SCRIPTS_DIR = MCP_HOME / "scripts"
RUNS_DIR = MCP_HOME / "runs"
STATUS_FILE = MCP_HOME / "status.json"
STOP_FILE = MCP_HOME / "stop.flag"
LOG_FILE = MCP_HOME / "mcp.log"
BRIDGE_JOURNAL = SERVER_ROOT.parent / "products" / "workbench" / "scripts" / "ansys_workbench_bridge.wbjn"

_INITIAL_LAZY_VALUES: dict[str, Any] = {}
_EXE_ENV_AND_CONFIG: dict[str, tuple[str, str]] = {
    "RUNWB2": ("ANSYS_RUNWB2", "workbench_exe"),
    "MECHANICAL": ("ANSYS_MECHANICAL", "mechanical_exe"),
    "MAPDL": ("ANSYS_MAPDL", "mapdl_exe"),
    "FLUENT": ("ANSYS_FLUENT", "fluent_exe"),
    "CFX_SOLVE": ("ANSYS_CFX_SOLVE", "cfx_solve_exe"),
    "CFX_PRE": ("ANSYS_CFX_PRE", "cfx_pre_exe"),
}


def _resolve_exe_path(env_key: str, config_attr: str) -> Path:
    """Resolve an executable path dynamically from os.environ or active config."""
    from ansys_unified_mcp.config import config

    default_path = str(getattr(config, config_attr))
    return Path(os.environ.get(env_key, default_path))


def _resolve_dynamic_exe(attr_name: str) -> Path:
    override = globals().get(attr_name)
    if isinstance(override, Path) and override != _INITIAL_LAZY_VALUES.get(attr_name):
        return override
    env_key, config_attr = _EXE_ENV_AND_CONFIG[attr_name]
    return _resolve_exe_path(env_key, config_attr)


def get_runwb2() -> Path:
    return _resolve_dynamic_exe("RUNWB2")


def get_mechanical() -> Path:
    return _resolve_dynamic_exe("MECHANICAL")


def get_mapdl() -> Path:
    return _resolve_dynamic_exe("MAPDL")


def get_fluent() -> Path:
    return _resolve_dynamic_exe("FLUENT")


def get_cfx_solve() -> Path:
    return _resolve_dynamic_exe("CFX_SOLVE")


def get_cfx_pre() -> Path:
    return _resolve_dynamic_exe("CFX_PRE")


def get_logs_dir() -> Path:
    override = globals().get("LOGS_DIR")
    if isinstance(override, Path) and override != _INITIAL_LAZY_VALUES.get("LOGS_DIR"):
        return override
    env_logs = os.environ.get("LOGS_DIR")
    if env_logs:
        return Path(env_logs)
    if os.environ.get("ANSYS_WORKBENCH_MCP_HOME"):
        return MCP_HOME / ".runtime" / "logs"
    from ansys_unified_mcp.core.paths import resolve_runtime_dir

    return resolve_runtime_dir() / "logs"


def get_workbench_queue_dir() -> Path:
    override = globals().get("WORKBENCH_QUEUE_DIR")
    if isinstance(override, Path) and override != _INITIAL_LAZY_VALUES.get("WORKBENCH_QUEUE_DIR"):
        return override
    env_queue = os.environ.get("WORKBENCH_QUEUE_DIR")
    if env_queue:
        return Path(env_queue)
    if os.environ.get("ANSYS_WORKBENCH_MCP_HOME"):
        return MCP_HOME / ".runtime" / "queue"
    from ansys_unified_mcp.core.paths import resolve_runtime_dir

    return resolve_runtime_dir() / "queue"


def __getattr__(name: str) -> Any:
    if name in _EXE_ENV_AND_CONFIG:
        val = _resolve_dynamic_exe(name)
        _INITIAL_LAZY_VALUES.setdefault(name, val)
        return val
    if name.startswith("DEFAULT_") and name[len("DEFAULT_"):] in _EXE_ENV_AND_CONFIG:
        from ansys_unified_mcp.config import config

        _, config_attr = _EXE_ENV_AND_CONFIG[name[len("DEFAULT_"):]]
        return str(getattr(config, config_attr))
    if name == "LOGS_DIR":
        val = get_logs_dir()
        _INITIAL_LAZY_VALUES.setdefault("LOGS_DIR", val)
        return val
    if name == "WORKBENCH_QUEUE_DIR":
        val = get_workbench_queue_dir()
        _INITIAL_LAZY_VALUES.setdefault("WORKBENCH_QUEUE_DIR", val)
        return val
    if name == "_DEFAULT_RUNTIME":
        from ansys_unified_mcp.core.paths import resolve_runtime_dir

        return resolve_runtime_dir()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

DEFAULT_TIMEOUT = 30.0

WORKBENCH_ANALYSIS_TEMPLATES: dict[str, list[dict[str, str]]] = {
    "steady_state_thermal": [{"template_name": "Steady-State Thermal", "solver": "ANSYS"}],
    "transient_thermal": [{"template_name": "Transient Thermal", "solver": "ANSYS"}],
    "static_structural": [{"template_name": "Static Structural", "solver": "ANSYS"}],
    "transient_structural": [{"template_name": "Transient Structural", "solver": "ANSYS"}],
    "modal": [{"template_name": "Modal", "solver": "ANSYS"}],
    "harmonic_response": [{"template_name": "Harmonic Response", "solver": "ANSYS"}],
    "response_spectrum": [{"template_name": "Response Spectrum", "solver": "ANSYS"}],
    "random_vibration": [{"template_name": "Random Vibration", "solver": "ANSYS"}],
    "cfx": [{"template_name": "Fluid Flow (CFX)", "solver": ""}, {"template_name": "CFX", "solver": ""}],
    "fluent": [{"template_name": "Fluid Flow (Fluent)", "solver": ""}, {"template_name": "Fluent", "solver": ""}],
}

WORKBENCH_DEFAULT_PROJECT_NAMES: dict[str, str] = {
    "steady_state_thermal": "steady_state_thermal",
    "transient_thermal": "transient_thermal",
    "static_structural": "static_structural",
    "transient_structural": "transient_structural",
    "modal": "modal_analysis",
    "harmonic_response": "harmonic_response",
    "response_spectrum": "response_spectrum",
    "random_vibration": "random_vibration",
    "cfx": "cfx_flow",
    "fluent": "fluent_flow",
}


def _split_extra_args(extra_args: str) -> list[str]:
    if not extra_args.strip():
        return []
    return shlex.split(extra_args, posix=False)


def _analysis_key(value: str) -> str:
    return value.strip().lower().replace("-", "_").replace(" ", "_")


def _analysis_candidates(analysis_type: str, template_name: str = "", solver: str = "") -> list[dict[str, str]]:
    if template_name:
        return [{"template_name": template_name, "solver": solver}]
    key = _analysis_key(analysis_type)
    candidates = WORKBENCH_ANALYSIS_TEMPLATES.get(key)
    if not candidates:
        supported = ", ".join(sorted(WORKBENCH_ANALYSIS_TEMPLATES))
        raise ValueError(f"Unsupported analysis_type {analysis_type!r}. Supported values: {supported}")
    return candidates


def _default_project_name(analysis_type: str, fallback: str = "workbench_analysis") -> str:
    return WORKBENCH_DEFAULT_PROJECT_NAMES.get(_analysis_key(analysis_type), fallback)


def _read_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def _read_json_retry(path: Path, retries: int = 5, delay: float = 0.05) -> dict[str, Any]:
    """Read JSON file with retry, to prevent reading half-written IPC files."""
    for _ in range(retries):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            time.sleep(delay)
    return {}


def _get_active_project_path() -> Optional[Path]:
    return None


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def _ensure_dirs() -> None:
    for d in (COMMANDS_DIR, RESULTS_DIR, get_logs_dir(), get_workbench_queue_dir()):
        d.mkdir(parents=True, exist_ok=True)


def _as_path(p: str | Path) -> Path:
    return Path(p).resolve() if not isinstance(p, Path) else p


def _json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False)


def _run_process(
    args: list[str],
    cwd: Path,
    timeout_seconds: int,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    started = time.time()
    proc = subprocess.run(
        args,
        cwd=str(cwd),
        env=env,
        text=True,
        capture_output=True,
        timeout=timeout_seconds,
        check=False,
    )
    return {
        "returncode": proc.returncode,
        "elapsed_seconds": round(time.time() - started, 3),
        "stdout": proc.stdout[-12000:],
        "stderr": proc.stderr[-12000:],
    }


def _workbench_command(journal_path: Path, batch: bool) -> list[str]:
    args = [str(get_runwb2())]
    if batch:
        args.append("-B")
    else:
        # "-B" 缺席不會自動變成「顯示 GUI」；RunWB2 在完全沒指定模式時預設
        # 不建立主視窗。必須明確加 "-I"（互動模式）才會真的跳出視窗，
        # 對應官方 PyWorkbench launcher 的 show_gui=True 行為。
        args.append("-I")
    args.extend(["-R", str(journal_path)])
    return args


def _read_status() -> dict[str, Any]:
    return _read_json(STATUS_FILE)


def _send_command(cmd_type: str, timeout: float = DEFAULT_TIMEOUT, **kwargs: Any) -> dict[str, Any]:
    _ensure_dirs()
    cmd_id = uuid.uuid4().hex[:8]
    command = {"id": cmd_id, "type": cmd_type, "timestamp": time.time(), **kwargs}
    cmd_path = COMMANDS_DIR / f"cmd_{cmd_id}.json"
    result_path = RESULTS_DIR / f"{cmd_id}.json"

    _write_json(cmd_path, command)
    deadline = time.time() + float(timeout)
    while time.time() < deadline:
        if result_path.exists():
            result = _read_json_retry(result_path)
            if not result:
                continue
            try:
                result_path.unlink()
            except Exception:
                pass
            return result
        time.sleep(0.05)

    try:
        cmd_path.unlink()
    except Exception:
        pass
    return {"success": False, "error": f"Timeout: no response from Workbench bridge in {timeout}s"}


def _format_bridge_result(result: dict[str, Any]) -> str:
    """將 bridge 回傳的 dict 格式化為字串（本函式回傳 str 供後續再包 _envelope）"""
    if result.get("success"):
        data = result.get("data")
        output = result.get("output", "")
        if data is not None:
            import json
            return json.dumps(data if isinstance(data, dict) else {"data": data, "output": output}, indent=2, ensure_ascii=False)
        return output if output else "(Command executed successfully, no output)"
    error = result.get("error", "Unknown error")
    tb = result.get("traceback", "")
    if error == "Unknown error" and not tb:
        import json
        return f"Error: {error}\nRaw result: {json.dumps(result, indent=2, ensure_ascii=False)}"
    return f"Error: {error}\n{tb}".strip()


def _wait_for_log_marker(log_path: Path, marker: str, timeout_seconds: int) -> bool:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        if log_path.exists():
            try:
                if marker in log_path.read_text(encoding="utf-8", errors="replace"):
                    return True
            except OSError:
                pass
        time.sleep(0.5)
    return False


# Public aliases for transport/facade consumers (keep _-prefixed originals for compatibility)
split_extra_args = _split_extra_args
analysis_key = _analysis_key
analysis_candidates = _analysis_candidates
default_project_name = _default_project_name
read_json = _read_json
read_json_retry = _read_json_retry
get_active_project_path = _get_active_project_path
write_json = _write_json
ensure_dirs = _ensure_dirs
as_path = _as_path
to_json = _json
run_process = _run_process
workbench_command = _workbench_command
read_status = _read_status
format_bridge_result = _format_bridge_result
wait_for_log_marker = _wait_for_log_marker


