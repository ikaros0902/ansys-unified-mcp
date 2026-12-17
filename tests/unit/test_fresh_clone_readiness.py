"""Fresh-clone readiness tests for local DB/doc absence graceful degradation."""

from __future__ import annotations

import asyncio
import importlib

import pytest

pytest.importorskip("fastmcp", reason="FastMCP requires Python >= 3.10 environment")

from ansys_unified_mcp.analytics.apikb import config as apikb_cfg
from ansys_unified_mcp.analytics.apikb import federated_query as fed_query
from ansys_unified_mcp.analytics.apikb import query as kb_query
from ansys_unified_mcp.analytics.docsearch import config as docsearch_cfg
from ansys_unified_mcp.analytics.docsearch import index as docsearch_index
from ansys_unified_mcp.shared import mcp
from ansys_unified_mcp.tools import docs_tools
from ansys_unified_mcp.tools.apikb_tools import (
    api_federated_search,
    api_get,
    api_path,
    api_search,
    api_validate_script,
)
from ansys_unified_mcp.tools.docs_tools import (
    ans_get_knowledge_dictionary,
    get_ansys_doc_chunk,
    list_ansys_docs,
    rebuild_ansys_docs_index,
    search_ansys_docs,
)


@pytest.fixture
def missing_local_assets(tmp_path, monkeypatch):
    """Simulate a fresh clone where api_inventory, Documentation_clean, and Documentation_md are absent."""
    missing_docs_root = tmp_path / "docs"
    missing_api_inventory = missing_docs_root / "api_inventory"
    missing_clean_dir = missing_docs_root / "Documentation_clean"
    missing_source_dir = missing_docs_root / "Documentation_md"
    missing_subgraphs_dir = missing_clean_dir / "subgraphs"

    # API KB config
    monkeypatch.setattr(apikb_cfg, "DOCS_DIR", missing_api_inventory)
    monkeypatch.setattr(
        apikb_cfg,
        "SOURCES",
        {"mechanical": missing_api_inventory / "mechanical_api.json"},
    )
    monkeypatch.setattr(apikb_cfg, "DB_DIR", missing_clean_dir)
    monkeypatch.setattr(apikb_cfg, "DB_PATH", missing_clean_dir / "api_kb.sqlite")
    kb_query._fast_sources_current_check.cache_clear()

    # Docsearch config
    monkeypatch.setattr(docsearch_cfg, "DOCS_ROOT", missing_docs_root)
    monkeypatch.setattr(docsearch_cfg, "SOURCE_DIR", missing_source_dir)
    monkeypatch.setattr(docsearch_cfg, "CLEAN_DIR", missing_clean_dir)
    monkeypatch.setattr(docsearch_cfg, "INDEX_PATH", missing_clean_dir / "docs_index.sqlite")
    monkeypatch.setattr(
        docsearch_cfg,
        "EXTRA_SOURCE_DIRS",
        [missing_docs_root / "knowledge_dictionary"],
    )
    docsearch_index._catalog_cache.clear()

    # Federated query config
    monkeypatch.setattr(fed_query, "DOCS_CLEAN_DIR", missing_clean_dir)
    monkeypatch.setattr(fed_query, "DEFAULT_SUBGRAPHS_DIR", missing_subgraphs_dir)
    monkeypatch.setattr(fed_query, "_GLOBAL_POOL", None)

    yield tmp_path

    kb_query._fast_sources_current_check.cache_clear()
    docsearch_index._catalog_cache.clear()


def test_apikb_tools_degrade_gracefully_when_db_missing(missing_local_assets):
    for fn, args in (
        (api_search, ("AddFixedSupport",)),
        (api_get, ("Analysis",)),
        (api_path, ("Analysis", "EquivalentStress")),
        (api_validate_script, ("analysis.AddFixedSupport()", "mechanical")),
    ):
        res = fn(*args)
        assert res["ok"] is False
        assert res["status"] == "unavailable"
        assert res["error"]
        assert "extract_all_apis.py" in res["hint"]


def test_api_search_fastmcp_call_returns_structured_unavailable(missing_local_assets):
    from fastmcp import Client

    async def run():
        async with Client(mcp) as client:
            return await client.call_tool(
                "api_search",
                {"query": "AddFixedSupport", "product": "mechanical"},
                raise_on_error=False,
            )

    result = asyncio.run(run())
    assert result.is_error is False
    assert result.structured_content["ok"] is False
    assert result.structured_content["status"] == "unavailable"
    assert "extract_all_apis.py" in result.structured_content["hint"]


def test_docs_tools_degrade_gracefully_when_docs_and_index_missing(
    missing_local_assets, monkeypatch
):
    monkeypatch.setattr(docs_tools, "REPO_ROOT", missing_local_assets)

    for res in (
        list_ansys_docs(summary_only=True),
        search_ansys_docs("BeamSupport"),
        get_ansys_doc_chunk("Mechanical_Object_Reference", 0),
        rebuild_ansys_docs_index(),
        ans_get_knowledge_dictionary(),
    ):
        assert res["ok"] is False
        assert res["status"] == "unavailable"
        assert res["error"]
        assert "ANSYS_DOCS_ROOT" in res["hint"]


def test_federated_search_returns_empty_without_raising(missing_local_assets):
    res = api_federated_search(query="EquivalentStress")
    assert (res["ok"] is True and res["count"] == 0 and res["results"] == []) or (
        res["ok"] is False and res.get("status") == "unavailable"
    )


def test_entrypoint_and_mcp_list_tools_load_cleanly(missing_local_assets):
    entrypoint = importlib.import_module("ansys_unified_mcp.__main__")
    assert entrypoint.mcp is mcp

    tools = asyncio.run(mcp.list_tools())
    tool_names = {tool.name for tool in tools}
    assert {
        "api_search",
        "list_ansys_docs",
        "search_ansys_docs",
        "api_federated_search",
    } <= tool_names
