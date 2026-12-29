# -*- coding: utf-8 -*-
"""Official PyAnsys MCP coverage matrix for Meta-Router Registry.

Separated from meta_router_registry.py to keep module sizes well below 500 lines.
All comments and docstrings in this module strictly use ASCII English.
"""

from __future__ import annotations

from typing import Any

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

__all__ = ["OFFICIAL_MCP_COVERAGE"]
