# -*- coding: utf-8 -*-
"""Unit tests for lsdyna_mesh_audit_and_cfl_report offline helpers."""

import importlib.util
import math
from pathlib import Path

import pytest


SCRIPT_PATH = (
    Path(__file__).resolve().parents[2]
    / "agents"
    / "skills"
    / "geometry-meshing"
    / "ansys-mesh"
    / "scripts"
    / "lsdyna_mesh_audit_and_cfl_report.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "lsdyna_mesh_audit_and_cfl_report", str(SCRIPT_PATH)
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MOD = _load_module()


class TestClassifyBodyTopology:
    """Verify topology-based Method, Size, and explicit guardrail routing."""

    def test_sheet_body_uses_quad_dominant_and_no_auto_repair(self):
        res = MOD.classify_body_topology(
            is_sheet=True,
            volume_mm3=0.0,
            area_mm2=10000.0,
            bbox_dims_mm=(200.0, 100.0, 1.0),
            num_faces=6,
            planar_ratio=1.0,
        )
        assert res["category"] == "sheet"
        assert res["method"] == "QuadDominant"
        assert res["prime_auto_repair"] is False
        assert res["initial_size_mm"] == pytest.approx(5.0)
        assert res["defeature_size_mm"] == pytest.approx(1.25)
        assert res["element_order"] == "Linear"
        assert res["allow_pyramids"] is False

    def test_fixture_box_uses_multizone_8_to_12_mm(self):
        res = MOD.classify_body_topology(
            is_sheet=False,
            volume_mm3=1000000.0,
            area_mm2=60000.0,
            bbox_dims_mm=(100.0, 100.0, 100.0),
            num_faces=6,
            planar_ratio=1.0,
            is_fixture=True,
        )
        assert res["category"] == "fixture_box"
        assert res["method"] == "MultiZone"
        assert 8.0 <= res["initial_size_mm"] <= 12.0
        assert res["allow_pyramids"] is False

    def test_regular_thin_solid_routes_to_sweep(self):
        # 100 x 100 x 2 mm plate: V=20000, A~20800 -> t_eq ~ 1.923 <= 0.1 * 100
        res = MOD.classify_body_topology(
            is_sheet=False,
            volume_mm3=20000.0,
            area_mm2=20800.0,
            bbox_dims_mm=(100.0, 100.0, 2.0),
            num_faces=6,
            planar_ratio=0.95,
        )
        assert res["category"] == "regular_solid"
        assert res["method"] == "Sweep"
        assert res["t_eq_mm"] == pytest.approx(2.0 * 20000.0 / 20800.0, rel=1e-3)
        assert res["thin_wall_max_size_mm"] == pytest.approx(
            res["t_eq_mm"] / 3.0, rel=1e-3
        )
        assert res["element_order"] == "Linear"
        assert res["allow_pyramids"] is False

    def test_regular_block_low_faces_routes_to_multizone(self):
        res = MOD.classify_body_topology(
            is_sheet=False,
            volume_mm3=64000.0,
            area_mm2=9600.0,
            bbox_dims_mm=(40.0, 40.0, 40.0),
            num_faces=12,
            planar_ratio=0.85,
        )
        assert res["category"] == "regular_solid"
        assert res["method"] == "MultiZone"
        assert res["initial_size_mm"] == pytest.approx(4.0)

    def test_complex_solid_routes_to_patch_conforming_tet(self):
        res = MOD.classify_body_topology(
            is_sheet=False,
            volume_mm3=50000.0,
            area_mm2=12000.0,
            bbox_dims_mm=(80.0, 50.0, 30.0),
            num_faces=240,
            planar_ratio=0.30,
        )
        assert res["category"] == "complex_solid"
        assert res["method"] == "PatchConformingTet"
        assert res["defeature_size_mm"] == pytest.approx(
            0.25 * res["initial_size_mm"], rel=1e-3
        )


class TestCharacteristicLengthAndCFL:
    """Verify LS-DYNA DT_ENGINE='mesh' L_c formulas and CFL timestep math."""

    def test_tri3_lc(self):
        assert MOD.compute_elem_lc("Tri3", 10.0, 5.0) == pytest.approx(4.0)

    def test_quad4_lc(self):
        assert MOD.compute_elem_lc("Quad4", 20.0, 5.0) == pytest.approx(4.0)

    def test_tet4_and_tet10_lc(self):
        lc_tet4 = MOD.compute_elem_lc("Tet4", 12.0, 6.0)
        lc_tet10 = MOD.compute_elem_lc("Tet10", 12.0, 6.0)
        assert lc_tet4 == pytest.approx(6.0)
        assert lc_tet10 == pytest.approx(3.0)

    def test_hex8_and_wedge6_lc(self):
        assert MOD.compute_elem_lc("Hex8", 27.0, 9.0) == pytest.approx(3.0)
        assert MOD.compute_elem_lc("Wedge6", 18.0, 6.0) == pytest.approx(3.0)

    def test_invalid_elem_type_raises(self):
        with pytest.raises(ValueError):
            MOD.compute_elem_lc("Pyramid5", 10.0, 5.0)

    def test_estimate_cfl_dt_steel_solid_and_shell(self):
        e_steel = 210.0e9
        rho_steel = 7850.0
        nu_steel = 0.30

        c_solid = math.sqrt(
            (e_steel * (1.0 - nu_steel))
            / (rho_steel * (1.0 + nu_steel) * (1.0 - 2.0 * nu_steel))
        )
        dt_solid = MOD.estimate_cfl_dt(
            lc_mm=2.0,
            youngs_modulus_pa=e_steel,
            density_kg_m3=rho_steel,
            poisson_ratio=nu_steel,
            is_shell=False,
            tssfac=0.90,
        )
        assert dt_solid == pytest.approx(0.90 * 2.0e-3 / c_solid, rel=1e-9)

        c_shell = math.sqrt(e_steel / (rho_steel * (1.0 - nu_steel * nu_steel)))
        dt_shell = MOD.estimate_cfl_dt(
            lc_mm=2.0,
            youngs_modulus_pa=e_steel,
            density_kg_m3=rho_steel,
            poisson_ratio=nu_steel,
            is_shell=True,
            tssfac=0.90,
        )
        assert dt_shell == pytest.approx(0.90 * 2.0e-3 / c_shell, rel=1e-9)


class TestScalingAndNbadSOP:
    """Verify element-count compression scaling and N_bad action rules."""

    def test_scaling_within_budget(self):
        res = MOD.estimate_scaled_elements(
            current_elements=100000,
            current_size_mm=4.0,
            target_size_mm=2.0,
            dimension=3,
        )
        assert res["estimated_elements"] == 800000
        assert res["exceeds_budget"] is False
        assert res["recommended_size_mm"] == pytest.approx(2.0)

    def test_scaling_exceeds_budget_recommends_coarser_size(self):
        res = MOD.estimate_scaled_elements(
            current_elements=500000,
            current_size_mm=4.0,
            target_size_mm=2.0,
            dimension=3,
            max_elements=2000000,
        )
        assert res["estimated_elements"] == 4000000
        assert res["exceeds_budget"] is True
        expected_min_size = 4.0 * ((500000.0 / 2000000.0) ** (1.0 / 3.0))
        assert res["recommended_size_mm"] == pytest.approx(expected_min_size, rel=1e-3)

    def test_nbad_convergence_actions(self):
        assert MOD.classify_nbad_action(0)["action"] == "done"
        assert MOD.classify_nbad_action(12)["action"] == "local_fix"
        assert (
            MOD.classify_nbad_action(50)["action"] == "global_resize_or_method_switch"
        )
