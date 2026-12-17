from __future__ import annotations
import logging
from typing import Any

from ansys_unified_mcp.bridges import workbench_socket
from ansys_unified_mcp.bridges import workbench_filequeue

logger = logging.getLogger(__name__)

def send_command(action: str, timeout: float = 30.0, transport: str = "auto", **kwargs: Any) -> dict[str, Any]:
    """
    Route commands to Mechanical/Workbench via the specified transport layer.
    
    Args:
        action: The command action string.
        timeout: Timeout in seconds.
        transport: 'auto' (try socket, fallback queue), 'socket', or 'queue'.
        **kwargs: Additional payload arguments.
        
    Returns:
        dict: Standardized response envelope (with 'ok' flag).
    """
    req = {"action": action}
    req.update(kwargs)
    
    if transport in ("auto", "socket"):
        # Try socket first
        try:
            resp = workbench_socket.send_request(req, timeout=timeout)
            
            # If socket succeeds, or user forced socket, format and return
            if resp and resp.get("status") != "error":
                if "status" in resp:
                    resp["ok"] = (resp["status"] == "success")
                return resp
            
            # If forced socket but failed, return the error
            if transport == "socket":
                if "status" in resp:
                    resp["ok"] = False
                return resp
                
            # If 'auto' and socket failed (e.g. refused connection), log and fallback
            logger.debug(f"Socket transport failed, falling back to file queue. Reason: {resp.get('message')}")
            
        except Exception as e:
            if transport == "socket":
                return {"ok": False, "error": str(e)}
            logger.debug(f"Socket exception, falling back to file queue. Error: {str(e)}")
            
    # Fallback or explicit 'queue' transport
    return workbench_filequeue._send_command(action, timeout=timeout, **kwargs)


# Public Workbench bridge / process / path helpers (avoiding private _ imports in products/)
__version__ = workbench_filequeue.__version__
BRIDGE_JOURNAL = workbench_filequeue.BRIDGE_JOURNAL
COMMANDS_DIR = workbench_filequeue.COMMANDS_DIR
LOG_FILE = workbench_filequeue.LOG_FILE
MCP_HOME = workbench_filequeue.MCP_HOME
RESULTS_DIR = workbench_filequeue.RESULTS_DIR
RUNS_DIR = workbench_filequeue.RUNS_DIR
SERVER_ROOT = workbench_filequeue.SERVER_ROOT
STATUS_FILE = workbench_filequeue.STATUS_FILE
STOP_FILE = workbench_filequeue.STOP_FILE
WORKBENCH_ANALYSIS_TEMPLATES = workbench_filequeue.WORKBENCH_ANALYSIS_TEMPLATES
WORKBENCH_DEFAULT_PROJECT_NAMES = workbench_filequeue.WORKBENCH_DEFAULT_PROJECT_NAMES

analysis_candidates = workbench_filequeue.analysis_candidates
analysis_key = workbench_filequeue.analysis_key
as_path = workbench_filequeue.as_path
default_project_name = workbench_filequeue.default_project_name
ensure_dirs = workbench_filequeue.ensure_dirs
format_bridge_result = workbench_filequeue.format_bridge_result
get_cfx_pre = workbench_filequeue.get_cfx_pre
get_cfx_solve = workbench_filequeue.get_cfx_solve
get_fluent = workbench_filequeue.get_fluent
get_logs_dir = workbench_filequeue.get_logs_dir
get_mapdl = workbench_filequeue.get_mapdl
get_mechanical = workbench_filequeue.get_mechanical
get_runwb2 = workbench_filequeue.get_runwb2
get_workbench_queue_dir = workbench_filequeue.get_workbench_queue_dir
read_json = workbench_filequeue.read_json
read_json_retry = workbench_filequeue.read_json_retry
read_status = workbench_filequeue.read_status
run_process = workbench_filequeue.run_process
split_extra_args = workbench_filequeue.split_extra_args
to_json = workbench_filequeue.to_json
wait_for_log_marker = workbench_filequeue.wait_for_log_marker
workbench_command = workbench_filequeue.workbench_command
write_json = workbench_filequeue.write_json

_DYNAMIC_FILEQUEUE_ATTRS = frozenset(
    {
        "RUNWB2",
        "MECHANICAL",
        "MAPDL",
        "FLUENT",
        "CFX_SOLVE",
        "CFX_PRE",
        "LOGS_DIR",
        "WORKBENCH_QUEUE_DIR",
    }
)


def __getattr__(name: str) -> Any:
    """動態轉發執行檔與執行期目錄屬性至 workbench_filequeue，維持版本切換即時生效。"""
    if name in _DYNAMIC_FILEQUEUE_ATTRS:
        return getattr(workbench_filequeue, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
