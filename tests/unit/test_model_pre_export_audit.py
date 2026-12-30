"""Unit tests for the read-only 6-Gate LS-DYNA shock model pre-export auditor."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SCRIPT_PATH = (
    Path(__file__).resolve().parents[2]
    / "agents"
    / "skills"
    / "structural-mechanics"
    / "shock-analysis-workflow"
    / "scripts"
    / "model_pre_export_audit.py"
)


def _load_audit_module():
    spec = importlib.util.spec_from_file_location("model_pre_export_audit", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def audit():
    return _load_audit_module()


def _golden_snapshot() -> dict:
    return {
        "unit_system": "StandardNMM",
        "object_names": [
            "Scr_PCB_Top",
            "Scr_Chassis_Bot",
            "Scr_Initial_vel_Z+",
            "Scr_Velocity_Z+",
        ],
        "empty_material_count": 0,
        "struct_steel_default_count": 0,
        "unique_material_count": 4,
        "net_weight_kg": 12.5,
        "active_bodies": 10,
        "surface_bodies": 4,
        "surface_thickness_nonzero_count": 4,
        "contacts_total": 6,
        "connect_ns_count": 12,
        "nodes": 45000,
        "elements": 38000,
        "element_order": "Linear",
        "automatic_method_count": 10,
        "remote_points_total": 4,
        "joints_total": 4,
        "under_defined_joints": 0,
        "over_defined_joints": 0,
        "scr_ns_count": 4,
        "section_names": ["scr_shell_ex16", "scr_tetra_ex10", "scr_hex_ex-2"],
        "initial_velocities": [
            {"name": "Scr_Initial_vel_Z+", "suppressed": False},
            {"name": "Scr_Initial_vel_Z-", "suppressed": True},
        ],
        "velocities": [
            {"name": "Scr_Velocity_Z+", "suppressed": False},
            {"name": "Scr_Velocity_Z-", "suppressed": True},
        ],
    }


def test_golden_snapshot_passes_all_gates(audit):
    """Given a compliant model snapshot, When auditing gates, Then G0-G6 all PASS."""
    result = audit.evaluate_pre_export_gates(_golden_snapshot(), expected_unit="StandardNMM")

    assert result["overall_status"] == "PASS"
    assert result["counts"] == {"PASS": 7, "WARN": 0, "FAIL": 0}
    for gate_id in ("G0", "G1", "G2", "G3", "G4", "G5", "G6"):
        assert result["gates"][gate_id]["status"] == "PASS"
    assert result["gates"]["G3"]["name"] == "connection_check"
    assert result["gates"]["G4"]["name"] == "mesh_settings"


def test_port_10000_simulated_snapshot_catches_all_failures(audit):
    """Given an unconfigured port-10000 style snapshot, When auditing, Then G0-G6 all FAIL."""
    snapshot = {
        "unit_system": "",
        "object_names": [],
        "empty_material_count": 3,
        "struct_steel_default_count": 5,
        "unique_material_count": 1,
        "net_weight_kg": 0.0,
        "active_bodies": 8,
        "surface_bodies": 2,
        "surface_thickness_nonzero_count": 0,
        "contacts_total": 0,
        "connect_ns_count": 0,
        "nodes": 0,
        "elements": 0,
        "element_order": "Quadratic",
        "automatic_method_count": 0,
        "remote_points_total": 0,
        "joints_total": 0,
        "under_defined_joints": 2,
        "over_defined_joints": 1,
        "scr_ns_count": 4,
        "section_names": [],
        "initial_velocities": [],
        "velocities": [],
    }

    result = audit.evaluate_pre_export_gates(snapshot, expected_unit="StandardNMM")

    assert result["overall_status"] == "FAIL"
    assert result["counts"]["FAIL"] == 7
    for gate_id in ("G0", "G1", "G2", "G3", "G4", "G5", "G6"):
        assert result["gates"][gate_id]["status"] == "FAIL"
        assert result["gates"][gate_id]["findings"]


def test_port_10001_simulated_snapshot_reports_expected_warnings(audit):
    """Given a legacy port-10001 style snapshot, When auditing, Then expected WARNs are raised."""
    snapshot = _golden_snapshot()
    snapshot["object_names"] = [
        "Scr_PCB_Top",
        "scr_pcb_bot",
        "Scr_Initial_vel_Z+",
        "scr_velocity_z+",
    ]
    snapshot["connect_ns_count"] = 16  # exceeds contacts_total * 2 (12)
    snapshot["automatic_method_count"] = 6  # less than active_bodies (10)
    snapshot["scr_ns_count"] = 6  # differs from remote_points_total (4)
    snapshot["section_names"] = ["scr_shell_ex16", "scr_tetra_ex10", "scr_hex_ex10"]

    result = audit.evaluate_pre_export_gates(snapshot, expected_unit="StandardNMM")

    assert result["overall_status"] == "WARN"
    assert result["counts"]["FAIL"] == 0
    assert result["gates"]["G0"]["status"] == "PASS"
    assert result["gates"]["G0"]["findings"] == []
    assert result["gates"]["G2"]["status"] == "WARN"
    assert any("unpaired" in f.lower() for f in result["gates"]["G2"]["findings"])
    assert result["gates"]["G3"]["name"] == "connection_check"
    assert result["gates"]["G3"]["status"] == "WARN"
    assert result["gates"]["G4"]["name"] == "mesh_settings"
    assert result["gates"]["G4"]["status"] == "WARN"
    assert result["gates"]["G5"]["status"] == "WARN"
    assert any("scr_hex_ex-2" in f for f in result["gates"]["G5"]["findings"])
    assert result["gates"]["G6"]["status"] == "PASS"


def test_g6_fails_when_multiple_active_loads_exist(audit):
    """Given two active Scr_Velocity_* loads, When auditing G6, Then status is FAIL."""
    snapshot = _golden_snapshot()
    snapshot["velocities"] = [
        {"name": "Scr_Velocity_Z+", "suppressed": False},
        {"name": "Scr_Velocity_Z-", "suppressed": False},
    ]

    result = audit.evaluate_pre_export_gates(snapshot)

    assert result["gates"]["G6"]["status"] == "FAIL"
    assert result["overall_status"] == "FAIL"


def test_g5_fails_when_surface_thickness_missing(audit):
    """Given surface bodies with zero thickness, When auditing G5, Then status is FAIL."""
    snapshot = _golden_snapshot()
    snapshot["surface_bodies"] = 5
    snapshot["surface_thickness_nonzero_count"] = 3

    result = audit.evaluate_pre_export_gates(snapshot)

    assert result["gates"]["G5"]["status"] == "FAIL"


@pytest.mark.parametrize(
    ("weight_kg", "expected_g", "expected_vc_ips"),
    [
        (0.5, 50.0, 180.0),
        (9.0, 50.0, 180.0),
        (9.01, 40.0, 167.0),
        (16.0, 40.0, 167.0),
        (16.01, 40.0, 152.0),
        (23.0, 40.0, 152.0),
        (23.01, 35.0, 152.0),
        (40.0, 35.0, 152.0),
        (40.01, 35.0, 136.0),
        (70.0, 35.0, 136.0),
        (70.01, 25.0, 118.0),
        (90.0, 25.0, 118.0),
        (90.01, 20.0, 96.0),
        (120.0, 20.0, 96.0),
    ],
)
def test_calculate_sw_shock_params_seven_tiers(audit, weight_kg, expected_g, expected_vc_ips):
    """Given weights across all 7 tier boundaries, When calculating, Then params match spec."""
    params = audit.calculate_sw_shock_params(weight_kg)

    assert params["G"] == expected_g
    assert params["vc_ips"] == expected_vc_ips
    assert params["vc_mm_s"] == pytest.approx(expected_vc_ips * 25.4, rel=1e-9)
    expected_duration = (expected_vc_ips * 2.54 / 100.0) / expected_g / 9.80665
    assert params["duration_s"] == pytest.approx(expected_duration, rel=1e-9)


def test_calculate_sw_shock_params_rejects_non_positive_weight(audit):
    """Given zero or negative weight, When calculating shock params, Then ValueError is raised."""
    with pytest.raises(ValueError):
        audit.calculate_sw_shock_params(0.0)
    with pytest.raises(ValueError):
        audit.calculate_sw_shock_params(-5.0)


def test_g3_fails_on_unconstrained_bodies_under_frictionless(audit):
    """Given unconstrained non-fixture bodies with Frictionless BI, G3 FAILs with samples."""
    snapshot = _golden_snapshot()
    snapshot["unconstrained_body_count"] = 6
    snapshot["unconstrained_body_samples"] = [
        "Bracket_A",
        "Bracket_B",
        "Bracket_C",
        "Bracket_D",
        "Bracket_E",
        "Bracket_F",
    ]
    snapshot["body_interaction_frictionless"] = True

    result = audit.evaluate_pre_export_gates(snapshot)

    assert result["gates"]["G3"]["name"] == "connection_check"
    assert result["gates"]["G3"]["status"] == "FAIL"
    assert result["overall_status"] == "FAIL"
    findings_text = " ".join(result["gates"]["G3"]["findings"])
    assert "6" in findings_text
    for sample in ("Bracket_A", "Bracket_B", "Bracket_C", "Bracket_D", "Bracket_E"):
        assert sample in findings_text
    assert "Bracket_F" not in findings_text


def test_g3_passes_when_zero_unconstrained_bodies(audit):
    """Given zero unconstrained bodies under Frictionless BI, When auditing G3, Then PASS."""
    snapshot = _golden_snapshot()
    snapshot["unconstrained_body_count"] = 0
    snapshot["unconstrained_body_samples"] = []
    snapshot["body_interaction_frictionless"] = True

    result = audit.evaluate_pre_export_gates(snapshot)

    assert result["gates"]["G3"]["name"] == "connection_check"
    assert result["gates"]["G3"]["status"] == "PASS"
    assert result["overall_status"] == "PASS"


def test_g1_snapshot_to_kg_strips_bracketed_units(audit):
    """Given bracketed unit strings like '[kg]', '[g]', '[t]', _to_kg converts accurately."""
    assert '.strip("[]")' in audit._READONLY_SNAPSHOT_IRONPY

    # Extract and execute _safe_str and _to_kg helpers from the embedded snapshot script
    script_src = audit._READONLY_SNAPSHOT_IRONPY
    start = script_src.index("def _safe_str(")
    end = script_src.index("object_names = []")
    ns: dict = {}
    exec(script_src[start:end], ns)
    to_kg = ns["_to_kg"]

    class _MassObj:
        def __init__(self, value, unit):
            self.Value = value
            self.Unit = unit

    assert to_kg(_MassObj(12.5, "[kg]")) == pytest.approx(12.5)
    assert to_kg(_MassObj(2500.0, "[g]")) == pytest.approx(2.5)
    assert to_kg(_MassObj(0.015, "[t]")) == pytest.approx(15.0)
    assert to_kg(_MassObj(0.02, " [tonne] ")) == pytest.approx(20.0)


def test_g1_fails_on_abnormal_single_body_mass_spike(audit):
    """Given a single-body mass spike > 1e5 kg, When auditing G1, Then status is FAIL."""
    snapshot = _golden_snapshot()
    snapshot["max_body_mass_kg"] = 2.5e5
    snapshot["abnormal_mass_body_count"] = 1

    result = audit.evaluate_pre_export_gates(snapshot)

    assert result["gates"]["G1"]["status"] == "FAIL"
    assert result["overall_status"] == "FAIL"
    assert any("mass spike" in f.lower() for f in result["gates"]["G1"]["findings"])


def test_g4_fails_on_under_defined_automatic_method(audit):
    """Given UnderDefined AutomaticMethod controls, When auditing G4, Then status is FAIL."""
    snapshot = _golden_snapshot()
    snapshot["automatic_method_count"] = 10
    snapshot["under_defined_mesh_controls"] = 2

    result = audit.evaluate_pre_export_gates(snapshot)

    assert result["gates"]["G4"]["status"] == "FAIL"
    assert result["gates"]["G4"]["metrics"]["under_defined_mesh_controls"] == 2
    assert any("under-defined" in f.lower() for f in result["gates"]["G4"]["findings"])
    assert "under_defined_mesh_controls" in audit._READONLY_SNAPSHOT_IRONPY


def test_g5_recognizes_scr_rubber_tetra_ex13(audit):
    """Given scr_rubber_tetra_ex13 in section_names, G5 PASSes and snapshot filter includes it."""
    snapshot = _golden_snapshot()
    snapshot["section_names"] = ["scr_rubber_tetra_ex13"]

    result = audit.evaluate_pre_export_gates(snapshot)

    assert result["gates"]["G5"]["status"] == "PASS"
    assert result["gates"]["G5"]["metrics"]["has_rubber_tetra_ex13"] is True
    assert "scr_rubber_tetra_ex" in audit._READONLY_SNAPSHOT_IRONPY


@pytest.mark.parametrize(
    "unit_system",
    [
        "StandardNMM",
        "StandardMKS",
        "StandardNMMton",
        "Metric (m, kg, N, s, V, A)",
    ],
)
def test_g0_passes_for_any_readable_unit_system_and_mixed_scr_casing(audit, unit_system):
    """Given any readable unit system and mixed Scr_/scr_ names, G0 PASSes with no warnings."""
    snapshot = _golden_snapshot()
    snapshot["unit_system"] = unit_system
    snapshot["object_names"] = [
        "Scr_PCB_Top",
        "scr_pcb_bot",
        "Scr_Initial_vel_Z+",
        "scr_velocity_z+",
    ]

    result = audit.evaluate_pre_export_gates(snapshot, expected_unit="StandardNMM")

    g0 = result["gates"]["G0"]
    assert g0["status"] == "PASS"
    assert g0["findings"] == []
    assert g0["metrics"]["unit_system"] == unit_system
    assert g0["metrics"]["upper_scr_count"] == 2
    assert g0["metrics"]["lower_scr_count"] == 2
    assert result["overall_status"] == "PASS"


@pytest.mark.parametrize("missing_unit", ["", "   ", None])
def test_g0_fails_only_when_unit_system_missing_or_unreadable(audit, missing_unit):
    """Given missing or blank unit_system, G0 FAILs with a clear finding."""
    snapshot = _golden_snapshot()
    snapshot["unit_system"] = missing_unit

    result = audit.evaluate_pre_export_gates(snapshot, expected_unit="StandardNMM")

    assert result["gates"]["G0"]["status"] == "FAIL"
    assert result["gates"]["G0"]["findings"]
    assert result["overall_status"] == "FAIL"
