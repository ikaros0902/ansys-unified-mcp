# -*- coding: utf-8 -*-
"""Unit tests for DomainToolIndex and multi-domain routing in meta_router_tools."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from ansys_unified_mcp.tools.meta_router_tools import (
    DOMAIN_TOOL_INDEX,
    DomainToolIndex,
    ans_call_domain_tool,
)


class TestDomainToolIndex:
    """Tests for static pre-indexing, many-to-many lookup, and incremental sync."""

    def test_static_router_and_virtual_tools_indexed(self) -> None:
        index = DomainToolIndex()
        structural_tools = index.get_domain_tools("structural")
        assert isinstance(structural_tools, tuple)
        assert "mechanical_connect" in structural_tools
        assert "dyna_solve" in structural_tools

        optics_tools = index.get_domain_tools("optics")
        assert "optics_ray_trace_simulation" in optics_tools
        assert "optics" in index.get_tool_domains("optics_ray_trace_simulation")

        # Domain synonyms normalize automatically
        assert index.get_domain_tools("cfd") == index.get_domain_tools("fluids")
        assert index.get_domain_tools("mechanical") == structural_tools

    def test_many_to_many_mechanical_run_script_resolution(self) -> None:
        index = DomainToolIndex()
        index.add_tool("mechanical_run_script", ("structural", "thermal", "fluids"))

        domains = index.get_tool_domains("mechanical_run_script")
        assert domains == frozenset({"structural", "thermal", "fluids"})
        assert "mechanical_run_script" in index.get_domain_tools("structural")
        assert "mechanical_run_script" in index.get_domain_tools("thermal")
        assert "mechanical_run_script" in index.get_domain_tools("fluids")

        # Preferred domain wins on multi-domain hits
        assert index.resolve_domain("mechanical_run_script", preferred_domain="thermal") == "thermal"
        assert index.resolve_domain("mechanical_run_script", preferred_domain="fluids") == "fluids"
        assert index.resolve_domain("mechanical_run_script", preferred_domain="structural") == "structural"
        assert index.resolve_domain("mechanical_run_script", preferred_domain="optics") in domains

    def test_get_domain_tools_all_returns_unique_tuple(self) -> None:
        index = DomainToolIndex()
        index.add_tool("shared_multi_tool", ("structural", "thermal"))
        all_tools = index.get_domain_tools("all")
        assert isinstance(all_tools, tuple)
        assert all_tools.count("shared_multi_tool") == 1

    def test_incremental_sync_from_dynamic_tools(self) -> None:
        index = DomainToolIndex()
        assert index.get_tool_domains("custom_thermal_probe") == frozenset()

        fake_tools = [
            SimpleNamespace(
                name="custom_thermal_probe",
                description="Measure heat flux and temperature distribution.",
            )
        ]
        updated = index.sync_tools(fake_tools, get_module=lambda _: "ansys_unified_mcp.products.icepak.tools")
        assert updated == 1
        assert "thermal" in index.get_tool_domains("custom_thermal_probe")
        assert "custom_thermal_probe" in index.get_domain_tools("thermal")

        # Syncing the same tool again reports zero changes
        updated_again = index.sync_tools(fake_tools, get_module=lambda _: "ansys_unified_mcp.products.icepak.tools")
        assert updated_again == 0

    def test_module_singleton_contains_virtual_and_router_tools(self) -> None:
        assert "optics" in DOMAIN_TOOL_INDEX.get_tool_domains("optics_ray_trace_simulation")
        assert "structural" in DOMAIN_TOOL_INDEX.get_tool_domains("mechanical_connect")
        assert "materials" in DOMAIN_TOOL_INDEX.get_tool_domains("mechanical_assign_material")
        assert "structural" in DOMAIN_TOOL_INDEX.get_tool_domains("mechanical_assign_material")


class TestMetaRouterDispatchWithIndex:
    """Tests for ans_call_domain_tool dispatch using DomainToolIndex."""

    @pytest.mark.anyio
    async def test_call_virtual_optics_tool(self) -> None:
        res = await ans_call_domain_tool(
            domain="optics",
            tool_name="optics_ray_trace_simulation",
            arguments={},
        )
        assert res["ok"] is True
        assert res["status"] == "success"
        assert res["data"]["tool"] == "optics_ray_trace_simulation"
        assert res["data"]["domain"] == "optics"
        assert res["data"]["status"] == "validated_staging"

    @pytest.mark.anyio
    async def test_call_unknown_tool_returns_error_envelope(self) -> None:
        res = await ans_call_domain_tool(
            domain="structural",
            tool_name="unknown_solver_tool_xyz",
            arguments={},
        )
        assert res["ok"] is False
        assert res["status"] == "error"
        assert res["error_code"] == "TOOL_NOT_FOUND"
        assert "unknown_solver_tool_xyz" in res["message"]
        assert "recovery_action" in res
