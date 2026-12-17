# -*- coding: utf-8 -*-
"""LS-DYNA MCP 工具層：向 FastMCP 暴露 PyDYNA 離線 keyword deck 生成工具。

純離線設計：僅在記憶體中組裝 .k deck 文字或寫出檔案，不連線 LS-DYNA solver
或任何實機，亦不涉及求解執行與結果讀取（結果讀取見 ansys-ls-prepost 相關
技能與 drivers 中 d3plot/glstat 解析邏輯）。
"""

from __future__ import annotations

from ansys_unified_mcp.shared import mcp, as_envelope as _envelope
from ansys_unified_mcp.products.dyna import controller


@mcp.tool(
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def dyna_create_keyword_deck(endtim: float, hourglass_control: bool = False) -> dict:
    """Create a basic LS-DYNA keyword deck string offline.

    Args:
        endtim: Termination time for *CONTROL_TERMINATION.
        hourglass_control: If True, append *CONTROL_ENERGY for hourglass and sliding energy tracking.
    """
    result = controller.create_keyword_deck(endtim=endtim, hourglass_control=hourglass_control)
    return _envelope(result)


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def dyna_export_keyword_file(output_path: str, endtim: float, hourglass_control: bool = False) -> dict:
    """Export a basic LS-DYNA keyword deck to a .k file offline.

    Args:
        output_path: Absolute output path for the .k file.
        endtim: Termination time for *CONTROL_TERMINATION.
        hourglass_control: If True, append *CONTROL_ENERGY.
    """
    result = controller.export_keyword_file(
        output_path=output_path, endtim=endtim, hourglass_control=hourglass_control
    )
    return _envelope(result)


@mcp.tool(
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def dyna_list_keyword_types() -> dict:
    """List common supported LS-DYNA keyword category names."""
    result = controller.list_keyword_types()
    return _envelope(result)


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False}
)
def dyna_solve(
    k_file_path: str,
    ncpu: int = 4,
    memory: str = "100m",
    working_dir: str = "",
    dry_run: bool = False,
    timeout: float = 300.0,
    precision: str = "dp",
) -> dict:
    """Run the local LS-DYNA solver on a keyword file.

    Args:
        k_file_path: Path to the input .k or .key keyword file.
        ncpu: Number of CPU cores (negative values enable reproducible SMP mode).
        memory: Memory allocation string (for example, "100m" or "500m").
        working_dir: Working directory path (defaults to keyword file directory).
        dry_run: If True, check inputs and return command without starting solver.
        timeout: Solver timeout in seconds (default 300).
        precision: Solver precision ("dp" for double, "sp" for single).
    """
    result = controller.solve_keyword(
        k_file_path=k_file_path,
        ncpu=ncpu,
        memory=memory,
        precision=precision,
        working_dir=working_dir,
        dry_run=dry_run,
        timeout=timeout,
    )
    return _envelope(result)


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False}
)
def dyna_run_prepost(
    cfile_path: str = "",
    script_content: str = "",
    working_dir: str = "",
    dry_run: bool = False,
    timeout: float = 120.0,
) -> dict:
    """Run an SCL or cfile script in headless LS-PrePost batch mode.

    Args:
        cfile_path: Path to an existing .cfile command script.
        script_content: Inline SCL or cfile script text to write and run.
        working_dir: Working directory path.
        dry_run: If True, check command construction without starting LS-PrePost.
        timeout: Execution timeout in seconds (default 120).
    """
    result = controller.run_prepost(
        cfile_path=cfile_path,
        script_content=script_content,
        working_dir=working_dir,
        dry_run=dry_run,
        timeout=timeout,
    )
    return _envelope(result)


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def lsdyna_setup_shock_analysis(
    pulse_type: str = "half_sine",
    peak_g: float = 50.0,
    duration_ms: float = 11.0,
    direction: str = "Z",
    output_k_path: str = "",
) -> dict:
    """Create standard LS-DYNA shock analysis keywords and pulse load curve.

    Args:
        pulse_type: Pulse waveform ('half_sine' or 'trapezoidal').
        peak_g: Peak shock acceleration in G.
        duration_ms: Pulse duration in ms.
        direction: Shock axis ('X', 'Y', or 'Z').
        output_k_path: Optional output .k file path.
    """
    result = controller.setup_shock_analysis(
        pulse_type=pulse_type,
        peak_g=peak_g,
        duration_ms=duration_ms,
        direction=direction,
        output_k_path=output_k_path,
    )
    return _envelope(result)


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def lsdyna_setup_drop_test(
    drop_height_mm: float = 1000.0,
    impact_surface: str = "rigid_floor",
    gravity_g: float = 9.80665,
    output_k_path: str = "",
) -> dict:
    """Create standard LS-DYNA drop test keywords with rigid floor and initial velocity.

    Args:
        drop_height_mm: Equivalent drop height in mm.
        impact_surface: Floor type ('rigid_floor' or 'elastic_floor').
        gravity_g: Gravitational acceleration in m/s^2 (default 9.80665).
        output_k_path: Optional output .k file path.
    """
    result = controller.setup_drop_test(
        drop_height_mm=drop_height_mm,
        impact_surface=impact_surface,
        gravity_g=gravity_g,
        output_k_path=output_k_path,
    )
    return _envelope(result)


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def dyna_screenshot(
    d3plot_path: str,
    file_path: str = "dyna_screenshot.png",
    fringe_component: int = 9,
    view: str = "iso",
    state: int = -1,
    dry_run: bool = False,
    timeout: float = 120.0,
    return_image: bool = True,
) -> dict:
    """Capture a stress or deformation contour PNG from d3plot via LS-PrePost.

    Args:
        d3plot_path: Path to the d3plot result file.
        file_path: Output PNG file path.
        fringe_component: LS-PrePost fringe component code (default 9 for von Mises stress).
        view: Camera view command (default 'iso').
        state: Result state index (-1 for final state).
        dry_run: If True, check inputs and build cfile script without running LS-PrePost.
        timeout: Execution timeout in seconds.
        return_image: If True, check local image file presence and return status.
    """
    from pathlib import Path
    from ansys_unified_mcp.core.screenshot_helper import (
        finalize_screenshot_response,
        resolve_screenshot_path,
    )

    out_path = resolve_screenshot_path(file_path, "dyna_screenshot.png")
    d3_posix = Path(d3plot_path).as_posix()
    out_posix = out_path.as_posix()
    view_cmd = (view or "iso").strip().lower()
    lines = [
        f'open d3plot "{d3_posix}"',
        "ac",
        f"state {int(state)}",
        f"fringe {int(fringe_component)}",
        "pfringe",
        view_cmd,
        "ac",
        f'print png "{out_posix}" enlisted DPI 150',
        "exit",
    ]
    cfile_script = "\n".join(lines) + "\n"
    res = controller.run_prepost(
        script_content=cfile_script,
        dry_run=dry_run,
        timeout=timeout,
    )
    env = _envelope(res)
    env["product"] = "dyna"
    env["file_path"] = str(out_path)
    if dry_run:
        env["cfile_script"] = cfile_script
    return finalize_screenshot_response(env, return_image=return_image, as_tool_result=False)


