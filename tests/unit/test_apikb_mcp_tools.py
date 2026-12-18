"""
API 知識庫 MCP 工具層調用測試
"""
import pytest
pytest.importorskip("fastmcp", reason="FastMCP requires Python >= 3.10 environment")

from ansys_unified_mcp.tools import apikb_tools
from ansys_unified_mcp.tools.apikb_tools import (
    api_search,
    api_get,
    api_path,
    api_validate_script,
    api_federated_path,
    api_federated_search,
    api_cross_bridge,
)


def test_api_search_tool():
    res = api_search("fixed support", product="mechanical", top_k=3)
    assert res["ok"] is True
    assert "results" in res
    assert len(res["results"]) > 0


def test_api_get_tool():
    res = api_get("Analysis", product="mechanical")
    assert res["ok"] is True
    assert res["found"] is True
    assert "symbol" in res


def test_api_get_tool_selects_optislang_core_snapshot():
    res = api_get(
        "ansys.optislang.core.optislang.Optislang",
        include="members",
        product="optislang_core",
        interface="PyOptiSLang 1.6.0 Optislang client",
    )

    assert res["ok"] is True
    assert res["found"] is True
    assert res["symbol"]["product"] == "optislang_core"
    assert res["symbol"]["source"]["sdk_version"] == "1.6.0"


def test_api_get_tool_reports_ambiguous_source_candidates(monkeypatch):
    candidates = [
        {"product": "optislang", "release": "unknown", "interface": "PyOptiSLang and scripting API"},
        {"product": "optislang_core", "release": "unknown", "interface": "PyOptiSLang 1.6.0 Optislang client"},
    ]
    monkeypatch.setattr(
        apikb_tools.kb_query,
        "get",
        lambda **kwargs: {"ambiguous": True, "candidates": candidates},
    )

    res = api_get("ansys.optislang.core.optislang.Optislang")

    assert res["ok"] is False
    assert res["found"] is False
    assert res["ambiguous"] is True
    assert res["candidates"] == candidates


def test_api_path_tool():
    res = api_path("Analysis", "EquivalentStress", product="mechanical")
    assert res["ok"] is True
    assert res["paths_count"] > 0
    assert len(res["paths"]) > 0


def test_api_validate_script_tool():
    valid_code = "analysis = ExtAPI.DataModel.Project.Model.Analyses[0]\nanalysis.AddFixedSupport()"
    res = api_validate_script(valid_code, "mechanical")
    assert res["ok"] is True
    assert res["valid"] is True



def test_api_validate_script_fastmcp_parser_boundaries():
    import asyncio

    from fastmcp import Client

    from ansys_unified_mcp.shared import mcp

    async def run():
        async with Client(mcp) as client:
            for code in ("break", "return", 'print "hello"', "\ud800"):
                result = await client.call_tool(
                    "api_validate_script", {"code": code, "product": "mechanical"}
                )
                assert result.structured_content["valid"] is None
                assert result.structured_content["syntax_status"] == "unverified"
            result = await client.call_tool(
                "api_validate_script",
                {"code": "print 1\n(x. # comment\n MissingMethodExample())", "product": "mechanical"},
            )
            assert result.structured_content["valid"] is False
            assert result.structured_content["name_check_complete"] is True

    asyncio.run(run())


def test_api_federated_tools_graceful():
    """驗證聯邦 MCP 工具在空/無子圖環境下具備安全優雅降級行為"""
    res_path = api_federated_path(from_uid=1, to_uid=2)
    assert res_path["ok"] is True
    assert "paths" in res_path

    res_search = api_federated_search(query="NonExistentSymbol")
    assert res_search["ok"] is True
    assert "results" in res_search

    res_bridge = api_cross_bridge(coupling_type="FSI")
    assert res_bridge["ok"] is True
    assert "bridges" in res_bridge


def test_federated_ro_no_empty_sqlite_created(tmp_path):
    """唯讀查詢不存在的 subgraphs / multiphysics_bridge.sqlite 時不得建立空檔案。"""
    from ansys_unified_mcp.analytics.apikb.federated_query import (
        SubgraphConnectionPool,
        query_cross_domain_bridge,
    )

    subgraphs_dir = tmp_path / "subgraphs"
    subgraphs_dir.mkdir()
    pool = SubgraphConnectionPool(subgraphs_dir)
    assert pool.get_bridge_connection() is None
    assert pool.get_connection(subgraphs_dir / "missing.sqlite") is None
    assert not (subgraphs_dir / "multiphysics_bridge.sqlite").exists()
    assert not (tmp_path / "multiphysics_bridge.sqlite").exists()
    assert not (subgraphs_dir / "missing.sqlite").exists()

    assert query_cross_domain_bridge(coupling_type="FSI", subgraphs_dir=subgraphs_dir) == []
    assert not (subgraphs_dir / "multiphysics_bridge.sqlite").exists()
    assert not (tmp_path / "multiphysics_bridge.sqlite").exists()


def test_api_get_compact_projection_default_and_include_docs():
    compact = api_get("Analysis", product="mechanical")
    assert compact["ok"] is True
    sym = compact["symbol"]
    for key in ("fqname", "name", "kind", "signature", "summary", "edges_out", "edges_in"):
        assert key in sym
    assert "doc" not in sym
    assert "public_status" not in sym
    assert "validation_status" not in sym
    assert len(sym["members"]) > 0
    first_member = sym["members"][0]
    assert "doc" not in first_member
    assert "public_status" not in first_member
    assert "validation_status" not in first_member

    full = api_get("Analysis", product="mechanical", include_docs=True)
    assert full["ok"] is True
    full_sym = full["symbol"]
    assert "doc" in full_sym
    assert "public_status" in full_sym
    assert "validation_status" in full_sym
    assert "doc" in full_sym["members"][0]
    assert "public_status" in full_sym["members"][0]


def test_api_search_kind_filter_sources_dedup_prefix_and_synonyms():
    from ansys_unified_mcp.analytics.apikb.synonyms import ENGINEERING_SYNONYMS

    assert len(ENGINEERING_SYNONYMS) >= 20

    res = api_search("Analysis", product="mechanical", kind="class", top_k=5)
    assert res["ok"] is True
    assert isinstance(res["sources"], dict) and len(res["sources"]) >= 1
    assert len(res["results"]) > 0
    for item in res["results"]:
        assert "source" not in item
        assert item["source_id"] in res["sources"]
        assert item["item_type"] == "symbol"
        assert item["kind"] == "class"

    method_res = api_search("AddFixedSupport", product="mechanical", kind="method", top_k=5)
    assert method_res["ok"] is True
    assert len(method_res["results"]) > 0
    assert all(r["kind"] == "method" for r in method_res["results"])

    short_res = api_search("Id", product="mechanical", top_k=5)
    assert short_res["ok"] is True
    assert len(short_res["results"]) > 0

    syn_res = api_search("cantilever", top_k=5)
    assert syn_res["ok"] is True
    assert len(syn_res["results"]) > 0


def test_api_path_reports_ambiguity_by_default():
    res = api_path("Analysis", "EquivalentStress")
    assert res["ok"] is False
    assert res["ambiguous"] is True
    assert len(res["from_candidates"]) > 1


def test_ans_search_official_examples_compact_and_cached(monkeypatch):
    import json
    from ansys_unified_mcp.tools.apikb_tools import ans_search_official_examples

    compact_res = ans_search_official_examples("cantilever", top_k=3)
    assert compact_res["ok"] is True
    assert compact_res["compact"] is True
    assert compact_res["count"] >= 1
    for item in compact_res["results"]:
        assert "steps" not in item["example"]

    calls = []
    orig_load = json.load

    def tracked_load(*args, **kwargs):
        calls.append(1)
        return orig_load(*args, **kwargs)

    monkeypatch.setattr(json, "load", tracked_load)
    full_res = ans_search_official_examples("cantilever", top_k=3, compact=False)
    assert full_res["ok"] is True
    assert full_res["compact"] is False
    assert "steps" in full_res["results"][0]["example"]
    assert calls == []
