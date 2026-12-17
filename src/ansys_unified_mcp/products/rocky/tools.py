# -*- coding: utf-8 -*-
"""ANSYS Rocky DEM MCP 工具層：暴露離散元顆粒模擬工具。"""

from __future__ import annotations

from ansys_unified_mcp.shared import mcp, as_envelope as _envelope
from ansys_unified_mcp.products.rocky.driver import RockyDriver


@mcp.tool(
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def rocky_check_connection() -> dict:
    """Check local ANSYS Rocky DEM solver availability."""
    driver = RockyDriver()
    valid, message = driver.validate_prerequisites()
    return _envelope({
        "available": valid,
        "solver_bin": driver.solver_bin,
        "message": message,
    })


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def rocky_solve(
    particle_radius_mm: float = 5.0,
    density_kg_m3: float = 2500.0,
    restitution_coeff: float = 0.5,
    num_particles: int = 250,
    drop_height_m: float = 0.5,
    sim_time_s: float = 1.0,
    dt_s: float = 0.001,
    dry_run: bool = False,
) -> dict:
    """Solve discrete-element particle fall, impact, and deposition energy dissipation in Rocky DEM.

    Args:
        particle_radius_mm: Mean particle radius in mm.
        density_kg_m3: Particle material density in kg/m^3.
        restitution_coeff: Normal restitution coefficient between 0 and 1.
        num_particles: Total number of particles.
        drop_height_m: Initial particle drop height in m.
        sim_time_s: Total simulation duration in s.
        dt_s: Integration time step in s.
        dry_run: If True, check input parameters without solving.
    """
    if dry_run:
        return _envelope({"ok": True, "dry_run": True, "estimated_steps": int(sim_time_s / dt_s)})

    driver = RockyDriver()
    result = driver.solve_dem_particle_deposition(
        particle_radius_mm=particle_radius_mm,
        density_kg_m3=density_kg_m3,
        restitution_coeff=restitution_coeff,
        num_particles=num_particles,
        drop_height_m=drop_height_m,
        sim_time_s=sim_time_s,
        dt_s=dt_s,
    )
    result = driver.with_backend_metadata(result)
    return _envelope({"ok": True, **result})
