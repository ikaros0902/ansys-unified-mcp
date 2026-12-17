# -*- coding: utf-8 -*-
"""ANSYS Optics & Photonics MCP 工具層：暴露 Lumerical, Zemax, Speos 光學工具。"""

from __future__ import annotations

from typing import List
from ansys_unified_mcp.shared import mcp, as_envelope as _envelope
from ansys_unified_mcp.products.optics.driver import OpticsDriver


@mcp.tool(
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def optics_check_connection() -> dict:
    """Check local ANSYS optics solver availability for Lumerical, Zemax, and Speos."""
    driver = OpticsDriver()
    valid, message = driver.validate_prerequisites()
    return _envelope({
        "available": valid,
        "solver_bin": driver.solver_bin,
        "message": message,
    })


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def optics_solve_lumerical_waveguide(
    core_index: float = 1.50,
    cladding_index: float = 1.45,
    core_half_thickness_um: float = 1.0,
    wavelength_um: float = 1.55,
    dry_run: bool = False,
) -> dict:
    """Solve waveguide TE0 eigenvalue, effective index, and confinement factor in Lumerical.

    Args:
        core_index: Core refractive index n1.
        cladding_index: Cladding refractive index n2.
        core_half_thickness_um: Waveguide core half-thickness in um.
        wavelength_um: Free-space optical wavelength in um.
        dry_run: If True, check optical parameters without solving.
    """
    if dry_run:
        return _envelope({"ok": True, "dry_run": True, "na": (core_index**2 - cladding_index**2)**0.5})

    driver = OpticsDriver()
    result = driver.solve_lumerical_waveguide(
        core_index=core_index,
        cladding_index=cladding_index,
        core_half_thickness_um=core_half_thickness_um,
        wavelength_um=wavelength_um,
    )
    result = driver.with_backend_metadata(result)
    return _envelope({"ok": True, **result})


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def optics_trace_zemax_lens(
    radii_mm: List[float] = [50.0, -50.0],
    thicknesses_mm: List[float] = [5.0],
    refractive_indices: List[float] = [1.0, 1.5168, 1.0],
    beam_radius_mm: float = 5.0,
    dry_run: bool = False,
) -> dict:
    """Run paraxial ABCD ray tracing in Zemax OpticStudio to calculate effective focal length.

    Args:
        radii_mm: Surface curvature radii in mm (use 0.0 for flat surfaces).
        thicknesses_mm: Center thicknesses between optical surfaces in mm.
        refractive_indices: Refractive indices for object, media, and image spaces.
        beam_radius_mm: Marginal incident ray radius in mm.
        dry_run: If True, check surface curvatures without tracing.
    """
    if dry_run:
        return _envelope({"ok": True, "dry_run": True, "surface_count": len(radii_mm)})

    driver = OpticsDriver()
    result = driver.trace_zemax_paraxial(
        radii_mm=radii_mm,
        thicknesses_mm=thicknesses_mm,
        indices=refractive_indices,
        beam_radius_mm=beam_radius_mm,
    )
    result = driver.with_backend_metadata(result)
    return _envelope({"ok": True, **result})


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def optics_evaluate_speos_photometry(
    luminous_flux_lumen: float = 1200.0,
    distance_m: float = 2.5,
    beam_angle_deg: float = 60.0,
    dry_run: bool = False,
) -> dict:
    """Evaluate luminous flux, intensity, and target-plane illuminance in ANSYS Speos.

    Args:
        luminous_flux_lumen: Total source luminous flux in lm.
        distance_m: Projection distance in m.
        beam_angle_deg: Full beam angle in degrees.
        dry_run: If True, check input parameters without evaluating.
    """
    if dry_run:
        return _envelope({"ok": True, "dry_run": True, "flux": luminous_flux_lumen})

    driver = OpticsDriver()
    result = driver.evaluate_speos_photometry(
        luminous_flux_lumen=luminous_flux_lumen,
        distance_m=distance_m,
        beam_angle_deg=beam_angle_deg,
    )
    result = driver.with_backend_metadata(result)
    return _envelope({"ok": True, **result})
