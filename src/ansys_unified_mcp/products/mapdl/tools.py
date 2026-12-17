# -*- coding: utf-8 -*-
"""ANSYS MAPDL (Mechanical APDL) MCP 工具層：向 FastMCP 暴露經典有限元素求解工具。"""

from __future__ import annotations

from ansys_unified_mcp.products.mapdl.facade import controller
from ansys_unified_mcp.shared import mcp, as_envelope as _envelope


@mcp.tool(
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def mapdl_check_connection() -> dict:
    """Check local ANSYS MAPDL executable and solver environment status."""
    return _envelope(controller.check_connection())


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False}
)
def mapdl_solve_input(
    input_path: str,
    job_name: str = "ansys_job",
    np: int = 4,
    working_dir: str = "",
    dry_run: bool = False,
    timeout: float = 300.0,
) -> dict:
    """Run an APDL input file in batch mode using MAPDL.

    Args:
        input_path: Absolute path to the APDL input file (.inp, .dat, or .mac).
        job_name: Job name prefix for output .out, .rst, and .log files.
        np: Number of parallel CPU cores (default 4).
        working_dir: Working directory path (defaults to input_path parent directory).
        dry_run: If True, check inputs and build the command without starting MAPDL.
        timeout: Solver timeout in seconds (default 300).
    """
    return _envelope(
        controller.solve_input(
            input_path=input_path,
            job_name=job_name,
            np=np,
            working_dir=working_dir,
            dry_run=dry_run,
            timeout=timeout,
        )
    )


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False}
)
def mapdl_run_apdl(
    apdl_commands: str,
    job_name: str = "ansys_inline",
    working_dir: str = "",
    dry_run: bool = False,
    timeout: float = 120.0,
) -> dict:
    """Run inline APDL commands in batch mode using MAPDL.

    Args:
        apdl_commands: Plain-text APDL command sequence.
        job_name: Job name prefix for output files.
        working_dir: Working directory path.
        dry_run: If True, check inputs and write the temporary file without solving.
        timeout: Execution timeout in seconds.
    """
    return _envelope(
        controller.run_apdl(
            apdl_commands=apdl_commands,
            job_name=job_name,
            working_dir=working_dir,
            dry_run=dry_run,
            timeout=timeout,
        )
    )
