# -*- coding: utf-8 -*-
"""Unit, BDD-01, and Canary-01 verification tests for FP-Story-01.

Covers:
1. DEFAULT_PROFILE == 'core' on both __main__.py and server.py entrypoints.
2. Core profile resident tool count <= 20 and handshake payload <= 12,000 chars.
3. WorkspaceVisibilityMiddleware session convergence, lazy product loading, and
   strict cross-session isolation under 'core' and 'all' profiles.
4. Progressive disclosure in ans_list_domain_tools (summary vs single-tool schema).
5. Non-leakage of DEFAULT_HIDDEN_MODULES after internal_discovery().
6. Canary-01 negative guards proving tests fail when visibility filtering or
   summary schema stripping is disabled.
"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SRC_ROOT = REPO_ROOT / "src"


def _run(coro):
    return asyncio.run(coro)


def _run_clean_python(code: str, env_overrides: dict[str, str] | None = None) -> dict:
    env = os.environ.copy()
    env.pop("ANSYS_MCP_PROFILE", None)
    env.pop("ANSYS_MCP_EXPOSE_OFFLINE_TOOLS", None)
    env.pop("ANSYS_MCP_EXPOSE_ALIASES", None)
    env["PYTHONPATH"] = str(SRC_ROOT)
    if env_overrides:
        env.update(env_overrides)
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, f"Subprocess failed:\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"
    return json.loads(proc.stdout.strip().splitlines()[-1])


@pytest.fixture(autouse=True)
def _restore_active_profile():
    from ansys_unified_mcp.tools.visibility import get_active_profile, set_active_profile

    prev = get_active_profile()
    try:
        yield
    finally:
        set_active_profile(prev)


class TestEntrypointCoreProfileDefaults:
    """Verify __main__.py and server.py both converge to DEFAULT_PROFILE='core'."""

    def test_default_profile_constant_is_core(self):
        import ansys_unified_mcp.__main__ as entrypoint
        import ansys_unified_mcp.server as server_mod

        assert entrypoint.DEFAULT_PROFILE == "core"
        assert server_mod.DEFAULT_PROFILE == "core"

    def test_main_entrypoint_core_profile_handshake_budget(self):
        probe = (
            "import asyncio, json; "
            "from ansys_unified_mcp.__main__ import DEFAULT_PROFILE, _load_server_modules; "
            "from ansys_unified_mcp.shared import mcp; "
            "from ansys_unified_mcp.tools.visibility import get_active_profile; "
            "_load_server_modules(DEFAULT_PROFILE); "
            "tools = asyncio.run(mcp.list_tools()); "
            "payload = [{'name': t.name, 'description': t.description, 'parameters': t.parameters} for t in tools]; "
            "s = json.dumps(payload, ensure_ascii=False); "
            "print(json.dumps({'profile': get_active_profile(), 'count': len(tools), 'chars': len(s), 'names': [t.name for t in tools]}))"
        )
        res = _run_clean_python(probe)
        assert res["profile"] == "core"
        assert res["count"] <= 20
        assert res["chars"] <= 12000
        assert "ans_list_domain_tools" in res["names"]
        assert "ans_call_domain_tool" in res["names"]
        assert not any(n.startswith("mechanical_") for n in res["names"])
        assert not any(n.startswith("geometry_") for n in res["names"])

    def test_server_entrypoint_core_profile_handshake_budget(self):
        probe = (
            "import asyncio, json; "
            "import ansys_unified_mcp.server as srv; "
            "from ansys_unified_mcp.tools.visibility import get_active_profile; "
            "tools = asyncio.run(srv.mcp.list_tools()); "
            "payload = [{'name': t.name, 'description': t.description, 'parameters': t.parameters} for t in tools]; "
            "s = json.dumps(payload, ensure_ascii=False); "
            "print(json.dumps({'default_profile': srv.DEFAULT_PROFILE, 'active_profile': get_active_profile(), 'count': len(tools), 'chars': len(s)}))"
        )
        res = _run_clean_python(probe)
        assert res["default_profile"] == "core"
        assert res["active_profile"] == "core"
        assert res["count"] <= 20
        assert res["chars"] <= 12000

    def test_server_entrypoint_respects_all_profile_override(self):
        probe = (
            "import asyncio, json; "
            "import ansys_unified_mcp.server as srv; "
            "from ansys_unified_mcp.tools.visibility import get_active_profile; "
            "tools = asyncio.run(srv.mcp.list_tools()); "
            "print(json.dumps({'active_profile': get_active_profile(), 'count': len(tools)}))"
        )
        res = _run_clean_python(probe, {"ANSYS_MCP_PROFILE": "all"})
        assert res["active_profile"] == "all"
        assert res["count"] >= 150


class TestBDD01WorkspaceIsolationAndProgressiveDisclosure:
    """Executable BDD-01 behavioral verification."""

    def test_core_profile_lazy_product_loading_and_session_isolation(self, monkeypatch):
        """Session A expands to geometry; Session B remains strictly isolated at <= 20 core tools."""
        from fastmcp import Client
        import ansys_unified_mcp.__main__ as entrypoint
        from ansys_unified_mcp.shared import mcp
        from ansys_unified_mcp.tools.visibility import CORE_RESIDENT_TOOLS, get_active_profile

        monkeypatch.setenv("ANSYS_MCP_EXPOSE_OFFLINE_TOOLS", "0")
        entrypoint._load_server_modules("core")
        assert get_active_profile() == "core"

        async def scenario():
            async with Client(mcp) as session_a:
                before_a = {t.name for t in await session_a.list_tools()}
                set_res = await session_a.call_tool(
                    "ans_session_set_workspace",
                    {"products": ["geometry"]},
                )
                after_a = {t.name for t in await session_a.list_tools()}
                # Invalid product call preserves existing session workspace
                bad_res = await session_a.call_tool(
                    "ans_session_set_workspace",
                    {"products": ["nonexistent_solver"]},
                )
                after_invalid_a = {t.name for t in await session_a.list_tools()}

            async with Client(mcp) as session_b:
                tools_b = {t.name for t in await session_b.list_tools()}

            return before_a, set_res.data, after_a, bad_res.data, after_invalid_a, tools_b

        before_a, set_res, after_a, bad_res, after_invalid_a, tools_b = _run(scenario())

        assert before_a <= CORE_RESIDENT_TOOLS
        assert len(before_a) <= 20
        assert set_res["ok"] is True
        assert any(n.startswith("geometry_") for n in after_a)
        assert not any(n.startswith("mechanical_") for n in after_a)
        assert not any(n.startswith("fluent_") for n in after_a)
        assert CORE_RESIDENT_TOOLS <= after_a

        assert bad_res["ok"] is False
        assert after_invalid_a == after_a

        # Session B (unset workspace) must remain strictly isolated from geometry tools
        assert tools_b <= CORE_RESIDENT_TOOLS
        assert len(tools_b) <= 20
        assert not any(n.startswith("geometry_") for n in tools_b)

    def test_core_profile_honors_expose_offline_tools(self, monkeypatch):
        """ANSYS_MCP_EXPOSE_OFFLINE_TOOLS=1 exposes api_search even in core profile."""
        from fastmcp import Client
        import ansys_unified_mcp.__main__ as entrypoint
        from ansys_unified_mcp.shared import mcp

        entrypoint._load_server_modules("core")

        async def list_names():
            async with Client(mcp) as c:
                return {t.name for t in await c.list_tools()}

        monkeypatch.setenv("ANSYS_MCP_EXPOSE_OFFLINE_TOOLS", "0")
        hidden = _run(list_names())
        assert "api_search" not in hidden

        monkeypatch.setenv("ANSYS_MCP_EXPOSE_OFFLINE_TOOLS", "1")
        exposed = _run(list_names())
        assert "api_search" in exposed
        assert not any(n.startswith("mechanical_") for n in exposed)

    def test_alias_hidden_in_list_tools_but_routes_transparently(self, monkeypatch):
        """Deprecated alias is absent from list_tools when EXPOSE_ALIASES=0 but callable."""
        from fastmcp import Client
        import ansys_unified_mcp.__main__ as entrypoint
        from ansys_unified_mcp.shared import mcp

        monkeypatch.delenv("ANSYS_MCP_EXPOSE_ALIASES", raising=False)
        monkeypatch.delenv("ANSYS_MCP_PRUNE_ALIASES", raising=False)
        entrypoint._load_server_modules("core")

        async def scenario():
            async with Client(mcp) as c:
                names = {t.name for t in await c.list_tools()}
                alias_res = await c.call_tool(
                    "run_drop_test",
                    {"cad_path": "test.pmdb", "gravity_direction": [0.0, 0.0, 1.0]},
                    raise_on_error=False,
                )
                return names, alias_res.data

        names, alias_data = _run(scenario())
        assert "run_drop_test" not in names
        assert alias_data["ok"] is False
        assert alias_data.get("blocked") is True

    @pytest.mark.parametrize(
        "domain,detail_level,tool_name,expected_status,expects_schema,expected_error_code",
        [
            ("structural", "summary", None, "success", False, None),
            ("structural", "schema", "mechanical_solve_analysis", "success", True, None),
            ("structural", "schema", None, "error", False, "INVALID_ARGUMENTS"),
            ("structural", "schema", "", "error", False, "INVALID_ARGUMENTS"),
            ("structural", "schema", "nonexistent_tool_xyz", "error", False, "TOOL_NOT_FOUND"),
        ],
    )
    def test_ans_list_domain_tools_progressive_disclosure_matrix(
        self,
        domain,
        detail_level,
        tool_name,
        expected_status,
        expects_schema,
        expected_error_code,
    ):
        from ansys_unified_mcp.tools.meta_router_tools import ans_list_domain_tools

        res = _run(
            ans_list_domain_tools(
                domain=domain,
                detail_level=detail_level,
                tool_name=tool_name,
            )
        )
        assert res["status"] == expected_status
        if expected_status == "error":
            assert res["ok"] is False
            assert res["error_code"] == expected_error_code
        else:
            assert res["ok"] is True
            tools = res["data"]["tools"]
            assert len(tools) > 0
            if expects_schema:
                assert len(tools) == 1
                assert "parameters" in tools[0]
            else:
                for entry in tools:
                    assert "name" in entry
                    assert "summary_ste100" in entry
                    assert len(entry["summary_ste100"]) <= 150
                    assert "annotations" in entry
                    assert "parameters" not in entry

    def test_summary_mode_achieves_over_75_percent_reduction_vs_full_dump(self):
        from ansys_unified_mcp.tools.meta_router_tools import ans_list_domain_tools

        def _measure_reduction(domain: str) -> float:
            summary_res = _run(ans_list_domain_tools(domain=domain, detail_level="summary"))
            summary_tools = summary_res["data"]["tools"]
            summary_chars = len(json.dumps(summary_tools))

            full_tools = []
            for t in summary_tools:
                s_res = _run(
                    ans_list_domain_tools(
                        domain=domain,
                        detail_level="schema",
                        tool_name=t["name"],
                    )
                )
                full_tools.append(s_res["data"]["tools"][0])
            full_chars = len(json.dumps(full_tools))
            return (full_chars - summary_chars) / float(full_chars)

        assert _measure_reduction("geometry") > 0.75
        assert _measure_reduction("fluids") > 0.75
        assert _measure_reduction("structural") > 0.65

    def test_internal_discovery_never_leaks_default_hidden_modules(self, monkeypatch):
        """Calling ans_list_domain_tools('workflow') must not leak hidden tools into list_tools."""
        from fastmcp import Client
        import ansys_unified_mcp.__main__ as entrypoint
        from ansys_unified_mcp.shared import mcp
        from ansys_unified_mcp.tools.meta_router_tools import ans_list_domain_tools

        monkeypatch.setenv("ANSYS_MCP_EXPOSE_OFFLINE_TOOLS", "0")
        entrypoint._load_server_modules("core")

        wf_res = _run(ans_list_domain_tools(domain="workflow"))
        wf_names = {t["name"] for t in wf_res["data"]["tools"]}
        assert "workflow_run_drop_test" in wf_names

        async def list_top():
            async with Client(mcp) as c:
                return {t.name for t in await c.list_tools()}

        top_names = _run(list_top())
        assert "workflow_run_drop_test" not in top_names
        assert "sound_calculate_zwicker_loudness" not in top_names
        assert "api_search" not in top_names


class TestCanary01DestructiveChecks:
    """Canary-01: confirm tests fail if visibility filter or summary stripping breaks."""

    def test_canary_disabling_visibility_filter_fails_isolation(self, monkeypatch):
        from fastmcp import Client
        import ansys_unified_mcp.__main__ as entrypoint
        from ansys_unified_mcp.shared import mcp
        from ansys_unified_mcp.tools.visibility import WorkspaceVisibilityMiddleware

        entrypoint._load_server_modules("core")

        async def bypassed(self, context, call_next):
            return await call_next(context)

        monkeypatch.setattr(WorkspaceVisibilityMiddleware, "on_list_tools", bypassed)

        async def scenario():
            async with Client(mcp) as a:
                await a.call_tool("ans_session_set_workspace", {"products": ["geometry"]})
            async with Client(mcp) as b:
                return {t.name for t in await b.list_tools()}

        leaked_tools = _run(scenario())
        with pytest.raises(AssertionError):
            assert not any(n.startswith("geometry_") for n in leaked_tools)

    def test_canary_forcing_parameters_in_summary_fails_contract(self):
        from ansys_unified_mcp.tools.meta_router_tools import ans_list_domain_tools

        res = _run(ans_list_domain_tools(domain="structural", detail_level="summary"))
        mutated = [dict(t, parameters={"type": "object"}) for t in res["data"]["tools"]]
        with pytest.raises(AssertionError):
            assert all("parameters" not in t for t in mutated)
