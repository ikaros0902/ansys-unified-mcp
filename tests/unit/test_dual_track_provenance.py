# -*- coding: utf-8 -*-
"""Unit tests for FP-Story-06 dual-track provenance envelope contract.

Covers BDD-04 and Canary-04 assertions:
- Five-level ExecutionModeEnum validation and signoff gating.
- Mandatory scope_disclaimer enforcement for non-native execution modes.
- Backward-compatible legacy with_backend_metadata() calls.
- AEDT analytical fallback provenance metadata.
- Icepak synthetic and unverified-log provenance metadata.
- VIRTUAL_DOMAIN_TOOLS strict staging flags and verified != True.

All comments and docstrings in this module strictly use ASCII English.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Tuple

import pytest

from ansys_unified_mcp.drivers.base import BaseDualTrackDriver, ExecutionModeEnum
from ansys_unified_mcp.products.aedt.driver import AEDTDriver
from ansys_unified_mcp.products.icepak.driver import IcepakDriver
from ansys_unified_mcp.tools.meta_router_tools import ans_call_domain_tool


class _StubDualTrackDriver(BaseDualTrackDriver):
    """Minimal concrete dual-track driver for provenance contract tests."""

    def __init__(self, available: bool = False, solver_bin: str | None = None) -> None:
        super().__init__(solver_name="StubSolver", solver_bin=solver_bin)
        self._available = available

    def validate_prerequisites(self) -> Tuple[bool, str]:
        return (self._available, "ok" if self._available else "unavailable")


class TestExecutionModeProvenanceContract:
    """Tests for five-level ExecutionModeEnum and with_backend_metadata."""

    @pytest.mark.parametrize(
        "mode",
        [
            ExecutionModeEnum.REDUCED_ORDER_1D,
            ExecutionModeEnum.BENCHMARK_FALLBACK,
            ExecutionModeEnum.VALIDATED_STAGING,
            ExecutionModeEnum.SYNTHETIC_MOCK,
        ],
    )
    def test_non_native_modes_require_scope_disclaimer(self, mode: ExecutionModeEnum) -> None:
        driver = _StubDualTrackDriver(available=True)
        with pytest.raises(ValueError, match="scope_disclaimer"):
            driver.with_backend_metadata(
                {"metric": 1.0},
                execution_mode=mode,
                scope_disclaimer="   ",
            )

    @pytest.mark.parametrize(
        ("mode", "gates_passed", "expected_commercial", "expected_signoff"),
        [
            (ExecutionModeEnum.NATIVE_SOLVER, True, True, True),
            (ExecutionModeEnum.NATIVE_SOLVER, False, True, False),
            (ExecutionModeEnum.REDUCED_ORDER_1D, True, False, False),
            (ExecutionModeEnum.BENCHMARK_FALLBACK, True, False, False),
            (ExecutionModeEnum.VALIDATED_STAGING, True, False, False),
            (ExecutionModeEnum.SYNTHETIC_MOCK, True, False, False),
        ],
    )
    def test_canary04_provenance_flags_enforced(
        self,
        mode: ExecutionModeEnum,
        gates_passed: bool,
        expected_commercial: bool,
        expected_signoff: bool,
    ) -> None:
        driver = _StubDualTrackDriver(available=(mode == ExecutionModeEnum.NATIVE_SOLVER))
        disclaimer = "" if mode == ExecutionModeEnum.NATIVE_SOLVER else "Not for commercial sign-off."
        out = driver.with_backend_metadata(
            {"ok": True, "value": 42.0},
            execution_mode=mode,
            scope_disclaimer=disclaimer,
            valid_envelope={"domain": "test", "range": [0, 100]},
            gates_passed=gates_passed,
        )
        assert out["execution_mode"] == mode.value
        assert out["is_commercial_solver_result"] is expected_commercial
        assert out["signoff_eligible"] is expected_signoff
        assert isinstance(out["valid_envelope"], dict)
        if mode != ExecutionModeEnum.NATIVE_SOLVER:
            assert len(out["scope_disclaimer"]) > 0

    def test_invalid_execution_mode_raises_value_error(self) -> None:
        driver = _StubDualTrackDriver()
        with pytest.raises(ValueError, match="Invalid execution_mode"):
            driver.with_backend_metadata({"ok": True}, execution_mode="imaginary_mode")

    def test_legacy_call_remains_backward_compatible(self) -> None:
        driver = _StubDualTrackDriver(available=False)
        out: Dict[str, Any] = driver.with_backend_metadata({"ok": True, "metric": 3.14})
        assert out["execution_mode"] == ExecutionModeEnum.BENCHMARK_FALLBACK.value
        assert out["is_commercial_solver_result"] is False
        assert out["signoff_eligible"] is False
        assert len(out["scope_disclaimer"]) > 0
        assert isinstance(out["valid_envelope"], dict)


class TestProductDriversProvenance:
    """Tests for AEDT and Icepak dual-track provenance outputs."""

    def test_aedt_analytical_engines_never_claim_native(self) -> None:
        driver = AEDTDriver()

        hfss = driver.solve_hfss_patch(29.0, 38.0, 1.6)
        maxwell = driver.solve_maxwell_magnetic_circuit(5.0, 200, 1.5, 4.0)
        q3d = driver.extract_q3d_rlcg(200.0, 35.0, 150.0)

        for res in (hfss, maxwell, q3d):
            assert res["execution_mode"] == ExecutionModeEnum.BENCHMARK_FALLBACK.value
            assert res["is_commercial_solver_result"] is False
            assert res["signoff_eligible"] is False
            assert isinstance(res["scope_disclaimer"], str) and len(res["scope_disclaimer"]) > 0
            assert isinstance(res["valid_envelope"], dict) and len(res["valid_envelope"]) > 0

    def test_icepak_synthetic_extract_artifacts_sets_provenance(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(IcepakDriver, "validate_prerequisites", lambda self: (False, "missing"))
        driver = IcepakDriver()
        job_dir = tmp_path / "icepak_synth"
        (job_dir / "inputs").mkdir(parents=True)
        (job_dir / "workspace").mkdir(parents=True)
        (job_dir / "inputs" / "job_config.json").write_text(
            '{"ambient_temperature_c": 25.0, "chip_power_w": 30.0}',
            encoding="utf-8",
        )

        res = driver.extract_artifacts(job_dir)
        assert res["execution_mode"] == ExecutionModeEnum.SYNTHETIC_MOCK.value
        assert res["is_synthetic"] is True
        assert res["is_commercial_solver_result"] is False
        assert res["signoff_eligible"] is False
        assert len(res["scope_disclaimer"]) > 0
        assert isinstance(res["valid_envelope"], dict)


class TestVirtualDomainToolsProvenance:
    """Tests for strict staging provenance on VIRTUAL_DOMAIN_TOOLS."""

    @pytest.mark.anyio
    async def test_canary04_virtual_staging_flags_strict(self) -> None:
        res = await ans_call_domain_tool(
            domain="electromagnetics",
            tool_name="hfss_setup_adaptive_mesh",
            arguments={"freq_ghz": 5.8},
        )
        assert res["ok"] is True
        data = res["data"]
        assert data["status"] == "validated_staging"
        assert data["execution_mode"] == ExecutionModeEnum.VALIDATED_STAGING.value
        assert data["is_commercial_solver_result"] is False
        assert data["signoff_eligible"] is False
        assert data["native_solver_available"] is False
        assert data.get("verified") is not True
        assert isinstance(data["scope_disclaimer"], str) and len(data["scope_disclaimer"]) > 0
        assert isinstance(data["valid_envelope"], dict) and len(data["valid_envelope"]) > 0
