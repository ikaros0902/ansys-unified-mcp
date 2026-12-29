# -*- coding: utf-8 -*-
"""Unit tests for FP-Story-05 runtime complexity routing and telemetry.

Covers BDD-03 and Canary-03 assertions:
- Tier 0..3 classification accuracy.
- Unsafe downgrade rejection for Tier-3 expert tasks.
- Invalid token budget rejection without silent unlimited fallback.
- Escalation to expert tier after repeated failures.
- JSONL token metric persistence, sanitization, silent stdout, and IO resilience.
- Compact telemetry attachment in Meta-Router envelopes.

All comments and docstrings in this module strictly use ASCII English.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from ansys_unified_mcp.core.routing_policy import ExecutionTier, classify_task_tier
from ansys_unified_mcp.core.telemetry import record_tool_token_metric
from ansys_unified_mcp.tools.meta_router_tools import ans_call_domain_tool, ans_list_domain_tools


class TestClassifyTaskTier:
    """Tests for runtime execution tier classification."""

    def test_tier0_deterministic_bundle_ready(self) -> None:
        res = classify_task_tier(
            "repeatable_parametric_run",
            context={"deterministic_bundle_ready": True},
        )
        assert res["tier"] == ExecutionTier.TIER0_ZERO_TOKEN
        assert res["recommended_model_class"] == "none"
        assert res["prefer_cli_or_gui"] is True
        assert isinstance(res["reason"], str) and len(res["reason"]) > 0

    def test_tier1_lightweight_version_and_apikb(self) -> None:
        for query in ("ans_list_installed_versions", "apikb_signature_lookup"):
            res = classify_task_tier(query)
            assert res["tier"] == ExecutionTier.TIER1_LIGHTWEIGHT
            assert res["recommended_model_class"] in ("none", "flash_lite", "flash")
            assert res["prefer_cli_or_gui"] is True

    def test_tier1_schema_lookup_uses_flash(self) -> None:
        res = classify_task_tier("ans_list_domain_tools", context={"detail_level": "schema"})
        assert res["tier"] == ExecutionTier.TIER1_LIGHTWEIGHT
        assert res["recommended_model_class"] == "flash"

    def test_tier2_standard_single_domain_setup(self) -> None:
        res = classify_task_tier("single_product_mesh_setup")
        assert res["tier"] == ExecutionTier.TIER2_STANDARD
        assert res["recommended_model_class"] == "inherit"
        assert res["prefer_cli_or_gui"] is False

    def test_tier3_multiphysics_and_divergence_debug(self) -> None:
        for query in ("multiphysics_divergence_debug", "lsdyna_drop_test_penetration"):
            res = classify_task_tier(query)
            assert res["tier"] == ExecutionTier.TIER3_EXPERT
            assert res["recommended_model_class"] == "pro"
            assert res["prefer_cli_or_gui"] is False

    def test_repeated_failures_escalate_to_expert(self) -> None:
        res = classify_task_tier("mechanical_set_mesh", context={"consecutive_failures": 2})
        assert res["tier"] == ExecutionTier.TIER3_EXPERT
        assert res["recommended_model_class"] == "pro"

    def test_canary03_unsafe_downgrade_rejected(self) -> None:
        with pytest.raises(ValueError, match="UNSAFE_DOWNGRADE"):
            classify_task_tier(
                "multiphysics_divergence_debug",
                context={"requested_model_class": "flash_lite"},
            )

    @pytest.mark.parametrize("bad_budget", [0, -100, -0.5, float("nan"), float("inf"), True, "abc"])
    def test_canary03_invalid_token_budget_rejected(self, bad_budget: object) -> None:
        with pytest.raises(ValueError, match="INVALID_TOKEN_BUDGET"):
            classify_task_tier("single_product_mesh_setup", context={"token_budget": bad_budget})

    def test_canary03_apikb_never_routed_to_pro(self) -> None:
        res = classify_task_tier("apikb_signature_lookup")
        assert res["recommended_model_class"] != "pro"
        assert res["tier"] != ExecutionTier.TIER3_EXPERT


class TestTelemetryRecorder:
    """Tests for JSONL token telemetry recording."""

    def test_record_metric_creates_dirs_and_writes_jsonl(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        target = tmp_path / "nested" / "telemetry" / "token_metrics.jsonl"
        monkeypatch.setenv("ANSYS_MCP_TELEMETRY_PATH", str(target))

        record_tool_token_metric("ans_list_domain_tools", 400, "tier_1")

        captured = capsys.readouterr()
        assert captured.out == ""
        assert target.exists()

        lines = target.read_text(encoding="utf-8").strip().splitlines()
        assert len(lines) == 1
        rec = json.loads(lines[0])
        assert rec["tool_name"] == "ans_list_domain_tools"
        assert rec["payload_chars"] == 400
        assert rec["estimated_tokens"] == 100
        assert rec["tier"] == "tier_1"
        assert "timestamp" in rec

    def test_record_metric_redacts_sensitive_tokens(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        target = tmp_path / "token_metrics.jsonl"
        monkeypatch.setenv("ANSYS_MCP_TELEMETRY_PATH", str(target))

        record_tool_token_metric("api_key=super_secret_value", -50, "token=abc123")
        rec = json.loads(target.read_text(encoding="utf-8").strip())
        assert "super_secret_value" not in rec["tool_name"]
        assert "abc123" not in rec["tier"]
        assert rec["payload_chars"] == 0
        assert rec["estimated_tokens"] == 0

    def test_record_metric_never_crashes_on_io_error(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        target = tmp_path / "token_metrics.jsonl"
        monkeypatch.setenv("ANSYS_MCP_TELEMETRY_PATH", str(target))

        with patch.object(Path, "open", side_effect=OSError("disk full")):
            record_tool_token_metric("safe_tool", 120, "tier_1")

        assert any("Failed to record tool token metric" in m for m in caplog.messages)


class TestMetaRouterTelemetryIntegration:
    """Tests that Meta-Router attaches compact telemetry without breaking envelopes."""

    @pytest.mark.anyio
    async def test_list_domain_tools_attaches_telemetry(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        target = tmp_path / "token_metrics.jsonl"
        monkeypatch.setenv("ANSYS_MCP_TELEMETRY_PATH", str(target))

        res = await ans_list_domain_tools(domain="fluids")
        assert res["ok"] is True
        assert "telemetry" in res
        tel = res["telemetry"]
        assert tel["payload_chars"] > 0
        assert tel["recommended_tier"] == ExecutionTier.TIER1_LIGHTWEIGHT.value
        assert tel["recommended_model_class"] in ("flash_lite", "flash")
        assert target.exists()

    @pytest.mark.anyio
    async def test_call_domain_tool_staging_attaches_telemetry(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        target = tmp_path / "token_metrics.jsonl"
        monkeypatch.setenv("ANSYS_MCP_TELEMETRY_PATH", str(target))

        res = await ans_call_domain_tool(
            domain="electromagnetics",
            tool_name="hfss_setup_adaptive_mesh",
            arguments={"freq_ghz": 5.8},
        )
        assert res["ok"] is True
        assert "telemetry" in res
        assert res["telemetry"]["payload_chars"] > 0
        assert target.exists()
