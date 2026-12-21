"""Workbench File-IPC 橋接資源與即時分析系統建置 MCP 工具。"""
from __future__ import annotations

import json
import os
import subprocess
import time
from typing import Any

from ansys_unified_mcp.bridges import transport as _transport
from ansys_unified_mcp.core.security_middleware import (
    SecurityGatePermissionError,
    SessionZeroExecutionError,
    security_middleware,
)
from ansys_unified_mcp.products.workbench.journal_templates import (
    build_mechanical_live_script,
    build_spaceclaim_live_script,
    parse_mechanical_live_result,
    resolve_send_command,
    resolve_tools_attr,
    resolve_workbench_command,
)
from ansys_unified_mcp.shared import as_envelope as _envelope, error_envelope, mcp
from ansys_unified_mcp.tools.connection_tools import check_ansys_installation


@mcp.resource("ansys-workbench://status")
def workbench_status_resource() -> str:
    """Current Ansys Workbench bridge status."""
    status = _transport.read_status()
    mcp_home = resolve_tools_attr("MCP_HOME", lambda: _transport.MCP_HOME)
    if not status:
        return json.dumps(
            {"connected": False, "detail": "status.json not found", "mcp_home": str(mcp_home)},
            indent=2,
            ensure_ascii=False,
        )
    return json.dumps(status, indent=2, ensure_ascii=False)


@mcp.resource("ansys-workbench://installation")
def installation_resource() -> str:
    """Configured Ansys executable paths for this MCP server."""
    result = check_ansys_installation()
    return json.dumps(result, indent=2, ensure_ascii=False)


@mcp.tool()
def start_workbench_bridge(batch: bool = True, wait_seconds: int = 20) -> dict:
    """Start Workbench with the file-IPC bridge journal loaded.

    Args:
        batch: If True, run Workbench in batch mode without GUI.
        wait_seconds: Maximum seconds to wait for bridge startup (default 20).
    """
    runwb2 = resolve_tools_attr("RUNWB2", _transport.get_runwb2)
    bridge_journal = resolve_tools_attr("BRIDGE_JOURNAL", lambda: _transport.BRIDGE_JOURNAL)
    stop_file = resolve_tools_attr("STOP_FILE", lambda: _transport.STOP_FILE)
    mcp_home = resolve_tools_attr("MCP_HOME", lambda: _transport.MCP_HOME)
    server_root = resolve_tools_attr("SERVER_ROOT", lambda: _transport.SERVER_ROOT)
    send_cmd = resolve_send_command()

    if not runwb2.exists():
        return _envelope({"ok": False, "error": f"RunWB2 not found: {runwb2}"})
    if not bridge_journal.exists():
        return _envelope({"ok": False, "error": f"Bridge journal not found: {bridge_journal}"})

    status = _transport.read_status()
    if status.get("status") == "running":
        ping_result = send_cmd("ping", timeout=5.0)
        if ping_result.get("success"):
            return _envelope({"ok": True, "already_running": True, "status": status, "ping": ping_result})

    _transport.ensure_dirs()
    try:
        if stop_file.exists():
            stop_file.unlink()
    except Exception:
        pass

    env = os.environ.copy()
    env["ANSYS_WORKBENCH_MCP_HOME"] = str(mcp_home)
    # 僅在 MCP 啟動的專用橋接實例啟用阻塞式輪詢迴圈，互動視窗維持 console 可用性。
    env["ANSYS_MCP_AUTO_LOOP"] = "1"
    try:
        bridge_cmd, bridge_env = security_middleware.guard_command(
            resolve_workbench_command(bridge_journal, batch=batch),
            env=env,
            check_session=True,
            inject_headless=False,
        )
    except (SecurityGatePermissionError, SessionZeroExecutionError) as exc:
        return security_middleware.format_security_error(exc)

    proc = subprocess.Popen(
        bridge_cmd,
        cwd=str(server_root),
        env=bridge_env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    deadline = time.time() + max(1, int(wait_seconds))
    ping_result: dict[str, Any] = {}
    while time.time() < deadline:
        status = _transport.read_status()
        if status.get("status") == "running":
            ping_result = send_cmd("ping", timeout=5.0)
            if ping_result.get("success"):
                return _envelope({"ok": True, "pid": proc.pid, "status": status, "ping": ping_result})
        time.sleep(0.5)

    return _envelope({"ok": False, "pid": proc.pid, "status": _transport.read_status(), "detail": "Bridge did not answer before timeout"})


@mcp.tool()
def stop_workbench_bridge(timeout_seconds: int = 10) -> dict:
    """Stop the running Workbench file-IPC bridge loop.

    Args:
        timeout_seconds: Maximum seconds to wait for bridge shutdown (default 10).
    """
    send_cmd = resolve_send_command()
    stop_file = resolve_tools_attr("STOP_FILE", lambda: _transport.STOP_FILE)
    result = send_cmd("stop", timeout=min(float(timeout_seconds), 5.0))
    if not result.get("success"):
        try:
            stop_file.write_text("stop", encoding="utf-8")
        except Exception:
            pass

    deadline = time.time() + max(1, int(timeout_seconds))
    while time.time() < deadline:
        status = _transport.read_status()
        if status.get("status") in {"stopped", "ready"}:
            return _envelope({"ok": True, "status": status, "command_result": result})
        time.sleep(0.25)

    return _envelope({"ok": False, "status": _transport.read_status(), "command_result": result})


@mcp.tool()
def check_workbench_connection() -> dict:
    """Check whether the Workbench bridge journal is running and responding."""
    status = _transport.read_status()
    if not status:
        return "Workbench bridge status not found. Run start_workbench_bridge() or load ansys_workbench_bridge.wbjn in Workbench."

    if status.get("status") != "running":
        return f"Workbench bridge is not running: {_transport.to_json(status)}"

    result = resolve_send_command()("ping", timeout=10.0)
    if result.get("success"):
        data = result.get("data", {})
        version = data.get("version", "?") if isinstance(data, dict) else "?"
        return f"Connected to Ansys Workbench bridge v{version}.\nStatus: {_transport.to_json(status)}"
    return f"Workbench bridge status exists but ping failed: {_transport.to_json(result)}"


@mcp.tool()
def execute_workbench_script(script: str, timeout_seconds: int = 60) -> dict:
    """Run Python or Workbench journal code inside the running bridge.

    Args:
        script: Workbench Python journal script text.
        timeout_seconds: Command timeout in seconds (default 60).
    """
    is_safe, warnings = security_middleware.guard_script(
        script,
        context="workbench.execute_workbench_script",
    )
    if not is_safe:
        return error_envelope(
            "Script blocked by security guard: " + "; ".join(warnings),
            security_block="script_guard",
        )
    result = resolve_send_command()("execute_script", timeout=float(timeout_seconds), script=script)
    return _envelope(_transport.format_bridge_result(result))


@mcp.tool()
def execute_spaceclaim_script_live(script: str, system_name: str = "", timeout_seconds: int = 120) -> dict:
    """Run a SpaceClaim Python script in the active Workbench bridge session.

    Args:
        script: SpaceClaim Python script text.
        system_name: Target Workbench system name (empty picks the first geometry system).
        timeout_seconds: Command timeout in seconds (default 120).
    """
    is_safe, warnings = security_middleware.guard_script(
        script,
        context="workbench.execute_spaceclaim_script_live",
    )
    if not is_safe:
        return error_envelope(
            "Script blocked by security guard: " + "; ".join(warnings),
            security_block="script_guard",
        )

    wb_script = build_spaceclaim_live_script(script, system_name=system_name)
    result = resolve_send_command()("execute_script", timeout=float(timeout_seconds), script=wb_script)
    return _envelope(_transport.format_bridge_result(result))


@mcp.tool()
def execute_mechanical_script_live(script: str, system_name: str = "", timeout_seconds: int = 120) -> dict:
    """Run a Mechanical ACT script in the active Workbench bridge session.

    Args:
        script: Mechanical ACT Python script text.
        system_name: Target Workbench system name (empty picks the first Mechanical system).
        timeout_seconds: Positive integer command timeout in seconds (default 120).
    """
    if not isinstance(timeout_seconds, int) or isinstance(timeout_seconds, bool) or timeout_seconds <= 0:
        return _envelope({"ok": False, "error": "timeout_seconds must be a positive integer"})

    is_safe, warnings = security_middleware.guard_script(
        script,
        context="workbench.execute_mechanical_script_live",
    )
    if not is_safe:
        return error_envelope(
            "Script blocked by security guard: " + "; ".join(warnings),
            security_block="script_guard",
        )

    wb_script = build_mechanical_live_script(
        script,
        system_name=system_name,
        timeout_seconds=timeout_seconds,
    )
    result = resolve_send_command()(
        "execute_script",
        timeout=float(timeout_seconds),
        transport="queue",
        script=wb_script,
    )
    return _envelope(parse_mechanical_live_result(result))


@mcp.tool()
def get_project_info(timeout_seconds: int = 30) -> dict:
    """Get project, system, and component information from the Workbench bridge.

    Args:
        timeout_seconds: Command timeout in seconds (default 30).
    """
    result = resolve_send_command()("get_project_info", timeout=float(timeout_seconds))
    return _envelope(_transport.format_bridge_result(result))


@mcp.tool()
def open_project(project_file: str, timeout_seconds: int = 120) -> dict:
    """Open a Workbench project in the running Workbench bridge.

    Args:
        project_file: Path to the .wbpj project file.
        timeout_seconds: Command timeout in seconds (default 120).
    """
    if not project_file or not str(project_file).strip():
        return error_envelope("project_file cannot be empty.")
    try:
        guarded_file = security_middleware.guard_path(
            os.path.abspath(project_file), access_type="read"
        )
    except SecurityGatePermissionError as exc:
        return security_middleware.format_security_error(exc)
    result = resolve_send_command()(
        "open_project", timeout=float(timeout_seconds), project_file=str(guarded_file)
    )
    return _envelope(_transport.format_bridge_result(result))


@mcp.tool()
def save_project(project_file: str = "", overwrite: bool = True, timeout_seconds: int = 120) -> dict:
    """Save the current Workbench project through the running bridge.

    Args:
        project_file: Output .wbpj file path (saves in place if empty).
        overwrite: If True, overwrite an existing project file.
        timeout_seconds: Command timeout in seconds (default 120).
    """
    target_project = project_file
    if project_file and str(project_file).strip():
        try:
            target_project = str(
                security_middleware.guard_path(
                    os.path.abspath(project_file), access_type="write"
                )
            )
        except SecurityGatePermissionError as exc:
            return security_middleware.format_security_error(exc)
    result = resolve_send_command()(
        "save_project",
        timeout=float(timeout_seconds),
        project_file=target_project,
        overwrite=overwrite,
    )
    return _envelope(_transport.format_bridge_result(result))


@mcp.tool()
def update_project(timeout_seconds: int = 600) -> dict:
    """Run Workbench Update() in the running bridge.

    Args:
        timeout_seconds: Command timeout in seconds (default 600).
    """
    result = resolve_send_command()("update_project", timeout=float(timeout_seconds))
    return _envelope(_transport.format_bridge_result(result))


@mcp.tool()
def probe_workbench_analysis_templates_live(timeout_seconds: int = 60) -> dict:
    """Check Workbench template availability for supported analysis systems.

    Args:
        timeout_seconds: Command timeout in seconds (default 60).
    """
    result = resolve_send_command()(
        "probe_analysis_templates",
        timeout=float(timeout_seconds),
        analysis_templates=_transport.WORKBENCH_ANALYSIS_TEMPLATES,
    )
    return _envelope(_transport.format_bridge_result(result))


@mcp.tool()
def create_workbench_analysis_system_live(
    analysis_type: str,
    project_dir: str,
    project_name: str = "",
    geometry_file: str = "",
    refresh_model: bool = False,
    reset_project: bool = True,
    template_name: str = "",
    solver: str = "",
    timeout_seconds: int = 180,
) -> dict:
    """Create a Workbench analysis system in the running bridge.

    Args:
        analysis_type: Supported analysis key, such as static_structural, modal, or fluent.
        project_dir: Directory to save the project.
        project_name: Project base name. Leave empty for an automatic name.
        geometry_file: Optional CAD geometry file path to attach.
        refresh_model: Set True to refresh the Mechanical model cell.
        reset_project: Set True to reset the project before you create the system.
        template_name: Optional Workbench template name override.
        solver: Optional solver name override.
        timeout_seconds: Command timeout in seconds. Default is 180.
    """
    try:
        candidates = _transport.analysis_candidates(analysis_type, template_name, solver)
    except ValueError as exc:
        return _envelope({"ok": False, "error": str(exc)})
    result = resolve_send_command()(
        "create_analysis_system",
        timeout=float(timeout_seconds),
        analysis_type=_transport.analysis_key(analysis_type),
        project_dir=project_dir,
        project_name=project_name or _transport.default_project_name(analysis_type),
        geometry_file=geometry_file,
        refresh_model=refresh_model,
        reset_project=reset_project,
        template_candidates=candidates,
    )
    return _envelope(_transport.format_bridge_result(result))


@mcp.tool()
def create_steady_state_thermal_system_live(
    project_dir: str,
    project_name: str = "steady_state_thermal",
    geometry_file: str = "",
    refresh_model: bool = False,
    timeout_seconds: int = 180,
) -> dict:
    """Create a Steady-State Thermal system in the running Workbench bridge."""
    result = resolve_send_command()(
        "create_steady_state_thermal_system",
        timeout=float(timeout_seconds),
        project_dir=project_dir,
        project_name=project_name,
        geometry_file=geometry_file,
        refresh_model=refresh_model,
    )
    return _envelope(_transport.format_bridge_result(result))


@mcp.tool()
def create_transient_thermal_system_live(
    project_dir: str,
    project_name: str = "transient_thermal",
    geometry_file: str = "",
    refresh_model: bool = False,
    timeout_seconds: int = 180,
) -> dict:
    """Create a Transient Thermal system in the running Workbench bridge."""
    return create_workbench_analysis_system_live(
        "transient_thermal",
        project_dir,
        project_name,
        geometry_file,
        refresh_model,
        True,
        timeout_seconds=timeout_seconds,
    )


@mcp.tool()
def create_static_structural_system_live(
    project_dir: str,
    project_name: str = "static_structural",
    geometry_file: str = "",
    refresh_model: bool = False,
    timeout_seconds: int = 180,
) -> dict:
    """Create a Static Structural system in the running Workbench bridge."""
    return create_workbench_analysis_system_live(
        "static_structural",
        project_dir,
        project_name,
        geometry_file,
        refresh_model,
        True,
        timeout_seconds=timeout_seconds,
    )


@mcp.tool()
def create_transient_structural_system_live(
    project_dir: str,
    project_name: str = "transient_structural",
    geometry_file: str = "",
    refresh_model: bool = False,
    timeout_seconds: int = 180,
) -> dict:
    """Create a Transient Structural dynamics system in the running Workbench bridge."""
    return create_workbench_analysis_system_live(
        "transient_structural",
        project_dir,
        project_name,
        geometry_file,
        refresh_model,
        True,
        timeout_seconds=timeout_seconds,
    )


@mcp.tool()
def create_modal_analysis_system_live(
    project_dir: str,
    project_name: str = "modal_analysis",
    geometry_file: str = "",
    refresh_model: bool = False,
    timeout_seconds: int = 180,
) -> dict:
    """Create a Modal dynamics system in the running Workbench bridge."""
    return create_workbench_analysis_system_live(
        "modal",
        project_dir,
        project_name,
        geometry_file,
        refresh_model,
        True,
        timeout_seconds=timeout_seconds,
    )


@mcp.tool()
def create_harmonic_response_system_live(
    project_dir: str,
    project_name: str = "harmonic_response",
    geometry_file: str = "",
    refresh_model: bool = False,
    timeout_seconds: int = 180,
) -> dict:
    """Create a Harmonic Response dynamics system in the running Workbench bridge."""
    return create_workbench_analysis_system_live(
        "harmonic_response",
        project_dir,
        project_name,
        geometry_file,
        refresh_model,
        True,
        timeout_seconds=timeout_seconds,
    )


@mcp.tool()
def create_response_spectrum_system_live(
    project_dir: str,
    project_name: str = "response_spectrum",
    geometry_file: str = "",
    refresh_model: bool = False,
    timeout_seconds: int = 180,
) -> dict:
    """Create a Response Spectrum dynamics system in the running Workbench bridge."""
    return create_workbench_analysis_system_live(
        "response_spectrum",
        project_dir,
        project_name,
        geometry_file,
        refresh_model,
        True,
        timeout_seconds=timeout_seconds,
    )


@mcp.tool()
def create_random_vibration_system_live(
    project_dir: str,
    project_name: str = "random_vibration",
    geometry_file: str = "",
    refresh_model: bool = False,
    timeout_seconds: int = 180,
) -> dict:
    """Create a Random Vibration dynamics system in the running Workbench bridge."""
    return create_workbench_analysis_system_live(
        "random_vibration",
        project_dir,
        project_name,
        geometry_file,
        refresh_model,
        True,
        timeout_seconds=timeout_seconds,
    )


@mcp.tool()
def create_cfx_flow_system_live(
    project_dir: str,
    project_name: str = "cfx_flow",
    geometry_file: str = "",
    refresh_model: bool = False,
    timeout_seconds: int = 180,
) -> dict:
    """Create a Fluid Flow (CFX) system in the running Workbench bridge."""
    return create_workbench_analysis_system_live(
        "cfx",
        project_dir,
        project_name,
        geometry_file,
        refresh_model,
        True,
        timeout_seconds=timeout_seconds,
    )


@mcp.tool()
def create_fluent_flow_system_live(
    project_dir: str,
    project_name: str = "fluent_flow",
    geometry_file: str = "",
    refresh_model: bool = False,
    timeout_seconds: int = 180,
) -> dict:
    """Create a Fluid Flow (Fluent) system in the running Workbench bridge."""
    return create_workbench_analysis_system_live(
        "fluent",
        project_dir,
        project_name,
        geometry_file,
        refresh_model,
        True,
        timeout_seconds=timeout_seconds,
    )


@mcp.tool()
def create_thermal_bar_demo_live(
    project_dir: str = "",
    timeout_seconds: int = 600,
) -> dict:
    """Create and solve a simple thermal bar demo through the running Workbench bridge."""
    runs_dir = resolve_tools_attr("RUNS_DIR", lambda: _transport.RUNS_DIR)
    resolved_dir = project_dir.strip() if project_dir and project_dir.strip() else str(runs_dir / "thermal_bar_demo_live")
    try:
        security_middleware.guard_path(resolved_dir, access_type="write")
    except SecurityGatePermissionError as exc:
        return security_middleware.format_security_error(exc)
    result = resolve_send_command()(
        "create_thermal_bar_demo",
        timeout=float(timeout_seconds),
        project_dir=resolved_dir,
    )
    return _envelope(_transport.format_bridge_result(result))
