# -*- coding: utf-8 -*-
"""Static domain registry and virtual tool catalog for Meta-Router Tools.

Separated from meta_router_tools.py to keep module sizes well below 800 lines.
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

# Mapping of physics domain identifiers to their corresponding Python modules
DOMAIN_MODULE_MAP: dict[str, list[str]] = {
    "structural": [
        "ansys_unified_mcp.products.mechanical.tools",
        "ansys_unified_mcp.products.dyna.tools",
        "ansys_unified_mcp.products.dpf.tools",
        "ansys_unified_mcp.products.mapdl.tools",
        "ansys_unified_mcp.products.sherlock.tools",
    ],
    "fluids": [
        "ansys_unified_mcp.products.fluent.tools",
        "ansys_unified_mcp.products.workbench.tools",
    ],
    "geometry": [
        "ansys_unified_mcp.products.geometry.tools",
    ],
    "workbench": [
        "ansys_unified_mcp.products.workbench.tools",
    ],
    "coupling": [
        "ansys_unified_mcp.products.workbench.tools",
        "ansys_unified_mcp.products.systems.tools",
        "ansys_unified_mcp.tools.intent_tools",
    ],
    "optimization": [
        "ansys_unified_mcp.products.optislang.tools",
        "ansys_unified_mcp.tools.intent_tools",
    ],
    "thermal": [
        "ansys_unified_mcp.products.mechanical.tools",
        "ansys_unified_mcp.products.workbench.tools",
        "ansys_unified_mcp.products.icepak.tools",
        "ansys_unified_mcp.tools.intent_tools",
    ],
    "materials": [
        "ansys_unified_mcp.products.mechanical.tools",
        "ansys_unified_mcp.products.granta.tools",
    ],
    "multibody": [
        "ansys_unified_mcp.products.mechanical.tools",
        "ansys_unified_mcp.products.rocky.tools",
    ],
    "common": [
        "ansys_unified_mcp.tools.connection_tools",
        "ansys_unified_mcp.tools.docs_tools",
        "ansys_unified_mcp.tools.apikb_tools",
        "ansys_unified_mcp.tools.sentinel_tools",
        "ansys_unified_mcp.tools.session_manager_tools",
    ],
    "workflow": [
        "ansys_unified_mcp.tools.intent_tools",
    ],
    "electromagnetics": [
        "ansys_unified_mcp.products.aedt.tools",
    ],
    "optics": [
        "ansys_unified_mcp.products.optics.tools",
    ],
    "sound": [
        "ansys_unified_mcp.tools.sound_tools",
    ],
    "aqwa": [
        "ansys_unified_mcp.products.aqwa.tools",
    ],
    "lumerical": [
        "ansys_unified_mcp.products.optics.tools",
    ],
    "chemkin": [
        "ansys_unified_mcp.products.chemkin.tools",
    ],
    "motorcad": [
        "ansys_unified_mcp.products.motorcad.tools",
    ],
}

# Domain metadata catalog across 14 physics disciplines and infrastructure services
DOMAIN_CATALOG: dict[str, dict[str, Any]] = {
    "structural": {
        "domain_id": "structural",
        "name": "Structural Mechanics",
        "description": "ANSYS Mechanical, LS-DYNA, and MAPDL finite element analysis.",
        "solvers": ["mechanical", "lsdyna", "mapdl", "dpf"],
        "maturity_levels": [0, 1, 2, 3, 4, 5, 6, 7],
    },
    "fluids": {
        "domain_id": "fluids",
        "name": "Computational Fluid Dynamics",
        "description": "ANSYS Fluent and CFX Navier-Stokes fluid and thermal flow.",
        "solvers": ["fluent", "cfx"],
        "maturity_levels": [0, 1, 2, 3, 4, 5, 6, 7],
    },
    "electromagnetics": {
        "domain_id": "electromagnetics",
        "name": "Electromagnetics (HF & LF)",
        "description": "ANSYS HFSS high-frequency wave propagation and Maxwell low-frequency EM.",
        "solvers": ["hfss", "maxwell", "q3d"],
        "maturity_levels": [0, 1, 2, 3, 4, 5, 6, 7],
    },
    "optics": {
        "domain_id": "optics",
        "name": "Optics & Ray Tracing",
        "description": "ANSYS Speos and Zemax optical ray tracing, illumination, and photometry.",
        "solvers": ["speos", "zemax"],
        "maturity_levels": [0, 1, 2, 3, 4, 5, 6, 7],
    },
    "multibody": {
        "domain_id": "multibody",
        "name": "Multibody Dynamics",
        "description": "Rigid body kinematics, joints, contact constraints, and vibration.",
        "solvers": ["mechanical_rigid", "motion"],
        "maturity_levels": [0, 1, 2, 3, 4, 5, 6, 7],
    },
    "thermal": {
        "domain_id": "thermal",
        "name": "Thermal Analysis",
        "description": "Steady-state and transient heat conduction, convection, and radiation.",
        "solvers": ["mechanical_thermal", "fluent"],
        "maturity_levels": [0, 1, 2, 3, 4, 5, 6, 7],
    },
    "coupling": {
        "domain_id": "coupling",
        "name": "System Coupling & Multiphysics",
        "description": "Conjugate heat transfer (CHT) and fluid-structure interaction (FSI).",
        "solvers": ["system_coupling", "workbench"],
        "maturity_levels": [0, 1, 2, 3, 4, 5, 6, 7],
    },
    "materials": {
        "domain_id": "materials",
        "name": "Materials & Composites",
        "description": "Composite layup definition (ACP) and material constitutive behavior.",
        "solvers": ["acp", "granta"],
        "maturity_levels": [0, 1, 2, 3, 4, 5, 6, 7],
    },
    "geometry": {
        "domain_id": "geometry",
        "name": "Geometry Modeling & Defeaturing",
        "description": "SpaceClaim and PyAnsys Geometry 3D modeling and CAD preparation.",
        "solvers": ["spaceclaim", "geometry"],
        "maturity_levels": [0, 1, 2, 3, 4, 5, 6, 7],
    },
    "optimization": {
        "domain_id": "optimization",
        "name": "Process Optimization & Surrogate",
        "description": "optiSLang MOP surrogate modeling and parameter optimization.",
        "solvers": ["optislang"],
        "maturity_levels": [0, 1, 2, 3, 4, 5, 6, 7],
    },
    "sound": {
        "domain_id": "sound",
        "name": "Acoustics & Psychoacoustics",
        "description": "Ansys Sound acoustic propagation, spherical decay, and Zwicker loudness.",
        "solvers": ["ansys_sound", "mechanical_acoustic"],
        "maturity_levels": [0, 1, 2, 3, 4, 5, 6, 7],
    },
    "aqwa": {
        "domain_id": "aqwa",
        "name": "Marine Hydrodynamics",
        "description": "Ansys AQWA wave diffraction, radiation, RAO, and floating body heave.",
        "solvers": ["aqwa"],
        "maturity_levels": [0, 1, 2, 3, 4, 5, 6, 7],
    },
    "lumerical": {
        "domain_id": "lumerical",
        "name": "Wave Optics & Photonics",
        "description": "Ansys Lumerical FDTD, MODE waveguide solver, and photonic circuits.",
        "solvers": ["lumerical_fdtd", "lumerical_mode"],
        "maturity_levels": [0, 1, 2, 3, 4, 5, 6, 7],
    },
    "chemkin": {
        "domain_id": "chemkin",
        "name": "Chemical Reaction Kinetics",
        "description": "Ansys Chemkin-Pro 0D/1D reactor kinetics and Arrhenius mechanisms.",
        "solvers": ["chemkin_pro"],
        "maturity_levels": [0, 1, 2, 3, 4, 5, 6, 7],
    },
    "motorcad": {
        "domain_id": "motorcad",
        "name": "Electric Machine Design",
        "description": "Ansys Motor-CAD PMSM electromechanical efficiency and loss maps.",
        "solvers": ["motor_cad"],
        "maturity_levels": [0, 1, 2, 3, 4, 5, 6, 7],
    },
    "workbench": {
        "domain_id": "workbench",
        "name": "Workbench Integration",
        "description": "Ansys Workbench project schematic management and journaling.",
        "solvers": ["workbench"],
        "maturity_levels": [0, 1, 2, 3, 4, 5, 6, 7],
    },
    "common": {
        "domain_id": "common",
        "name": "System & Session Utilities",
        "description": "Session lifecycle, diagnostics, and documentation search.",
        "solvers": ["core"],
        "maturity_levels": [0],
    },
    "workflow": {
        "domain_id": "workflow",
        "name": "Automated Workflows",
        "description": "End-to-end multi-step simulation pipelines.",
        "solvers": ["orchestrator"],
        "maturity_levels": [0, 1, 2, 3, 4, 5, 6, 7],
    },
}

# Mapping of physics domain identifiers to their router tools
DOMAIN_ROUTER_TOOL_MAP: dict[str, list[str]] = {
    "structural": [
        "mechanical_connect",
        "mechanical_launch",
        "mechanical_disconnect",
        "mechanical_check_connection",
        "mechanical_get_model_info",
        "mechanical_list_materials",
        "mechanical_assign_material",
        "mechanical_set_mesh_element_size",
        "mechanical_generate_mesh",
        "mechanical_get_mesh_statistics",
        "mechanical_add_fixed_support",
        "mechanical_add_force",
        "mechanical_add_pressure",
        "mechanical_list_boundary_conditions",
        "mechanical_solve_analysis",
        "mechanical_get_solve_status",
        "mechanical_add_total_deformation",
        "mechanical_setup_and_solve_static_structural",
        "mechanical_setup_and_solve_modal",
        "dyna_solve",
        "dpf_extract_structural_results",
    ],
    "fluids": [
        "fluent_launch",
        "fluent_read_case",
        "fluent_read_mesh",
        "fluent_set_solver",
        "fluent_set_boundary",
        "fluent_set_material",
        "fluent_initialize",
        "fluent_iterate",
        "fluent_get_residuals",
        "fluent_save",
        "fluent_exit",
        "run_fluent_journal",
    ],
    "geometry": [
        "geometry_launch",
        "geometry_create_design",
        "geometry_create_block",
        "geometry_create_cylinder",
        "geometry_create_sphere",
        "geometry_sketch_and_extrude",
        "geometry_create_enclosure",
        "geometry_simplify_ram",
        "geometry_simplify_heatsink",
        "spaceclaim_run_script",
    ],
    "workbench": [
        "start_workbench_bridge",
        "stop_workbench_bridge",
        "check_workbench_connection",
        "execute_workbench_script",
        "open_project",
        "save_project",
        "update_project",
        "create_workbench_analysis_system_live",
        "workbench_run_journal",
    ],
    "coupling": [
        "create_thermal_bar_demo_live",
        "create_and_run_thermal_bar_demo",
        "workflow_run_thermal_warpage",
    ],
    "optimization": [
        "optislang_connect",
        "optislang_get_version",
        "optislang_run_script",
        "optislang_start_project",
        "optislang_disconnect",
        "optislang_setup_mop",
        "workflow_train_surrogate_model",
    ],
    "thermal": [
        "create_steady_state_thermal_system_live",
        "create_transient_thermal_system_live",
        "workflow_run_thermal_warpage",
    ],
    "materials": [
        "mechanical_list_materials",
        "mechanical_assign_material",
        "mechanical_assign_materials_from_bom",
    ],
    "multibody": [
        "mechanical_create_joints_from_groups",
        "mechanical_list_point_masses",
    ],
    "electromagnetics": [
        "hfss_setup_adaptive_mesh",
        "maxwell_setup_solver",
    ],
    "optics": [
        "optics_ray_trace_simulation",
    ],
    "sound": [
        "sound_compute_loudness_zwicker",
        "sound_monopole_propagation",
    ],
    "aqwa": [
        "aqwa_heave_natural_frequency",
        "aqwa_hydrodynamic_diffraction",
    ],
    "lumerical": [
        "lumerical_solve_slab_waveguide_modes",
        "lumerical_fdtd_sweep",
    ],
    "chemkin": [
        "chemkin_solve_arrhenius_kinetics",
        "chemkin_load_mechanism",
    ],
    "motorcad": [
        "motorcad_pmsm_efficiency_map",
        "motorcad_solve_electromagnetic",
    ],
    "common": [
        "ans_session_diagnose",
        "ans_session_connect",
        "ans_session_launch",
        "ans_session_status",
        "ans_session_disconnect",
        "ans_session_set_workspace",
        "check_ansys_installation",
        "search_ansys_docs",
        "get_ansys_doc_chunk",
    ],
    "workflow": [
        "workflow_run_drop_test",
        "workflow_run_shock_analysis",
        "workflow_run_random_vibration",
        "workflow_run_thermal_warpage",
        "workflow_train_surrogate_model",
    ],
}

# Synonyms for domain normalization
DOMAIN_SYNONYMS: dict[str, str] = {
    "cfd": "fluids",
    "fluid": "fluids",
    "structure": "structural",
    "structures": "structural",
    "mechanical": "structural",
    "fem": "structural",
    "fea": "structural",
    "cad": "geometry",
    "spaceclaim": "geometry",
    "dyna": "structural",
    "lsdyna": "structural",
    "explicit": "structural",
    "dpf": "structural",
    "postprocessing": "structural",
    "optislang": "optimization",
    "optim": "optimization",
    "multiphysics": "coupling",
    "wb": "workbench",
    "em": "electromagnetics",
    "electromagnetic": "electromagnetics",
    "hfss": "electromagnetics",
    "maxwell": "electromagnetics",
    "speos": "optics",
    "zemax": "optics",
    "optical": "optics",
    "heat": "thermal",
    "temperature": "thermal",
    "joints": "multibody",
    "rigid_dynamics": "multibody",
    "material": "materials",
    "acoustic": "sound",
    "acoustics": "sound",
    "psychoacoustics": "sound",
    "marine": "aqwa",
    "hydrodynamic": "aqwa",
    "hydrodynamics": "aqwa",
    "wave_optics": "lumerical",
    "wave-optics": "lumerical",
    "photonics": "lumerical",
    "fdtd": "lumerical",
    "kinetics": "chemkin",
    "combustion": "chemkin",
    "chemistry": "chemkin",
    "motor_cad": "motorcad",
    "motor-cad": "motorcad",
    "electric_machine": "motorcad",
    "electric_machines": "motorcad",
}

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

# Official PyAnsys MCP coverage matrix:
# 1) pyproject_optional_mcp: 6 packages declared in pyproject.toml [official-mcp]
# 2) pyansys_badge_mcp: 7 projects carrying the MCP badge on PyAnsys projects.html
OFFICIAL_MCP_COVERAGE: dict[str, dict[str, Any]] = {
    "pyproject_optional_mcp": {
        "ansys-mechanical-mcp": {
            "package": "ansys-mechanical-mcp",
            "project_name": "PyMechanical",
            "min_version": ">=0.3.1",
            "products": ["mechanical"],
            "import_candidates": [
                "ansys.mechanical.mcp",
                "ansys_mechanical_mcp",
                "ansys.mcp.mechanical",
            ],
            "docs_url": "https://mechanical-mcp.docs.pyansys.com/version/stable/",
            "repo_url": "https://github.com/ansys/pymechanical-mcp",
            "verification_status": "VERIFIED",
            "auto_delegation_enabled": True,
            "official_scope": (
                "Single-product Mechanical session attach, tree read/preview, "
                "basic property edits, and standard solve."
            ),
            "unified_moat_notes": (
                "Retain Workbench orchestration, compiled ACT plugins, BOM material "
                "assignment, group joints, CFL mesh tuning, and Gatekeeper checks."
            ),
        },
        "ansys-fluent-mcp": {
            "package": "ansys-fluent-mcp",
            "project_name": "PyFluent",
            "min_version": ">=0.8.0",
            "products": ["fluent", "fluids"],
            "import_candidates": [
                "ansys.fluent.mcp",
                "ansys_fluent_mcp",
                "ansys.mcp.fluent",
            ],
            "docs_url": "https://fluent.docs.pyansys.com/version/stable/",
            "repo_url": "https://github.com/ansys/pyfluent-mcp",
            "verification_status": "VERIFIED",
            "auto_delegation_enabled": True,
            "official_scope": (
                "Single-product Fluent case/mesh I/O, solver settings, initialization, "
                "iteration, and residual inspection."
            ),
            "unified_moat_notes": (
                "Retain Workbench CHT handoff, UDF compilation/hooking, mapper reset, "
                "and Sentinel async job supervision."
            ),
        },
        "ansys-mapdl-mcp": {
            "package": "ansys-mapdl-mcp",
            "project_name": "PyMAPDL",
            "min_version": ">=0.3.2",
            "products": ["mapdl"],
            "import_candidates": [
                "ansys.mapdl.mcp",
                "ansys_mapdl_mcp",
                "ansys.mcp.mapdl",
            ],
            "docs_url": "https://mapdl.docs.pyansys.com/version/stable/",
            "repo_url": "https://github.com/ansys/pymapdl-mcp",
            "verification_status": "VERIFIED",
            "auto_delegation_enabled": True,
            "official_scope": (
                "Single-product MAPDL session management and interactive APDL commands."
            ),
            "unified_moat_notes": (
                "Retain batch .dat/.inp submission, DPF .rst result extraction, "
                "and Gatekeeper verification."
            ),
        },
        "ansys-aedt-mcp": {
            "package": "ansys-aedt-mcp",
            "project_name": "PyAEDT",
            "min_version": ">=0.3.2",
            "products": ["aedt", "hfss", "maxwell", "electromagnetics"],
            "import_candidates": [
                "ansys.aedt.mcp",
                "ansys_aedt_mcp",
                "ansys.mcp.aedt",
            ],
            "docs_url": "https://aedt.docs.pyansys.com/version/stable/",
            "repo_url": "https://github.com/ansys/pyaedt-mcp",
            "verification_status": "VERIFIED",
            "auto_delegation_enabled": True,
            "official_scope": (
                "Single-product AEDT session management across HFSS, Maxwell, and Q3D."
            ),
            "unified_moat_notes": (
                "Retain dual-track benchmark fallback provenance, RLCG workflows, "
                "and Sherlock/Icepak cross-domain pipelines."
            ),
        },
        "ansys-cfx-mcp": {
            "package": "ansys-cfx-mcp",
            "project_name": "PyCFX",
            "min_version": ">=0.2.0",
            "products": ["cfx"],
            "import_candidates": [
                "ansys.cfx.mcp",
                "ansys_cfx_mcp",
                "ansys.mcp.cfx",
            ],
            "docs_url": "https://github.com/ansys/pycfx-mcp",
            "repo_url": "https://github.com/ansys/pycfx-mcp",
            "verification_status": "VERIFIED",
            "auto_delegation_enabled": True,
            "official_scope": (
                "Single-product CFX model inspection, scripting, solving, and CFD-Post."
            ),
            "unified_moat_notes": (
                "Retain Workbench CFX system creation and cross-domain CHT orchestration."
            ),
        },
        "ansys-lumerical-mcp": {
            "package": "ansys-lumerical-mcp",
            "project_name": "PyLumerical",
            "min_version": ">=0.1.0",
            "products": ["lumerical"],
            "import_candidates": [
                "ansys.lumerical.mcp",
                "ansys_lumerical_mcp",
                "ansys.mcp.lumerical",
            ],
            "docs_url": "https://pypi.org/project/ansys-lumerical-mcp/",
            "repo_url": "https://github.com/ansys/pylumerical-mcp",
            "verification_status": "VERIFIED",
            "auto_delegation_enabled": True,
            "official_scope": (
                "Single-product Lumerical FDTD, MODE, DEVICE, and INTERCONNECT sessions."
            ),
            "unified_moat_notes": (
                "Retain dual-track analytical waveguide benchmarks with explicit "
                "provenance envelopes."
            ),
        },
    },
    "pyansys_badge_mcp": {
        "ansys-fluent-mcp": {
            "package": "ansys-fluent-mcp",
            "project_name": "PyFluent",
            "pyansys_badge": True,
            "in_pyproject_optional_mcp": True,
            "products": ["fluent", "fluids"],
            "import_candidates": [
                "ansys.fluent.mcp",
                "ansys_fluent_mcp",
                "ansys.mcp.fluent",
            ],
            "docs_url": "https://fluent.docs.pyansys.com/version/stable/",
            "repo_url": "https://github.com/ansys/pyfluent-mcp",
            "verification_status": "VERIFIED",
            "auto_delegation_enabled": True,
            "official_scope": (
                "Official PyFluent MCP badge project for Fluent CFD sessions."
            ),
            "unified_moat_notes": (
                "Unified MCP adds Workbench coupling, UDF hooks, and Sentinel supervision."
            ),
        },
        "ansys-mapdl-mcp": {
            "package": "ansys-mapdl-mcp",
            "project_name": "PyMAPDL",
            "pyansys_badge": True,
            "in_pyproject_optional_mcp": True,
            "products": ["mapdl"],
            "import_candidates": [
                "ansys.mapdl.mcp",
                "ansys_mapdl_mcp",
                "ansys.mcp.mapdl",
            ],
            "docs_url": "https://mapdl.docs.pyansys.com/version/stable/",
            "repo_url": "https://github.com/ansys/pymapdl-mcp",
            "verification_status": "VERIFIED",
            "auto_delegation_enabled": True,
            "official_scope": (
                "Official PyMAPDL MCP badge project for APDL commands and sessions."
            ),
            "unified_moat_notes": (
                "Unified MCP adds batch execution, DPF extraction, and physics gates."
            ),
        },
        "ansys-aedt-mcp": {
            "package": "ansys-aedt-mcp",
            "project_name": "PyAEDT",
            "pyansys_badge": True,
            "in_pyproject_optional_mcp": True,
            "products": ["aedt", "hfss", "maxwell", "electromagnetics"],
            "import_candidates": [
                "ansys.aedt.mcp",
                "ansys_aedt_mcp",
                "ansys.mcp.aedt",
            ],
            "docs_url": "https://aedt.docs.pyansys.com/version/stable/",
            "repo_url": "https://github.com/ansys/pyaedt-mcp",
            "verification_status": "VERIFIED",
            "auto_delegation_enabled": True,
            "official_scope": (
                "Official PyAEDT MCP badge project for AEDT HFSS/Maxwell/Q3D."
            ),
            "unified_moat_notes": (
                "Unified MCP adds dual-track fallback tagging and multiphysics handoff."
            ),
        },
        "ansys-mechanical-mcp": {
            "package": "ansys-mechanical-mcp",
            "project_name": "PyMechanical",
            "pyansys_badge": True,
            "in_pyproject_optional_mcp": True,
            "products": ["mechanical"],
            "import_candidates": [
                "ansys.mechanical.mcp",
                "ansys_mechanical_mcp",
                "ansys.mcp.mechanical",
            ],
            "docs_url": "https://mechanical-mcp.docs.pyansys.com/version/stable/",
            "repo_url": "https://github.com/ansys/pymechanical-mcp",
            "verification_status": "VERIFIED",
            "auto_delegation_enabled": True,
            "official_scope": (
                "Official PyMechanical MCP badge project for Mechanical read/edit/solve."
            ),
            "unified_moat_notes": (
                "Unified MCP adds ACT compiled plugins, BOM/joints tools, and Gatekeeper."
            ),
        },
        "ansys-geometry-mcp": {
            "package": "ansys-geometry-mcp",
            "project_name": "PyAnsys Geometry",
            "pyansys_badge": True,
            "in_pyproject_optional_mcp": False,
            "products": ["geometry"],
            "import_candidates": [
                "ansys.geometry.mcp",
                "ansys_geometry_mcp",
                "ansys.mcp.geometry",
            ],
            "docs_url": "https://geometry.docs.pyansys.com/version/stable/",
            "repo_url": "https://github.com/ansys/pyansys-geometry-mcp",
            "verification_status": "VERIFIED",
            "auto_delegation_enabled": True,
            "official_scope": (
                "Official PyAnsys Geometry MCP badge project for CAD primitive modeling."
            ),
            "unified_moat_notes": (
                "Retain SpaceClaim .ironpy scripts (midsurface, defeature, BGA/RAM/heatsink "
                "simplification) and strict gRPC transport/cert validation; note official "
                "ansys-geometry-mcp HTTP mode lacks built-in authentication."
            ),
        },
        "ansys-lumerical-mcp": {
            "package": "ansys-lumerical-mcp",
            "project_name": "PyLumerical",
            "pyansys_badge": True,
            "in_pyproject_optional_mcp": True,
            "products": ["lumerical"],
            "import_candidates": [
                "ansys.lumerical.mcp",
                "ansys_lumerical_mcp",
                "ansys.mcp.lumerical",
            ],
            "docs_url": "https://pypi.org/project/ansys-lumerical-mcp/",
            "repo_url": "https://github.com/ansys/pylumerical-mcp",
            "verification_status": "VERIFIED",
            "auto_delegation_enabled": True,
            "official_scope": (
                "Official PyLumerical MCP badge project for photonics and wave optics."
            ),
            "unified_moat_notes": (
                "Unified MCP retains dual-track analytical waveguide benchmarks."
            ),
        },
        "ansys-hps-mcp": {
            "package": "ansys-hps-mcp",
            "project_name": "PyHPS",
            "pyansys_badge": True,
            "in_pyproject_optional_mcp": False,
            "products": ["hps", "pyhps"],
            "import_candidates": [
                "ansys.hps.mcp",
                "ansys_hps_mcp",
                "ansys.mcp.hps",
            ],
            "docs_url": "https://hps.docs.pyansys.com/version/stable/",
            "pypi_url": "https://pypi.org/project/ansys-hps-mcp/",
            "repo_url": "https://github.com/ansys/pyhps-mcp",
            "verification_status": "[\u26a0\ufe0f UNVERIFIED]",
            "auto_delegation_enabled": False,
            "official_scope": (
                "PyPI ansys-hps-mcp and GitHub ansys/pyhps-mcp exist on ansys-common-mcp "
                "for ansys-hps-client, but local knowledge base (0.13.0) and local "
                "install are unverified; automatic delegation is disabled unless verified."
            ),
            "unified_moat_notes": (
                "Keep automatic delegation disabled until local ansys-hps-mcp endpoints "
                "and HPS server compatibility are verified."
            ),
        },
    },
}
