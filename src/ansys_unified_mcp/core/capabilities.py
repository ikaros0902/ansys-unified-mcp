# -*- coding: utf-8 -*-
"""Capability Ownership and Official PyAnsys MCP Boundary Matrix.

Classifies tools between official PyAnsys MCP candidates and Unified MCP
differentiation moats (Workbench, SpaceClaim, DPF, ACT, physics gates),
and provides read-only installation probing via importlib.util.find_spec.

All comments, docstrings, and logic strictly follow clean ASCII conventions.
"""

from __future__ import annotations

from enum import Enum
import importlib.util
from typing import Any

from ansys_unified_mcp.tools.meta_router_registry import OFFICIAL_MCP_COVERAGE

UNVERIFIED_STATUS = "[\u26a0\ufe0f UNVERIFIED]"
VERIFIED_STATUS = "VERIFIED"
NA_STATUS = "N/A"


class CapabilityOwnership(str, Enum):
    """Ownership classification between official PyAnsys MCPs and Unified MCP."""

    OFFICIAL_CANDIDATE = "OFFICIAL_CANDIDATE"
    UNIFIED_MOAT = "UNIFIED_MOAT"
    DUAL_TRACK = "DUAL_TRACK"


_PRODUCT_SYNONYMS: dict[str, str] = {
    "mech": "mechanical",
    "mechanical": "mechanical",
    "fluent": "fluent",
    "fluids": "fluent",
    "cfd": "fluent",
    "mapdl": "mapdl",
    "apdl": "mapdl",
    "aedt": "aedt",
    "hfss": "aedt",
    "maxwell": "aedt",
    "q3d": "aedt",
    "electromagnetics": "aedt",
    "cfx": "cfx",
    "lumerical": "lumerical",
    "photonics": "lumerical",
    "fdtd": "lumerical",
    "geometry": "geometry",
    "pyansys-geometry": "geometry",
    "cad": "geometry",
    "hps": "hps",
    "pyhps": "hps",
    "workbench": "workbench",
    "wb": "workbench",
    "spaceclaim": "spaceclaim",
    "scdm": "spaceclaim",
    "dpf": "dpf",
    "dyna": "dyna",
    "lsdyna": "dyna",
    "ls-dyna": "dyna",
    "optislang": "optislang",
    "systems": "systems",
    "system_coupling": "systems",
    "granta": "granta",
    "sherlock": "sherlock",
    "icepak": "icepak",
    "rocky": "rocky",
    "motorcad": "motorcad",
    "aqwa": "aqwa",
    "chemkin": "chemkin",
    "optics": "optics",
    "sound": "sound",
    "common": "common",
    "workflow": "workflow",
    "core": "core",
    "sentinel": "sentinel",
    "apikb": "apikb",
    "docs": "docs",
}

_PRODUCT_TO_OFFICIAL_PACKAGE: dict[str, str] = {
    "mechanical": "ansys-mechanical-mcp",
    "fluent": "ansys-fluent-mcp",
    "mapdl": "ansys-mapdl-mcp",
    "aedt": "ansys-aedt-mcp",
    "cfx": "ansys-cfx-mcp",
    "lumerical": "ansys-lumerical-mcp",
    "geometry": "ansys-geometry-mcp",
    "hps": "ansys-hps-mcp",
}

_MOAT_ONLY_PRODUCTS: frozenset[str] = frozenset({
    "workbench",
    "spaceclaim",
    "dpf",
    "dyna",
    "optislang",
    "systems",
    "granta",
    "sherlock",
    "icepak",
    "rocky",
    "motorcad",
    "aqwa",
    "chemkin",
    "optics",
    "sound",
    "common",
    "workflow",
    "core",
    "sentinel",
    "apikb",
    "docs",
})

_MOAT_TOOL_PREFIXES: tuple[str, ...] = (
    "ans_",
    "workflow_",
    "workbench_",
    "spaceclaim_",
    "dpf_",
    "dyna_",
    "lsdyna_",
    "optislang_",
    "systems_",
    "granta_",
    "sherlock_",
    "icepak_",
    "rocky_",
    "motorcad_",
    "aqwa_",
    "chemkin_",
    "sound_",
    "start_workbench_",
    "stop_workbench_",
    "check_workbench_",
    "execute_workbench_",
    "create_workbench_",
    "probe_workbench_",
    "execute_mechanical_script_",
    "execute_spaceclaim_script_",
    "check_ansys_",
    "open_project",
    "save_project",
    "update_project",
    "get_project_info",
    "submit_simulation_job",
    "get_simulation_status",
    "tail_simulation_log",
    "abort_simulation_job",
)

_MOAT_SPECIFIC_TOOLS: frozenset[str] = frozenset({
    "mechanical_assign_materials_from_bom",
    "mechanical_create_joints_from_groups",
    "mechanical_convert_part_to_point_mass",
    "mechanical_convert_prefix_to_point_mass",
    "mechanical_list_point_masses",
    "mechanical_diagnose_model_health",
    "mechanical_tune_cfl_mesh",
    "mechanical_generate_report",
    "mechanical_setup_and_solve_modal",
    "mechanical_setup_and_solve_static_structural",
    "geometry_simplify_ram",
    "geometry_simplify_ram_batch",
    "geometry_simplify_heatsink",
    "geometry_midsurface",
    "geometry_defeature_features",
    "geometry_imprint_contacts",
    "geometry_create_bga_array",
    "geometry_create_hole_groups",
    "geometry_suppress_and_hide",
    "fluent_get_mapping_report",
    "fluent_reset_mapper",
    "fluent_hook_udf",
    "fluent_list_udfs",
    "fluent_load_udf",
    "fluent_get_script",
    "run_fluent_journal",
})

_DUAL_TRACK_TOOLS: frozenset[str] = frozenset({
    "mechanical_run_script",
    "mechanical_launch",
    "geometry_launch",
    "fluent_launch",
    "fluent_tui",
    "mapdl_run_apdl",
    "mapdl_solve_input",
    "aedt_solve_hfss",
    "aedt_solve_maxwell",
    "aedt_extract_rlcg",
    "hfss_setup_adaptive_mesh",
    "maxwell_setup_solver",
    "optics_solve_lumerical_waveguide",
    "lumerical_solve_slab_waveguide_modes",
    "lumerical_fdtd_sweep",
})


def _iter_official_package_specs() -> dict[str, dict[str, Any]]:
    """Merge pyproject and PyAnsys badge package entries keyed by package name."""
    merged: dict[str, dict[str, Any]] = {}
    for section in ("pyproject_optional_mcp", "pyansys_badge_mcp"):
        entries = OFFICIAL_MCP_COVERAGE.get(section, {})
        for pkg_name, meta in entries.items():
            if pkg_name not in merged:
                merged[pkg_name] = dict(meta)
            else:
                merged[pkg_name].update(meta)
    return merged


def _safe_find_spec(module_name: str) -> bool:
    """Safely check module availability without importing or executing binaries."""
    try:
        return importlib.util.find_spec(module_name) is not None
    except (ModuleNotFoundError, ValueError, ImportError):
        return False


def probe_official_mcp_packages() -> dict[str, bool]:
    """Probe installed official PyAnsys MCP packages using read-only find_spec."""
    results: dict[str, bool] = {}
    for pkg_name, meta in _iter_official_package_specs().items():
        candidates = meta.get("import_candidates", ())
        results[pkg_name] = any(_safe_find_spec(mod) for mod in candidates)
    return results


def build_official_mcp_coverage_summary() -> dict[str, Any]:
    """Build a compact diagnostic summary of official 6/7 MCP coverage and probes."""
    installed = probe_official_mcp_packages()
    pyproject_pkgs = list(OFFICIAL_MCP_COVERAGE.get("pyproject_optional_mcp", {}).keys())
    badge_entries = OFFICIAL_MCP_COVERAGE.get("pyansys_badge_mcp", {})
    badge_pkgs = list(badge_entries.keys())
    unverified = [
        pkg
        for pkg, meta in badge_entries.items()
        if meta.get("verification_status") == UNVERIFIED_STATUS
    ]
    delegation_disabled = [
        pkg
        for pkg, meta in _iter_official_package_specs().items()
        if not meta.get("auto_delegation_enabled", True)
    ]
    return {
        "pyproject_optional_mcp_count": len(pyproject_pkgs),
        "pyproject_optional_mcp_packages": pyproject_pkgs,
        "pyansys_badge_mcp_count": len(badge_pkgs),
        "pyansys_badge_mcp_packages": badge_pkgs,
        "installed_count": sum(1 for present in installed.values() if present),
        "installed_packages": installed,
        "unverified_packages": unverified,
        "delegation_disabled_packages": delegation_disabled,
    }


def _normalize_product(product: str, tool_name: str) -> str:
    clean_prod = (product or "").strip().lower()
    if clean_prod in _PRODUCT_SYNONYMS:
        return _PRODUCT_SYNONYMS[clean_prod]
    lower_tool = (tool_name or "").strip().lower()
    for prefix, mapped in (
        ("hps_", "hps"),
        ("pyhps_", "hps"),
        ("workbench_", "workbench"),
        ("spaceclaim_", "spaceclaim"),
        ("dpf_", "dpf"),
        ("dyna_", "dyna"),
        ("lsdyna_", "dyna"),
        ("mechanical_", "mechanical"),
        ("fluent_", "fluent"),
        ("mapdl_", "mapdl"),
        ("aedt_", "aedt"),
        ("hfss_", "aedt"),
        ("maxwell_", "aedt"),
        ("cfx_", "cfx"),
        ("lumerical_", "lumerical"),
        ("geometry_", "geometry"),
    ):
        if lower_tool.startswith(prefix):
            return mapped
    return clean_prod or "unknown"


def resolve_tool_ownership(tool_name: str, product: str) -> dict[str, Any]:
    """Resolve ownership between official PyAnsys MCP and Unified MCP moats."""
    clean_tool = (tool_name or "").strip()
    lower_tool = clean_tool.lower()
    norm_product = _normalize_product(product, clean_tool)
    specs = _iter_official_package_specs()
    installed_map = probe_official_mcp_packages()

    # 1. PyHPS gate: officially listed with MCP badge on projects.html, but
    # unverified locally -> disable automatic delegation until verified.
    if norm_product == "hps":
        pkg = "ansys-hps-mcp"
        meta = specs.get(pkg, {})
        return {
            "tool_name": clean_tool,
            "product": norm_product,
            "ownership": CapabilityOwnership.OFFICIAL_CANDIDATE.value,
            "official_package": pkg,
            "official_package_installed": installed_map.get(pkg, False),
            "differentiation_moat_notes": meta.get(
                "unified_moat_notes",
                "PyPI ansys-hps-mcp and GitHub ansys/pyhps-mcp exist, but local "
                "knowledge base and install are unverified; delegation disabled.",
            ),
            "recommend_delegation": False,
            "verification_status": meta.get("verification_status", UNVERIFIED_STATUS),
        }

    # 2. Explicit Unified Moat products and tools (Workbench/SpaceClaim/DPF/ACT/gates)
    if (
        norm_product in _MOAT_ONLY_PRODUCTS
        or lower_tool in _MOAT_SPECIFIC_TOOLS
        or lower_tool.startswith(_MOAT_TOOL_PREFIXES)
    ):
        moat_notes = (
            "Unified MCP moat capability: Workbench orchestration, SpaceClaim "
            "scripts, DPF extraction, compiled ACT plugins, or physics gates."
        )
        official_pkg = _PRODUCT_TO_OFFICIAL_PACKAGE.get(norm_product)
        if official_pkg and official_pkg in specs:
            moat_notes = specs[official_pkg].get("unified_moat_notes", moat_notes)
        return {
            "tool_name": clean_tool,
            "product": norm_product,
            "ownership": CapabilityOwnership.UNIFIED_MOAT.value,
            "official_package": None,
            "official_package_installed": False,
            "differentiation_moat_notes": moat_notes,
            "recommend_delegation": False,
            "verification_status": NA_STATUS,
        }

    official_pkg = _PRODUCT_TO_OFFICIAL_PACKAGE.get(norm_product)
    if official_pkg and official_pkg in specs:
        meta = specs[official_pkg]
        ver_status = meta.get("verification_status", VERIFIED_STATUS)
        auto_ok = bool(meta.get("auto_delegation_enabled", True)) and (
            ver_status == VERIFIED_STATUS
        )

        # 3. Dual-track tools: official MCP exists for the product, while Unified MCP
        # adds deterministic script guards, gRPC security, or fallback provenance.
        if (
            lower_tool in _DUAL_TRACK_TOOLS
            or lower_tool.endswith("_staging")
            or lower_tool.endswith("_live")
        ):
            return {
                "tool_name": clean_tool,
                "product": norm_product,
                "ownership": CapabilityOwnership.DUAL_TRACK.value,
                "official_package": official_pkg,
                "official_package_installed": installed_map.get(official_pkg, False),
                "differentiation_moat_notes": meta.get(
                    "unified_moat_notes",
                    "Unified MCP adds transport security, script guards, or dual-track provenance.",
                ),
                "recommend_delegation": False,
                "verification_status": ver_status,
            }

        # 4. Official MCP candidate (single-product CRUD / lifecycle / solver op)
        return {
            "tool_name": clean_tool,
            "product": norm_product,
            "ownership": CapabilityOwnership.OFFICIAL_CANDIDATE.value,
            "official_package": official_pkg,
            "official_package_installed": installed_map.get(official_pkg, False),
            "differentiation_moat_notes": meta.get(
                "unified_moat_notes",
                "Standard single-product operation covered by official PyAnsys MCP.",
            ),
            "recommend_delegation": auto_ok,
            "verification_status": ver_status,
        }

    # 5. Fallback for unmapped/custom domains -> Unified Moat
    return {
        "tool_name": clean_tool,
        "product": norm_product,
        "ownership": CapabilityOwnership.UNIFIED_MOAT.value,
        "official_package": None,
        "official_package_installed": False,
        "differentiation_moat_notes": (
            "Unified MCP custom or cross-product orchestration domain."
        ),
        "recommend_delegation": False,
        "verification_status": NA_STATUS,
    }
