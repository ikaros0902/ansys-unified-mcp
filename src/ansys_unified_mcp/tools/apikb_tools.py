"""
ANSYS API 知識庫 MCP 工具層 (API Knowledge Base MCP Tools)
提供 Agent 快速檢索 API 符號、獲取成員定義、尋找物件導航鏈、以及腳本 API 靜態校驗功能。
"""

from __future__ import annotations
import json
import threading
from pathlib import Path
from typing import Optional

from ansys_unified_mcp.shared import mcp, as_envelope as _envelope
from ansys_unified_mcp.analytics.apikb import query as kb_query
from ansys_unified_mcp.analytics.apikb import validate as kb_validate
from ansys_unified_mcp.analytics.apikb import federated_query as fed_query
from ansys_unified_mcp.analytics.apikb.synonyms import expand_query_terms


_APIKB_UNAVAILABLE_HINT = (
    "Run scripts/api_extraction/extract_all_apis.py or build API KB first."
)


def _apikb_call(fn, /, *args, **kwargs):
    """Execute an API KB backend call, degrading gracefully when local DB is absent."""
    try:
        return fn(*args, **kwargs), None
    except (FileNotFoundError, RuntimeError) as exc:
        if isinstance(exc, RuntimeError):
            msg = str(exc).lower()
            if "stale" in msg and "preserved" in msg:
                raise
        return None, _envelope(
            {
                "ok": False,
                "status": "unavailable",
                "error": str(exc),
                "hint": _APIKB_UNAVAILABLE_HINT,
            }
        )


_CATALOG_LOCK = threading.Lock()
_CATALOG_CACHE: dict[tuple[str, int, int], dict[str, list[dict]]] = {}


def _load_examples_catalog(catalog_path: Path) -> dict[str, list[dict]]:
    resolved = str(catalog_path.resolve())
    st = catalog_path.stat()
    cache_key = (resolved, st.st_mtime_ns, st.st_size)
    with _CATALOG_LOCK:
        cached = _CATALOG_CACHE.get(cache_key)
        if cached is not None:
            return cached
    with open(catalog_path, "r", encoding="utf-8") as f:
        loaded: dict[str, list[dict]] = json.load(f)
    with _CATALOG_LOCK:
        _CATALOG_CACHE.clear()
        _CATALOG_CACHE[cache_key] = loaded
    return loaded


def _dedupe_sources(results: list[dict]) -> tuple[list[dict], dict[str, dict]]:
    sources: dict[str, dict] = {}
    key_by_sig: dict[tuple, str] = {}
    compact_results: list[dict] = []
    for item in results:
        entry = dict(item)
        src = entry.pop("source", None) or {}
        sig = (
            entry.get("product", ""),
            entry.get("release", ""),
            entry.get("interface", ""),
            src.get("path", ""),
            src.get("sha256", ""),
            src.get("sdk_version", ""),
            src.get("artifact_sha256", ""),
            src.get("rea_evidence_id", ""),
        )
        src_key = key_by_sig.get(sig)
        if src_key is None:
            base = f"{entry.get('product', 'unknown')}:{entry.get('release', 'unknown')}"
            src_key = base
            idx = 2
            while src_key in sources:
                src_key = f"{base}#{idx}"
                idx += 1
            key_by_sig[sig] = src_key
            sources[src_key] = src
        entry["source_id"] = src_key
        compact_results.append(entry)
    return compact_results, sources


@mcp.tool(
    annotations={
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    }
)
def api_search(query: str, product: str = "", kind: str = "", top_k: int = 8) -> dict:
    """Search symbols from indexed ANSYS API, SDK, and REA snapshots.

    Args:
        query: API name or search term, such as "AddFixedSupport" or "DatumPlaneCreator".
        product: Optional APIKB source key, such as "mechanical", "spaceclaim", or "act_core_rea".
        kind: Optional symbol kind: "class", "method", "property", "enum", "keyword", "symbol", or "member".
        top_k: Maximum number of results to return. Default is 8.
    """
    results, err = _apikb_call(
        kb_query.search,
        query=query,
        product=product or None,
        kind=kind or None,
        top_k=top_k,
    )
    if err is not None:
        return err
    compact_results, sources = _dedupe_sources(results)
    return _envelope(
        {
            "query": query,
            "product": product or "all",
            "count": len(compact_results),
            "sources": sources,
            "results": compact_results,
        }
    )


@mcp.tool(
    annotations={
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    }
)
def api_get(
    fqname: str,
    include: str = "members,edges",
    limit: int = 50,
    product: Optional[str] = None,
    release: Optional[str] = None,
    interface: Optional[str] = None,
    include_docs: bool = False,
) -> dict:
    """Get definition of a specific API symbol, including its methods, properties, and connected type links.

    Args:
        fqname: Fully-qualified name or class name (e.g. "Ansys.ACT.Automation.Mechanical.Analysis", "Analysis", "Part").
        include: Comma-separated list of details to include: "members,edges", "members", or "edges".
        limit: Maximum number of members and edges to return (default: 50).
        product: Optional product key, such as "optislang_core".
        release: Optional product release recorded by the snapshot.
        interface: Optional source interface name for selecting a specific snapshot.
        include_docs: Whether to include per-member doc strings and status metadata (default: False).
    """
    include_tuple = tuple(item.strip() for item in include.split(",") if item.strip())
    detail, err = _apikb_call(
        kb_query.get,
        fqname=fqname,
        include=include_tuple,
        limit=limit,
        product=product,
        release=release,
        interface=interface,
        include_docs=include_docs,
    )
    if err is not None:
        return err
    if not detail:
        return _envelope(
            {"found": False, "error": f"Symbol '{fqname}' not found in API Knowledge Base."}
        )
    if detail.get("ambiguous"):
        return _envelope(
            {
                "found": False,
                "ambiguous": True,
                "candidates": detail["candidates"],
                "error": "Specify product, release, or interface to select one API source.",
            }
        )
    return _envelope({"found": True, "symbol": detail})


@mcp.tool(
    annotations={
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    }
)
def api_path(
    from_type: str,
    to_type: str,
    product: str = "",
    max_depth: int = 4,
    report_ambiguity: bool = True,
) -> dict:
    """Find object-navigation paths between two API types in the Knowledge Graph (e.g. from Analysis to EquivalentStress).

    Args:
        from_type: Source type or class name (e.g. "Analysis").
        to_type: Target type or class name (e.g. "EquivalentStress").
        product: Optional product filter.
        max_depth: Maximum navigation depth (default: 4).
        report_ambiguity: When True, return candidate sources when symbol names collide across products (default: True).
    """
    paths, err = _apikb_call(
        kb_query.path,
        from_type=from_type,
        to_type=to_type,
        product=product or None,
        max_depth=max_depth,
        report_ambiguity=report_ambiguity,
    )
    if err is not None:
        return err
    if isinstance(paths, dict) and paths.get("ambiguous"):
        return _envelope(
            {
                "ok": False,
                "ambiguous": True,
                "from": from_type,
                "to": to_type,
                "from_candidates": paths.get("from_candidates", []),
                "to_candidates": paths.get("to_candidates", []),
                "paths_count": 0,
                "paths": [],
                "error": "Ambiguous symbol across multiple API sources; specify product to disambiguate.",
            }
        )
    return _envelope({"from": from_type, "to": to_type, "paths_count": len(paths), "paths": paths})


@mcp.tool(
    annotations={
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    }
)
def api_validate_script(
    code: str, product: str, release: str = "", interface: str = ""
) -> dict:
    """Statically validate a Python, ACT, or PyAnsys script against the official API dictionary.

    Args:
        code: Script code snippet to validate.
        product: Target product domain key (e.g. "mechanical", "spaceclaim", "pyaedt", "fluent_core", "mapdl", "dpf", "rocky", "motorcad", "speos", "reaction_chemkin").
        release: Optional exact product release filter (e.g. "v251", "v261").
        interface: Optional specific source interface filter.
    """
    report, err = _apikb_call(
        kb_validate.validate_script,
        code=code,
        product=product,
        release=release or None,
        interface=interface or None,
    )
    if err is not None:
        return err
    return _envelope(report)


@mcp.tool(
    annotations={
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    }
)
def ans_search_official_examples(
    query: str = "", product: str = "", top_k: int = 5, compact: bool = True
) -> dict:
    """Search official PyAnsys and ANSYS verified code examples.

    Args:
        query: Keyword query for example title, purpose, or API method.
        product: Optional product filter (e.g. "mechanical", "mapdl", "fluent", "pyaedt", "geometry").
        top_k: Maximum number of ranked examples to return (default: 5).
        compact: When True, omits verbose steps arrays from returned examples (default: True).
    """
    from ansys_unified_mcp.analytics.docsearch import config as docsearch_config

    catalog_path = (
        docsearch_config.REPO_ROOT
        / "src"
        / "ansys_unified_mcp"
        / "resources"
        / "manifests"
        / "official_examples_catalog.json"
    )
    if not catalog_path.is_file():
        return _envelope(
            {
                "ok": False,
                "error": "Official examples catalog not found. Run scrape_pyansys_examples.py first.",
            }
        )

    try:
        catalog = _load_examples_catalog(catalog_path)
    except Exception as exc:
        return _envelope({"ok": False, "error": f"Failed to load examples catalog: {exc}"})

    results = []
    prod_lower = product.strip().lower()
    query_lower = query.strip().lower()
    synonym_terms = [s.lower() for s in expand_query_terms(query)] if query_lower else []

    for p_key, examples in catalog.items():
        if prod_lower and prod_lower not in p_key.lower():
            continue
        for ex in examples:
            score = 0
            if query_lower:
                text_blob = (
                    f"{ex.get('title', '')} {' '.join(ex.get('steps', []))} "
                    f"{ex.get('verification', '')} {ex.get('id', '')}"
                ).lower()
                if query_lower in text_blob:
                    score += 10
                else:
                    words = query_lower.split()
                    matched_words = sum(1 for w in words if w in text_blob)
                    score += matched_words * 2
                if synonym_terms:
                    score += sum(1 for syn in synonym_terms if syn in text_blob)
                if score == 0:
                    continue
            else:
                score = 1

            projected = (
                {k: v for k, v in ex.items() if k != "steps"}
                if compact
                else dict(ex)
            )
            results.append({"product": p_key, "score": score, "example": projected})

    results.sort(key=lambda x: x["score"], reverse=True)
    top_results = results[: max(1, min(top_k, 20))]

    return _envelope(
        {
            "ok": True,
            "query": query,
            "product": product or "all",
            "compact": compact,
            "count": len(top_results),
            "results": top_results,
        }
    )


@mcp.tool(
    annotations={
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    }
)
def api_federated_path(
    from_uid: int,
    to_uid: int,
    path_semantics: str = "",
    max_hops: int = 8,
    limit: int = 10,
) -> dict:
    """Find object-navigation paths across 10 physics subgraphs using 2-Stage 8-Hop Meet-in-the-Middle Join.

    Args:
        from_uid: 64-bit deterministic symbol_uid of the source API entity.
        to_uid: 64-bit deterministic symbol_uid of the target API entity.
        path_semantics: Optional filter for path semantics: "FACTORY_CREATE", "READ_TRAVERSAL", or "CROSS_BRIDGE".
        max_hops: Maximum traversal depth between 1 and 8 hops (default: 8).
        limit: Maximum number of paths to return (default: 10).
    """
    paths, err = _apikb_call(
        fed_query.query_api_path,
        from_uid=from_uid,
        to_uid=to_uid,
        path_semantics=path_semantics or None,
        max_hops=max_hops,
        limit=limit,
    )
    if err is not None:
        return err
    return _envelope(
        {
            "from_uid": from_uid,
            "to_uid": to_uid,
            "max_hops": max_hops,
            "paths_count": len(paths),
            "paths": paths,
        }
    )


@mcp.tool(
    annotations={
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    }
)
def api_federated_search(
    query: str,
    domain: str = "",
    kind: str = "",
    level: str = "L0",
    top_k: int = 10,
) -> dict:
    """Federated symbol search across 10 physics domains returning progressive L0/L1 cards.

    Args:
        query: Symbol name, FQN prefix, or method keyword.
        domain: Optional domain filter: "foundation", "structural", "fluids", "electromagnetics", "optics", "thermal", "multibody", "particles", "materials", "framework".
        kind: Optional symbol kind filter: "CLASS", "PROPERTY", "METHOD", "ENUM".
        level: Progressive card level: "L0" (~50 tokens summary), "L1" (~250 tokens signature), or "ALL".
        top_k: Maximum number of symbols to return (default: 10).
    """
    hits, err = _apikb_call(
        fed_query.search_symbols_federated,
        query=query,
        domain=domain or None,
        kind=kind or None,
        level=level,
        top_k=top_k,
    )
    if err is not None:
        return err
    return _envelope(
        {
            "query": query,
            "domain": domain or "all",
            "level": level,
            "count": len(hits),
            "results": hits,
        }
    )


@mcp.tool(
    annotations={
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    }
)
def api_cross_bridge(
    coupling_type: str = "",
    source_domain: str = "",
    target_domain: str = "",
    variable_name: str = "",
) -> dict:
    """Query multiphysics interface variable pairings from multiphysics_bridge.sqlite.

    Args:
        coupling_type: Optional multiphysics coupling type: "FSI", "CHT", "MBD-DEM", "STOP".
        source_domain: Source physics domain name or ID.
        target_domain: Target physics domain name or ID.
        variable_name: Interface variable name filter (e.g. "Force", "HeatFlux", "Displacement").
    """
    bridges, err = _apikb_call(
        fed_query.query_cross_domain_bridge,
        coupling_type=coupling_type or None,
        source_domain=source_domain or None,
        target_domain=target_domain or None,
        variable_name=variable_name or None,
    )
    if err is not None:
        return err
    return _envelope(
        {
            "coupling_type": coupling_type or "all",
            "count": len(bridges),
            "bridges": bridges,
        }
    )
