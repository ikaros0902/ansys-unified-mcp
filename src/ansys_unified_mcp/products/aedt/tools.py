# -*- coding: utf-8 -*-
"""ANSYS Electronics Desktop (AEDT) MCP 工具層：暴露 HFSS, Maxwell, Q3D 電磁分析工具。"""

from __future__ import annotations

from ansys_unified_mcp.shared import mcp, as_envelope as _envelope
from ansys_unified_mcp.products.aedt.driver import AEDTDriver


@mcp.tool(
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def aedt_check_connection() -> dict:
    """Check local ANSYS Electronics Desktop installation and solver availability."""
    driver = AEDTDriver()
    valid, message = driver.validate_prerequisites()
    return _envelope({
        "available": valid,
        "solver_bin": driver.solver_bin,
        "message": message,
    })


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def aedt_solve_hfss(
    antenna_length_mm: float = 30.0,
    antenna_width_mm: float = 40.0,
    substrate_h_mm: float = 1.6,
    er: float = 4.4,
    f_start_ghz: float = 2.0,
    f_stop_ghz: float = 3.0,
    dry_run: bool = False,
) -> dict:
    """Solve microstrip patch antenna resonant frequency, S11 return loss, and bandwidth in HFSS.

    Args:
        antenna_length_mm: Patch length L in mm.
        antenna_width_mm: Patch width W in mm.
        substrate_h_mm: Dielectric substrate thickness h in mm.
        er: Substrate relative permittivity (default 4.4 for FR4).
        f_start_ghz: Frequency sweep start in GHz.
        f_stop_ghz: Frequency sweep stop in GHz.
        dry_run: If True, check geometry and frequency inputs without solving.
    """
    if dry_run:
        return _envelope({
            "ok": True,
            "dry_run": True,
            "parameters": {
                "L": antenna_length_mm,
                "W": antenna_width_mm,
                "h": substrate_h_mm,
                "er": er,
                "f_range": [f_start_ghz, f_stop_ghz],
            },
        })

    driver = AEDTDriver()
    result = driver.solve_hfss_patch(
        length_mm=antenna_length_mm,
        width_mm=antenna_width_mm,
        substrate_h_mm=substrate_h_mm,
        er=er,
        f_start_ghz=f_start_ghz,
        f_stop_ghz=f_stop_ghz,
    )
    result = driver.with_backend_metadata(result)
    return _envelope({"ok": True, **result})


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def aedt_solve_maxwell(
    current_a: float = 5.0,
    turns: int = 200,
    air_gap_mm: float = 1.5,
    core_area_cm2: float = 4.0,
    core_ur: float = 2000.0,
    dry_run: bool = False,
) -> dict:
    """Solve electromagnet magnetomotive force, magnetic flux, and attractive force in Maxwell.

    Args:
        current_a: Coil excitation current in A.
        turns: Number of coil turns.
        air_gap_mm: Air gap length in mm.
        core_area_cm2: Core cross-sectional area in cm^2.
        core_ur: Core relative permeability.
        dry_run: If True, check input parameters without solving.
    """
    if dry_run:
        return _envelope({
            "ok": True,
            "dry_run": True,
            "mmf_estimate": current_a * turns,
        })

    driver = AEDTDriver()
    result = driver.solve_maxwell_magnetic_circuit(
        current_a=current_a,
        turns=turns,
        air_gap_mm=air_gap_mm,
        core_area_cm2=core_area_cm2,
        core_ur=core_ur,
    )
    result = driver.with_backend_metadata(result)
    return _envelope({"ok": True, **result})


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def aedt_extract_rlcg(
    trace_width_um: float = 200.0,
    trace_thickness_um: float = 35.0,
    dielectric_height_um: float = 150.0,
    er: float = 4.4,
    length_mm: float = 25.0,
    dry_run: bool = False,
) -> dict:
    """Extract microstrip RLCG parasitic parameters and characteristic impedance in Q3D Extractor.

    Args:
        trace_width_um: Trace width in um.
        trace_thickness_um: Trace copper thickness in um.
        dielectric_height_um: Dielectric layer thickness in um.
        er: Dielectric relative permittivity.
        length_mm: Total trace length in mm.
        dry_run: If True, return geometry configuration without solving.
    """
    if dry_run:
        return _envelope({"ok": True, "dry_run": True, "trace_w_h_ratio": trace_width_um / dielectric_height_um})

    driver = AEDTDriver()
    result = driver.extract_q3d_rlcg(
        trace_width_um=trace_width_um,
        trace_thickness_um=trace_thickness_um,
        dielectric_height_um=dielectric_height_um,
        er=er,
        length_mm=length_mm,
    )
    result = driver.with_backend_metadata(result)
    return _envelope({"ok": True, **result})
