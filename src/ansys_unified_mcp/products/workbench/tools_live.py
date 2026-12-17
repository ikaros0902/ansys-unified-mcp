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
    """Start a new Ansys Workbench server and connect a PyWorkbench client.

    Args:
        show_gui: If True, show the Workbench GUI window.
        version: Optional Ansys version string.
        port: Server port (-1 selects an available port automatically).
        use_insecure_connection: If True, disable mTLS transport security.
        host: Optional host address to bind.
        server_workdir: Working directory for the Workbench server.
        client_workdir: Working directory for the PyWorkbench client.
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
    """Connect to a running Workbench server via PyWorkbench.

    Args:
        port: Workbench server port.
        host: Server host address.
        client_workdir: Working directory for the PyWorkbench client.
        security: Transport security mode (default 'mtls').
    """
    return resolve_controller().connect(port=port, host=host, client_workdir=client_workdir, security=security)


@mcp.tool()
def workbench_run_script_live(script: str, key: Optional[str] = None, log_level: str = "error") -> dict:
    """Run a Workbench Python journal string via PyWorkbench.

    Args:
        script: Workbench Python journal script text (set wb_script_result to return data).
        key: Optional session key in the registry.
        log_level: PyWorkbench log verbosity level (default 'error').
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
    """Start a Mechanical gRPC server from Workbench for a model cell.

    Args:
        system_name: Target Workbench system name.
        port: Requested Mechanical gRPC port (0 auto-assigns a port).
        key: Optional Workbench session key in the registry.
    """
    return resolve_controller().start_mechanical_server(system_name=system_name, port=port, key=key)


@mcp.tool()
def workbench_upload_file(file_paths: list[str], key: Optional[str] = None) -> dict:
    """Upload local files to the Workbench server working directory.

    Args:
        file_paths: List of local file paths to upload.
        key: Optional Workbench session key in the registry.
    """
    try:
        for file_path in file_paths:
            security_middleware.guard_path(os.path.abspath(file_path), access_type="read")
    except SecurityGatePermissionError as exc:
        return security_middleware.format_security_error(exc)
    return resolve_controller().upload_file(*file_paths, key=key)


@mcp.tool()
def workbench_download_archive(archive_name: str, key: Optional[str] = None) -> dict:
    """Download the current Workbench project archive from the server.

    Args:
        archive_name: Output archive file name.
        key: Optional Workbench session key in the registry.
    """
    return resolve_controller().download_project_archive(archive_name, key=key)


@mcp.tool()
def workbench_disconnect_server(key: Optional[str] = None) -> dict:
    """Disconnect the PyWorkbench session while leaving the server running.

    Args:
        key: Optional Workbench session key in the registry.
    """
    return resolve_controller().disconnect(key=key)


@mcp.tool()
def workbench_server_status() -> dict:
    """Get PyWorkbench session status and connected keys."""
    return resolve_controller().status()
