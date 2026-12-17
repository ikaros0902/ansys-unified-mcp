# -*- coding: utf-8 -*-
"""ANSYS Sherlock MCP 工具層：暴露電子產品可靠度物理 (PoF)、焊點熱疲勞與振動壽命分析工具。"""

from __future__ import annotations

from ansys_unified_mcp.shared import mcp, as_envelope as _envelope
from ansys_unified_mcp.products.sherlock.driver import SherlockDriver


@mcp.tool(
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def sherlock_check_connection() -> dict:
    """Check local ANSYS Sherlock reliability solver availability."""
    driver = SherlockDriver()
    valid, message = driver.validate_prerequisites()
    return _envelope({
        "available": valid,
        "solver_bin": driver.solver_bin,
        "message": message,
    })


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def sherlock_run_thermal_fatigue_life(
    delta_t_c: float = 80.0,
    t_mean_c: float = 40.0,
    package_diagonal_mm: float = 25.0,
    solder_joint_height_mm: float = 0.25,
    delta_cte_ppm: float = 12.0,
    dwell_time_minutes: float = 15.0,
    dry_run: bool = False,
) -> dict:
    """Calculate BGA solder thermal fatigue life under temperature cycling in Sherlock.

    Args:
        delta_t_c: Temperature cycle range in degrees Celsius.
        t_mean_c: Mean ambient temperature in degrees Celsius.
        package_diagonal_mm: Chip package diagonal size in mm.
        solder_joint_height_mm: Solder ball standoff height in mm.
        delta_cte_ppm: CTE mismatch between chip and PCB in ppm/C.
        dwell_time_minutes: High-temperature dwell duration in minutes.
        dry_run: If True, check input parameters without calculating.
    """
    if dry_run:
        return _envelope({"ok": True, "dry_run": True, "package": package_diagonal_mm})

    driver = SherlockDriver()
    result = driver.calculate_solder_thermal_fatigue(
        delta_t_c=delta_t_c,
        t_mean_c=t_mean_c,
        package_diagonal_mm=package_diagonal_mm,
        solder_joint_height_mm=solder_joint_height_mm,
        delta_cte_ppm=delta_cte_ppm,
        dwell_time_minutes=dwell_time_minutes,
    )
    result = driver.with_backend_metadata(result)
    return _envelope({"ok": True, **result})


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def sherlock_run_vibration_life(
    g_rms: float = 5.0,
    pcb_natural_freq_hz: float = 120.0,
    transmissibility_q: float = 10.0,
    lead_wire_diameter_mm: float = 0.5,
    dry_run: bool = False,
) -> dict:
    """Calculate PCB component lead fatigue life under random vibration in Sherlock.

    Args:
        g_rms: Input random vibration root-mean-square acceleration in G_rms.
        pcb_natural_freq_hz: First natural frequency of the PCB in Hz.
        transmissibility_q: Resonance transmissibility amplification factor Q.
        lead_wire_diameter_mm: Component lead wire diameter in mm.
        dry_run: If True, check input parameters without calculating.
    """
    if dry_run:
        return _envelope({"ok": True, "dry_run": True, "g_rms": g_rms})

    driver = SherlockDriver()
    result = driver.calculate_vibration_fatigue(
        g_rms=g_rms,
        pcb_natural_freq_hz=pcb_natural_freq_hz,
        transmissibility_q=transmissibility_q,
        lead_wire_diameter_mm=lead_wire_diameter_mm,
    )
    result = driver.with_backend_metadata(result)
    return _envelope({"ok": True, **result})
