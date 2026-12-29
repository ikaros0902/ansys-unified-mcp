# -*- coding: utf-8 -*-
"""Unit tests for FP-Story-02: Official 6/7 PyAnsys MCP Boundary and Delegation Matrix."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from unittest.mock import patch

from ansys_unified_mcp.core.capabilities import (
    CapabilityOwnership,
    probe_official_mcp_packages,
    resolve_tool_ownership,
)
from ansys_unified_mcp.tools.connection_tools import check_ansys_installation
from ansys_unified_mcp.tools.meta_router_registry import OFFICIAL_MCP_COVERAGE


def test_official_mcp_coverage_documents_6_pyproject_and_7_badges():
    """OFFICIAL_MCP_COVERAGE must capture both 6 pyproject packages and 7 PyAnsys badges."""
    pyproject_mcp = OFFICIAL_MCP_COVERAGE["pyproject_optional_mcp"]
    badge_mcp = OFFICIAL_MCP_COVERAGE["pyansys_badge_mcp"]

    expected_pyproject = {
        "ansys-mechanical-mcp",
        "ansys-fluent-mcp",
        "ansys-mapdl-mcp",
        "ansys-aedt-mcp",
        "ansys-cfx-mcp",
        "ansys-lumerical-mcp",
    }
    expected_badges = {
        "ansys-fluent-mcp",
        "ansys-mapdl-mcp",
        "ansys-aedt-mcp",
        "ansys-mechanical-mcp",
        "ansys-geometry-mcp",
        "ansys-lumerical-mcp",
        "ansys-hps-mcp",
    }

    assert set(pyproject_mcp.keys()) == expected_pyproject
    assert set(badge_mcp.keys()) == expected_badges
    assert len(pyproject_mcp) == 6
    assert len(badge_mcp) == 7

    # PyHPS carries the MCP badge on projects.html but is locally unverified
    hps = badge_mcp["ansys-hps-mcp"]
    assert hps["project_name"] == "PyHPS"
    assert hps["verification_status"] == "[\u26a0\ufe0f UNVERIFIED]"
    assert hps["auto_delegation_enabled"] is False
    assert "ansys/pyhps-mcp" in hps["repo_url"]

    # Geometry HTTP authentication caveat must be documented in moat notes
    geom = badge_mcp["ansys-geometry-mcp"]
    assert "HTTP" in geom["unified_moat_notes"]


def test_resolve_tool_ownership_classifications():
    """resolve_tool_ownership must distinguish official candidates, dual-track, and moats."""
    # Official single-product candidate
    mech_info = resolve_tool_ownership("mechanical_get_model_info", "mechanical")
    assert mech_info["ownership"] == CapabilityOwnership.OFFICIAL_CANDIDATE.value
    assert mech_info["official_package"] == "ansys-mechanical-mcp"
    assert mech_info["recommend_delegation"] is True
    assert mech_info["verification_status"] == "VERIFIED"
    assert mech_info["differentiation_moat_notes"]

    # Unified Moat: Workbench / SpaceClaim / DPF / BOM / ACT / physics gates
    for tool_name, product in (
        ("mechanical_assign_materials_from_bom", "mechanical"),
        ("geometry_midsurface", "geometry"),
        ("open_project", "workbench"),
        ("dpf_extract_structural_results", "dpf"),
        ("dyna_solve", "lsdyna"),
        ("spaceclaim_run_script", "spaceclaim"),
    ):
        res = resolve_tool_ownership(tool_name, product)
        assert res["ownership"] == CapabilityOwnership.UNIFIED_MOAT.value
        assert res["recommend_delegation"] is False

    # Dual-track: official MCP exists, Unified MCP adds security/provenance/scripts
    geom_launch = resolve_tool_ownership("geometry_launch", "geometry")
    assert geom_launch["ownership"] == CapabilityOwnership.DUAL_TRACK.value
    assert geom_launch["official_package"] == "ansys-geometry-mcp"
    assert geom_launch["recommend_delegation"] is False

    hfss_solve = resolve_tool_ownership("aedt_solve_hfss", "aedt")
    assert hfss_solve["ownership"] == CapabilityOwnership.DUAL_TRACK.value
    assert hfss_solve["official_package"] == "ansys-aedt-mcp"
    assert hfss_solve["recommend_delegation"] is False


def test_pyhps_unverified_gating_blocks_auto_delegation():
    """PyHPS must stay flagged [UNVERIFIED] with automatic delegation disabled."""
    for product in ("hps", "pyhps"):
        res = resolve_tool_ownership("hps_get_projects", product)
        assert res["official_package"] == "ansys-hps-mcp"
        assert res["verification_status"] == "[\u26a0\ufe0f UNVERIFIED]"
        assert res["recommend_delegation"] is False

    # Even if an hps tool is queried without explicit product name
    res_prefix = resolve_tool_ownership("hps_submit_job", "")
    assert res_prefix["official_package"] == "ansys-hps-mcp"
    assert res_prefix["verification_status"] == "[\u26a0\ufe0f UNVERIFIED]"
    assert res_prefix["recommend_delegation"] is False


def test_probe_official_mcp_packages_readonly_find_spec():
    """probe_official_mcp_packages must use read-only find_spec and cover all 8 packages."""
    with patch("importlib.util.find_spec", return_value=None) as mock_find_spec:
        probed = probe_official_mcp_packages()
        assert mock_find_spec.called
        assert len(probed) == 8
        assert all(v is False for v in probed.values())

    def _fake_find_spec(name: str):
        if name == "ansys.mechanical.mcp":
            return importlib.machinery.ModuleSpec(name, loader=None)
        if name == "ansys_fluent_mcp":
            raise ModuleNotFoundError("parent missing")
        return None

    with patch("importlib.util.find_spec", side_effect=_fake_find_spec):
        probed = probe_official_mcp_packages()
        assert probed["ansys-mechanical-mcp"] is True
        assert probed["ansys-fluent-mcp"] is False
        assert probed["ansys-hps-mcp"] is False


def test_check_ansys_installation_includes_official_mcp_fields():
    """check_ansys_installation must expose official_mcp_installed and summary."""
    res = check_ansys_installation()
    assert res["ok"] is True
    assert "official_mcp_installed" in res
    assert isinstance(res["official_mcp_installed"], dict)
    assert set(res["official_mcp_installed"].keys()) == {
        "ansys-mechanical-mcp",
        "ansys-fluent-mcp",
        "ansys-mapdl-mcp",
        "ansys-aedt-mcp",
        "ansys-cfx-mcp",
        "ansys-lumerical-mcp",
        "ansys-geometry-mcp",
        "ansys-hps-mcp",
    }
    assert all(isinstance(v, bool) for v in res["official_mcp_installed"].values())

    summary = res["official_mcp_coverage_summary"]
    assert summary["pyproject_optional_mcp_count"] == 6
    assert summary["pyansys_badge_mcp_count"] == 7
    assert "ansys-hps-mcp" in summary["unverified_packages"]
    assert "ansys-hps-mcp" in summary["delegation_disabled_packages"]


def test_owned_source_files_are_pure_ascii():
    """New/updated registry, capabilities, and connection tool docstrings must be pure ASCII."""
    repo_root = Path(__file__).resolve().parents[2]
    for rel_path in (
        "src/ansys_unified_mcp/core/capabilities.py",
        "src/ansys_unified_mcp/tools/meta_router_registry.py",
        "src/ansys_unified_mcp/tools/meta_router_virtual_tools.py",
        "src/ansys_unified_mcp/tools/meta_router_official_mcp.py",
    ):
        text = (repo_root / rel_path).read_text(encoding="utf-8")
        non_ascii = [
            (i, line)
            for i, line in enumerate(text.splitlines(), 1)
            if any(ord(c) > 127 for c in line)
        ]
        assert non_ascii == [], f"{rel_path} has non-ASCII lines: {non_ascii}"

    from ansys_unified_mcp.tools.connection_tools import (
        ans_list_installed_versions,
        ans_set_active_version,
        check_ansys_installation,
    )

    for fn in (
        check_ansys_installation,
        ans_list_installed_versions,
        ans_set_active_version,
    ):
        doc = fn.__doc__ or ""
        assert all(ord(c) <= 127 for c in doc), f"{fn.__name__} docstring contains non-ASCII"
