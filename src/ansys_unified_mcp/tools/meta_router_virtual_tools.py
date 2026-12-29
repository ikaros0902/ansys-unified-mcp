# -*- coding: utf-8 -*-
"""Virtual staging domain tool definitions for Meta-Router Registry.

Separated from meta_router_registry.py to keep module sizes well below 500 lines.
All comments and docstrings in this module strictly use ASCII English.
"""

from __future__ import annotations

from typing import Any

from ansys_unified_mcp.schemas.domain_inputs import (
    ChemkinReactionKineticsInput,
    FluentBoundaryConditionInput,
    FluentSolverSettingsInput,
    GeometryCreateBlockInput,
    GeometryCreateCylinderInput,
    HFSSAdaptiveMeshInput,
    LSDynaDropTestInput,
    LumericalSlabWaveguideInput,
    MarineAqwaHeaveInput,
    MaterialAssignmentInput,
    MaxwellSetupInput,
    MechanicalBoundaryConditionInput,
    MechanicalMeshInput,
    MotorCADEfficiencyInput,
    MultibodyJointInput,
    OpticsSimulationInput,
    OptislangMOPInput,
    SoundPsychoacousticsInput,
    StaticStructuralSolveInput,
    SteadyThermalSolveInput,
)
from ansys_unified_mcp.schemas.tool_annotations import ToolAnnotations

# Domain schema virtual tools for domains in staging
VIRTUAL_DOMAIN_TOOLS: dict[str, list[dict[str, Any]]] = {
    "electromagnetics": [
        {
            "name": "hfss_setup_adaptive_mesh",
            "description": "Configure adaptive mesh refinement setup in ANSYS HFSS.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": HFSSAdaptiveMeshInput.model_json_schema(),
            "schema_model": HFSSAdaptiveMeshInput,
        },
        {
            "name": "maxwell_setup_solver",
            "description": "Configure electromagnetic solver setup in ANSYS Maxwell.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": MaxwellSetupInput.model_json_schema(),
            "schema_model": MaxwellSetupInput,
        },
    ],
    "optics": [
        {
            "name": "optics_ray_trace_simulation",
            "description": "Run optical Monte Carlo ray tracing simulation in ANSYS Speos / Zemax.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": OpticsSimulationInput.model_json_schema(),
            "schema_model": OpticsSimulationInput,
        },
    ],
    "sound": [
        {
            "name": "sound_compute_loudness_zwicker",
            "description": "Compute ISO 532-1 Zwicker psychoacoustic loudness and phon levels.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": SoundPsychoacousticsInput.model_json_schema(),
            "schema_model": SoundPsychoacousticsInput,
        },
        {
            "name": "sound_monopole_propagation",
            "description": "Calculate spherical monopole wave propagation with 6 dB decay per distance doubling.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": SoundPsychoacousticsInput.model_json_schema(),
            "schema_model": SoundPsychoacousticsInput,
        },
    ],
    "aqwa": [
        {
            "name": "aqwa_heave_natural_frequency",
            "description": "Calculate marine vessel heave hydrodynamic natural frequency and period.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": MarineAqwaHeaveInput.model_json_schema(),
            "schema_model": MarineAqwaHeaveInput,
        },
        {
            "name": "aqwa_hydrodynamic_diffraction",
            "description": "Compute 3D boundary element wave diffraction forces and radiation damping.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": MarineAqwaHeaveInput.model_json_schema(),
            "schema_model": MarineAqwaHeaveInput,
        },
    ],
    "lumerical": [
        {
            "name": "lumerical_solve_slab_waveguide_modes",
            "description": "Solve symmetric dielectric slab waveguide TE0 mode effective index.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": LumericalSlabWaveguideInput.model_json_schema(),
            "schema_model": LumericalSlabWaveguideInput,
        },
        {
            "name": "lumerical_fdtd_sweep",
            "description": "Run finite-difference time-domain wavelength parameter sweep in Ansys Lumerical.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": LumericalSlabWaveguideInput.model_json_schema(),
            "schema_model": LumericalSlabWaveguideInput,
        },
    ],
    "chemkin": [
        {
            "name": "chemkin_solve_arrhenius_kinetics",
            "description": "Solve 0D isothermal homogeneous reactor chemical kinetics with Arrhenius rate law.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": ChemkinReactionKineticsInput.model_json_schema(),
            "schema_model": ChemkinReactionKineticsInput,
        },
        {
            "name": "chemkin_load_mechanism",
            "description": "Load and parse chemical reaction kinetics mechanism file in Ansys Chemkin.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": ChemkinReactionKineticsInput.model_json_schema(),
            "schema_model": ChemkinReactionKineticsInput,
        },
    ],
    "motorcad": [
        {
            "name": "motorcad_pmsm_efficiency_map",
            "description": "Calculate PMSM torque constant, back-EMF, copper losses, and electromechanical efficiency.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": MotorCADEfficiencyInput.model_json_schema(),
            "schema_model": MotorCADEfficiencyInput,
        },
        {
            "name": "motorcad_solve_electromagnetic",
            "description": "Execute electromagnetic finite element analysis and winding analysis in Motor-CAD.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": MotorCADEfficiencyInput.model_json_schema(),
            "schema_model": MotorCADEfficiencyInput,
        },
    ],
    "fluids": [
        {
            "name": "fluent_configure_boundary_staging",
            "description": "Configure Fluent boundary condition parameters in staging.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": FluentBoundaryConditionInput.model_json_schema(),
            "schema_model": FluentBoundaryConditionInput,
        },
        {
            "name": "fluent_configure_solver_staging",
            "description": "Configure Fluent solver formulation and iteration settings in staging.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": FluentSolverSettingsInput.model_json_schema(),
            "schema_model": FluentSolverSettingsInput,
        },
    ],
    "structural": [
        {
            "name": "mechanical_configure_mesh_staging",
            "description": "Configure Mechanical global mesh parameters in staging.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": MechanicalMeshInput.model_json_schema(),
            "schema_model": MechanicalMeshInput,
        },
        {
            "name": "mechanical_configure_bc_staging",
            "description": "Configure Mechanical structural boundary condition in staging.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": MechanicalBoundaryConditionInput.model_json_schema(),
            "schema_model": MechanicalBoundaryConditionInput,
        },
        {
            "name": "mechanical_static_structural_staging",
            "description": "Configure Static Structural analysis execution parameters in staging.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": StaticStructuralSolveInput.model_json_schema(),
            "schema_model": StaticStructuralSolveInput,
        },
        {
            "name": "dyna_drop_test_staging",
            "description": "Configure LS-DYNA drop impact test parameters in staging.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": LSDynaDropTestInput.model_json_schema(),
            "schema_model": LSDynaDropTestInput,
        },
    ],
    "thermal": [
        {
            "name": "thermal_steady_state_staging",
            "description": "Configure Steady-State Thermal analysis parameters in staging.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": SteadyThermalSolveInput.model_json_schema(),
            "schema_model": SteadyThermalSolveInput,
        },
    ],
    "geometry": [
        {
            "name": "geometry_create_block_staging",
            "description": "Configure 3D rectangular block geometry parameters in staging.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": GeometryCreateBlockInput.model_json_schema(),
            "schema_model": GeometryCreateBlockInput,
        },
        {
            "name": "geometry_create_cylinder_staging",
            "description": "Configure 3D cylinder geometry parameters in staging.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": GeometryCreateCylinderInput.model_json_schema(),
            "schema_model": GeometryCreateCylinderInput,
        },
    ],
    "multibody": [
        {
            "name": "multibody_define_joint_staging",
            "description": "Configure multibody kinematic joint parameters in staging.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": MultibodyJointInput.model_json_schema(),
            "schema_model": MultibodyJointInput,
        },
    ],
    "materials": [
        {
            "name": "materials_assign_body_staging",
            "description": "Configure body material assignment parameters in staging.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": MaterialAssignmentInput.model_json_schema(),
            "schema_model": MaterialAssignmentInput,
        },
    ],
    "optimization": [
        {
            "name": "optislang_mop_staging",
            "description": "Configure optiSLang Metamodel of Optimal Prognosis (MOP) parameters in staging.",
            "annotations": ToolAnnotations.external(destructive=False, idempotent=True).to_dict(),
            "parameters": OptislangMOPInput.model_json_schema(),
            "schema_model": OptislangMOPInput,
        },
    ],
}

__all__ = ["VIRTUAL_DOMAIN_TOOLS"]
