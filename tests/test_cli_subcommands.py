# -*- coding: utf-8 -*-
"""Story 03 CLI 子命令與預設隱藏工具可見性契約測試。"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from ansys_unified_mcp import cli
from ansys_unified_mcp import __main__ as mcp_main


def _run(coro):
    return asyncio.run(coro)


def _run_cli_subprocess(args: list[str], cwd: Path, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    src_dir = str(Path(__file__).resolve().parents[1] / "src")
    env["PYTHONPATH"] = src_dir + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        [sys.executable, "-m", "ansys_unified_mcp", *args],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_docs_index_check_missing_returns_exit_3(tmp_path: Path, monkeypatch, capsys):
    from ansys_unified_mcp.analytics.docsearch import config as doc_cfg

    missing = tmp_path / "missing_docs_index.sqlite"
    monkeypatch.setattr(doc_cfg, "INDEX_PATH", missing)

    code = cli.main(["docs-index", "--check", "--json"])
    out = json.loads(capsys.readouterr().out.strip())

    assert code == 3
    assert out["ok"] is False
    assert out["error_code"] == "INDEX_NOT_BUILT"


def test_docs_index_check_present_returns_exit_0(tmp_path: Path, monkeypatch, capsys):
    from ansys_unified_mcp.analytics.docsearch import config as doc_cfg

    existing = tmp_path / "docs_index.sqlite"
    existing.write_bytes(b"sqlite-placeholder")
    monkeypatch.setattr(doc_cfg, "INDEX_PATH", existing)

    code = cli.main(["docs-index", "--check", "--json"])
    out = json.loads(capsys.readouterr().out.strip())

    assert code == 0
    assert out["ok"] is True
    assert out["action"] == "check"
    assert out["size_bytes"] == len(b"sqlite-placeholder")


def test_docs_index_subprocess_no_server_side_effects(tmp_path: Path):
    """執行 docs-index --check --json 子程序時不得匯入 connection_manager 或建立 .runtime/logs。"""
    src_dir = str(Path(__file__).resolve().parents[1] / "src")
    env = os.environ.copy()
    env["PYTHONPATH"] = src_dir
    env["ANSYS_DOCS_ROOT"] = str(tmp_path / "no_docs")

    probe_code = (
        "import json, sys; "
        "from ansys_unified_mcp import __main__ as m; "
        "rc = m.main(['docs-index', '--check', '--json']); "
        "sys.stderr.write(json.dumps({'cm_loaded': 'ansys_unified_mcp.bridges.connection_manager' in sys.modules})); "
        "raise SystemExit(rc)"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe_code],
        cwd=str(tmp_path),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert proc.returncode == 3
    stdout_payload = json.loads(proc.stdout.strip())
    assert stdout_payload["ok"] is False
    assert stdout_payload["error_code"] == "INDEX_NOT_BUILT"

    stderr_payload = json.loads(proc.stderr.strip())
    assert stderr_payload["cm_loaded"] is False
    assert not (tmp_path / ".runtime" / "logs").exists()


def test_apikb_query_missing_index_returns_exit_3(tmp_path: Path, monkeypatch, capsys):
    from ansys_unified_mcp.analytics.apikb import config as apikb_cfg
    from ansys_unified_mcp.analytics.apikb import federated_pool

    monkeypatch.setattr(apikb_cfg, "DB_PATH", tmp_path / "missing_api_kb.sqlite")
    monkeypatch.setattr(federated_pool, "DEFAULT_SUBGRAPHS_DIR", tmp_path / "missing_subgraphs")

    rc_sym = cli.main(["apikb-query", "--symbol", "Analysis", "--json"])
    out_sym = json.loads(capsys.readouterr().out.strip())
    assert rc_sym == 3
    assert out_sym["ok"] is False
    assert out_sym["error_code"] == "INDEX_NOT_BUILT"

    rc_path = cli.main(["apikb-query", "--path", "1:2", "--json"])
    out_path = json.loads(capsys.readouterr().out.strip())
    assert rc_path == 3
    assert out_path["ok"] is False
    assert out_path["error_code"] == "INDEX_NOT_BUILT"


def test_batch_wb_generate_and_validate(tmp_path: Path, capsys):
    spec_file = tmp_path / "wb_spec.json"
    out_wbjn = tmp_path / "create_static.wbjn"
    spec_file.write_text(
        json.dumps(
            {
                "analysis_type": "static_structural",
                "project_dir": str(tmp_path / "proj"),
                "project_name": "unit_test_proj",
            }
        ),
        encoding="utf-8",
    )

    rc_gen = cli.main(
        ["batch-wb", "--action", "generate-wbjn", "--spec", str(spec_file), "--out", str(out_wbjn), "--json"]
    )
    out_gen = json.loads(capsys.readouterr().out.strip())
    assert rc_gen == 0
    assert out_gen["ok"] is True
    assert out_wbjn.is_file()

    val_spec = tmp_path / "val_spec.json"
    val_spec.write_text(json.dumps({"journal_path": str(out_wbjn)}), encoding="utf-8")
    rc_val = cli.main(["batch-wb", "--action", "validate-wbjn", "--spec", str(val_spec), "--json"])
    out_val = json.loads(capsys.readouterr().out.strip())
    assert rc_val == 0
    assert out_val["ok"] is True
    assert out_val["valid"] is True


def test_sound_calc_zwicker_and_sharpness(tmp_path: Path, capsys):
    tone_file = tmp_path / "tone.json"
    tone_file.write_text(
        json.dumps({"frequency": 1000.0, "spl_db": 40.0, "field_type": "free"}),
        encoding="utf-8",
    )

    rc_l = cli.main(["sound-calc", "--metric", "zwicker-loudness", "--input", str(tone_file), "--json"])
    out_l = json.loads(capsys.readouterr().out.strip())
    assert rc_l == 0
    assert out_l["ok"] is True
    assert out_l["loudness_sone"] == pytest.approx(1.0, rel=0.15)

    rc_s = cli.main(["sound-calc", "--metric", "sharpness", "--input", str(tone_file), "--json"])
    out_s = json.loads(capsys.readouterr().out.strip())
    assert rc_s == 0
    assert out_s["ok"] is True
    assert out_s["sharpness_acum"] > 0.0


def test_serve_dispatches_profile(monkeypatch):
    captured: dict[str, object] = {}

    def _fake_run_server(profile=None):
        captured["profile"] = profile

    monkeypatch.setattr(mcp_main, "run_mcp_server", _fake_run_server)
    rc = cli.main(["serve", "--profile", "core_cae"])
    assert rc == 0
    assert captured["profile"] == "core_cae"


def test_invalid_subcommand_returns_exit_2(tmp_path: Path):
    proc = _run_cli_subprocess(["not-a-command", "--json"], cwd=tmp_path)
    assert proc.returncode == 2
    payload = json.loads(proc.stdout.strip())
    assert payload["ok"] is False
    assert payload["error_code"] == "INVALID_ARGUMENTS"


def test_visibility_hides_default_offline_tools_and_preserves_meta_router(monkeypatch):
    """ANSYS_MCP_EXPOSE_OFFLINE_TOOLS=0 時頂層 list_tools 隱藏離線工具；設為 1 時暴露；ans_call_domain_tool 仍可呼叫。"""
    from fastmcp import Client
    from ansys_unified_mcp.shared import mcp

    # 確保伺服器工具模組已載入（但不啟動 stdio loop）
    mcp_main._load_server_modules("all")

    hidden_samples = {
        "list_ansys_docs",
        "api_search",
        "sound_calculate_zwicker_loudness",
        "run_workbench_journal",
        "workflow_run_drop_test",
        "create_thermal_bar_demo_live",
        "create_static_structural_system_live",
    }
    stateful_samples = {
        "ans_session_status",
        "ans_call_domain_tool",
        "start_workbench_bridge",
        "execute_workbench_script",
        "create_workbench_analysis_system_live",
    }

    async def _list_and_call():
        async with Client(mcp) as c:
            tools = {t.name for t in await c.list_tools()}
            res = await c.call_tool(
                "ans_call_domain_tool",
                {
                    "domain": "sound",
                    "tool_name": "sound_calculate_zwicker_loudness",
                    "arguments": {"frequency": 1000.0, "spl_db": 40.0},
                },
            )
            return tools, res.data

    # 關閉暴露（預設隱藏）
    monkeypatch.setenv("ANSYS_MCP_EXPOSE_OFFLINE_TOOLS", "0")
    hidden_tools, call_res = _run(_list_and_call())
    assert hidden_samples.isdisjoint(hidden_tools), (
        f"Expected hidden tools to be filtered out, found: {hidden_samples & hidden_tools}"
    )
    assert stateful_samples.issubset(hidden_tools), (
        f"Missing stateful/core tools: {stateful_samples - hidden_tools}"
    )
    assert call_res["status"] == "success"
    assert call_res["data"]["ok"] is True

    # 開啟暴露
    monkeypatch.setenv("ANSYS_MCP_EXPOSE_OFFLINE_TOOLS", "1")
    exposed_tools, _ = _run(_list_and_call())
    assert hidden_samples.issubset(exposed_tools), (
        f"Expected hidden tools to be exposed when flag=1, missing: {hidden_samples - exposed_tools}"
    )


def test_meta_router_discovers_default_hidden_domains(monkeypatch):
    """ANSYS_MCP_EXPOSE_OFFLINE_TOOLS=0 下，ans_list_domain_tools 仍須列出 workflow 與 sound 完整工具。"""
    from ansys_unified_mcp.tools.meta_router_tools import ans_list_domain_tools

    mcp_main._load_server_modules("all")
    monkeypatch.setenv("ANSYS_MCP_EXPOSE_OFFLINE_TOOLS", "0")

    wf_res = _run(ans_list_domain_tools(domain="workflow"))
    snd_res = _run(ans_list_domain_tools(domain="sound"))

    assert wf_res["status"] == "success"
    wf_names = {t["name"] for t in wf_res["data"]["tools"]}
    assert "workflow_run_drop_test" in wf_names
    assert wf_res["data"]["tool_count"] >= 4

    assert snd_res["status"] == "success"
    snd_names = {t["name"] for t in snd_res["data"]["tools"]}
    assert "sound_calculate_zwicker_loudness" in snd_names
    assert "sound_calculate_sharpness" in snd_names
    assert "sound_calculate_sound_pressure_level" in snd_names
