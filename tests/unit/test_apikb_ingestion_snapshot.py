import hashlib
import io
import json
import sqlite3
from pathlib import Path

from ansys_unified_mcp.analytics.apikb import build, config


def test_build_uses_one_snapshot_for_metadata_and_symbols(tmp_path, monkeypatch):
    source = tmp_path / "source.json"
    raw = json.dumps({"version": "v1", "modules": {"pkg": {"classes": {"First": {}}}}}).encode()
    source.write_bytes(raw)
    other = json.dumps({"version": "v2", "modules": {"pkg": {"classes": {"Second": {}}}}})
    original_open = open

    def changing_open(file, *args, **kwargs):
        if Path(file) == source:
            return io.StringIO(other)
        return original_open(file, *args, **kwargs)

    monkeypatch.setattr("builtins.open", changing_open)
    monkeypatch.setattr(config, "DB_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.sqlite")
    monkeypatch.setattr(config, "source_snapshots", lambda: [("mechanical", source)])
    build.build_database(force=True)
    with sqlite3.connect(config.DB_PATH) as conn:
        assert conn.execute("SELECT release, sha256 FROM api_sources").fetchone() == (
            "v1", hashlib.sha256(raw).hexdigest()
        )
        assert conn.execute("SELECT name FROM symbols").fetchone() == ("First",)


def test_ingestion_fts_and_source_isolation(tmp_path):
    raw = json.dumps({
        "version": "v1",
        "modules": {"pkg": {"classes": {
            "First": {"methods": [{"name": "FindThing", "return_type": "Second"}]},
            "Second": {"methods": [{"name": "FindThing", "return_type": "Second"}]},
        }}},
    }).encode()
    later = raw.replace(b"v1", b"v2")
    conn = sqlite3.connect(":memory:")
    try:
        stats, count = build._ingest_sources(conn, [
            ("mechanical", tmp_path / "a.json", raw),
            ("mechanical", tmp_path / "b.json", later),
        ])
        assert count == 2
        assert stats["symbols"] == 4
        assert stats["unique_members"] == 2
        assert stats["symbol_members"] == 4
        assert stats["edges"] == 2
        assert conn.execute("SELECT release, sha256 FROM api_sources ORDER BY id").fetchall() == [
            ("v1", hashlib.sha256(raw).hexdigest()),
            ("v2", hashlib.sha256(later).hexdigest()),
        ]
        rows = conn.execute(
            "SELECT item_type, ref_id, source_id FROM search_fts WHERE search_fts MATCH 'FindThing'"
        ).fetchall()
        expected = conn.execute(
            "SELECT 'member', m.id, s.source_id FROM members m "
            "JOIN symbol_members sm ON sm.member_id=m.id "
            "JOIN symbols s ON s.id=sm.symbol_id GROUP BY m.id, s.source_id"
        ).fetchall()
        assert sorted(rows) == sorted(expected)
        assert len(rows) == 2
    finally:
        conn.close()


def test_bad_second_source_rolls_back(tmp_path):
    import pytest

    good = b'{"version":"v1","modules":{"pkg":{"classes":{"First":{}}}}}'
    conn = sqlite3.connect(":memory:")
    try:
        with pytest.raises(json.JSONDecodeError):
            build._ingest_sources(conn, [
                ("mechanical", tmp_path / "a.json", good),
                ("mechanical", tmp_path / "b.json", b"{"),
            ])
        assert not conn.in_transaction
        assert conn.execute("SELECT COUNT(*) FROM api_sources").fetchone() == (0,)
        assert conn.execute("SELECT COUNT(*) FROM symbols").fetchone() == (0,)
        assert conn.execute("SELECT COUNT(*) FROM search_fts").fetchone() == (0,)
    finally:
        conn.close()


def test_line_endings_and_public_metadata_decoding(tmp_path):
    import pytest

    raw = b'{\r\n"version":"v1",\r"modules":{"pkg":{"classes":{"First":{}}}}\r\n}'
    path = tmp_path / "source.json"
    path.write_bytes(raw)
    meta = config.source_metadata("mechanical", path)
    assert meta["sha256"] == hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()
    conn = sqlite3.connect(":memory:")
    try:
        build._ingest_sources(conn, [("mechanical", path, raw)])
        assert conn.execute("SELECT name FROM symbols").fetchone() == ("First",)
    finally:
        conn.close()

    for invalid, error in [(b"\xef\xbb\xbf{}", json.JSONDecodeError), (b"\xff", UnicodeDecodeError)]:
        path.write_bytes(invalid)
        conn = sqlite3.connect(":memory:")
        try:
            with pytest.raises(error):
                build._ingest_sources(conn, [("mechanical", path, invalid)])
        finally:
            conn.close()
    path.write_bytes(b"\xef\xbb\xbf" + b'{"version":"bom"}')
    assert config.source_metadata("mechanical", path)["release"] == "bom"
    path.write_bytes(b"{")
    assert config.source_metadata("mechanical", path)["release"] == "unknown"


def test_existing_transaction_is_rejected():
    import pytest

    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("CREATE TABLE existing (value INTEGER)")
        conn.execute("INSERT INTO existing VALUES (1)")
        with pytest.raises(ValueError, match="fresh exclusive"):
            build._ingest_sources(conn, [])
        assert conn.in_transaction
        assert conn.execute("SELECT value FROM existing").fetchone() == (1,)
    finally:
        conn.close()


def test_rebuild_reads_each_source_once_with_existing_database(tmp_path, monkeypatch):
    source = tmp_path / "source.json"
    source.write_bytes(b'{"version":"v1","modules":{"pkg":{"classes":{"First":{}}}}}')
    monkeypatch.setattr(config, "DB_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.sqlite")
    monkeypatch.setattr(config, "source_snapshots", lambda: [("mechanical", source)])
    build.build_database(force=True)
    original = Path.read_bytes
    reads = []

    def count_read(path):
        if path == source:
            reads.append(path)
        return original(path)

    monkeypatch.setattr(Path, "read_bytes", count_read)
    result = build.build_database(force=True)
    assert result["status"] == "success"
    assert reads == [source]


def test_cached_source_remains_in_build_when_path_disappears(tmp_path, monkeypatch):
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"
    first.write_bytes(b'{"version":"v1","modules":{"pkg":{"classes":{"First":{}}}}}')
    second.write_bytes(b'{"version":"v1","modules":{"pkg":{"classes":{"Second":{}}}}}')
    monkeypatch.setattr(config, "DB_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.sqlite")
    monkeypatch.setattr(config, "source_snapshots", lambda: [("mechanical", first), ("mechanical", second)])
    build.build_database(force=True)
    original = build._ensure_previous_sources_available

    def remove_after_guard(*args):
        original(*args)
        first.unlink()

    monkeypatch.setattr(build, "_ensure_previous_sources_available", remove_after_guard)
    build.build_database(force=True)
    with sqlite3.connect(config.DB_PATH) as conn:
        assert {row[0] for row in conn.execute("SELECT name FROM symbols")} == {"First", "Second"}
        assert conn.execute("SELECT count(*) FROM api_sources").fetchone()[0] == 2


def test_reused_temp_path_is_not_deleted_after_promotion(tmp_path, monkeypatch):
    source = tmp_path / "source.json"
    source.write_bytes(b'{"version":"v1","modules":{"pkg":{"classes":{"First":{}}}}}')
    monkeypatch.setattr(config, "DB_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.sqlite")
    monkeypatch.setattr(config, "source_snapshots", lambda: [("mechanical", source)])
    build.build_database(force=True)
    original_replace = build.os.replace
    reused = []

    def replace_and_reuse(src, dst):
        original_replace(src, dst)
        Path(src).write_bytes(b"other process")
        reused.append(Path(src))

    monkeypatch.setattr(build.os, "replace", replace_and_reuse)
    build.build_database(force=True)
    assert reused[0].read_bytes() == b"other process"


def test_unreadable_source_blocks_promotion_and_reports_temp(tmp_path, monkeypatch):
    import pytest

    source = tmp_path / "missing.json"
    monkeypatch.setattr(config, "DB_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.sqlite")
    monkeypatch.setattr(config, "source_snapshots", lambda: [("mechanical", source)])
    with pytest.raises(FileNotFoundError) as error:
        build.build_database(force=True)
    assert not config.DB_PATH.exists()
    assert "Temporary database may remain" in error.value.__notes__[0]
    assert len(list(tmp_path.glob("test.*.tmp"))) == 1



def test_unrecognized_database_is_never_replaced(tmp_path, monkeypatch):
    import sqlite3
    import pytest

    monkeypatch.setattr(config, "DB_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "user.sqlite")
    source = tmp_path / "source.json"
    source.write_text(json.dumps({"version": "v1", "modules": {"pkg": {"classes": {"First": {}}}}}))
    monkeypatch.setattr(config, "source_snapshots", lambda: [("mechanical", source)])
    for contents in (b"not a sqlite database", None):
        if contents is None:
            config.DB_PATH.unlink()
            with sqlite3.connect(str(config.DB_PATH)) as conn:
                conn.execute("CREATE TABLE personal_data (value TEXT)")
                conn.execute("INSERT INTO personal_data VALUES ('keep')")
        else:
            config.DB_PATH.write_bytes(contents)
        original = config.DB_PATH.read_bytes()
        for force in (False, True):
            with pytest.raises(RuntimeError, match="existing database"):
                build.build_database(force=force)
            assert config.DB_PATH.read_bytes() == original


def test_error_without_add_note_keeps_original_and_reports_temp(tmp_path, monkeypatch, capsys):
    import pytest

    class LegacyError(Exception):
        add_note = None

    original = LegacyError("original failure")
    monkeypatch.setattr(config, "DB_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.sqlite")
    monkeypatch.setattr(config, "source_snapshots", lambda: [])
    def fail(*args, **kwargs):
        raise original
    monkeypatch.setattr(build, "_ingest_sources", fail)
    with pytest.raises(LegacyError) as caught:
        build.build_database()
    assert caught.value is original
    assert "Temporary database may remain" in capsys.readouterr().err



def test_publication_cannot_overwrite_racing_file(tmp_path, monkeypatch):
    import pytest

    source = tmp_path / "source.json"
    source.write_text(json.dumps({"version": "v1", "modules": {"pkg": {"classes": {"First": {}}}}}))
    target = tmp_path / "target.sqlite"
    monkeypatch.setattr(config, "DB_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", target)
    monkeypatch.setattr(config, "source_snapshots", lambda: [("mechanical", source)])
    original_link = build.os.link

    def race(src, dst):
        target.write_bytes(b"concurrent user data")
        return original_link(src, dst)

    monkeypatch.setattr(build.os, "link", race)
    with pytest.raises((RuntimeError, FileExistsError)):
        build.build_database(force=True)
    assert target.read_bytes() == b"concurrent user data"
