# -*- coding: utf-8 -*-
"""ANSYS Motor-CAD MCP 工具層：暴露永磁同步馬達 (PMSM) 反電動勢、銅損與電磁效率計算工具。"""

from __future__ import annotations

from ansys_unified_mcp.shared import mcp, as_envelope as _envelope
from ansys_unified_mcp.products.motorcad.driver import MotorCADDriver


@mcp.tool(
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def motorcad_check_connection() -> dict:
    """Check local ANSYS Motor-CAD installation and availability."""
    driver = MotorCADDriver()
    valid, message = driver.validate_prerequisites()
    return _envelope({
        "available": valid,
        "solver_bin": driver.solver_bin,
        "message": message,
    })


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def motorcad_solve_efficiency_point(
    pole_pairs: int = 4,
    flux_linkage_wb: float = 0.05,
    stator_resistance_ohm: float = 0.10,
    omega_m_rad_s: float = 300.0,
    torque_target_nm: float = 15.0,
    dry_run: bool = False,
) -> dict:
    """Solve PMSM copper loss and electromagnetic efficiency at an operating point in Motor-CAD.

    Args:
        pole_pairs: Number of pole pairs.
        flux_linkage_wb: Permanent magnet flux linkage in Wb.
        stator_resistance_ohm: Per-phase stator resistance in Ohm.
        omega_m_rad_s: Mechanical angular speed in rad/s.
        torque_target_nm: Target electromagnetic torque in N*m.
        dry_run: If True, check motor parameters without solving.
    """
    if dry_run:
        return _envelope({"ok": True, "dry_run": True, "target_power_w": omega_m_rad_s * torque_target_nm})

    driver = MotorCADDriver()
    result = driver.solve_operating_point(
        pole_pairs=pole_pairs,
        flux_linkage_wb=flux_linkage_wb,
        stator_resistance_ohm=stator_resistance_ohm,
        omega_m_rad_s=omega_m_rad_s,
        torque_target_nm=torque_target_nm,
    )
    result = driver.with_backend_metadata(result)
    return _envelope({"ok": True, **result})
