import sqlite3
from pathlib import Path

import pytest

from ansys_unified_mcp.analytics.apikb import build
from scripts.api_extraction import extract_all_apis


def test_schema_race_never_creates_database(tmp_path, monkeypatch):
    tmp_path = tmp_path / 'isolated'
    tmp_path.mkdir()
    target = tmp_path / 'vanished #.sqlite'
    monkeypatch.setattr(Path, 'is_file', lambda self: True)
    assert not build._schema_is_current(target)
    assert list(tmp_path.iterdir()) == []


def test_schema_disappears_at_connect_without_recreation(tmp_path, monkeypatch):
    target = tmp_path / 'vanished #.sqlite'
    con = sqlite3.connect(target)
    con.execute('CREATE TABLE example (value)')
    con.close()
    original_connect = sqlite3.connect
    calls = []

    def disappear(database, **kwargs):
        calls.append((database, kwargs))
        target.unlink()
        return original_connect(database, **kwargs)

    monkeypatch.setattr(build.sqlite3, 'connect', disappear)
    assert not build._schema_is_current(target)
    assert len(calls) == 1
    assert 'mode=ro' in calls[0][0] and calls[0][1]['uri'] is True
    assert not target.exists()
    assert not list(tmp_path.glob('vanished*'))


def test_schema_wal_never_creates_sidecars(tmp_path):
    tmp_path = tmp_path / 'isolated'
    tmp_path.mkdir()
    target = tmp_path / 'wal.sqlite'
    with sqlite3.connect(target) as con:
        con.execute('PRAGMA journal_mode=WAL')
        con.execute('CREATE TABLE sample (value)')
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    assert not build._schema_is_current(target)
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


@pytest.mark.parametrize('option', ['', '--native-pe-exports', '--rea-metadata'])
def test_cli_fails_before_extraction(monkeypatch, option):
    monkeypatch.setattr('sys.argv', ['extract_all_apis.py', option])
    monkeypatch.setattr(extract_all_apis, 'build_native_export_snapshots', lambda: pytest.fail('write attempted'))
    monkeypatch.setattr(extract_all_apis, 'build_rea_metadata_snapshots', lambda: pytest.fail('write attempted'))
    monkeypatch.setattr(extract_all_apis, 'extract_spaceclaim', lambda: pytest.fail('write attempted'))
    with pytest.raises(RuntimeError, match='disk build.*disabled'):
        extract_all_apis.main()
