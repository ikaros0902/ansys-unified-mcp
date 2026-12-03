import asyncio

import pytest

pytest.importorskip("fastmcp")


def test_stale_api_search_error_preserves_database_guidance(monkeypatch):
    from fastmcp import Client

    from ansys_unified_mcp.analytics.apikb import query
    from ansys_unified_mcp.shared import mcp
    import ansys_unified_mcp.tools.apikb_tools  # noqa: F401

    monkeypatch.setattr(query, "_sources_are_current", lambda: False)

    async def run():
        async with Client(mcp) as client:
            return await client.call_tool("api_search", {"query": "example"}, raise_on_error=False)

    result = asyncio.run(run())
    assert result.is_error
    message = " ".join(item.text for item in result.content if hasattr(item, "text"))
    assert "stale" in message.lower()
    assert "preserved" in message.lower()
    assert "no safe disk build or update" in message.lower()
    assert "build_database" not in message
    assert "force=True" not in message
