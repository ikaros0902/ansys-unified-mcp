# -*- coding: utf-8 -*-
"""ANSYS Systems & Digital Twin MCP 工具層：暴露 System Coupling 與 TwinAI 工具。"""

from __future__ import annotations

from ansys_unified_mcp.shared import mcp, as_envelope as _envelope
from ansys_unified_mcp.products.systems.driver import SystemsDriver


@mcp.tool(
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def systems_check_connection() -> dict:
    """Check local ANSYS System Coupling and TwinAI solver availability."""
    driver = SystemsDriver()
    valid, message = driver.validate_prerequisites()
    return _envelope({
        "available": valid,
        "solver_bin": driver.solver_bin,
        "message": message,
    })


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def systems_solve_coupling_cht(
    t_bulk_k: float = 500.0,
    h_conv_w_m2k: float = 250.0,
    l_solid_m: float = 0.02,
    k_solid_w_mk: float = 20.0,
    t_cold_k: float = 300.0,
    use_aitken: bool = True,
    dry_run: bool = False,
) -> dict:
    """Solve two-way conjugate heat transfer coupling in ANSYS System Coupling.

    Args:
        t_bulk_k: Bulk fluid reference temperature in K.
        h_conv_w_m2k: Convective heat transfer coefficient in W/(m^2*K).
        l_solid_m: Solid wall thickness in m.
        k_solid_w_mk: Solid thermal conductivity in W/(m*K).
        t_cold_k: Outer solid cooling temperature in K.
        use_aitken: If True, enable Aitken dynamic relaxation acceleration.
        dry_run: If True, check operating parameters without solving.
    """
    if dry_run:
        return _envelope({"ok": True, "dry_run": True, "delta_t": t_bulk_k - t_cold_k})

    driver = SystemsDriver()
    result = driver.solve_coupling_cht(
        t_bulk_k=t_bulk_k,
        h_conv_w_m2k=h_conv_w_m2k,
        l_solid_m=l_solid_m,
        k_solid_w_mk=k_solid_w_mk,
        t_cold_k=t_cold_k,
        use_aitken=use_aitken,
    )
    result = driver.with_backend_metadata(result)
    return _envelope({"ok": True, **result})


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def systems_run_twin_rom(
    time_steps: int = 50,
    dt_s: float = 0.1,
    input_magnitude: float = 1.0,
    damping_ratio: float = 0.15,
    natural_frequency_rad_s: float = 5.0,
    dry_run: bool = False,
) -> dict:
    """Run a 1D state-space reduced-order model simulation in ANSYS TwinAI.

    Args:
        time_steps: Number of simulation time steps.
        dt_s: Time step size in s.
        input_magnitude: Step excitation input amplitude.
        damping_ratio: Damping ratio zeta.
        natural_frequency_rad_s: Natural circular frequency in rad/s.
        dry_run: If True, check input parameters without running.
    """
    if dry_run:
        return _envelope({"ok": True, "dry_run": True, "total_time": time_steps * dt_s})

    driver = SystemsDriver()
    result = driver.run_twin_rom(
        time_steps=time_steps,
        dt_s=dt_s,
        input_magnitude=input_magnitude,
        damping_ratio=damping_ratio,
        natural_frequency_rad_s=natural_frequency_rad_s,
    )
    result = driver.with_backend_metadata(result)
    return _envelope({"ok": True, **result})
