"""Read-only 6-Gate pre-export auditor for ANSYS Mechanical LS-DYNA shock models.

Provides pure evaluation functions that run without ANSYS for unit testing,
plus a read-only CLI that connects to a live PyMechanical gRPC session.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

STANDARD_GRAVITY_M_S2 = 9.80665

# (max_weight_kg_inclusive, peak_g, vc_ips)
SW_SHOCK_TIERS = (
    (9.0, 50.0, 180.0),
    (16.0, 40.0, 167.0),
    (23.0, 40.0, 152.0),
    (40.0, 35.0, 152.0),
    (70.0, 35.0, 136.0),
    (90.0, 25.0, 118.0),
    (float("inf"), 20.0, 96.0),
)

REQUIRED_SECTION_TOKENS = (
    "scr_shell_ex16",
    "scr_tetra_ex10",
    "scr_hex_ex-2",
)
RUBBER_SECTION_TOKEN = "scr_rubber_tetra_ex13"
LEGACY_HEX_SECTION_TOKENS = ("scr_hex_ex10", "scr_hex_ex2")
ABNORMAL_BODY_MASS_KG = 1.0e5

_STATUS_RANK = {"PASS": 0, "WARN": 1, "FAIL": 2}


def _worst_status(*statuses: str) -> str:
    return max(statuses, key=lambda s: _STATUS_RANK.get(s, 2))


def _make_gate(name: str, status: str, findings: list[str], metrics: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": name,
        "status": status,
        "findings": findings,
        "metrics": metrics,
    }


def _eval_g0_unit_and_naming(snapshot: dict[str, Any], expected_unit: str = "") -> dict[str, Any]:
    unit_system = str(snapshot.get("unit_system") or "").strip()
    object_names = [str(n) for n in snapshot.get("object_names", [])]

    upper_scr_names = [n for n in object_names if n.startswith("Scr_")]
    lower_scr_names = [n for n in object_names if n.startswith("scr_")]

    findings: list[str] = []
    status = "PASS"

    if not unit_system:
        status = "FAIL"
        findings.append("Active unit system is missing or unreadable from Mechanical session.")

    metrics: dict[str, Any] = {
        "unit_system": unit_system,
        "upper_scr_count": len(upper_scr_names),
        "lower_scr_count": len(lower_scr_names),
    }
    if expected_unit:
        metrics["expected_unit"] = expected_unit

    return _make_gate("unit_and_naming", status, findings, metrics)


def _eval_g1_material_assignment(snapshot: dict[str, Any]) -> dict[str, Any]:
    empty_count = int(snapshot.get("empty_material_count", 0))
    default_steel_count = int(snapshot.get("struct_steel_default_count", 0))
    unique_count = int(snapshot.get("unique_material_count", 0))
    net_weight_kg = snapshot.get("net_weight_kg")
    max_body_mass_kg = snapshot.get("max_body_mass_kg")
    abnormal_mass_body_count = int(snapshot.get("abnormal_mass_body_count", 0))

    findings: list[str] = []
    status = "PASS"

    if empty_count > 0:
        status = "FAIL"
        findings.append(
            "Found {0} active body(ies) with empty/unassigned material.".format(empty_count)
        )
    if default_steel_count > 0:
        status = "FAIL"
        findings.append(
            "Found {0} active body(ies) still assigned default Structural Steel.".format(
                default_steel_count
            )
        )

    if abnormal_mass_body_count > 0 or (
        max_body_mass_kg is not None and float(max_body_mass_kg) > ABNORMAL_BODY_MASS_KG
    ):
        status = "FAIL"
        findings.append(
            "Abnormal single-body mass spike detected (max_body_mass_kg={0}, threshold={1} kg); "
            "verify material density units.".format(
                max_body_mass_kg if max_body_mass_kg is not None else ">threshold",
                ABNORMAL_BODY_MASS_KG,
            )
        )
    elif net_weight_kg is not None and float(net_weight_kg) > ABNORMAL_BODY_MASS_KG:
        status = "FAIL"
        findings.append(
            "Abnormal total net mass spike detected (net_weight_kg={0} > {1} kg); "
            "verify material density units.".format(float(net_weight_kg), ABNORMAL_BODY_MASS_KG)
        )

    metrics: dict[str, Any] = {
        "empty_material_count": empty_count,
        "struct_steel_default_count": default_steel_count,
        "unique_material_count": unique_count,
        "abnormal_mass_body_count": abnormal_mass_body_count,
    }
    if net_weight_kg is not None:
        metrics["net_weight_kg"] = float(net_weight_kg)
    if max_body_mass_kg is not None:
        metrics["max_body_mass_kg"] = float(max_body_mass_kg)

    return _make_gate("material_assignment", status, findings, metrics)


def _eval_g2_contact_creation(snapshot: dict[str, Any]) -> dict[str, Any]:
    contacts_total = int(snapshot.get("contacts_total", 0))
    connect_ns_count = int(snapshot.get("connect_ns_count", 0))
    expected_ns = contacts_total * 2
    ns_diff = connect_ns_count - expected_ns

    findings: list[str] = []
    status = "PASS"

    if contacts_total <= 0:
        status = "FAIL"
        findings.append("No contact regions found (contacts_total == 0).")
    elif connect_ns_count > expected_ns:
        status = _worst_status(status, "WARN")
        findings.append(
            "Connect named selections ({0}) exceed contacts_total * 2 ({1}); "
            "unpaired NS may exist.".format(connect_ns_count, expected_ns)
        )

    return _make_gate(
        "contact_creation",
        status,
        findings,
        {
            "contacts_total": contacts_total,
            "connect_ns_count": connect_ns_count,
            "expected_connect_ns": expected_ns,
            "connect_ns_diff": ns_diff,
        },
    )


def _eval_g3_connection_check(snapshot: dict[str, Any]) -> dict[str, Any]:
    remote_points_total = int(snapshot.get("remote_points_total", 0))
    joints_total = int(snapshot.get("joints_total", 0))
    under_defined_joints = int(snapshot.get("under_defined_joints", 0))
    over_defined_joints = int(snapshot.get("over_defined_joints", 0))
    scr_ns_count = int(snapshot.get("scr_ns_count", 0))

    findings: list[str] = []
    status = "PASS"

    if remote_points_total <= 0 and joints_total <= 0:
        status = "FAIL"
        findings.append("No remote points or joints found (both are 0).")
    if under_defined_joints > 0:
        status = "FAIL"
        findings.append("Found {0} under-defined joint(s).".format(under_defined_joints))
    if over_defined_joints > 0:
        status = "FAIL"
        findings.append("Found {0} over-defined joint(s).".format(over_defined_joints))

    has_unconstrained_metric = (
        "unconstrained_body_count" in snapshot and snapshot.get("unconstrained_body_count") is not None
    )
    metrics: dict[str, Any] = {
        "remote_points_total": remote_points_total,
        "joints_total": joints_total,
        "under_defined_joints": under_defined_joints,
        "over_defined_joints": over_defined_joints,
        "scr_ns_count": scr_ns_count,
    }
    if has_unconstrained_metric:
        unconstrained_body_count = int(snapshot.get("unconstrained_body_count", 0))
        unconstrained_body_samples = [
            str(name) for name in (snapshot.get("unconstrained_body_samples") or [])
        ]
        body_interaction_frictionless = bool(snapshot.get("body_interaction_frictionless", True))
        metrics["unconstrained_body_count"] = unconstrained_body_count
        metrics["unconstrained_body_samples"] = unconstrained_body_samples[:5]
        metrics["body_interaction_frictionless"] = body_interaction_frictionless
        if unconstrained_body_count > 0 and body_interaction_frictionless:
            status = "FAIL"
            sample_list = ", ".join(unconstrained_body_samples[:5])
            if sample_list:
                findings.append(
                    "Found {0} unconstrained non-fixture body(ies) under Frictionless "
                    "Body Interaction (floating body risk): {1}.".format(
                        unconstrained_body_count, sample_list
                    )
                )
            else:
                findings.append(
                    "Found {0} unconstrained non-fixture body(ies) under Frictionless "
                    "Body Interaction (floating body risk).".format(unconstrained_body_count)
                )

    if status != "FAIL" and remote_points_total != scr_ns_count:
        status = _worst_status(status, "WARN")
        findings.append(
            "Remote point count ({0}) does not match Scr/scr named selection count ({1}).".format(
                remote_points_total, scr_ns_count
            )
        )

    return _make_gate("connection_check", status, findings, metrics)


def _eval_g4_mesh_settings(snapshot: dict[str, Any]) -> dict[str, Any]:
    nodes = int(snapshot.get("nodes", 0))
    elements = int(snapshot.get("elements", 0))
    element_order = str(snapshot.get("element_order") or "")
    automatic_method_count = int(snapshot.get("automatic_method_count", 0))
    under_defined_mesh_controls = int(snapshot.get("under_defined_mesh_controls", 0))
    active_bodies = int(snapshot.get("active_bodies", 0))

    findings: list[str] = []
    status = "PASS"

    if nodes <= 0 or elements <= 0:
        status = "FAIL"
        findings.append("Mesh is empty or ungenerated (nodes={0}, elements={1}).".format(nodes, elements))
    if element_order != "Linear":
        status = "FAIL"
        findings.append(
            "Element order must be 'Linear' for LS-DYNA explicit shock, got '{0}'.".format(
                element_order or "<empty>"
            )
        )
    if under_defined_mesh_controls > 0:
        status = "FAIL"
        findings.append(
            "Found {0} under-defined AutomaticMethod mesh control(s).".format(
                under_defined_mesh_controls
            )
        )

    if status != "FAIL" and automatic_method_count < active_bodies:
        status = _worst_status(status, "WARN")
        findings.append(
            "Automatic mesh method count ({0}) is less than active bodies ({1}).".format(
                automatic_method_count, active_bodies
            )
        )

    return _make_gate(
        "mesh_settings",
        status,
        findings,
        {
            "nodes": nodes,
            "elements": elements,
            "element_order": element_order,
            "automatic_method_count": automatic_method_count,
            "under_defined_mesh_controls": under_defined_mesh_controls,
            "active_bodies": active_bodies,
        },
    )


def _eval_g5_section_assignment(snapshot: dict[str, Any]) -> dict[str, Any]:
    surface_bodies = int(snapshot.get("surface_bodies", 0))
    thickness_nonzero = int(snapshot.get("surface_thickness_nonzero_count", 0))
    section_names = [str(n) for n in snapshot.get("section_names", [])]
    section_names_lower = [n.lower() for n in section_names]

    found_required = [
        token for token in REQUIRED_SECTION_TOKENS if any(token in name for name in section_names_lower)
    ]
    has_rubber_tetra = any(RUBBER_SECTION_TOKEN in name for name in section_names_lower)
    legacy_found = [
        token for token in LEGACY_HEX_SECTION_TOKENS if any(token in name for name in section_names_lower)
    ]
    has_legacy_hex = bool(legacy_found)
    has_current_hex = "scr_hex_ex-2" in found_required

    findings: list[str] = []
    status = "PASS"

    if surface_bodies > 0 and thickness_nonzero < surface_bodies:
        status = "FAIL"
        findings.append(
            "Surface bodies with nonzero thickness ({0}) < total surface bodies ({1}).".format(
                thickness_nonzero, surface_bodies
            )
        )

    if not found_required and not has_rubber_tetra and not has_legacy_hex:
        status = "FAIL"
        findings.append(
            "Missing LS-DYNA Section objects ({0}).".format(", ".join(REQUIRED_SECTION_TOKENS))
        )
    elif has_legacy_hex and not has_current_hex:
        status = _worst_status(status, "WARN")
        findings.append(
            "Legacy section(s) '{0}' detected; current ACT default is 'scr_hex_ex-2'.".format(
                ", ".join(legacy_found)
            )
        )

    return _make_gate(
        "section_assignment",
        status,
        findings,
        {
            "surface_bodies": surface_bodies,
            "surface_thickness_nonzero_count": thickness_nonzero,
            "section_names": section_names,
            "matched_required_sections": found_required,
            "has_rubber_tetra_ex13": has_rubber_tetra,
            "has_legacy_hex_ex10": has_legacy_hex,
        },
    )


def _eval_g6_constraint_and_load(snapshot: dict[str, Any]) -> dict[str, Any]:
    init_vels = snapshot.get("initial_velocities", [])
    vels = snapshot.get("velocities", [])

    active_init = [v for v in init_vels if not bool(v.get("suppressed", False))]
    active_vel = [v for v in vels if not bool(v.get("suppressed", False))]

    findings: list[str] = []
    status = "PASS"

    if not init_vels and not vels:
        status = "FAIL"
        findings.append("No shock load objects (Initial Velocity or Velocity) found.")
    else:
        if len(active_init) != 1:
            status = "FAIL"
            findings.append(
                "Expected exactly 1 active Scr_Initial_vel_* load, found {0}.".format(
                    len(active_init)
                )
            )
        if len(active_vel) != 1:
            status = "FAIL"
            findings.append(
                "Expected exactly 1 active Scr_Velocity_* load, found {0}.".format(
                    len(active_vel)
                )
            )

    return _make_gate(
        "constraint_and_load",
        status,
        findings,
        {
            "initial_velocity_total": len(init_vels),
            "initial_velocity_active": len(active_init),
            "velocity_total": len(vels),
            "velocity_active": len(active_vel),
        },
    )


def evaluate_pre_export_gates(
    snapshot: dict[str, Any], expected_unit: str = "StandardNMM"
) -> dict[str, Any]:
    """Evaluate G0-G6 pre-export audit gates from a read-only model snapshot."""
    gates = {
        "G0": _eval_g0_unit_and_naming(snapshot, expected_unit),
        "G1": _eval_g1_material_assignment(snapshot),
        "G2": _eval_g2_contact_creation(snapshot),
        "G3": _eval_g3_connection_check(snapshot),
        "G4": _eval_g4_mesh_settings(snapshot),
        "G5": _eval_g5_section_assignment(snapshot),
        "G6": _eval_g6_constraint_and_load(snapshot),
    }

    counts = {"PASS": 0, "WARN": 0, "FAIL": 0}
    overall_status = "PASS"
    for gate in gates.values():
        g_status = gate["status"]
        counts[g_status] = counts.get(g_status, 0) + 1
        overall_status = _worst_status(overall_status, g_status)

    return {
        "expected_unit": expected_unit,
        "overall_status": overall_status,
        "counts": counts,
        "gates": gates,
    }


def calculate_sw_shock_params(weight_kg: float) -> dict[str, float]:
    """Calculate square-wave shock parameters from the 7-tier weight table."""
    weight = float(weight_kg)
    if weight <= 0.0:
        raise ValueError("weight_kg must be strictly positive, got {0}".format(weight_kg))

    for max_weight, peak_g, vc_ips in SW_SHOCK_TIERS:
        if weight <= max_weight:
            vc_mm_s = vc_ips * 25.4
            duration_s = (vc_ips * 2.54 / 100.0) / peak_g / STANDARD_GRAVITY_M_S2
            return {
                "weight_kg": weight,
                "G": peak_g,
                "vc_ips": vc_ips,
                "vc_mm_s": vc_mm_s,
                "duration_s": duration_s,
            }

    raise RuntimeError("Shock tier lookup failed for weight_kg={0}".format(weight_kg))


_READONLY_SNAPSHOT_IRONPY = r"""
import json

model = ExtAPI.DataModel.Project.Model
dm = ExtAPI.DataModel

unit_system = ""
try:
    unit_system = str(ExtAPI.Application.ActiveUnitSystem)
except Exception:
    try:
        unit_system = str(model.CurrentUnitSystem)
    except Exception:
        unit_system = ""

def _safe_str(obj):
    try:
        return str(obj)
    except Exception:
        return ""

def _is_suppressed(obj):
    try:
        return bool(obj.Suppressed)
    except Exception:
        return False

def _to_kg(mass_obj):
    if mass_obj is None:
        return 0.0
    try:
        val = float(mass_obj.Value)
        unit = _safe_str(mass_obj.Unit).strip().strip("[]").lower()
        if unit == "g":
            return val / 1000.0
        if unit == "t" or unit == "tonne":
            return val * 1000.0
        return val
    except Exception:
        return 0.0

object_names = []
def _collect_names(node):
    try:
        n = _safe_str(node.Name)
        if n:
            object_names.append(n)
    except Exception:
        pass
    try:
        for ch in node.Children:
            _collect_names(ch)
    except Exception:
        pass

_collect_names(model)

def _get_objects_safe(cat_name):
    try:
        cat = getattr(DataModelObjectCategory, cat_name, None)
        if cat is None:
            return []
        return list(dm.GetObjectsByType(cat))
    except Exception:
        return []

bodies = _get_objects_safe("Body")
active_bodies = 0
surface_bodies = 0
surface_thickness_nonzero_count = 0
empty_material_count = 0
struct_steel_default_count = 0
unique_materials = set()
net_weight_kg = 0.0
max_body_mass_kg = 0.0
abnormal_mass_body_count = 0

for b in bodies:
    if _is_suppressed(b):
        continue
    active_bodies += 1
    b_name = _safe_str(b.Name).lower()
    mat = _safe_str(b.Material).strip()
    if not mat:
        empty_material_count += 1
    else:
        unique_materials.add(mat)
        if mat.lower() == "structural steel":
            struct_steel_default_count += 1

    is_surface = False
    try:
        geo_body = b.GetGeoBody()
        if geo_body is not None:
            btype = _safe_str(geo_body.BodyType).lower()
            if "surface" in btype or "sheet" in btype:
                is_surface = True
    except Exception:
        pass
    if is_surface:
        surface_bodies += 1
        try:
            t_val = float(b.Thickness.Value)
            if t_val > 0.0:
                surface_thickness_nonzero_count += 1
        except Exception:
            pass

    body_mass_kg = 0.0
    try:
        body_mass_kg = _to_kg(b.Mass)
    except Exception:
        body_mass_kg = 0.0
    if body_mass_kg > max_body_mass_kg:
        max_body_mass_kg = body_mass_kg
    if body_mass_kg > 1.0e5:
        abnormal_mass_body_count += 1
    if "fixture" not in b_name:
        net_weight_kg += body_mass_kg

contacts = _get_objects_safe("ContactRegion")
contacts_total = len([c for c in contacts if not _is_suppressed(c)])

named_selections = _get_objects_safe("NamedSelection")
connect_ns_count = 0
scr_ns_count = 0
for ns in named_selections:
    if _is_suppressed(ns):
        continue
    ns_name = _safe_str(ns.Name)
    ns_lower = ns_name.lower()
    if ns_lower.startswith("connect_") or ns_lower.startswith("connect "):
        connect_ns_count += 1
    if ns_lower.startswith("scr_"):
        scr_ns_count += 1

nodes = 0
elements = 0
element_order = ""
try:
    nodes = int(model.Mesh.Nodes)
except Exception:
    pass
try:
    elements = int(model.Mesh.Elements)
except Exception:
    pass
try:
    element_order = _safe_str(model.Mesh.ElementOrder)
except Exception:
    pass

methods = _get_objects_safe("AutomaticMethod")
automatic_method_count = 0
under_defined_mesh_controls = 0
for m in methods:
    if _is_suppressed(m):
        continue
    state = ""
    try:
        state = _safe_str(m.ObjectState).lower()
    except Exception:
        pass
    if "underdefined" in state:
        under_defined_mesh_controls += 1
    else:
        automatic_method_count += 1

remote_points = _get_objects_safe("RemotePoint")
remote_points_total = len([rp for rp in remote_points if not _is_suppressed(rp)])

joints = _get_objects_safe("Joint")
joints_total = 0
under_defined_joints = 0
over_defined_joints = 0
for j in joints:
    if _is_suppressed(j):
        continue
    joints_total += 1
    try:
        state = _safe_str(j.ObjectState).lower()
        if "underdefined" in state:
            under_defined_joints += 1
        elif "overdefined" in state:
            over_defined_joints += 1
    except Exception:
        pass

section_names = []
seen_sec = set()
for n in object_names:
    nl = n.lower()
    if (
        "scr_shell_ex" in nl
        or "scr_tetra_ex" in nl
        or "scr_rubber_tetra_ex" in nl
        or "scr_hex_ex" in nl
    ) and n not in seen_sec:
        seen_sec.add(n)
        section_names.append(n)

geo_id_to_body_key = {}
non_fixture_bodies = []
for b in bodies:
    if _is_suppressed(b):
        continue
    b_name = _safe_str(b.Name)
    try:
        b_key = b.ObjectId
    except Exception:
        b_key = id(b)
    if "fixture" not in b_name.lower():
        non_fixture_bodies.append((b_key, b_name))
    try:
        geo_body = b.GetGeoBody()
        if geo_body is not None:
            try:
                geo_id_to_body_key[geo_body.Id] = b_key
            except Exception:
                pass
            for attr in ("Faces", "Edges", "Vertices"):
                try:
                    for ent in getattr(geo_body, attr):
                        geo_id_to_body_key[ent.Id] = b_key
                except Exception:
                    pass
    except Exception:
        pass

constrained_body_keys = set()
def _mark_location(loc):
    if loc is None:
        return
    try:
        for ent_id in loc.Ids:
            b_key = geo_id_to_body_key.get(ent_id)
            if b_key is not None:
                constrained_body_keys.add(b_key)
    except Exception:
        pass

for c in contacts:
    if _is_suppressed(c):
        continue
    for attr in ("SourceLocation", "TargetLocation"):
        try:
            _mark_location(getattr(c, attr, None))
        except Exception:
            pass

for rp in remote_points:
    if _is_suppressed(rp):
        continue
    try:
        _mark_location(getattr(rp, "Location", None))
    except Exception:
        pass

for j in joints:
    if _is_suppressed(j):
        continue
    for attr in ("ReferenceLocation", "MobileLocation"):
        try:
            _mark_location(getattr(j, attr, None))
        except Exception:
            pass

unconstrained_body_samples = []
for b_key, b_name in non_fixture_bodies:
    if b_key not in constrained_body_keys:
        unconstrained_body_samples.append(b_name)
unconstrained_body_count = len(unconstrained_body_samples)

body_interaction_frictionless = False
for bi in _get_objects_safe("BodyInteraction"):
    if _is_suppressed(bi):
        continue
    ctype = ""
    try:
        ctype = _safe_str(bi.ContactType).lower()
    except Exception:
        pass
    if "frictionless" in ctype:
        body_interaction_frictionless = True
        break
    if "frictional" in ctype:
        try:
            if float(bi.FrictionCoefficient.Value) == 0.0:
                body_interaction_frictionless = True
                break
        except Exception:
            pass

initial_velocities = []
velocities = []
seen_load_ids = set()

def _record_load(item, target):
    oid = None
    try:
        oid = item.ObjectId
    except Exception:
        oid = id(item)
    if oid in seen_load_ids:
        return
    seen_load_ids.add(oid)
    target.append({"name": _safe_str(item.Name), "suppressed": _is_suppressed(item)})

for obj_list, target, prefix in (
    (_get_objects_safe("InitialVelocity"), initial_velocities, "scr_initial_vel_"),
    (_get_objects_safe("Velocity"), velocities, "scr_velocity_"),
):
    for item in obj_list:
        if _safe_str(item.Name).lower().startswith(prefix):
            _record_load(item, target)

def _walk_analysis_loads(node):
    try:
        name = _safe_str(node.Name)
        nl = name.lower()
        if nl.startswith("scr_initial_vel_"):
            _record_load(node, initial_velocities)
        elif nl.startswith("scr_velocity_"):
            _record_load(node, velocities)
    except Exception:
        pass
    try:
        for ch in node.Children:
            _walk_analysis_loads(ch)
    except Exception:
        pass

for a in model.Analyses:
    _walk_analysis_loads(a)

snapshot = {
    "unit_system": unit_system,
    "object_names": object_names,
    "empty_material_count": empty_material_count,
    "struct_steel_default_count": struct_steel_default_count,
    "unique_material_count": len(unique_materials),
    "net_weight_kg": round(net_weight_kg, 6),
    "max_body_mass_kg": round(max_body_mass_kg, 6),
    "abnormal_mass_body_count": abnormal_mass_body_count,
    "active_bodies": active_bodies,
    "surface_bodies": surface_bodies,
    "surface_thickness_nonzero_count": surface_thickness_nonzero_count,
    "contacts_total": contacts_total,
    "connect_ns_count": connect_ns_count,
    "nodes": nodes,
    "elements": elements,
    "element_order": element_order,
    "automatic_method_count": automatic_method_count,
    "under_defined_mesh_controls": under_defined_mesh_controls,
    "remote_points_total": remote_points_total,
    "joints_total": joints_total,
    "under_defined_joints": under_defined_joints,
    "over_defined_joints": over_defined_joints,
    "unconstrained_body_count": unconstrained_body_count,
    "unconstrained_body_samples": unconstrained_body_samples[:20],
    "body_interaction_frictionless": body_interaction_frictionless,
    "scr_ns_count": scr_ns_count,
    "section_names": section_names,
    "initial_velocities": initial_velocities,
    "velocities": velocities,
}

json.dumps(snapshot)
"""


def collect_live_snapshot(port: int) -> dict[str, Any]:
    """Connect read-only to a PyMechanical gRPC session and extract a snapshot."""
    from ansys.mechanical.core import connect_to_mechanical

    mc = connect_to_mechanical(port=port)
    raw = mc.run_python_script(_READONLY_SNAPSHOT_IRONPY)
    if not raw or not str(raw).strip():
        raise RuntimeError("Empty snapshot response from Mechanical on port {0}".format(port))
    return json.loads(str(raw).strip())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only 6-Gate pre-export audit for ANSYS Mechanical LS-DYNA shock models."
    )
    parser.add_argument("--port", type=int, required=True, help="PyMechanical gRPC port.")
    parser.add_argument(
        "--expected-unit",
        default="StandardNMM",
        help="Optional reference unit system label (informational only; G0 records active unit).",
    )
    args = parser.parse_args(argv)

    snapshot = collect_live_snapshot(args.port)
    report = evaluate_pre_export_gates(snapshot, expected_unit=args.expected_unit)
    report["port"] = args.port

    net_weight_kg = snapshot.get("net_weight_kg")
    if net_weight_kg is not None and float(net_weight_kg) > 0.0:
        report["shock_params"] = calculate_sw_shock_params(float(net_weight_kg))

    sys.stdout.write(json.dumps(report, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
