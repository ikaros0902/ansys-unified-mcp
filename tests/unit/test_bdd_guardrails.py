# -*- coding: utf-8 -*-
"""Executable BDD runner and Canary assertions for core guardrail Gherkin specs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import threading
import time
from typing import Any, Callable, Dict, List, Tuple
import pytest

from ansys_unified_mcp.core.jobs.token_bucket_scheduler import (
    LicenseLease,
    LicenseUnavailableError,
    TokenBucketLicenseScheduler,
)
from ansys_unified_mcp.core.permission_gate import (
    PermissionGate,
    SecurityGatePermissionError,
)
from ansys_unified_mcp.core.security_middleware import ExecutionSecurityMiddleware
from ansys_unified_mcp.drivers.base import BaseDualTrackDriver, SolverDriverError
from ansys_unified_mcp.products.icepak.driver import IcepakDriver
from ansys_unified_mcp.products.icepak.tools import icepak_solve


FEATURE_PATH = Path(__file__).resolve().parents[1] / "features" / "core_guardrails.feature"


@dataclass(frozen=True)
class GherkinStep:
    """Single parsed Gherkin step."""

    keyword: str
    text: str


@dataclass(frozen=True)
class GherkinScenario:
    """Expanded executable Gherkin scenario."""

    name: str
    steps: Tuple[GherkinStep, ...]


def _split_table_row(line: str) -> List[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def parse_feature_file(feature_path: Path) -> List[GherkinScenario]:
    """Parse Gherkin Feature/Rule/Scenario/Scenario Outline into executable scenarios."""
    lines = feature_path.read_text(encoding="utf-8").splitlines()
    scenarios: List[GherkinScenario] = []

    current_name: str | None = None
    current_is_outline = False
    current_steps: List[GherkinStep] = []
    in_examples = False
    example_headers: List[str] = []
    example_rows: List[List[str]] = []

    def _flush() -> None:
        nonlocal current_name, current_is_outline, current_steps, in_examples, example_headers, example_rows
        if current_name is None:
            return
        if current_is_outline and example_headers and example_rows:
            for idx, row in enumerate(example_rows, start=1):
                mapping = dict(zip(example_headers, row))
                expanded_steps = []
                for st in current_steps:
                    txt = st.text
                    for k, v in mapping.items():
                        txt = txt.replace(f"<{k}>", v)
                    expanded_steps.append(GherkinStep(keyword=st.keyword, text=txt))
                row_label = ", ".join(f"{k}={v}" for k, v in mapping.items())
                scenarios.append(
                    GherkinScenario(
                        name=f"{current_name} [{idx}: {row_label}]",
                        steps=tuple(expanded_steps),
                    )
                )
        else:
            scenarios.append(
                GherkinScenario(name=current_name, steps=tuple(current_steps))
            )
        current_name = None
        current_is_outline = False
        current_steps = []
        in_examples = False
        example_headers = []
        example_rows = []

    step_prefixes = ("Given ", "When ", "Then ", "And ", "But ")

    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith(("Feature:", "Rule:")):
            continue
        if line.startswith("Scenario Outline:"):
            _flush()
            current_name = line.split(":", 1)[1].strip()
            current_is_outline = True
            continue
        if line.startswith("Scenario:"):
            _flush()
            current_name = line.split(":", 1)[1].strip()
            current_is_outline = False
            continue
        if line.startswith("Examples:"):
            in_examples = True
            example_headers = []
            example_rows = []
            continue
        if in_examples and line.startswith("|"):
            cells = _split_table_row(line)
            if not example_headers:
                example_headers = cells
            else:
                example_rows.append(cells)
            continue
        for kw in step_prefixes:
            if line.startswith(kw):
                in_examples = False
                current_steps.append(GherkinStep(keyword=kw.strip(), text=line[len(kw):].strip()))
                break

    _flush()
    return scenarios


# ==============================================================================
# Step Binding Registry
# ==============================================================================

StepHandler = Callable[..., None]
_STEP_REGISTRY: List[Tuple[re.Pattern[str], StepHandler]] = []


def _register_step(pattern: str) -> Callable[[StepHandler], StepHandler]:
    compiled = re.compile(f"^{pattern}$")

    def _decorator(fn: StepHandler) -> StepHandler:
        _STEP_REGISTRY.append((compiled, fn))
        return fn

    return _decorator


given = _register_step
when = _register_step
then = _register_step


class _StubDualTrackDriver(BaseDualTrackDriver):
    """Minimal concrete BaseDualTrackDriver for BDD provenance checks."""

    def __init__(self, available: bool, solver_bin: str | None = None) -> None:
        super().__init__(solver_name="StubDualTrack", solver_bin=solver_bin)
        self._available = available

    def validate_prerequisites(self) -> Tuple[bool, str]:
        if self._available:
            return True, f"Found native solver at {self.solver_bin}"
        return False, "Native solver binary unavailable; analytical benchmark active."


@given("a runtime security permission gate")
def step_init_security_gate(ctx: Dict[str, Any]) -> None:
    gate = PermissionGate()
    ctx["middleware"] = ExecutionSecurityMiddleware(gate=gate)


@when(r'evaluating path "(?P<target_path>[^"]+)" for "(?P<access_type>read|write)" access')
def step_evaluate_path(ctx: Dict[str, Any], target_path: str, access_type: str) -> None:
    mw: ExecutionSecurityMiddleware = ctx["middleware"]
    try:
        resolved = mw.guard_path(target_path, access_type=access_type, enforce_allowed_roots=True)
        ctx["path_outcome"] = "allowed"
        ctx["resolved_path"] = resolved
    except SecurityGatePermissionError as exc:
        ctx["path_outcome"] = "blocked"
        ctx["path_error"] = exc


@then(r'the path check outcome should be "(?P<expected>allowed|blocked)"')
def step_assert_path_outcome(ctx: Dict[str, Any], expected: str) -> None:
    assert ctx["path_outcome"] == expected, (
        f"Expected path outcome {expected!r}, got {ctx['path_outcome']!r} "
        f"(error={ctx.get('path_error')})"
    )


@given(r'a mock license scheduler for feature "(?P<feature>[^"]+)" with (?P<total>\d+) total tokens and human buffer (?P<buf>\d+)')
def step_init_scheduler(ctx: Dict[str, Any], feature: str, total: str, buf: str) -> None:
    sched = TokenBucketLicenseScheduler(
        inventory={feature: int(total)},
        human_buffer=int(buf),
        mock_mode=True,
    )
    ctx["scheduler"] = sched


@given(r'an active job "(?P<job_id>[^"]+)" holds (?P<count>\d+) token of "(?P<feature>[^"]+)"')
def step_hold_initial_lease(ctx: Dict[str, Any], job_id: str, count: str, feature: str) -> None:
    sched: TokenBucketLicenseScheduler = ctx["scheduler"]
    lease = sched.acquire({feature: int(count)}, job_id=job_id, wait=False)
    assert isinstance(lease, LicenseLease)
    ctx.setdefault("leases", {})[job_id] = lease


@when(r'job "(?P<job_id>[^"]+)" requests "(?P<feature>[^"]+)" without waiting')
def step_request_no_wait(ctx: Dict[str, Any], job_id: str, feature: str) -> None:
    sched: TokenBucketLicenseScheduler = ctx["scheduler"]
    try:
        ctx["acq_result"] = sched.acquire(feature, job_id=job_id, wait=False)
        ctx["acq_error"] = None
    except Exception as exc:
        ctx["acq_result"] = None
        ctx["acq_error"] = exc


@when(r'"(?P<job_id>[^"]+)" releases its lease asynchronously after (?P<delay>[0-9.]+) seconds')
def step_async_release(ctx: Dict[str, Any], job_id: str, delay: str) -> None:
    sched: TokenBucketLicenseScheduler = ctx["scheduler"]
    lease: LicenseLease = ctx["leases"][job_id]
    delay_sec = float(delay)

    def _release_later() -> None:
        time.sleep(delay_sec)
        sched.release(lease, normal_exit=True)

    thread = threading.Thread(target=_release_later, daemon=True)
    ctx.setdefault("bg_threads", []).append(thread)
    thread.start()


@when(r'job "(?P<job_id>[^"]+)" requests "(?P<feature>[^"]+)" with waiting enabled and timeout (?P<timeout>[0-9.]+) seconds')
def step_request_with_wait(ctx: Dict[str, Any], job_id: str, feature: str, timeout: str) -> None:
    sched: TokenBucketLicenseScheduler = ctx["scheduler"]
    try:
        ctx["acq_result"] = sched.acquire(
            feature,
            job_id=job_id,
            wait=True,
            timeout=float(timeout),
            poll_interval=0.05,
        )
        ctx["acq_error"] = None
    except Exception as exc:
        ctx["acq_result"] = None
        ctx["acq_error"] = exc


@then("license acquisition fails with LicenseUnavailableError")
def step_assert_license_unavailable(ctx: Dict[str, Any]) -> None:
    err = ctx.get("acq_error")
    assert isinstance(err, LicenseUnavailableError), f"Expected LicenseUnavailableError, got {err!r}"


@then(r'license acquisition succeeds with an active lease for "(?P<job_id>[^"]+)"')
def step_assert_license_acquired(ctx: Dict[str, Any], job_id: str) -> None:
    for thread in ctx.get("bg_threads", []):
        thread.join(timeout=2.0)
    assert ctx.get("acq_error") is None, f"Unexpected error: {ctx.get('acq_error')}"
    lease = ctx.get("acq_result")
    assert isinstance(lease, LicenseLease)
    assert lease.is_active is True
    assert lease.task_id == job_id
    ctx["scheduler"].release(lease, normal_exit=True)


@given("a dual-track driver whose native binary is unavailable")
def step_driver_unavailable(ctx: Dict[str, Any]) -> None:
    ctx["driver"] = _StubDualTrackDriver(available=False, solver_bin=None)


@given("a dual-track driver whose native binary is available")
def step_driver_available(ctx: Dict[str, Any], tmp_path: Path) -> None:
    bin_dir = tmp_path / "v251"
    bin_dir.mkdir(parents=True, exist_ok=True)
    fake_exe = bin_dir / "ansysedt.exe"
    fake_exe.write_text("stub", encoding="utf-8")
    ctx["driver"] = _StubDualTrackDriver(available=True, solver_bin=str(fake_exe))


@given(r'a caller payload claiming execution_mode "(?P<mode>[^"]+)"')
def step_payload_claiming_mode(ctx: Dict[str, Any], mode: str) -> None:
    ctx["payload"] = {"ok": True, "execution_mode": mode, "metric": 1.23}


@given("a native solver result payload")
def step_native_payload(ctx: Dict[str, Any]) -> None:
    ctx["payload"] = {"ok": True, "stress_mpa": 142.0}


@when("backend metadata is attached with default arguments")
def step_attach_metadata_default(ctx: Dict[str, Any]) -> None:
    driver: BaseDualTrackDriver = ctx["driver"]
    ctx["meta_out"] = driver.with_backend_metadata(ctx["payload"])


@when("backend metadata is attached with force_benchmark=True")
def step_attach_metadata_force_benchmark(ctx: Dict[str, Any]) -> None:
    driver: BaseDualTrackDriver = ctx["driver"]
    ctx["meta_out"] = driver.with_backend_metadata(ctx["payload"], force_benchmark=True)


@then(r'metadata execution_mode is "(?P<expected>[^"]+)"')
def step_assert_exec_mode(ctx: Dict[str, Any], expected: str) -> None:
    assert ctx["meta_out"]["execution_mode"] == expected


@then(r"metadata native_solver_available is (?P<flag>True|False)")
def step_assert_native_avail(ctx: Dict[str, Any], flag: str) -> None:
    expected = flag == "True"
    assert ctx["meta_out"]["native_solver_available"] is expected


@then(r'metadata result_source is "(?P<expected>[^"]+)"')
def step_assert_result_source(ctx: Dict[str, Any], expected: str) -> None:
    assert ctx["meta_out"]["result_source"] == expected


@then("metadata backend_notice warns against commercial sign-off")
def step_assert_backend_notice(ctx: Dict[str, Any]) -> None:
    notice = ctx["meta_out"].get("backend_notice", "")
    assert "do not sign off" in notice.lower()


@then("metadata includes non-empty trace_id, ansys_version, and sdk_versions")
def step_assert_traceability_fields(ctx: Dict[str, Any]) -> None:
    out = ctx["meta_out"]
    assert isinstance(out.get("trace_id"), str) and len(out["trace_id"]) >= 8
    assert isinstance(out.get("ansys_version"), str) and len(out["ansys_version"]) > 0
    assert isinstance(out.get("sdk_versions"), dict) and len(out["sdk_versions"]) > 0


@given("no local ANSYS Icepak binary is installed")
def step_icepak_unavailable(ctx: Dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(IcepakDriver, "validate_prerequisites", lambda self: (False, "not installed"))


@when(r"Icepak job preparation runs with allow_synthetic=(?P<flag>True|False)")
def step_icepak_prepare(ctx: Dict[str, Any], tmp_path: Path, flag: str) -> None:
    driver = IcepakDriver()
    try:
        ctx["icepak_script"] = driver.prepare_job(
            tmp_path / "icepak_prep",
            {"ambient_temperature_c": 25.0, "chip_power_w": 50.0, "allow_synthetic": flag == "True"},
        )
        ctx["icepak_prep_error"] = None
    except Exception as exc:
        ctx["icepak_prep_error"] = exc


@then(r'SolverDriverError is raised mentioning "(?P<token>[^"]+)"')
def step_assert_solver_driver_error(ctx: Dict[str, Any], token: str) -> None:
    err = ctx.get("icepak_prep_error")
    assert isinstance(err, SolverDriverError), f"Expected SolverDriverError, got {err!r}"
    assert token in str(err)


@when(r"the Icepak MCP tool runs with allow_synthetic=(?P<flag>True|False)")
def step_icepak_tool_run(ctx: Dict[str, Any], tmp_path: Path, flag: str) -> None:
    job_dir = tmp_path / f"icepak_tool_{flag.lower()}"
    ctx["icepak_tool_res"] = icepak_solve(
        job_dir=str(job_dir),
        power_w=50.0,
        ambient_temp_c=30.0,
        h_coeff=22.0,
        dry_run=False,
        allow_synthetic=(flag == "True"),
    )


@then(r'the tool response returns ok=False and mentions "(?P<token>[^"]+)"')
def step_assert_tool_refusal(ctx: Dict[str, Any], token: str) -> None:
    res = ctx["icepak_tool_res"]
    assert res["ok"] is False
    assert token in res.get("error", "")


@then('the tool response returns ok=True with is_synthetic=True and result_source="synthetic"')
def step_assert_tool_synthetic(ctx: Dict[str, Any]) -> None:
    res = ctx["icepak_tool_res"]
    assert res["ok"] is True
    assert res["artifacts"]["is_synthetic"] is True
    assert res["artifacts"]["result_source"] == "synthetic"


def execute_bdd_steps(
    steps: Tuple[GherkinStep, ...],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Dict[str, Any]:
    """Execute parsed Gherkin steps sequentially using registered bindings."""
    ctx: Dict[str, Any] = {}
    for step in steps:
        matched = False
        for pattern, handler in _STEP_REGISTRY:
            m = pattern.match(step.text)
            if m is None:
                continue
            matched = True
            kwargs = m.groupdict()
            # Inject pytest fixtures only when requested by the step handler.
            code_vars = handler.__code__.co_varnames[: handler.__code__.co_argcount]
            if "tmp_path" in code_vars:
                kwargs["tmp_path"] = tmp_path
            if "monkeypatch" in code_vars:
                kwargs["monkeypatch"] = monkeypatch
            handler(ctx, **kwargs)
            break
        if not matched:
            raise LookupError(f"Unbound Gherkin step: {step.keyword} {step.text}")
    return ctx


_SCENARIOS = parse_feature_file(FEATURE_PATH)


@pytest.mark.parametrize("scenario", _SCENARIOS, ids=[s.name for s in _SCENARIOS])
def test_core_guardrail_bdd_scenarios(
    scenario: GherkinScenario,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Execute every scenario defined in tests/features/core_guardrails.feature."""
    execute_bdd_steps(scenario.steps, tmp_path=tmp_path, monkeypatch=monkeypatch)


def test_bdd_feature_inventory_completeness() -> None:
    """Ensure the feature file expands all expected guardrail scenarios."""
    assert len(_SCENARIOS) >= 13
    names = "\n".join(s.name for s in _SCENARIOS)
    assert "Enforce declarative path access restrictions" in names
    assert "Queue waiting request while busy" in names
    assert "Offline dual-track driver never masks benchmark fallback" in names
    assert "Icepak rejects unlicensed run when allow_synthetic is False" in names


def test_bdd_canary_broken_assertions_fail_strictly(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Canary gate: intentionally broken assertions must fail with AssertionError (never pass)."""
    broken_dual_track = (
        GherkinStep("Given", "a dual-track driver whose native binary is unavailable"),
        GherkinStep("And", 'a caller payload claiming execution_mode "native_solver"'),
        GherkinStep("When", "backend metadata is attached with default arguments"),
        GherkinStep("Then", 'metadata execution_mode is "native_solver"'),
    )
    with pytest.raises(AssertionError):
        execute_bdd_steps(broken_dual_track, tmp_path=tmp_path, monkeypatch=monkeypatch)

    broken_icepak = (
        GherkinStep("Given", "no local ANSYS Icepak binary is installed"),
        GherkinStep("When", "the Icepak MCP tool runs with allow_synthetic=False"),
        GherkinStep("Then", 'the tool response returns ok=True with is_synthetic=True and result_source="synthetic"'),
    )
    with pytest.raises(AssertionError):
        execute_bdd_steps(broken_icepak, tmp_path=tmp_path, monkeypatch=monkeypatch)


def test_bdd_canary_unbound_step_fails_strictly(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Canary gate: unbound Gherkin step must raise LookupError instead of skipping."""
    unbound = (GherkinStep("Then", "some unimplemented guardrail assertion passes"),)
    with pytest.raises(LookupError, match="Unbound Gherkin step"):
        execute_bdd_steps(unbound, tmp_path=tmp_path, monkeypatch=monkeypatch)
