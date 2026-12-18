# -*- coding: utf-8 -*-
"""Unit tests for Wave B.2 Pydantic schema wiring and ValidationError -> error_envelope."""

from __future__ import annotations

import inspect
import json
import pytest

from ansys_unified_mcp.schemas.domain_inputs import (
    FluentBoundaryConditionInput,
    FluentSolverSettingsInput,
    GeometryCreateBlockInput,
    GeometryCreateCylinderInput,
    LSDynaDropTestInput,
    MaterialAssignmentInput,
    MechanicalBoundaryConditionInput,
    MechanicalMeshInput,
    MultibodyJointInput,
    OptislangMOPInput,
    StaticStructuralSolveInput,
    SteadyThermalSolveInput,
)
from ansys_unified_mcp.tools.meta_router_tools import (
    VIRTUAL_DOMAIN_TOOLS,
    ans_call_domain_tool,
    ans_list_domain_tools,
)


class TestDomainInputsVirtualWiring:
    """Verify all 12 previously unused domain_inputs models are wired in VIRTUAL_DOMAIN_TOOLS."""

    def test_all_12_models_present_in_virtual_domain_tools(self):
        wired_models = {
            vt["schema_model"]
            for tools in VIRTUAL_DOMAIN_TOOLS.values()
            for vt in tools
            if "schema_model" in vt
        }
        expected_12 = {
            FluentBoundaryConditionInput,
            FluentSolverSettingsInput,
            MechanicalMeshInput,
            MechanicalBoundaryConditionInput,
            StaticStructuralSolveInput,
            SteadyThermalSolveInput,
            GeometryCreateBlockInput,
            GeometryCreateCylinderInput,
            LSDynaDropTestInput,
            MultibodyJointInput,
            MaterialAssignmentInput,
            OptislangMOPInput,
        }
        missing = expected_12 - wired_models
        assert not missing, f"Unwired domain_inputs models: {missing}"

    @pytest.mark.anyio
    @pytest.mark.parametrize(
        "domain,tool_name,valid_args,invalid_args",
        [
            (
                "fluids",
                "fluent_configure_boundary_staging",
                {"zone_name": "inlet"},
                {"zone_name": "inlet", "turbulent_intensity": 2.5},
            ),
            (
                "fluids",
                "fluent_configure_solver_staging",
                {"num_iterations": 50},
                {"num_iterations": 0},
            ),
            (
                "structural",
                "mechanical_configure_mesh_staging",
                {"element_size": 0.005},
                {"element_size": -1.0},
            ),
            (
                "structural",
                "mechanical_configure_bc_staging",
                {"named_selection": "Fixed", "bc_type": "FixedSupport"},
                {"named_selection": "Fixed"},
            ),
            (
                "structural",
                "mechanical_static_structural_staging",
                {"large_deflection": True},
                {"num_modes": 0},
            ),
            (
                "structural",
                "dyna_drop_test_staging",
                {"drop_height_mm": 1000.0},
                {"drop_height_mm": -10.0},
            ),
            (
                "thermal",
                "thermal_steady_state_staging",
                {"ambient_temperature": 25.0},
                {"convection_coefficient": -5.0},
            ),
            (
                "geometry",
                "geometry_create_block_staging",
                {"x_length": 10.0, "y_length": 20.0, "z_length": 5.0},
                {"x_length": 0.0, "y_length": 20.0, "z_length": 5.0},
            ),
            (
                "geometry",
                "geometry_create_cylinder_staging",
                {"radius": 5.0, "length": 15.0},
                {"radius": -2.0, "length": 15.0},
            ),
            (
                "multibody",
                "multibody_define_joint_staging",
                {"reference_body": "Base", "mobile_body": "Arm"},
                {"reference_body": "Base"},
            ),
            (
                "materials",
                "materials_assign_body_staging",
                {"part_name": "PCB", "material_name": "FR4"},
                {"part_name": "PCB", "unknown_extra": True},
            ),
            (
                "optimization",
                "optislang_mop_staging",
                {"design_variables": ["t"], "responses": ["stress"]},
                {"design_variables": [], "responses": ["stress"]},
            ),
        ],
    )
    async def test_virtual_staging_validation_and_error_envelope(
        self, domain, tool_name, valid_args, invalid_args
    ):
        listed = await ans_list_domain_tools(domain=domain)
        assert listed["ok"] is True
        names = {t["name"] for t in listed["data"]["tools"]}
        assert tool_name in names

        ok_res = await ans_call_domain_tool(
            domain=domain, tool_name=tool_name, arguments=valid_args
        )
        assert ok_res["ok"] is True
        assert ok_res["data"]["status"] == "validated_staging"

        err_res = await ans_call_domain_tool(
            domain=domain, tool_name=tool_name, arguments=invalid_args
        )
        assert err_res["ok"] is False
        assert err_res["error_code"] == "VALIDATION_ERROR"


class TestRawDictToolsSchemaWiring:
    """Verify ValidationError -> error_envelope on newly wired raw-dict tools."""

    @pytest.mark.anyio
    async def test_fluent_set_boundary_validation_error(self):
        from ansys_unified_mcp.products.fluent.tools import fluent_set_boundary

        res = await fluent_set_boundary(
            zone="inlet",
            bc_type="velocity-inlet",
            params="not_a_dict",  # type: ignore[arg-type]
        )
        assert res["ok"] is False
        assert res["error_code"] == "VALIDATION_ERROR"

    @pytest.mark.anyio
    async def test_geometry_tools_validation_error(self):
        from ansys_unified_mcp.products.geometry.tools import (
            geometry_execute_batch,
            geometry_simplify_heatsink,
        )

        res_hs = await geometry_simplify_heatsink(
            source="HS",
            body_densities="invalid_dict",  # type: ignore[arg-type]
        )
        assert res_hs["ok"] is False
        assert res_hs["error_code"] == "VALIDATION_ERROR"

        res_batch = await geometry_execute_batch(
            operations="not_a_list",  # type: ignore[arg-type]
        )
        assert res_batch["ok"] is False
        assert res_batch["error_code"] == "VALIDATION_ERROR"

    def test_mechanical_bom_and_force_direction_immutable_default(self):
        from ansys_unified_mcp.products.mechanical.tools import (
            mechanical_assign_materials_from_bom,
            setup_and_solve_static_structural,
        )

        sig = inspect.signature(setup_and_solve_static_structural)
        default_dir = sig.parameters["force_direction"].default
        assert isinstance(default_dir, tuple)
        assert default_dir == (0.0, -1.0, 0.0)

        res = mechanical_assign_materials_from_bom(
            bom_items="not_a_list",  # type: ignore[arg-type]
        )
        assert res["ok"] is False
        assert res["error_code"] == "VALIDATION_ERROR"

    def test_optislang_setup_mop_validation_error(self):
        from ansys_unified_mcp.products.optislang.tools import optislang_setup_mop

        res = optislang_setup_mop(
            input_parameters="not_a_list",  # type: ignore[arg-type]
            output_responses=["stress"],
        )
        assert res["ok"] is False
        assert res["error_code"] == "VALIDATION_ERROR"

    def test_intent_tools_validation_error(self):
        from ansys_unified_mcp.tools.intent_tools import (
            run_random_vibration,
            train_surrogate_model,
        )

        res_rv = run_random_vibration(
            cad_path="model.step",
            psd_table=[(20.0, 0.01)],
            effective_mass_ratio="not_a_dict",  # type: ignore[arg-type]
        )
        assert res_rv["ok"] is False
        assert res_rv["error_code"] == "VALIDATION_ERROR"

        res_mop = train_surrogate_model(
            workflow_config="not_a_dict",  # type: ignore[arg-type]
        )
        assert res_mop["ok"] is False
        assert res_mop["error_code"] == "VALIDATION_ERROR"

    def test_sentinel_submit_simulation_job_validation_error(self):
        from ansys_unified_mcp.tools.sentinel_tools import submit_simulation_job

        res = submit_simulation_job(
            workflow_type="drop_test",
            config="not_a_dict",  # type: ignore[arg-type]
        )
        assert res["ok"] is False
        assert res["error_code"] == "VALIDATION_ERROR"

    @pytest.mark.anyio
    async def test_session_manager_tools_validation_error(self):
        from ansys_unified_mcp.tools.session_manager_tools import (
            ans_capture_screenshot,
            ans_session_connect,
            ans_session_disconnect,
            ans_session_launch,
            ans_session_status,
        )

        for fn in (
            ans_session_connect,
            ans_session_launch,
            ans_session_status,
            ans_session_disconnect,
        ):
            res = fn(product="mechanical", options="not_a_dict")  # type: ignore[arg-type]
            assert res["ok"] is False
            assert res["error_code"] == "VALIDATION_ERROR"

        res_shot = await ans_capture_screenshot(
            product="mechanical",
            width=-10,
        )
        assert res_shot["ok"] is False
        assert res_shot["error_code"] == "VALIDATION_ERROR"

    @pytest.mark.anyio
    async def test_meta_router_call_domain_tool_validation_error(self):
        res = await ans_call_domain_tool(
            domain="fluids",
            tool_name="fluent_read_case",
            arguments="not_a_dict",  # type: ignore[arg-type]
        )
        assert res["ok"] is False
        assert res["error_code"] == "VALIDATION_ERROR"
