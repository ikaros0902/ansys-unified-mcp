# -*- coding: utf-8 -*-
"""ANSYS Chemkin MCP 工具層：暴露化學反應動力學、阿瑞尼斯速率常數與等溫反應槽模擬工具。"""

from __future__ import annotations

from ansys_unified_mcp.shared import mcp, as_envelope as _envelope
from ansys_unified_mcp.products.chemkin.driver import ChemkinDriver


@mcp.tool(
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def chemkin_check_connection() -> dict:
    """Check local ANSYS Chemkin chemical kinetics solver availability."""
    driver = ChemkinDriver()
    valid, message = driver.validate_prerequisites()
    return _envelope({
        "available": valid,
        "solver_bin": driver.solver_bin,
        "message": message,
    })


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def chemkin_solve_0d_reactor(
    temperature_k: float = 500.0,
    a0_pre_exponential: float = 1.0e6,
    ea_activation_energy_j_mol: float = 50000.0,
    initial_ca_mol_m3: float = 1.0,
    t_end_s: float = 5.0,
    dry_run: bool = False,
) -> dict:
    """Solve zero-dimensional isothermal reactor kinetics, Arrhenius rate constant, and half-life in Chemkin.

    Args:
        temperature_k: Reactor temperature in K.
        a0_pre_exponential: Pre-exponential factor A0 in 1/s.
        ea_activation_energy_j_mol: Activation energy Ea in J/mol.
        initial_ca_mol_m3: Initial concentration of reactant A in mol/m^3.
        t_end_s: Reaction simulation duration in s.
        dry_run: If True, check input parameters without solving.
    """
    if dry_run:
        return _envelope({"ok": True, "dry_run": True, "temp_k": temperature_k})

    driver = ChemkinDriver()
    result = driver.solve_batch_reactor(
        temperature_k=temperature_k,
        a0_pre_exponential=a0_pre_exponential,
        ea_activation_energy_j_mol=ea_activation_energy_j_mol,
        initial_ca_mol_m3=initial_ca_mol_m3,
        t_end_s=t_end_s,
    )
    result = driver.with_backend_metadata(result)
    return _envelope({"ok": True, **result})
