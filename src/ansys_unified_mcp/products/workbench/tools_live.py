"""PyWorkbench 即時 gRPC 伺服器與工作階段管理 MCP 工具。"""
from __future__ import annotations

import os
from typing import Optional

from ansys_unified_mcp.core.security_middleware import (
    SecurityGatePermissionError,
    security_middleware,
)
from ansys_unified_mcp.products.workbench.journal_templates import resolve_controller
from ansys_unified_mcp.shared import mcp


@mcp.tool()
def workbench_launch_server(
    show_gui: bool = True,
    version: Optional[str] = None,
    port: int = -1,
    use_insecure_connection: bool = False,
    host: Optional[str] = None,
    server_workdir: Optional[str] = None,
    client_workdir: Optional[str] = None,
) -> dict:
    """Launch a new Ansys Workbench server and connect a PyWorkbench client.

    Official client/server transport (replaces the hand-rolled batch/bridge for
    orchestration). VERIFIED @2026-10-07 against a live server (v261). Note: cold
    launch can take ~3 minutes.
    """
    return resolve_controller().launch(
        show_gui=show_gui,
        version=version,
        port=port,
        use_insecure_connection=use_insecure_connection,
        host=host,
        server_workdir=server_workdir,
        client_workdir=client_workdir,
    )


@mcp.tool()
def workbench_connect_server(
    port: int,
    host: Optional[str] = None,
    client_workdir: Optional[str] = None,
    security: str = "mtls",
) -> dict:
    """Connect to an already-running Workbench server via PyWorkbench."""
    return resolve_controller().connect(port=port, host=host, client_workdir=client_workdir, security=security)


@mcp.tool()
def workbench_run_script_live(script: str, key: Optional[str] = None, log_level: str = "error") -> dict:
    """Run a Workbench journal (Python) command string via PyWorkbench.

    The script may set ``wb_script_result`` (a string) to return data. Returns
    the journal result. VERIFIED @2026-10-07 (template probe round-trip).
    """
    out = resolve_controller().run_script(script, key=key, log_level=log_level)
    status = getattr(out, "status", None)
    if status == "success":
        return {"ok": True, "output": str(out)}
    if status == "unknown":
        return {"ok": False, "status": "unknown", "error": str(out)}
    if isinstance(out, str) and out.startswith("Error:"):
        return {"ok": False, "error": out[len("Error:"):].strip()}
    return {"ok": True, "output": out}


@mcp.tool()
def workbench_start_mechanical_server(system_name: str, port: int = 0, key: Optional[str] = None) -> dict:
    """Have Workbench start a Mechanical gRPC server for a system's Model cell.

    Returns the gRPC port PyMechanical can connect to (project-schematic handoff).
    """
    return resolve_controller().start_mechanical_server(system_name=system_name, port=port, key=key)


@mcp.tool()
def workbench_upload_file(file_paths: list[str], key: Optional[str] = None) -> dict:
    """Upload local files (e.g. geometry) to the Workbench server workdir."""
    try:
        for file_path in file_paths:
            security_middleware.guard_path(os.path.abspath(file_path), access_type="read")
    except SecurityGatePermissionError as exc:
        return security_middleware.format_security_error(exc)
    return resolve_controller().upload_file(*file_paths, key=key)


@mcp.tool()
def workbench_download_archive(archive_name: str, key: Optional[str] = None) -> dict:
    """Download the current Workbench project as an archive from the server."""
    return resolve_controller().download_project_archive(archive_name, key=key)


@mcp.tool()
def workbench_disconnect_server(key: Optional[str] = None) -> dict:
    """Drop the PyWorkbench session from the registry (server left running)."""
    return resolve_controller().disconnect(key=key)


@mcp.tool()
def workbench_server_status() -> dict:
    """Report PyWorkbench session status (connected sessions and current key)."""
    return resolve_controller().status()
