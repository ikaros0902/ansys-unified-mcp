# -*- coding: utf-8 -*-
"""Static domain registry and virtual tool catalog for Meta-Router Tools.

Separated from meta_router_tools.py to keep module sizes well below 800 lines.
All comments and docstrings in this module strictly use ASCII English.
"""

from __future__ import annotations

from typing import Any

from ansys_unified_mcp.tools.meta_router_official_mcp import OFFICIAL_MCP_COVERAGE
from ansys_unified_mcp.tools.meta_router_virtual_tools import VIRTUAL_DOMAIN_TOOLS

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

__all__ = [
    "DOMAIN_CATALOG",
    "DOMAIN_MODULE_MAP",
    "DOMAIN_ROUTER_TOOL_MAP",
    "DOMAIN_SYNONYMS",
    "OFFICIAL_MCP_COVERAGE",
    "VIRTUAL_DOMAIN_TOOLS",
]
