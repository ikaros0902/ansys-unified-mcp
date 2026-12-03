"""ANSYS Mechanical session and connection operations.

Guards Mechanical lifecycle: instance listing, connection, launch, disconnection,
connection status probing, and raw ACT script execution.
"""

from __future__ import annotations
from typing import Optional

from ansys_unified_mcp.products.mechanical.facade import controller

def _check_conn():
    """Return error payload if not connected."""
    from ansys_unified_mcp.products.mechanical import api
    return api._check_connection()

def list_instances() -> dict:
    """List all running and registered ANSYS instances (Mechanical, Workbench, etc.) and their ports."""
    from ansys_unified_mcp.bridges.connection_manager import connection_manager
    try:
        instances = connection_manager.get_registered_instances()
        return {"ok": True, "instances": instances}
    except Exception as e:
        return {"ok": False, "error": f"Failed to list instances: {e}"}

def connect_to_mechanical(port: Optional[int] = None, pid: Optional[int] = None) -> dict:
    """Connect to ANSYS Mechanical via gRPC.
    Args:
        port: gRPC connection port. If omitted, connects to the first running instance.
        pid: gRPC connection PID. Connects to the Mechanical instance with this PID.
    """
    return controller.connect(port=port, pid=pid)

def launch_mechanical(batch: bool = True) -> dict:
    """Launch a new headless Mechanical instance via PyMechanical.
    Args:
        batch: Launch in batch (headless) mode. Set False for a visible session.
    """
    return controller.launch(batch=batch)

def disconnect_from_mechanical() -> dict:
    """Disconnect the current Mechanical session."""
    err = _check_conn()
    if err:
        return err
    return controller.disconnect()

def check_mechanical_connection() -> dict:
    """Check the selected Mechanical session with one bounded RPC."""
    from ansys_unified_mcp.core.sessions import registry
    from ansys_unified_mcp.products.mechanical.facade import PRODUCT

    with registry._lock:
        current = registry.current_key(PRODUCT)
        sessions = registry.keys(PRODUCT)
        record, reason = registry.acquire_live(PRODUCT, current)
    if record is None:
        return {"ok": False, "connected": None if reason == "busy" else False, "current": current,
                "sessions": sessions, "error": f"Mechanical session {reason}."}
    info = controller.run_script(
        'print("\\n".join("[" + str(i) + "] " + str(a.Name) + " (" + str(a.AnalysisType) + ")" '
        'for i, a in enumerate(ExtAPI.DataModel.Project.Model.Analyses)))',
        _record=record,
    )
    status = getattr(info, "status", "unknown")
    if status != "success":
        return {"ok": False, "connected": None, "current": current,
                "sessions": sessions, "status": status, "error": str(info)}
    return {"ok": True, "connected": True, "current": current,
            "sessions": sessions, "status": status, "info": str(info)}

def run_mechanical_script(script: str, timeout_seconds: Optional[float] = None) -> dict:
    """Run custom Python script inside Mechanical ACT API."""
    result = (controller.run_script(script) if timeout_seconds is None
              else controller.run_script(script, timeout=timeout_seconds))
    status = getattr(result, "status", "unknown")
    if status != "success":
        return {"ok": False, "status": status, "error": str(result), "output": str(result)}
    return {"ok": True, "status": status, "output": str(result)}
