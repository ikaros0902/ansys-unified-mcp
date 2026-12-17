# -*- coding: utf-8 -*-
"""ANSYS Granta MI MCP 工具層：暴露材料情報檢索、物性隨溫度退化與環保管規評估工具。"""

from __future__ import annotations

from ansys_unified_mcp.shared import mcp, as_envelope as _envelope
from ansys_unified_mcp.products.granta.driver import GrantaDriver


@mcp.tool(
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def granta_check_connection() -> dict:
    """Check ANSYS Granta MI service and material database connection status."""
    driver = GrantaDriver()
    valid, message = driver.validate_prerequisites()
    return _envelope({
        "available": valid,
        "message": message,
    })


@mcp.tool(
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def granta_search_material(
    query_name: str = "steel",
    category: str = "all",
    dry_run: bool = False,
) -> dict:
    """Search ANSYS Granta MI for material physical properties.

    Args:
        query_name: Material name or grade keyword.
        category: Material category filter ('all', 'metal', 'composite', or 'plastic').
        dry_run: If True, check the query string without searching.
    """
    if dry_run:
        return _envelope({"ok": True, "dry_run": True, "query": query_name})

    driver = GrantaDriver()
    results = driver.search_materials(query=query_name, category=category)
    return _envelope(driver.with_backend_metadata({"ok": True, "count": len(results), "materials": results}))


@mcp.tool(
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def granta_evaluate_compliance(
    material_id: str = "structural_steel",
    regulation: str = "RoHS",
    dry_run: bool = False,
) -> dict:
    """Evaluate material compliance against environmental regulations in ANSYS Granta MI.

    Args:
        material_id: Material identifier.
        regulation: Target regulation ('RoHS', 'REACH', or 'Conflict_Minerals').
        dry_run: If True, check the regulation code without evaluating.
    """
    if dry_run:
        return _envelope({"ok": True, "dry_run": True, "material": material_id, "regulation": regulation})

    driver = GrantaDriver()
    result = driver.evaluate_compliance(material_id=material_id, regulation=regulation)
    result = driver.with_backend_metadata(result)
    return _envelope({"ok": True, **result})


@mcp.tool(
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def granta_get_temperature_curve(
    material_id: str = "structural_steel",
    temperature_c: float = 250.0,
    property_name: str = "youngs_modulus_gpa",
    dry_run: bool = False,
) -> dict:
    """Calculate temperature-dependent property degradation and reduction factor for a material.

    Args:
        material_id: Material identifier.
        temperature_c: Operating temperature in degrees Celsius.
        property_name: Target property name.
        dry_run: If True, check input parameters without calculating.
    """
    if dry_run:
        return _envelope({"ok": True, "dry_run": True, "temp": temperature_c})

    driver = GrantaDriver()
    result = driver.compute_temperature_degradation(
        material_id=material_id,
        temperature_c=temperature_c,
        property_name=property_name,
    )
    result = driver.with_backend_metadata(result)
    return _envelope({"ok": True, **result})
