import os
import tempfile

import pytest

from ansys_unified_mcp.analytics.apikb import build, config


@pytest.mark.parametrize("force", [False, True])
@pytest.mark.parametrize("existing", [False, True])
def test_disk_build_is_unavailable_without_touching_destination(tmp_path, monkeypatch, force, existing):
    target = tmp_path / "api.sqlite"
    if existing:
        target.write_bytes(b"user data")
    monkeypatch.setattr(config, "DB_DIR", tmp_path / "uncreated")
    monkeypatch.setattr(config, "DB_PATH", target)

    def forbidden(*args, **kwargs):
        pytest.fail("disk operation attempted")

    monkeypatch.setattr(build.sqlite3, "connect", forbidden)
    monkeypatch.setattr(tempfile, "mkstemp", forbidden)
    monkeypatch.setattr(os, "replace", forbidden)
    with pytest.raises(RuntimeError, match="safe.*publication.*unavailable"):
        build.build_database(force=force)
    assert not (tmp_path / "uncreated").exists()
    assert target.read_bytes() == b"user data" if existing else not target.exists()
