import json

import pytest

from ansys_unified_mcp.analytics.apikb import config as cfg, query
from ansys_unified_mcp.analytics.apikb.build import build_database


def test_changed_source_does_not_overwrite_existing_database(tmp_path, monkeypatch):
    source = tmp_path / 'mechanical_api.json'
    source.write_text(json.dumps({'version': '1', 'modules': {'Test': {'classes': {'Node': {'methods': []}}}}}))
    monkeypatch.setattr(cfg, 'DOCS_DIR', tmp_path)
    monkeypatch.setattr(cfg, 'SOURCES', {'mechanical': source})
    monkeypatch.setattr(cfg, 'DB_DIR', tmp_path)
    monkeypatch.setattr(cfg, 'DB_PATH', tmp_path / 'api.sqlite')
    build_database(force=True)
    before = cfg.DB_PATH.read_bytes()
    assert query._sources_are_current()
    source.write_text(source.read_text().replace('Node', 'OtherNode'))
    with pytest.raises(RuntimeError, match='stale'):
        query._get_connection()
    assert cfg.DB_PATH.read_bytes() == before


@pytest.fixture
def isolated_kb(tmp_path, monkeypatch):
    source = tmp_path / "mechanical_api.json"
    source.write_text(json.dumps({"version": "1", "modules": {"Test": {"classes": {"Node": {"methods": []}}}}}))
    monkeypatch.setattr(cfg, "DOCS_DIR", tmp_path)
    monkeypatch.setattr(cfg, "SOURCES", {"mechanical": source})
    monkeypatch.setattr(cfg, "DB_DIR", tmp_path)
    monkeypatch.setattr(cfg, "DB_PATH", tmp_path / "api.sqlite")
    build_database(force=True)
    return source


def test_added_and_removed_snapshots_are_stale(isolated_kb):
    extra = isolated_kb.parent / "mechanical_api_v251.json"
    extra.write_bytes(isolated_kb.read_bytes())
    assert not query._sources_are_current()
    extra.unlink()
    assert query._sources_are_current()
    isolated_kb.unlink()
    assert not query._sources_are_current()


def test_scan_race_fails_closed(isolated_kb, monkeypatch):
    original = cfg.source_metadata

    def changing_source(product, path):
        result = original(product, path)
        path.write_text(path.read_text() + " ")
        return result

    query._fast_sources_current_check.cache_clear()
    monkeypatch.setattr(cfg, "source_metadata", changing_source)
    with pytest.raises(RuntimeError, match="changed during scan"):
        query._sources_are_current()


def test_read_failure_does_not_rebuild(isolated_kb, monkeypatch):
    before = cfg.DB_PATH.read_bytes()
    query._fast_sources_current_check.cache_clear()

    def fail(*args):
        raise OSError("read denied")

    monkeypatch.setattr(cfg, "source_metadata", fail)
    with pytest.raises(OSError, match="read denied"):
        query._get_connection()
    assert cfg.DB_PATH.read_bytes() == before


def test_symlink_retarget_invalidates_cache(isolated_kb, tmp_path, monkeypatch):
    target = tmp_path / "other.json"
    target.write_bytes(isolated_kb.read_bytes())
    link = tmp_path / "linked.json"
    try:
        link.symlink_to(isolated_kb)
    except OSError:
        pytest.skip("symlink creation is unavailable")
    monkeypatch.setattr(cfg, "SOURCES", {"mechanical": link})
    assert query._sources_are_current()
    link.unlink()
    link.symlink_to(target)
    assert not query._sources_are_current()


def test_database_replacement_invalidates_verified_cache(isolated_kb, tmp_path):
    import os
    import sqlite3
    from contextlib import closing

    assert query._sources_are_current()
    replacement = tmp_path / "replacement.sqlite"
    replacement.write_bytes(cfg.DB_PATH.read_bytes())
    with closing(sql3_conn := sqlite3.connect(replacement)):
        sql3_conn.execute("UPDATE api_sources SET sha256 = 'wrong'")
        sql3_conn.commit()
    old_stat = cfg.DB_PATH.stat()
    os.utime(replacement, ns=(old_stat.st_atime_ns, old_stat.st_mtime_ns))
    os.replace(replacement, cfg.DB_PATH)
    assert not query._sources_are_current()


def test_hardlink_content_change_invalidates_cache(isolated_kb, tmp_path):
    import os

    alias = tmp_path / "alias.json"
    try:
        os.link(isolated_kb, alias)
    except OSError:
        pytest.skip("hardlink creation is unavailable")
    assert query._sources_are_current()
    alias.write_text(alias.read_text() + " ")
    assert not query._sources_are_current()
