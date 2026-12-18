"""ANSYS Mechanical mesh operations.

Handles global element sizing, mesh generation, mesh quality/statistics queries,
and explicit dynamics CFL timestep tuning.
"""

from __future__ import annotations
import json
import math
from typing import Any, Dict, Optional

from ansys_unified_mcp.shared import structured_envelope

def _check_conn():
    from ansys_unified_mcp.products.mechanical import api
    return api._check_connection()

def _run(script: str, timeout: Optional[float] = None) -> str:
    from ansys_unified_mcp.products.mechanical import api
    return api._run(script, timeout=timeout)

def _is_err(text: str) -> bool:
    if not text or not isinstance(text, str):
        return False
    lower = text.lower()
    return any(err in lower for err in [
        "exception:", "traceback", "syntaxerror:", "nameerror:", "attributeerror:",
        "typeerror:", "indexerror:", "keyerror:", "system.exception",
        "ansys.mechanical.core.errors", "script error:", "system.nullreferenceexception",
        "system.invalidoperationexception", "502 bad gateway", "500 internal server error"
    ])

def set_mesh_element_size(element_size_mm: float) -> dict:
    """Set global mesh element size in mm. Args: element_size_mm"""
    err = _check_conn()
    if err:
        return err
    size_m = element_size_mm / 1000.0
    script = (
        "model = ExtAPI.DataModel.Project.Model\n"
        "model.Mesh.ElementSize = Quantity(" + str(size_m) + ', "m")\n'
        'print("Element size set to ' + str(element_size_mm) + 'mm")\n'
    )
    result = _run(script)
    if not result or not result.strip():
        return structured_envelope(
            False,
            verified=False,
            error="Script execution returned empty output",
            raw_output=result,
        )
    if _is_err(result):
        return structured_envelope(
            False,
            verified=False,
            error=f"Script execution failed: {result[:200]}",
            raw_output=result,
        )
    if "element size set" not in result.lower():
        return structured_envelope(
            False,
            verified=False,
            error=f"Unexpected script output: {result[:200]}",
            raw_output=result,
        )
    return structured_envelope(True, verified=True, message=result)

def generate_mesh() -> dict:
    """Generate mesh. Visible live in Mechanical GUI."""
    err = _check_conn()
    if err:
        return err
    result = _run(
        "ExtAPI.DataModel.Project.Model.Mesh.GenerateMesh()\n"
        'print("Mesh generated successfully.")\n'
    )
    if not result or not result.strip():
        return structured_envelope(
            False,
            verified=False,
            error="Mesh generation failed: empty output",
            raw_output=result,
        )
    if _is_err(result):
        return structured_envelope(
            False,
            verified=False,
            error=f"Mesh generation failed: {result[:200]}",
            raw_output=result,
        )
    if "mesh generated successfully" not in result.lower():
        return structured_envelope(
            False,
            verified=False,
            error=f"Mesh generation failed: {result[:200]}",
            raw_output=result,
        )
    return structured_envelope(True, verified=True, message=result)

def get_mesh_statistics() -> dict:
    """Get mesh node and element counts."""
    err = _check_conn()
    if err:
        return err
    result = _run(
        "import json\n"
        "mesh = ExtAPI.DataModel.Project.Model.Mesh\n"
        "try:\n"
        '    stats = {"nodes": int(mesh.Nodes), "elements": int(mesh.Elements)}\n'
        "except:\n"
        '    stats = {"nodes": "N/A", "elements": "N/A"}\n'
        "print(json.dumps(stats))\n"
    )
    try:
        data = json.loads(result)
        has_counts = (
            isinstance(data, dict)
            and isinstance(data.get("nodes"), int)
            and isinstance(data.get("elements"), int)
        )
        return structured_envelope(True, verified=has_counts, mesh_statistics=data)
    except Exception:
        from ansys_unified_mcp.products.mechanical.api import _parse_mechanical_output
        return _parse_mechanical_output(result)

def tune_cfl_mesh(target_timestep: float = 1e-7, max_iterations: int = 3) -> dict:
    """Analyze mesh characteristics and compute target element size for explicit dynamics CFL stability.
    Args:
        target_timestep: Minimum acceptable timestep in seconds (default 1e-7 s).
        max_iterations: Maximum tuning attempts (default 3).
    """
    err = _check_conn()
    if err:
        return err
    if (
        not isinstance(target_timestep, (int, float))
        or isinstance(target_timestep, bool)
        or not math.isfinite(target_timestep)
        or target_timestep <= 0
    ):
        return structured_envelope(
            False,
            verified=False,
            error=f"Invalid target_timestep: {target_timestep}. Must be a finite positive number.",
        )

    c_sound = 5000.0
    est_size_mm = (c_sound * float(target_timestep)) * 1000.0

    script = f"""
import json
import math

target_dt = {float(target_timestep)}
model = ExtAPI.DataModel.Project.Model
mesh = model.Mesh

# Check elements
nodes_count = int(mesh.Nodes) if hasattr(mesh, "Nodes") else 0
elements_count = int(mesh.Elements) if hasattr(mesh, "Elements") else 0

# Estimate acoustic wave speed in typical steel/aluminum (c ~ 5000 m/s)
c_sound = 5000.0
# Minimum characteristic length required: L_min = c * dt
req_length_mm = (c_sound * target_dt) * 1000.0

mesh_control_info = {{
    "nodes": nodes_count,
    "elements": elements_count,
    "target_timestep_sec": target_dt,
    "target_element_size_mm": req_length_mm,
    "min_required_element_size_mm": req_length_mm,
    "estimate_only": True,
    "assumed_wave_speed_m_s": c_sound,
    "mesh_status": "Estimate only: analytical CFL target element size computed; mesh unmodified and unverified"
}}

result = {{
    "ok": True,
    "verified": False,
    "estimate_only": True,
    "target_element_size_mm": req_length_mm,
    "cfl_diagnostic": mesh_control_info
}}
print(json.dumps(result))
"""
    raw = _run(script)
    from ansys_unified_mcp.products.mechanical.api import _parse_mechanical_output
    parsed = _parse_mechanical_output(raw)
    if not parsed.get("ok"):
        return structured_envelope(
            False,
            verified=False,
            partial_failure=False,
            **{k: v for k, v in parsed.items() if k not in {"ok", "verified", "partial_failure"}},
        )

    cfl = dict(parsed.get("cfl_diagnostic") or {})
    cfl.setdefault("target_timestep_sec", float(target_timestep))
    cfl.setdefault("target_element_size_mm", est_size_mm)
    cfl.setdefault("min_required_element_size_mm", cfl["target_element_size_mm"])
    cfl["estimate_only"] = True
    cfl.setdefault("assumed_wave_speed_m_s", c_sound)
    status_str = str(cfl.get("mesh_status", ""))
    if not status_str or "verified" in status_str.lower():
        cfl["mesh_status"] = "Estimate only: analytical CFL target element size computed; mesh unmodified and unverified"

    warnings = list(parsed.get("warnings") or [])
    note = "CFL sizing is an analytical estimate only (c=5000 m/s); mesh was not modified or quality-verified."
    if note not in warnings:
        warnings.append(note)

    extra = {
        k: v for k, v in parsed.items()
        if k not in {"ok", "verified", "partial_failure", "warnings", "cfl_diagnostic", "estimate_only", "target_element_size_mm"}
    }
    return structured_envelope(
        True,
        verified=False,
        partial_failure=False,
        warnings=warnings,
        estimate_only=True,
        target_element_size_mm=cfl["target_element_size_mm"],
        cfl_diagnostic=cfl,
        **extra,
    )
