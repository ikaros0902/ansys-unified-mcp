"""Ansys Workbench 統一工具門面（匯聚 File-IPC 橋接、批次與 PyWorkbench 即時工具）。"""
from __future__ import annotations

from typing import Any

from ansys_unified_mcp.bridges import transport as _transport
from ansys_unified_mcp.bridges.transport import (
    WORKBENCH_ANALYSIS_TEMPLATES,
    WORKBENCH_DEFAULT_PROJECT_NAMES,
    __version__,
    analysis_candidates as _analysis_candidates,
    analysis_key as _analysis_key,
    as_path as _as_path,
    default_project_name as _default_project_name,
    ensure_dirs as _ensure_dirs,
    format_bridge_result as _format_bridge_result,
    read_json as _read_json,
    read_json_retry as _read_json_retry,
    read_status as _read_status,
    run_process as _run_process,
    send_command as _send_command,
    split_extra_args as _split_extra_args,
    to_json as _json,
    wait_for_log_marker as _wait_for_log_marker,
    workbench_command as _workbench_command,
    write_json as _write_json,
)
from ansys_unified_mcp.bridges.workbench_batch import (
    detect_workbench_environment,
    get_workbench_job_status,
    launch_mechanical_script,
    launch_workbench_journal,
    list_workbench_jobs,
    read_workbench_job_log,
)
from ansys_unified_mcp.core.security_middleware import (
    SecurityGatePermissionError,
    SessionZeroExecutionError,
    security_middleware,
)
from ansys_unified_mcp.products.workbench import controller
from ansys_unified_mcp.products.workbench.journal_templates import (
    run_guarded_process as _run_guarded_process,
)
from ansys_unified_mcp.products.workbench.tools_batch import (
    create_and_run_thermal_bar_demo,
    create_steady_state_thermal_system,
    create_workbench_analysis_system,
    mechanical_run_script_tool,
    run_cfx_solver,
    run_fluent_journal,
    run_mapdl_input,
    run_workbench_journal,
    workbench_detect_tool,
    workbench_job_log_tool,
    workbench_job_status_tool,
    workbench_list_jobs_tool,
    workbench_run_journal_tool,
)
from ansys_unified_mcp.products.workbench.tools_legacy_bridge import (
    check_workbench_connection,
    create_cfx_flow_system_live,
    create_fluent_flow_system_live,
    create_harmonic_response_system_live,
    create_modal_analysis_system_live,
    create_random_vibration_system_live,
    create_response_spectrum_system_live,
    create_static_structural_system_live,
    create_steady_state_thermal_system_live,
    create_thermal_bar_demo_live,
    create_transient_structural_system_live,
    create_transient_thermal_system_live,
    create_workbench_analysis_system_live,
    execute_mechanical_script_live,
    execute_spaceclaim_script_live,
    execute_workbench_script,
    get_project_info,
    installation_resource,
    open_project,
    probe_workbench_analysis_templates_live,
    save_project,
    start_workbench_bridge,
    stop_workbench_bridge,
    update_project,
    workbench_status_resource,
)
from ansys_unified_mcp.products.workbench.tools_live import (
    workbench_connect_server,
    workbench_disconnect_server,
    workbench_download_archive,
    workbench_launch_server,
    workbench_run_script_live,
    workbench_server_status,
    workbench_start_mechanical_server,
    workbench_upload_file,
)
from ansys_unified_mcp.shared import as_envelope as _envelope, error_envelope, mcp
from ansys_unified_mcp.tools.connection_tools import check_ansys_installation

_DEFAULT_RUN_PROCESS = _run_process

_DYNAMIC_TRANSPORT_ATTRS = frozenset(
    {
        "SERVER_ROOT",
        "MCP_HOME",
        "COMMANDS_DIR",
        "RESULTS_DIR",
        "RUNS_DIR",
        "LOGS_DIR",
        "WORKBENCH_QUEUE_DIR",
        "STATUS_FILE",
        "STOP_FILE",
        "LOG_FILE",
        "BRIDGE_JOURNAL",
        "RUNWB2",
        "MECHANICAL",
        "MAPDL",
        "FLUENT",
        "CFX_SOLVE",
        "CFX_PRE",
    }
)


def __getattr__(name: str) -> Any:
    """動態轉發執行檔與執行期路徑屬性，避免模組匯入時凍結版本設定。"""
    if name in _DYNAMIC_TRANSPORT_ATTRS:
        return getattr(_transport, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


_STATIC_ALL = [
    "WORKBENCH_ANALYSIS_TEMPLATES",
    "WORKBENCH_DEFAULT_PROJECT_NAMES",
    "SecurityGatePermissionError",
    "SessionZeroExecutionError",
    "__version__",
    "_envelope",
    "check_ansys_installation",
    "check_workbench_connection",
    "controller",
    "create_and_run_thermal_bar_demo",
    "create_cfx_flow_system_live",
    "create_fluent_flow_system_live",
    "create_harmonic_response_system_live",
    "create_modal_analysis_system_live",
    "create_random_vibration_system_live",
    "create_response_spectrum_system_live",
    "create_static_structural_system_live",
    "create_steady_state_thermal_system",
    "create_steady_state_thermal_system_live",
    "create_thermal_bar_demo_live",
    "create_transient_structural_system_live",
    "create_transient_thermal_system_live",
    "create_workbench_analysis_system",
    "create_workbench_analysis_system_live",
    "detect_workbench_environment",
    "error_envelope",
    "execute_mechanical_script_live",
    "execute_spaceclaim_script_live",
    "execute_workbench_script",
    "get_project_info",
    "get_workbench_job_status",
    "installation_resource",
    "launch_mechanical_script",
    "launch_workbench_journal",
    "list_workbench_jobs",
    "mcp",
    "mechanical_run_script_tool",
    "open_project",
    "probe_workbench_analysis_templates_live",
    "read_workbench_job_log",
    "run_cfx_solver",
    "run_fluent_journal",
    "run_mapdl_input",
    "run_workbench_journal",
    "save_project",
    "security_middleware",
    "start_workbench_bridge",
    "stop_workbench_bridge",
    "update_project",
    "workbench_connect_server",
    "workbench_detect_tool",
    "workbench_disconnect_server",
    "workbench_download_archive",
    "workbench_job_log_tool",
    "workbench_job_status_tool",
    "workbench_launch_server",
    "workbench_list_jobs_tool",
    "workbench_run_journal_tool",
    "workbench_run_script_live",
    "workbench_server_status",
    "workbench_start_mechanical_server",
    "workbench_status_resource",
    "workbench_upload_file",
]

__all__ = sorted([*_STATIC_ALL, *_DYNAMIC_TRANSPORT_ATTRS])
