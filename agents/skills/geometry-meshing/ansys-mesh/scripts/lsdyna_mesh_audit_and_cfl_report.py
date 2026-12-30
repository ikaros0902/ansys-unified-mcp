# -*- coding: utf-8 -*-
"""
Generic LS-DYNA Mesh Audit, Topology Classifier, and CFL Report Utility.

Dual-use module compatible with IronPython 2.7 (ANSYS Mechanical ACT Console)
and CPython 3.x (PyMechanical or offline CLI / unit testing).

Capabilities:
- Offline topology-based Method / Size classification (Sheet, Fixture Box,
  Regular Solid, Complex Solid) with explicit-analysis guardrails.
- Element-count compression scaling against MAX_EST_ELEMENTS budget.
- LS-DYNA DT_ENGINE="mesh" characteristic length (L_c) and CFL timestep
  estimation for Tri3, Quad4, Tet4, Tet10, Hex8, and Wedge6 elements.
- N_bad convergence action recommendation (done / local_fix / global switch).
- Mechanical live audit: inspects active bodies, ranks hotspots, reads
  MeshMetricType safely (handling OrthogonalQuality vs OrthogonalAngle),
  reuses existing TimeStepCalc without polluting the tree by default, and
  optionally exports a contour PNG.
"""

from __future__ import division, print_function

import argparse
import math
import os


MAX_EST_ELEMENTS = 2000000
DEFAULT_TSSFAC = 0.90
DEFAULT_NBAD_LOCAL_THRESHOLD = 50
VALID_ELEM_TYPES = ("Tri3", "Quad4", "Tet4", "Tet10", "Hex8", "Wedge6")


def _clamp(value, low, high):
    return max(low, min(high, float(value)))


def classify_body_topology(
    is_sheet,
    volume_mm3,
    area_mm2,
    bbox_dims_mm,
    num_faces,
    planar_ratio=0.0,
    is_fixture=False,
):
    """Classify a CAD body and recommend initial LS-DYNA mesh settings.

    Args:
        is_sheet (bool): True if the body is a 2D surface/sheet body.
        volume_mm3 (float): Body volume in mm^3 (ignored when is_sheet=True).
        area_mm2 (float): Total surface area in mm^2.
        bbox_dims_mm (sequence of 3 floats): Bounding-box extents in mm.
        num_faces (int): Total topological face count.
        planar_ratio (float): Fraction of planar face area in [0.0, 1.0].
        is_fixture (bool): True for non-critical fixture/enclosure boxes.

    Returns:
        dict: Recommended category, method, initial_size_mm, defeature_size_mm,
            t_eq_mm, slenderness, thin_wall_max_size_mm, prime_auto_repair,
            element_order, and allow_pyramids.
    """
    if len(bbox_dims_mm) != 3:
        raise ValueError("bbox_dims_mm must contain exactly 3 dimensions.")
    dims = sorted([float(d) for d in bbox_dims_mm], reverse=True)
    if dims[0] <= 0.0:
        raise ValueError("Bounding-box dimensions must be positive.")

    d_max, d_mid, d_min = dims[0], dims[1], dims[2]
    l_char = (max(d_max, 1e-9) * max(d_mid, 1e-9) * max(d_min, 1e-9)) ** (1.0 / 3.0)

    if is_sheet:
        size_mm = _clamp(d_mid / 20.0, 2.0, 8.0)
        return {
            "category": "sheet",
            "method": "QuadDominant",
            "initial_size_mm": round(size_mm, 4),
            "defeature_size_mm": round(0.25 * size_mm, 4),
            "t_eq_mm": 0.0,
            "slenderness": 0.0,
            "thin_wall_max_size_mm": None,
            "prime_auto_repair": False,
            "element_order": "Linear",
            "allow_pyramids": False,
        }

    vol = float(volume_mm3)
    area = float(area_mm2)
    if vol <= 0.0 or area <= 0.0:
        raise ValueError("Solid body requires positive volume_mm3 and area_mm2.")

    t_eq = (2.0 * vol) / area
    slenderness = d_mid / t_eq if t_eq > 0.0 else 0.0
    thin_wall_cap = t_eq / 3.0

    if is_fixture:
        size_mm = _clamp(l_char / 10.0, 8.0, 12.0)
        return {
            "category": "fixture_box",
            "method": "MultiZone",
            "initial_size_mm": round(size_mm, 4),
            "defeature_size_mm": round(0.25 * size_mm, 4),
            "t_eq_mm": round(t_eq, 4),
            "slenderness": round(slenderness, 4),
            "thin_wall_max_size_mm": round(thin_wall_cap, 4),
            "prime_auto_repair": True,
            "element_order": "Linear",
            "allow_pyramids": False,
        }

    is_thin_regular = t_eq <= (0.1 * d_mid)
    is_low_face_regular = int(num_faces) <= 50

    if (is_low_face_regular or is_thin_regular) and float(planar_ratio) >= 0.70:
        if is_thin_regular:
            method = "Sweep"
            size_mm = _clamp(min(d_mid / 15.0, 4.0 * t_eq), 1.0, 12.0)
        else:
            method = "MultiZone"
            size_mm = _clamp(l_char / 10.0, 1.5, 12.0)
        return {
            "category": "regular_solid",
            "method": method,
            "initial_size_mm": round(size_mm, 4),
            "defeature_size_mm": round(0.25 * size_mm, 4),
            "t_eq_mm": round(t_eq, 4),
            "slenderness": round(slenderness, 4),
            "thin_wall_max_size_mm": round(thin_wall_cap, 4),
            "prime_auto_repair": True,
            "element_order": "Linear",
            "allow_pyramids": False,
        }

    if slenderness >= 10.0:
        size_mm = _clamp(1.2 * t_eq, 0.8, 4.0)
    else:
        size_mm = _clamp(l_char / 10.0, 1.5, 10.0)

    return {
        "category": "complex_solid",
        "method": "PatchConformingTet",
        "initial_size_mm": round(size_mm, 4),
        "defeature_size_mm": round(0.25 * size_mm, 4),
        "t_eq_mm": round(t_eq, 4),
        "slenderness": round(slenderness, 4),
        "thin_wall_max_size_mm": round(thin_wall_cap, 4),
        "prime_auto_repair": True,
        "element_order": "Linear",
        "allow_pyramids": False,
    }


def estimate_scaled_elements(
    current_elements,
    current_size_mm,
    target_size_mm,
    dimension=3,
    max_elements=MAX_EST_ELEMENTS,
):
    """Estimate element count after changing element size and enforce budget.

    Args:
        current_elements (int): Existing element count (> 0).
        current_size_mm (float): Current nominal element size in mm (> 0).
        target_size_mm (float): Proposed new element size in mm (> 0).
        dimension (int): 2 for shell meshes, 3 for solid meshes.
        max_elements (int): Upper element budget (default 2,000,000).

    Returns:
        dict: estimated_elements, exceeds_budget, recommended_size_mm.
    """
    if current_elements <= 0:
        raise ValueError("current_elements must be positive.")
    if current_size_mm <= 0.0 or target_size_mm <= 0.0:
        raise ValueError("Element sizes must be positive.")
    if dimension not in (2, 3):
        raise ValueError("dimension must be 2 (shell) or 3 (solid).")
    if max_elements <= 0:
        raise ValueError("max_elements must be positive.")

    ratio = float(current_size_mm) / float(target_size_mm)
    est = int(math.ceil(float(current_elements) * (ratio ** dimension)))
    exceeds = est > int(max_elements)

    if exceeds:
        min_scale = (float(current_elements) / float(max_elements)) ** (1.0 / dimension)
        rec_size = float(current_size_mm) * min_scale
    else:
        rec_size = float(target_size_mm)

    return {
        "estimated_elements": est,
        "exceeds_budget": exceeds,
        "recommended_size_mm": round(rec_size, 4),
    }


def compute_elem_lc(elem_type, area_or_volume, max_edge_or_face_area):
    """Compute LS-DYNA DT_ENGINE='mesh' characteristic length L_c.

    Units must be consistent:
    - Shell (Tri3, Quad4): area in mm^2, max_edge in mm -> L_c in mm.
    - Solid (Tet4, Tet10, Hex8, Wedge6): volume in mm^3, max_face_area in mm^2 -> L_c in mm.
    """
    if elem_type not in VALID_ELEM_TYPES:
        raise ValueError("Unsupported elem_type: {0}".format(elem_type))
    measure = float(area_or_volume)
    denom = float(max_edge_or_face_area)
    if measure <= 0.0 or denom <= 0.0:
        raise ValueError("area_or_volume and max_edge_or_face_area must be positive.")

    if elem_type == "Tri3":
        return (2.0 * measure) / denom
    if elem_type == "Quad4":
        return measure / denom
    if elem_type == "Tet4":
        return (3.0 * measure) / denom
    if elem_type == "Tet10":
        return 0.5 * ((3.0 * measure) / denom)
    # Hex8 and Wedge6
    return measure / denom


def compute_wave_speed(youngs_modulus_pa, density_kg_m3, poisson_ratio, is_shell=False):
    """Compute acoustic wave speed c (m/s) for shell or 3D solid elements."""
    e_val = float(youngs_modulus_pa)
    rho = float(density_kg_m3)
    nu = float(poisson_ratio)

    if e_val <= 0.0 or rho <= 0.0:
        raise ValueError("youngs_modulus_pa and density_kg_m3 must be positive.")

    if is_shell:
        if nu <= -1.0 or nu >= 1.0:
            raise ValueError("Shell poisson_ratio must be in (-1.0, 1.0).")
        return math.sqrt(e_val / (rho * (1.0 - nu * nu)))

    if nu <= -1.0 or nu >= 0.5:
        raise ValueError("Solid poisson_ratio must be in (-1.0, 0.5).")
    denom = rho * (1.0 + nu) * (1.0 - 2.0 * nu)
    return math.sqrt((e_val * (1.0 - nu)) / denom)


def estimate_cfl_dt(
    lc_mm,
    youngs_modulus_pa,
    density_kg_m3,
    poisson_ratio,
    is_shell=False,
    tssfac=DEFAULT_TSSFAC,
):
    """Estimate explicit CFL critical timestep in seconds."""
    lc_val = float(lc_mm)
    sf = float(tssfac)
    if lc_val <= 0.0:
        raise ValueError("lc_mm must be positive.")
    if sf <= 0.0 or sf > 1.0:
        raise ValueError("tssfac must be in (0.0, 1.0].")

    c_m_s = compute_wave_speed(
        youngs_modulus_pa=youngs_modulus_pa,
        density_kg_m3=density_kg_m3,
        poisson_ratio=poisson_ratio,
        is_shell=is_shell,
    )
    lc_m = lc_val * 1.0e-3
    return sf * (lc_m / c_m_s)


def classify_nbad_action(n_bad, local_threshold=DEFAULT_NBAD_LOCAL_THRESHOLD):
    """Recommend convergence SOP action from bad-element count N_bad."""
    count = int(n_bad)
    if count < 0:
        raise ValueError("n_bad must be non-negative.")
    if count == 0:
        return {
            "action": "done",
            "reason": "Zero violating elements; lock sizing and finalize report.",
        }
    if count >= int(local_threshold):
        return {
            "action": "global_resize_or_method_switch",
            "reason": (
                "N_bad ({0}) >= {1}; adjust global/body sizing or switch mesh method."
            ).format(count, int(local_threshold)),
        }
    return {
        "action": "local_fix",
        "reason": (
            "0 < N_bad ({0}) < {1}; apply local smoothing, node merging, or local defeature."
        ).format(count, int(local_threshold)),
    }


def _resolve_metric_enum(mesh_metric_type_cls, preferred_name, fallback_name=None):
    """Resolve MeshMetricType enum safely across Mechanical versions."""
    if mesh_metric_type_cls is None:
        return None, None
    if hasattr(mesh_metric_type_cls, preferred_name):
        return getattr(mesh_metric_type_cls, preferred_name), preferred_name
    if fallback_name and hasattr(mesh_metric_type_cls, fallback_name):
        return getattr(mesh_metric_type_cls, fallback_name), fallback_name
    return None, None


def _find_existing_timestep_calc(data_model):
    """Find an existing LS-DYNA TimeStepCalc object without creating a new one."""
    if data_model is None:
        return None
    try:
        candidates = data_model.GetObjectsByType(
            data_model.Project.Model.Analyses[0].GetType()
        )
    except Exception:
        candidates = []

    # Fallback: scan analysis children for TimeStepCalc
    try:
        analyses = data_model.Project.Model.Analyses
        for analysis in analyses:
            for child in getattr(analysis, "Children", []):
                name_str = str(getattr(child, "Name", ""))
                type_str = str(type(child))
                if "TimeStepCalc" in type_str or "TimeStep" in name_str:
                    return child
    except Exception:
        pass
    _ = candidates
    return None


def _read_mesh_metric_summary(mesh, metric_enum):
    """Read min/max/avg for a single MeshMetricType if supported."""
    if mesh is None or metric_enum is None:
        return None
    try:
        mesh.MeshMetric = metric_enum
        return {
            "min": float(mesh.MetricMin.Value),
            "max": float(mesh.MetricMax.Value),
            "avg": float(mesh.MetricAverage.Value),
        }
    except Exception:
        return None


def run_mesh_audit_and_cfl_report(
    ext_api=None,
    data_model=None,
    graphics=None,
    top_n_hotspots=10,
    target_cfl_s=None,
    create_if_missing=False,
    output_png_path=None,
    metric_names=None,
):
    """Run a Mechanical LS-DYNA mesh audit, hotspot ranking, and CFL summary.

    Args:
        ext_api: Mechanical ExtAPI handle (auto-resolved from globals if None).
        data_model: Mechanical DataModel handle (auto-resolved if None).
        graphics: Mechanical Graphics handle for PNG export (optional).
        top_n_hotspots (int): Number of top element-count bodies to list.
        target_cfl_s (float, optional): Target minimum CFL timestep in seconds.
        create_if_missing (bool): If False (default), only reuses an existing
            TimeStepCalc object to prevent polluting the Mechanical tree.
        output_png_path (str, optional): File path to export viewport PNG.
        metric_names (list of str, optional): MeshMetricType names to query.

    Returns:
        dict: Structured audit report.
    """
    ext_api = ext_api if ext_api is not None else globals().get("ExtAPI")
    data_model = data_model if data_model is not None else globals().get("DataModel")
    graphics = graphics if graphics is not None else globals().get("Graphics")

    if data_model is None and ext_api is not None:
        data_model = getattr(ext_api, "DataModel", None)
    if data_model is None:
        raise RuntimeError(
            "Mechanical DataModel is unavailable. Pass data_model/ext_api or run in ACT."
        )

    model = data_model.Project.Model
    mesh = model.Mesh
    geometry = model.Geometry

    total_nodes = int(getattr(mesh, "Nodes", 0))
    total_elements = int(getattr(mesh, "Elements", 0))

    # Inspect active (unsuppressed) bodies
    body_rows = []
    try:
        geo_bodies = geometry.GetChildren(
            globals().get("DataModelObjectCategory").Body, True
        )
    except Exception:
        geo_bodies = []

    for body in geo_bodies:
        if getattr(body, "Suppressed", False):
            continue
        b_name = str(getattr(body, "Name", "UnnamedBody"))
        b_elems = int(getattr(body, "Elements", 0) or 0)
        b_nodes = int(getattr(body, "Nodes", 0) or 0)
        body_rows.append(
            {
                "name": b_name,
                "elements": b_elems,
                "nodes": b_nodes,
            }
        )

    body_rows.sort(key=lambda item: item["elements"], reverse=True)
    hotspots = body_rows[: max(1, int(top_n_hotspots))]

    # Query MeshMetricType safely (handles OrthogonalQuality vs OrthogonalAngle)
    metric_cls = globals().get("MeshMetricType")
    requested_metrics = metric_names or [
        "ElementQuality",
        "AspectRatio",
        "Skewness",
        "OrthogonalQuality",
        "JacobianRatio",
        "CharacteristicLengthLSD",
    ]
    metric_results = {}
    notes = []

    for m_name in requested_metrics:
        fallback = "OrthogonalAngle" if m_name == "OrthogonalQuality" else None
        if m_name == "CharacteristicLengthLSD":
            fallback = "CharacteristicLength"
        enum_val, resolved_name = _resolve_metric_enum(metric_cls, m_name, fallback)
        if enum_val is None:
            metric_results[m_name] = {"status": "unavailable"}
            continue
        summary = _read_mesh_metric_summary(mesh, enum_val)
        metric_results[resolved_name] = summary or {"status": "unreadable"}
        if resolved_name == "CharacteristicLength" and m_name == "CharacteristicLengthLSD":
            notes.append(
                "Fell back to CharacteristicLength; note it differs from "
                "CharacteristicLengthLSD on Quad and Hex elements."
            )

    # Reuse existing TimeStepCalc by default (avoid tree pollution)
    cfl_min_s = None
    cfl_source = "not_found"
    tsc_obj = _find_existing_timestep_calc(data_model)
    if tsc_obj is None and create_if_missing and ext_api is not None:
        try:
            tsc_obj = ext_api.DataModel.CreateObject("TimeStepCalc", "LSDYNA")
            cfl_source = "created"
        except Exception:
            tsc_obj = None
    elif tsc_obj is not None:
        cfl_source = "reused_existing"

    if tsc_obj is not None:
        try:
            tsc_obj.Activate()
            tsc_obj.Import()
            raw_val = tsc_obj.Properties["Minimum CFL value"].Value
            if raw_val is not None:
                cfl_min_s = float(raw_val)
        except Exception:
            cfl_min_s = None

    cfl_pass = None
    if target_cfl_s is not None and cfl_min_s is not None:
        cfl_pass = cfl_min_s >= float(target_cfl_s)

    # Optional contour PNG export
    exported_png = None
    if output_png_path and graphics is not None:
        try:
            out_dir = os.path.dirname(os.path.abspath(output_png_path))
            if out_dir and not os.path.isdir(out_dir):
                os.makedirs(out_dir)
            graphics.ExportImage(output_png_path)
            exported_png = output_png_path
        except Exception as exc:
            notes.append("PNG export failed: {0}".format(exc))

    report = {
        "total_nodes": total_nodes,
        "total_elements": total_elements,
        "active_body_count": len(body_rows),
        "exceeds_element_budget": total_elements > MAX_EST_ELEMENTS,
        "hotspots": hotspots,
        "metrics": metric_results,
        "cfl_min_s": cfl_min_s,
        "cfl_source": cfl_source,
        "cfl_pass": cfl_pass,
        "exported_png": exported_png,
        "notes": notes,
    }

    print("=== LS-DYNA Mesh Audit & CFL Report ===")
    print("Nodes: {0} | Elements: {1} | Active Bodies: {2}".format(
        total_nodes, total_elements, len(body_rows)
    ))
    print("CFL min (s): {0} (source={1})".format(cfl_min_s, cfl_source))
    return report


def _build_cli_parser():
    parser = argparse.ArgumentParser(
        description="Offline LS-DYNA L_c and CFL timestep calculator."
    )
    parser.add_argument(
        "--elem-type",
        choices=VALID_ELEM_TYPES,
        default="Hex8",
        help="Element topology type.",
    )
    parser.add_argument(
        "--measure",
        type=float,
        required=True,
        help="Element area (mm^2 for shell) or volume (mm^3 for solid).",
    )
    parser.add_argument(
        "--max-dim",
        type=float,
        required=True,
        help="Max edge length (mm for shell) or max face area (mm^2 for solid).",
    )
    parser.add_argument(
        "--youngs-pa",
        type=float,
        default=210.0e9,
        help="Young's modulus in Pa (default: 210e9).",
    )
    parser.add_argument(
        "--density",
        type=float,
        default=7850.0,
        help="Density in kg/m^3 (default: 7850).",
    )
    parser.add_argument(
        "--poisson",
        type=float,
        default=0.30,
        help="Poisson's ratio (default: 0.30).",
    )
    parser.add_argument(
        "--tssfac",
        type=float,
        default=DEFAULT_TSSFAC,
        help="Time step scale factor (default: 0.90).",
    )
    return parser


def main():
    parser = _build_cli_parser()
    args = parser.parse_args()
    is_shell = args.elem_type in ("Tri3", "Quad4")
    lc_mm = compute_elem_lc(args.elem_type, args.measure, args.max_dim)
    dt_s = estimate_cfl_dt(
        lc_mm=lc_mm,
        youngs_modulus_pa=args.youngs_pa,
        density_kg_m3=args.density,
        poisson_ratio=args.poisson,
        is_shell=is_shell,
        tssfac=args.tssfac,
    )
    print("elem_type={0} L_c={1:.6f} mm dt={2:.6e} s ({3:.4f} us)".format(
        args.elem_type, lc_mm, dt_s, dt_s * 1.0e6
    ))


if __name__ == "__main__":
    main()
