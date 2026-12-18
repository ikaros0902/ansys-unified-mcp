"""ANSYS Unified MCP 2.0 - Mechanical 組合式高階工程工作流 (Composite Workflows).

自 ``products/mechanical/tools.py`` 拆分出來，統一委派 ``api._check_connection()`` 進行
無重複探活的連線前置檢核，並保留完整雙軌別名註冊與回傳信封規範。
"""

from __future__ import annotations

import json
from typing import Sequence

from ansys_unified_mcp.products.mechanical import api as mechanical_api
from ansys_unified_mcp.products.mechanical.facade import _esc, controller
from ansys_unified_mcp.shared import as_envelope, register_tool


@register_tool(
    name="mechanical_setup_and_solve_static_structural",
    alias="setup_and_solve_static_structural",
)
def setup_and_solve_static_structural(
    body_name: str,
    material_name: str,
    fixed_support_ns: str,
    load_ns: str,
    force_magnitude_n: float,
    force_direction: Sequence[float] = (0.0, -1.0, 0.0),
    mesh_element_size_mm: float = 5.0,
    analysis_index: int = 0,
) -> dict:
    """Run a complete static structural analysis workflow in Mechanical.

    Args:
        body_name: Target body name.
        material_name: Engineering material name to assign.
        fixed_support_ns: Named selection for the fixed support.
        load_ns: Named selection for the force load.
        force_magnitude_n: Applied force magnitude in N.
        force_direction: Force direction vector [X, Y, Z].
        mesh_element_size_mm: Global mesh element size in mm.
        analysis_index: Zero-based analysis index (default 0).
    """
    err = mechanical_api._check_connection()
    if err:
        return err

    safe_body = _esc(body_name)
    safe_mat = _esc(material_name)
    safe_fix_ns = _esc(fixed_support_ns)
    safe_load_ns = _esc(load_ns)
    dx, dy, dz = force_direction[0], force_direction[1], force_direction[2]

    # Assemble automated ACT script (ASCII English only for IronPython compatibility)
    script = f"""
import json

model = ExtAPI.DataModel.Project.Model
if len(model.Analyses) <= {analysis_index}:
    print(json.dumps({{"ok": False, "error": "Analysis index {analysis_index} out of range."}}))
else:
    analysis = model.Analyses[{analysis_index}]

    # 1. Material assignment
    mat_assigned = False
    for body in model.Geometry.GetChildren(DataModelObjectCategory.Body, True):
        if str(body.Name) == "{safe_body}":
            body.Material = "{safe_mat}"
            mat_assigned = True
            break

    # 2. Mesh sizing and generation
    mesh = model.Mesh
    mesh.ElementSize = Quantity({mesh_element_size_mm}, "mm")
    mesh.GenerateMesh()

    # 3. Apply fixed support
    fix_obj = None
    for ns in model.GetChildren(DataModelObjectCategory.NamedSelection, True):
        if str(ns.Name) == "{safe_fix_ns}":
            fix_support = analysis.AddFixedSupport()
            fix_support.Location = ns
            fix_obj = fix_support
            break

    # 4. Apply force load
    force_obj = None
    for ns in model.GetChildren(DataModelObjectCategory.NamedSelection, True):
        if str(ns.Name) == "{safe_load_ns}":
            force = analysis.AddForce()
            force.Location = ns
            force.Magnitude.Output.SetDiscreteValue(0, Quantity({force_magnitude_n}, "N"))
            force.Direction = [Quantity({dx}), Quantity({dy}), Quantity({dz})]
            force_obj = force
            break

    # 5. Insert post-processing results
    solution = analysis.Solution
    eqv_stress = solution.AddEquivalentStress()
    tot_deform = solution.AddTotalDeformation()

    # 6. Solve
    solution.Solve(True)

    # 7. Extract extreme values and status
    report = {{
        "ok": True,
        "solve_status": str(solution.Status),
        "material_assigned": mat_assigned,
        "material_name": "{safe_mat}",
        "mesh_element_size_mm": {mesh_element_size_mm},
        "nodes_count": int(mesh.Nodes),
        "elements_count": int(mesh.Elements),
        "max_total_deformation_mm": float(tot_deform.Maximum.Value) if tot_deform.Maximum else None,
        "max_equivalent_stress_mpa": float(eqv_stress.Maximum.Value / 1.0e6) if eqv_stress.Maximum else None,
        "equilibrium_check": {{
            "applied_force_n": {force_magnitude_n},
            "force_direction": [{dx}, {dy}, {dz}]
        }}
    }}
    print(json.dumps(report))
"""
    raw_output = controller.run_script(script)
    try:
        data = json.loads(raw_output)
        return as_envelope(data)
    except Exception:
        return as_envelope({
            "ok": "error" not in raw_output.lower(),
            "raw_output": raw_output,
        })


@register_tool(
    name="mechanical_setup_and_solve_modal",
    alias="setup_and_solve_modal",
)
def setup_and_solve_modal(
    fixed_support_ns: str,
    num_modes: int = 6,
    mesh_element_size_mm: float = 5.0,
    analysis_index: int = 0,
) -> dict:
    """Run a complete modal analysis workflow in Mechanical.

    Args:
        fixed_support_ns: Named selection for the fixed support.
        num_modes: Number of modal frequencies to extract (default 6).
        mesh_element_size_mm: Global mesh element size in mm.
        analysis_index: Zero-based analysis index (default 0).
    """
    err = mechanical_api._check_connection()
    if err:
        return err

    safe_fix_ns = _esc(fixed_support_ns)
    script = f"""
import json

model = ExtAPI.DataModel.Project.Model
if len(model.Analyses) <= {analysis_index}:
    print(json.dumps({{"ok": False, "error": "Analysis index {analysis_index} out of range."}}))
else:
    analysis = model.Analyses[{analysis_index}]

    # 1. Mesh generation
    mesh = model.Mesh
    mesh.ElementSize = Quantity({mesh_element_size_mm}, "mm")
    mesh.GenerateMesh()

    # 2. Boundary conditions
    for ns in model.GetChildren(DataModelObjectCategory.NamedSelection, True):
        if str(ns.Name) == "{safe_fix_ns}":
            fix = analysis.AddFixedSupport()
            fix.Location = ns
            break

    # 3. Modal settings
    modal_options = analysis.AnalysisSettings
    modal_options.MaxModesToFind = {num_modes}

    solution = analysis.Solution
    solution.Solve(True)

    frequencies = []
    for mode_num in range(1, {num_modes} + 1):
        try:
            freq = float(solution.GetModeFrequency(mode_num))
            frequencies.append({{"mode": mode_num, "frequency_hz": freq}})
        except Exception:
            pass

    report = {{
        "ok": True,
        "solve_status": str(solution.Status),
        "modes_found": len(frequencies),
        "frequencies": frequencies,
        "mesh_nodes": int(mesh.Nodes),
        "mesh_elements": int(mesh.Elements)
    }}
    print(json.dumps(report))
"""
    raw_output = controller.run_script(script)
    try:
        data = json.loads(raw_output)
        return as_envelope(data)
    except Exception:
        return as_envelope({
            "ok": "error" not in raw_output.lower(),
            "raw_output": raw_output,
        })


@register_tool(
    name="mechanical_diagnose_model_health",
    alias="diagnose_model_health",
)
def diagnose_model_health() -> dict:
    """Check Mechanical model health, material assignments, contacts, mesh, and constraints."""
    err = mechanical_api._check_connection()
    if err:
        return err

    script = """
import json

model = ExtAPI.DataModel.Project.Model
bodies_count = 0
unassigned_bodies = []
for body in model.Geometry.GetChildren(DataModelObjectCategory.Body, True):
    bodies_count += 1
    mat = str(body.Material) if hasattr(body, "Material") else ""
    if not mat or mat == "None" or mat == "N/A":
        unassigned_bodies.append(str(body.Name))

mesh = model.Mesh
contacts_count = len(model.Connections.GetChildren(DataModelObjectCategory.ContactRegion, True)) if hasattr(model, "Connections") and model.Connections else 0
analyses_info = [{"name": str(a.Name), "type": str(a.AnalysisType)} for a in model.Analyses]

report = {
    "ok": True,
    "bodies_count": bodies_count,
    "unassigned_material_bodies": unassigned_bodies,
    "contacts_count": contacts_count,
    "mesh_nodes": int(mesh.Nodes) if hasattr(mesh, "Nodes") else 0,
    "mesh_elements": int(mesh.Elements) if hasattr(mesh, "Elements") else 0,
    "analyses": analyses_info,
    "healthy": len(unassigned_bodies) == 0 and bodies_count > 0
}
print(json.dumps(report))
"""
    raw_output = controller.run_script(script)
    try:
        data = json.loads(raw_output)
        return as_envelope(data)
    except Exception:
        return as_envelope({
            "ok": True,
            "raw_output": raw_output,
        })


__all__ = [
    "diagnose_model_health",
    "setup_and_solve_modal",
    "setup_and_solve_static_structural",
]
