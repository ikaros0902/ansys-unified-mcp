# -*- coding: utf-8 -*-
"""FP-Story-04 / BDD-02 / Canary-02: zero-token delivery layer tests."""

from __future__ import annotations

import json
from pathlib import Path
import re

import pytest

from ansys_unified_mcp import cli
from ansys_unified_mcp.core.distill_manifest import (
    DeliveryTarget,
    validate_zero_token_manifest,
)

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / "scripts" / "deploy" / "templates"


def _write(tmp_path: Path, name: str, data) -> Path:
    p = tmp_path / name
    p.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    return p


def _run(capsys, *argv: str):
    code = cli.main(list(argv))
    out = capsys.readouterr().out.strip()
    return code, (json.loads(out) if out else {})


def test_happy_path_zero_tokens_no_fastmcp(tmp_path, capsys, monkeypatch):
    import ansys_unified_mcp.__main__ as entry

    def _boom(*a, **k):
        raise AssertionError("MCP server must not start")

    monkeypatch.setattr(entry, "run_mcp_server", _boom, raising=False)
    params = _write(tmp_path, "p.json", {
        "M": 3, "N": 3, "size_x": 10, "size_y": 10, "pitch_x": 15, "pitch_y": 15,
        "output_dir": str(tmp_path / "out"),
    })
    code, payload = _run(capsys, "--json", "run-deterministic",
                         "--workflow", "box-array", "--params-json", str(params))
    assert code == 0 and payload["ok"] is True
    assert payload["llm_tokens"] == 0
    assert payload["count"] == 9
    assert payload["extent_x"] == 40 and payload["extent_y"] == 40
    assert (tmp_path / "out" / "run_result.json").is_file()


@pytest.mark.parametrize("m,n", [(0, 3), (3, 0), (-1, 3), (3, -2)])
def test_canary_non_positive_mn_rejected(tmp_path, capsys, m, n):
    params = _write(tmp_path, "p.json", {"M": m, "N": n})
    code, payload = _run(capsys, "--json", "run-deterministic",
                         "--workflow", "box-array", "--params-json", str(params))
    assert code != 0 and payload["ok"] is False
    assert payload["error_code"] == "INVALID_PARAMETER"


def test_missing_params_file(tmp_path, capsys):
    code, payload = _run(capsys, "--json", "run-deterministic", "--workflow", "box-array",
                         "--params-json", str(tmp_path / "nope.json"))
    assert code != 0 and payload["error_code"] == "PARAMS_FILE_NOT_FOUND"


def test_non_json_params(tmp_path, capsys):
    params = _write(tmp_path, "p.json", "not json {")
    code, payload = _run(capsys, "--json", "run-deterministic",
                         "--workflow", "box-array", "--params-json", str(params))
    assert code != 0 and payload["error_code"] == "PARAMS_NOT_JSON"


def test_unknown_workflow(tmp_path, capsys):
    params = _write(tmp_path, "p.json", {"M": 1, "N": 1})
    code, payload = _run(capsys, "--json", "run-deterministic",
                         "--workflow", "bogus", "--params-json", str(params))
    assert code != 0 and payload["error_code"] == "UNKNOWN_WORKFLOW"


def test_existing_subcommands_still_parse():
    parser = cli.build_parser()
    for sub in ("serve", "docs-index", "apikb-query", "batch-wb", "sound-calc"):
        assert sub in parser._subparsers._group_actions[0].choices


def test_delivery_target_enum():
    assert {t.value for t in DeliveryTarget} == {
        "CLI_BATCH", "POWERSHELL_GUI", "EMBEDDED_HTML", "FASTAPI_SERVICE"}


def test_manifest_valid(tmp_path):
    m = _write(tmp_path, "m.json", {"target": "CLI_BATCH", "entry": "run.ps1", "files": ["a/b.txt"]})
    assert validate_zero_token_manifest(m) == (True, [])


@pytest.mark.parametrize("data,tag", [
    ({"target": "EMBEDDED_HTML", "src": "https://cdn.example.com/x.js"}, "EXTERNAL_URL"),
    ({"target": "EMBEDDED_HTML", "src": "//cdn.example.com/x.js"}, "EXTERNAL_URL"),
    ({"target": "CLI_BATCH", "name": "{{ workflow_name }}"}, "UNRESOLVED_PLACEHOLDER"),
    ({"target": "CLI_BATCH", "files": ["../secret.txt"]}, "PATH_TRAVERSAL"),
    ({"target": "CLI_BATCH", "entry": "C:\\Windows\\x.ps1"}, "PATH_TRAVERSAL"),
    ({"target": "NOPE"}, "INVALID_TARGET"),
])
def test_manifest_rejections(tmp_path, data, tag):
    ok, errs = validate_zero_token_manifest(_write(tmp_path, "m.json", data))
    assert not ok and any(e.startswith(tag) for e in errs)


def test_manifest_missing_and_bad_json(tmp_path):
    assert validate_zero_token_manifest(tmp_path / "x.json")[0] is False
    assert validate_zero_token_manifest(_write(tmp_path, "b.json", "{"))[0] is False


def test_templates_ascii_and_offline():
    ps1 = (TEMPLATES / "gui_launcher_template.ps1").read_bytes()
    html = (TEMPLATES / "embedded_panel_template.html").read_bytes()
    for blob in (ps1, html):
        blob.decode("ascii")
    text = html.decode("ascii")
    urls = [u for u in re.findall(r"https?://[^\s\"']+", text)
            if u != "http://www.w3.org/2000/svg"]
    assert urls == []
    assert "<script src" not in text and "<link" not in text
    ps1_text = ps1.decode("ascii")
    for token in ("System.Windows.Forms", "ComboBox", "Start-Process", "run-deterministic"):
        assert token in ps1_text
    assert "<svg" in text and "paste" in text
