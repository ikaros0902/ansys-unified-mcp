# -*- coding: utf-8 -*-
"""ANSYS Aqwa MCP 工具層：暴露海洋水動力學、浮體垂盪振盪與水動力附加質量分析工具。"""

from __future__ import annotations

from ansys_unified_mcp.shared import mcp, as_envelope as _envelope
from ansys_unified_mcp.products.aqwa.driver import AqwaDriver


@mcp.tool(
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def aqwa_check_connection() -> dict:
    """Check local ANSYS Aqwa hydrodynamic solver availability."""
    driver = AqwaDriver()
    valid, message = driver.validate_prerequisites()
    return _envelope({
        "available": valid,
        "solver_bin": driver.solver_bin,
        "message": message,
    })


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def aqwa_solve_heave_oscillation(
    length_m: float = 20.0,
    beam_m: float = 10.0,
    draft_m: float = 2.0,
    added_mass_ratio: float = 0.8,
    damping_ratio: float = 0.05,
    initial_displacement_m: float = 1.0,
    simulation_time_s: float = 20.0,
    dry_run: bool = False,
) -> dict:
    """Solve floating structure heave decay oscillation, added mass, and natural period in Aqwa.

    Args:
        length_m: Waterline length L in m.
        beam_m: Waterline beam B in m.
        draft_m: Draft depth T in m.
        added_mass_ratio: Heave hydrodynamic added-mass ratio a_33 / m.
        damping_ratio: Hydrodynamic radiation damping ratio.
        initial_displacement_m: Initial heave perturbation displacement in m.
        simulation_time_s: Time-domain simulation duration in s.
        dry_run: If True, check floating-body geometry without solving.
    """
    if dry_run:
        return _envelope({"ok": True, "dry_run": True, "displaced_volume_m3": length_m * beam_m * draft_m})

    driver = AqwaDriver()
    result = driver.solve_heave_oscillation(
        length_m=length_m,
        beam_m=beam_m,
        draft_m=draft_m,
        added_mass_ratio=added_mass_ratio,
        damping_ratio=damping_ratio,
        initial_displacement_m=initial_displacement_m,
        simulation_time_s=simulation_time_s,
    )
    result = driver.with_backend_metadata(result)
    return _envelope({"ok": True, **result})
