"""Story 04 增量文件索引、引用計數保護、聯邦查詢 LRU 快取隔離驗證。"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time
from pathlib import Path

import pytest

from ansys_unified_mcp.analytics.apikb import federated_query
from ansys_unified_mcp.analytics.apikb.federated_schemas import (
    DOMAIN_SUBGRAPH_FILES,
    DomainID,
    create_symbol_uid,
    init_bridge_database,
    init_subgraph_database,
)
from ansys_unified_mcp.analytics.docsearch import config, index


@pytest.fixture
def library(tmp_path: Path, monkeypatch):
    root = tmp_path / "repo"
    corpus = root / "docs" / "ANSYS_Document"
    catalog = corpus / "_catalog" / "documents.json"
    catalog.parent.mkdir(parents=True)
    clean = tmp_path / "clean"
    monkeypatch.setattr(config, "REPO_ROOT", root)
    monkeypatch.setattr(config, "DOCS_ROOT", root / "docs")
    monkeypatch.setattr(config, "SOURCE_DIR", root / "Documentation_md")
    monkeypatch.setattr(config, "CLEAN_DIR", clean)
    monkeypatch.setattr(config, "INDEX_PATH", clean / "docs_index.sqlite")
    monkeypatch.setattr(config, "EXTRA_SOURCE_DIRS", [])
    monkeypatch.setattr(config, "API_DOCS", [])
    index._catalog_cache.clear()
    return root, corpus, catalog, clean


def _make_catalog_doc(
    corpus: Path,
    doc_id: str,
    body: str,
    *,
    release: str = "v251",
    product: str = "fluent",
    category: str = "api_reference",
) -> dict:
    path = corpus / "Fluent" / release / f"{doc_id}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return {
        "id": doc_id,
        "title": doc_id,
        "product": product,
        "release": release,
        "sdk_package": "ansys-fluent-core",
        "sdk_version": "0.30.0",
        "category": category,
        "source_url": f"https://example.invalid/{doc_id}",
        "path": path.relative_to(corpus).as_posix(),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "quality": "body_present",
    }


def _write_catalog(catalog: Path, documents: list[dict]) -> None:
    catalog.write_text(
        json.dumps({"schema_version": 1, "documents": documents}),
        encoding="utf-8",
    )


def _bump_mtime(path: Path, delta_ns: int = 2_000_000_000) -> None:
    st = path.stat()
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + delta_ns))


def test_incremental_build_skip_modify_delete_and_stat_only_update(library, monkeypatch):
    root, corpus, catalog, _ = library
    config.SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    (config.SOURCE_DIR / "bootstrap.md").write_text(
        "# Bootstrap API\nBootstrapToken curated anchor.\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        config,
        "API_DOCS",
        [{
            "name": "bootstrap",
            "title": "Bootstrap API",
            "category": "api_reference",
            "product": "mechanical",
            "style": "ansys",
        }],
    )
    skills_dir = root / "agents" / "skills" / "mechanical"
    skills_dir.mkdir(parents=True)
    files = {}
    for i in range(5):
        p = skills_dir / f"doc_{i}.md"
        p.write_text(f"# Doc {i}\nTokenAlpha{i} unique engineering content.\n", encoding="utf-8")
        files[i] = p
    _write_catalog(catalog, [])

    first = index.build_index()
    assert first["ok"] is True
    assert first["incremental"] is False
    assert first["reindexed_count"] == 6
    assert first["skipped_count"] == 0
    assert first["deleted_count"] == 0

    # 0 修改：全部跳過
    second = index.build_index()
    assert second["ok"] is True
    assert second["incremental"] is True
    assert second["skipped_count"] == 6
    assert second["reindexed_count"] == 0
    assert second["stat_updated_count"] == 0
    assert second["deleted_count"] == 0

    # 僅變更 mtime、內容不變：stat 更新但不重切塊
    _bump_mtime(files[0])
    stat_only = index.build_index()
    assert stat_only["ok"] is True
    assert stat_only["incremental"] is True
    assert stat_only["skipped_count"] == 5
    assert stat_only["stat_updated_count"] == 1
    assert stat_only["reindexed_count"] == 0
    assert stat_only["deleted_count"] == 0

    # 2 修改 + 1 刪除（剩餘 3 份跳過：bootstrap + 2 skills）
    files[1].write_text("# Doc 1\nTokenModifiedOne updated body.\n", encoding="utf-8")
    _bump_mtime(files[1])
    files[2].write_text("# Doc 2\nTokenModifiedTwo updated body.\n", encoding="utf-8")
    _bump_mtime(files[2])
    files[4].unlink()

    third = index.build_index()
    assert third["ok"] is True
    assert third["incremental"] is True
    assert third["skipped_count"] == 3
    assert third["reindexed_count"] == 2
    assert third["deleted_count"] == 1
    assert third["indexed_count"] == 5

    assert index.search("TokenModifiedOne", scope="all")["count"] == 1
    assert index.search("TokenModifiedTwo", scope="all")["count"] == 1
    assert index.search("TokenAlpha4", scope="all")["count"] == 0


def test_shared_catalog_content_key_refcount_protection(library):
    _, corpus, catalog, _ = library
    shared_body = "# Shared Manual\nSharedCatalogMarker controls solver convergence.\n"
    solo_body = "# Solo Manual\nSoloCatalogMarker controls thermal damping.\n"

    shared_a = _make_catalog_doc(corpus, "shared-a", shared_body, release="v251")
    shared_b = _make_catalog_doc(corpus, "shared-b", shared_body, release="v261")
    solo = _make_catalog_doc(corpus, "solo-doc", solo_body, release="v251")
    _write_catalog(catalog, [shared_a, shared_b, solo])

    first = index.build_index()
    assert first["ok"] is True
    assert first["catalog_indexed_count"] == 3
    assert first["catalog_content_count"] == 2

    # 刪除共用清冊中的 1 份（shared-a）與獨立清冊（solo-doc）
    _write_catalog(catalog, [shared_b])
    second = index.build_index()
    assert second["ok"] is True
    assert second["incremental"] is True
    assert second["deleted_count"] == 2
    assert second["catalog_indexed_count"] == 1

    # 共用清冊的存活項目（shared-b）仍必須可檢索
    shared_hits = index.search("SharedCatalogMarker", product="fluent", release="v261")
    assert shared_hits["count"] == 1
    assert shared_hits["results"][0]["doc"] == "shared-b"
    assert "SharedCatalogMarker" in index.get_chunk("shared-b", shared_hits["results"][0]["chunk_id"])["text"]

    # 獨立文件刪除後回傳 0 筆，且分塊確實清除
    solo_hits = index.search("SoloCatalogMarker", scope="all")
    assert solo_hits["count"] == 0


def test_legacy_db_missing_stat_columns_triggers_full_upgrade(library, monkeypatch):
    root, _, catalog, _ = library
    config.SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    (config.SOURCE_DIR / "bootstrap.md").write_text(
        "# Bootstrap API\nBootstrapToken curated anchor.\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        config,
        "API_DOCS",
        [{
            "name": "bootstrap",
            "title": "Bootstrap API",
            "category": "api_reference",
            "product": "mechanical",
            "style": "ansys",
        }],
    )
    skills_dir = root / "agents" / "skills" / "mechanical"
    skills_dir.mkdir(parents=True)
    (skills_dir / "upgrade.md").write_text("# Upgrade\nUpgradeTokenLegacy\n", encoding="utf-8")
    _write_catalog(catalog, [])

    index.build_index()

    # 移除 mtime_ns 與 file_size 模擬舊版 schema
    con = sqlite3.connect(str(config.INDEX_PATH))
    try:
        con.execute("ALTER TABLE docs_meta RENAME TO docs_meta_new")
        con.execute(
            "CREATE TABLE docs_meta ("
            "name TEXT PRIMARY KEY, title TEXT, category TEXT, product TEXT, "
            "chunk_count INTEGER, chars INTEGER, source_path TEXT, release TEXT, content_hash TEXT, quality TEXT, "
            "source_url TEXT DEFAULT '', sdk_package TEXT DEFAULT '', sdk_version TEXT DEFAULT '', "
            "content_key TEXT)"
        )
        con.execute(
            "INSERT INTO docs_meta SELECT name, title, category, product, chunk_count, chars, "
            "source_path, release, content_hash, quality, source_url, sdk_package, sdk_version, content_key "
            "FROM docs_meta_new"
        )
        con.execute("DROP TABLE docs_meta_new")
        con.commit()
    finally:
        con.close()

    assert index._needs_rebuild() is True
    upgraded = index.build_index()
    assert upgraded["ok"] is True
    assert upgraded["incremental"] is False

    # 升級後下一次建置應進入增量模式
    next_run = index.build_index()
    assert next_run["incremental"] is True
    assert next_run["skipped_count"] == 2


@pytest.fixture
def temp_subgraphs(tmp_path: Path):
    subgraphs_dir = tmp_path / "subgraphs"
    subgraphs_dir.mkdir(parents=True, exist_ok=True)
    struct_db = subgraphs_dir / DOMAIN_SUBGRAPH_FILES[DomainID.STRUCTURAL]
    conn = init_subgraph_database(struct_db)
    uid = create_symbol_uid(DomainID.STRUCTURAL, "mechanical", "Mechanical.ExtAPI", 0)
    conn.execute(
        """
        INSERT INTO symbols (
            symbol_uid, domain_id, canonical_uri, fqn, symbol_kind,
            return_type_uid, is_root_entry, is_hub_anchor,
            l0_summary_json, l1_signature_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            uid,
            DomainID.STRUCTURAL,
            "ansys://structural/mechanical/Mechanical.ExtAPI#0",
            "Mechanical.ExtAPI",
            "CLASS",
            None,
            1,
            0,
            json.dumps({"summary": "Initial summary"}),
            json.dumps({"signature": "ExtAPI"}),
        ),
    )
    conn.commit()
    conn.close()

    bridge_db = subgraphs_dir / "multiphysics_bridge.sqlite"
    bconn = init_bridge_database(bridge_db)
    bconn.close()

    federated_query.clear_query_cache()
    yield subgraphs_dir, struct_db, uid
    federated_query.clear_query_cache()


def test_federated_query_lru_cache_isolation_and_mtime_invalidation(temp_subgraphs):
    subgraphs_dir, struct_db, uid = temp_subgraphs

    # 1. 首次查詢並就地竄改回傳清單與巢狀字典
    first = federated_query.search_symbols_federated(
        "ExtAPI",
        domain=DomainID.STRUCTURAL,
        level="ALL",
        subgraphs_dir=subgraphs_dir,
    )
    assert len(first) == 1
    assert first[0]["l0_summary"]["summary"] == "Initial summary"
    first[0]["l0_summary"]["summary"] = "MUTATED"
    first.clear()

    # 2. 第二次查詢必須回傳完整未竄改資料
    second = federated_query.search_symbols_federated(
        "ExtAPI",
        domain=DomainID.STRUCTURAL,
        level="ALL",
        subgraphs_dir=subgraphs_dir,
    )
    assert len(second) == 1
    assert second[0]["l0_summary"]["summary"] == "Initial summary"

    # 3. 更新資料庫內容並確保 mtime_ns 異動 -> 快取自動失效
    time.sleep(0.02)
    conn = sqlite3.connect(str(struct_db))
    try:
        conn.execute(
            "UPDATE symbols SET l0_summary_json=? WHERE symbol_uid=?",
            (json.dumps({"summary": "Updated summary"}), uid),
        )
        conn.commit()
    finally:
        conn.close()
    _bump_mtime(struct_db)

    # 重置連線池以讀取最新檔案
    pool = federated_query.get_global_pool(subgraphs_dir)
    pool.close_all()

    third = federated_query.search_symbols_federated(
        "ExtAPI",
        domain=DomainID.STRUCTURAL,
        level="ALL",
        subgraphs_dir=subgraphs_dir,
    )
    assert len(third) == 1
    assert third[0]["l0_summary"]["summary"] == "Updated summary"
