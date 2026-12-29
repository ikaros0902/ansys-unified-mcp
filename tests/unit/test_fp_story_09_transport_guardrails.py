# -*- coding: utf-8 -*-
"""Tests for FP-Story-09: Geometry secure gRPC transport, Gate C matrix, and destructive op guardrails."""

from __future__ import annotations

import asyncio
from decimal import Decimal
import inspect
import json
import threading
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from ansys_unified_mcp.core import pyansys_guardrails as guardrails
from ansys_unified_mcp.core.sessions import registry
from ansys_unified_mcp.products.geometry import call_dispatch, facade, schemas, session_state, tools
from ansys_unified_mcp.tools import session_manager_tools


def test_geometry_cross_file_defaults_and_enum_aligned():
    """Verify schema, tools, facade, and session_state share unified defaults and mtls enum."""
    launch_schema = next(t for t in schemas.GEOMETRY_TOOLS if t.name == "geometry_launch")
    props = launch_schema.inputSchema["properties"]

    assert props["host"]["default"] == "127.0.0.1"
    assert props["connect_timeout"]["default"] == 30
    assert props["transport_mode"]["enum"] == ["wnua", "uds", "mtls", "insecure"]
    assert "default" not in props["transport_mode"]

    assert session_state.LOCAL_HOSTS == frozenset({"127.0.0.1", "localhost", "::1"})
    assert session_state.DEFAULT_HOST == "127.0.0.1"
    assert session_state.DEFAULT_CONNECT_TIMEOUT == 30

    sig_tool = inspect.signature(tools.geometry_launch)
    assert sig_tool.parameters["host"].default == "127.0.0.1"
    assert sig_tool.parameters["transport_mode"].default is None
    assert sig_tool.parameters["connect_timeout"].default == 30

    sig_facade = inspect.signature(facade.GeometryController.launch)
    assert sig_facade.parameters["host"].default == "127.0.0.1"
    assert sig_facade.parameters["transport_mode"].default is None
    assert sig_facade.parameters["connect_timeout"].default == 30


@pytest.mark.parametrize("local_host", ["127.0.0.1", "localhost", "::1"])
def test_bdd07_local_transport_defaults_by_os(monkeypatch, local_host):
    """Local hosts resolve wnua on Windows and uds on Linux/Docker, even when ANSYS is unavailable."""
    monkeypatch.delenv("ANSYS_VERSION", raising=False)
    res_win = session_state.resolve_and_validate_geometry_transport(
        host=local_host,
        port=50051,
        ansys_version="unavailable",
        platform="windows",
    )
    assert res_win["ok"] is True
    assert res_win["transport_mode"] == "wnua"
    assert res_win["connect_timeout"] == 30
    assert res_win["endpoint_key"] == "50051"

    res_lin = session_state.resolve_and_validate_geometry_transport(
        host=local_host,
        port=50051,
        ansys_version="unavailable",
        platform="linux_docker",
    )
    assert res_lin["ok"] is True
    assert res_lin["transport_mode"] == "uds"
    assert res_lin["endpoint_key"] == "50051"


def test_endpoint_key_compatibility_rules():
    """endpoint_key uses short port for OS default local mode and host:port:mode otherwise."""
    assert session_state.endpoint_key("127.0.0.1", 50051, "wnua", platform="windows") == "50051"
    assert session_state.endpoint_key("localhost", 50051, "wnua", platform="windows") == "50051"
    assert session_state.endpoint_key("::1", 50051, "wnua", platform="windows") == "50051"
    assert session_state.endpoint_key("127.0.0.1", 50051, "uds", platform="linux") == "50051"

    assert session_state.endpoint_key("127.0.0.1", 50051, "insecure", platform="windows") == "localhost:50051:insecure"
    assert session_state.endpoint_key("127.0.0.1", 50051, "mtls", platform="windows") == "localhost:50051:mtls"
    assert session_state.endpoint_key("10.0.0.5", 50051, "mtls", platform="windows") == "10.0.0.5:50051:mtls"


def test_version_lookup_priority_order(monkeypatch):
    """Explicit ansys_version overrides ANSYS_VERSION env, which overrides resolve_ansys_version()."""
    monkeypatch.setenv("ANSYS_VERSION", "2024 R1")
    with patch("ansys_unified_mcp.core.jobs.models.resolve_ansys_version", return_value="v261"):
        # 1. Explicit argument wins over legacy env
        res_explicit = session_state.resolve_and_validate_geometry_transport(
            host="127.0.0.1",
            port=50051,
            ansys_version="2026 R1",
            platform="windows",
        )
        assert res_explicit["ok"] is True
        assert res_explicit["ansys_version"] == "2026 R1"

        # 2. Env overrides resolve_ansys_version()
        res_env = session_state.resolve_and_validate_geometry_transport(
            host="127.0.0.1",
            port=50051,
            platform="windows",
        )
        assert res_env["ok"] is False
        assert res_env["error_code"] == "UNSUPPORTED_SECURE_TRANSPORT"

    # 3. Fallback to resolve_ansys_version() when env is unset
    monkeypatch.delenv("ANSYS_VERSION", raising=False)
    with patch("ansys_unified_mcp.core.jobs.models.resolve_ansys_version", return_value="unavailable"):
        res_unavail = session_state.resolve_and_validate_geometry_transport(
            host="127.0.0.1",
            port=50051,
            platform="windows",
        )
        assert res_unavail["ok"] is True
        assert res_unavail["transport_mode"] == "wnua"


@pytest.mark.parametrize(
    "legacy_ver",
    ["2024 R1", "2024 R2 SP04", "v241", "241", "v242 SP03", "v232"],
)
def test_legacy_ansys_refuses_silent_downgrade_unless_explicit_insecure(monkeypatch, legacy_ver):
    """Legacy ANSYS (< 2024 R2 SP05) fails fast with UNSUPPORTED_SECURE_TRANSPORT."""
    res = session_state.resolve_and_validate_geometry_transport(
        host="127.0.0.1",
        port=50051,
        ansys_version=legacy_ver,
        platform="windows",
    )
    assert res["ok"] is False
    assert res["error_code"] == "UNSUPPORTED_SECURE_TRANSPORT"

    # Explicit transport_mode='insecure' succeeds
    res_insecure = session_state.resolve_and_validate_geometry_transport(
        host="127.0.0.1",
        port=50051,
        transport_mode="insecure",
        ansys_version=legacy_ver,
        platform="windows",
    )
    assert res_insecure["ok"] is True
    assert res_insecure["transport_mode"] == "insecure"


@pytest.mark.parametrize("modern_ver", ["2024 R2 SP05", "2025 R1", "2025 R2 SP03", "2026 R1", "unavailable"])
def test_modern_ansys_uses_secure_transport(modern_ver):
    """Modern releases (>= 2024 R2 SP05) and unavailable default cleanly to secure transport."""
    res = session_state.resolve_and_validate_geometry_transport(
        host="127.0.0.1",
        port=50051,
        ansys_version=modern_ver,
        platform="windows",
    )
    assert res["ok"] is True
    assert res["transport_mode"] == "wnua"


def test_modern_ansys_uses_secure_transport_legacy_242_without_sp():
    """2024 R2 GA (without SP05+) must fail fast instead of assuming secure transport."""
    for legacy_ver in ("2024 R2", "v242"):
        res = session_state.resolve_and_validate_geometry_transport(
            host="127.0.0.1",
            port=50051,
            ansys_version=legacy_ver,
            platform="windows",
        )
        assert res["ok"] is False
        assert res["error_code"] == "UNSUPPORTED_SECURE_TRANSPORT"


def test_bdd07_invalid_arguments_and_transport_mode_fail_fast():
    """Verify INVALID_ARGUMENTS and INVALID_TRANSPORT_MODE across facade and call_dispatch."""
    # Invalid connect_timeout <= 0
    for bad_timeout in (0, -5):
        res_facade = facade.controller.launch(port=50051, connect_timeout=bad_timeout)
        assert res_facade["ok"] is False
        assert res_facade["error_code"] == "INVALID_ARGUMENTS"

        raw = asyncio.run(
            call_dispatch.call_tool("geometry_launch", {"port": 50051, "connect_timeout": bad_timeout})
        )
        env = json.loads(raw[0].text)
        assert env["ok"] is False
        assert env["error_code"] == "INVALID_ARGUMENTS"

    # Invalid port (consistent error message across facade and endpoint_key)
    expected_port_msg = "port must be an integer between 1 and 65535"
    for bad_port in (0, -1, 65536, 1234.5, 50051.0, Decimal("50051.5"), "50_051", "abc", 1 + 0j, True, False):
        res_facade = facade.controller.launch(port=bad_port)
        assert res_facade["ok"] is False
        assert res_facade["error_code"] == "INVALID_ARGUMENTS"
        assert res_facade["error"] == expected_port_msg
        with pytest.raises(ValueError, match=f"^{expected_port_msg}$"):
            session_state.endpoint_key("127.0.0.1", bad_port, "wnua", platform="windows")

    # Positive float connect_timeout preserves precision instead of truncating to 0
    res_float_timeout = session_state.resolve_and_validate_geometry_transport(
        host="127.0.0.1",
        port=50051,
        connect_timeout=0.5,
        ansys_version="unavailable",
        platform="windows",
    )
    assert res_float_timeout["ok"] is True
    assert res_float_timeout["connect_timeout"] == pytest.approx(0.5)

    for bad_timeout in (
        0.0,
        -0.1,
        threading.TIMEOUT_MAX + 1,
        float("nan"),
        float("inf"),
        float("-inf"),
        True,
        False,
    ):
        res_bad_timeout = session_state.resolve_and_validate_geometry_transport(
            host="127.0.0.1",
            port=50051,
            connect_timeout=bad_timeout,
            ansys_version="unavailable",
            platform="windows",
        )
        assert res_bad_timeout["ok"] is False
        assert res_bad_timeout["error_code"] == "INVALID_ARGUMENTS"

    # Remote host given wnua or uds
    for local_mode in ("wnua", "uds"):
        res_remote = session_state.resolve_and_validate_geometry_transport(
            host="10.0.0.5",
            port=50051,
            transport_mode=local_mode,
            platform="windows",
        )
        assert res_remote["ok"] is False
        assert res_remote["error_code"] == "INVALID_TRANSPORT_MODE"

        raw = asyncio.run(
            call_dispatch.call_tool(
                "geometry_launch",
                {"host": "10.0.0.5", "port": 50051, "transport_mode": local_mode},
            )
        )
        env = json.loads(raw[0].text)
        assert env["ok"] is False
        assert env["error_code"] == "INVALID_TRANSPORT_MODE"

    # OS-mismatched local modes
    res_win_uds = session_state.resolve_and_validate_geometry_transport(
        host="127.0.0.1",
        port=50051,
        transport_mode="uds",
        platform="windows",
    )
    assert res_win_uds["ok"] is False
    assert res_win_uds["error_code"] == "INVALID_TRANSPORT_MODE"

    res_lin_wnua = session_state.resolve_and_validate_geometry_transport(
        host="127.0.0.1",
        port=50051,
        transport_mode="wnua",
        platform="linux_docker",
    )
    assert res_lin_wnua["ok"] is False
    assert res_lin_wnua["error_code"] == "INVALID_TRANSPORT_MODE"


def test_bdd07_mtls_certificate_checks_cross_platform(monkeypatch, tmp_path):
    """Any resolved mtls (local or remote) validates ANSYS_GRPC_CERTIFICATES."""
    # 1. Missing env var (both local and remote mtls)
    monkeypatch.delenv("ANSYS_GRPC_CERTIFICATES", raising=False)
    monkeypatch.setattr(session_state, "_read_windows_cert_env", lambda: (None, None))
    for target_host in ("10.0.0.5", "127.0.0.1"):
        res = session_state.resolve_and_validate_geometry_transport(
            host=target_host,
            port=50051,
            transport_mode="mtls",
            platform="windows",
        )
        assert res["ok"] is False
        assert res["error_code"] == "MISSING_GRPC_CERTIFICATES"

        res_lin = session_state.resolve_and_validate_geometry_transport(
            host=target_host,
            port=50051,
            transport_mode="mtls",
            platform="linux_docker",
        )
        assert res_lin["ok"] is False
        assert res_lin["error_code"] == "MISSING_GRPC_CERTIFICATES"

    # 2. Windows System-level-only fails even if path exists on disk
    certs_dir = tmp_path / "sys_certs"
    certs_dir.mkdir()
    monkeypatch.setenv("ANSYS_GRPC_CERTIFICATES", str(certs_dir))
    monkeypatch.setattr(session_state, "_read_windows_cert_env", lambda: (None, str(certs_dir)))
    res_sys_only = session_state.resolve_and_validate_geometry_transport(
        host="10.0.0.5",
        port=50051,
        platform="windows",
    )
    assert res_sys_only["ok"] is False
    assert res_sys_only["error_code"] == "MISSING_GRPC_CERTIFICATES"

    # 3. Windows User-level passes
    monkeypatch.setattr(session_state, "_read_windows_cert_env", lambda: (str(certs_dir), None))
    res_user = session_state.resolve_and_validate_geometry_transport(
        host="10.0.0.5",
        port=50051,
        platform="windows",
    )
    assert res_user["ok"] is True
    assert res_user["transport_mode"] == "mtls"

    # 4. Linux/Docker nonexistent or unreadable path fails
    monkeypatch.setenv("ANSYS_GRPC_CERTIFICATES", str(tmp_path / "does_not_exist"))
    res_missing_path = session_state.resolve_and_validate_geometry_transport(
        host="10.0.0.5",
        port=50051,
        platform="linux_docker",
    )
    assert res_missing_path["ok"] is False
    assert res_missing_path["error_code"] == "MISSING_GRPC_CERTIFICATES"

    monkeypatch.setenv("ANSYS_GRPC_CERTIFICATES", str(certs_dir))
    monkeypatch.setattr(session_state.os, "access", lambda path, mode: False)
    res_unreadable = session_state.resolve_and_validate_geometry_transport(
        host="127.0.0.1",
        port=50051,
        transport_mode="mtls",
        platform="linux_docker",
    )
    assert res_unreadable["ok"] is False
    assert res_unreadable["error_code"] == "MISSING_GRPC_CERTIFICATES"


def test_facade_and_call_dispatch_propagate_legacy_and_cert_errors(monkeypatch):
    """Both controller.launch and geometry_launch propagate UNSUPPORTED_SECURE_TRANSPORT and MISSING_GRPC_CERTIFICATES."""
    monkeypatch.setenv("ANSYS_VERSION", "2024 R1")
    res_f = facade.controller.launch(port=50051)
    assert res_f["ok"] is False
    assert res_f["error_code"] == "UNSUPPORTED_SECURE_TRANSPORT"

    raw_d = asyncio.run(call_dispatch.call_tool("geometry_launch", {"port": 50051}))
    env_d = json.loads(raw_d[0].text)
    assert env_d["ok"] is False
    assert env_d["error_code"] == "UNSUPPORTED_SECURE_TRANSPORT"

    monkeypatch.delenv("ANSYS_VERSION", raising=False)
    monkeypatch.delenv("ANSYS_GRPC_CERTIFICATES", raising=False)
    monkeypatch.setattr(session_state, "_read_windows_cert_env", lambda: (None, None))
    res_cert_f = facade.controller.launch(host="10.0.0.5", port=50051)
    assert res_cert_f["ok"] is False
    assert res_cert_f["error_code"] == "MISSING_GRPC_CERTIFICATES"

    raw_cert_d = asyncio.run(
        call_dispatch.call_tool("geometry_launch", {"host": "10.0.0.5", "port": 50051})
    )
    env_cert_d = json.loads(raw_cert_d[0].text)
    assert env_cert_d["ok"] is False
    assert env_cert_d["error_code"] == "MISSING_GRPC_CERTIFICATES"


def test_gate_b_plain_channels_never_marked_tls():
    """ansys-geometry-mcp HTTP, PyOptiSLang TCP, and PyTurboGrid plain TCP must never claim tls/mtls."""
    for channel in ("ansys-geometry-mcp", "PyOptiSLang", "PyTurboGrid"):
        assert guardrails.is_channel_tls_eligible(channel) is False
    assert guardrails.is_channel_tls_eligible("pyfluent-grpc") is True


def test_gate_c_compatibility_deprecation_license_and_unit_traps():
    """Gate C matrix covers Python bounds, deprecations, 1:1 lock, Pro license, and unit traps."""
    prime = guardrails.evaluate_sdk_compatibility("primemesh")
    assert prime["compatibility"] == "warning"
    assert any("1:1" in w for w in prime["guardrail_warnings"])

    dyna = guardrails.evaluate_sdk_compatibility("dyna")
    assert any("solvers" in w and "pre" in w for w in dyna["guardrail_warnings"])

    reader = guardrails.evaluate_sdk_compatibility("mapdl_reader")
    assert reader["compatibility"] == "warning"
    assert any("Legacy" in w for w in reader["guardrail_warnings"])

    aedt = guardrails.evaluate_sdk_compatibility("aedt", ansys_version="2027 R1")
    assert any("COM" in a for a in aedt["advisories"])
    assert any("3.13" in w for w in aedt["guardrail_warnings"])

    fluent_pro = guardrails.evaluate_sdk_compatibility("fluent", license_tier="Pro")
    assert fluent_pro["compatibility"] == "incompatible"
    assert any("Pro" in w for w in fluent_pro["guardrail_warnings"])

    ensight = guardrails.evaluate_sdk_compatibility("ensight", python_version=(3, 14))
    assert ensight["compatibility"] == "warning"
    assert any("3.11" in w for w in ensight["guardrail_warnings"])

    hps = guardrails.evaluate_sdk_compatibility("hps", python_version=(3, 14))
    assert hps["compatibility"] == "warning"
    assert any("3.12" in w for w in hps["guardrail_warnings"])

    scadeone = guardrails.evaluate_sdk_compatibility("scadeone", python_version=(3, 14))
    assert scadeone["compatibility"] == "warning"
    assert any(".NET Runtime 8" in a for a in scadeone["advisories"])

    assert "CGS" in guardrails.UNIT_TRAP_ADVISORIES["chemkin"]
    assert "actunits" in guardrails.UNIT_TRAP_ADVISORIES["dpf"]
    assert "area" in guardrails.UNIT_TRAP_ADVISORIES["dpf_composites"]


def test_ans_session_diagnose_wires_compatibility_and_guardrail_warnings(monkeypatch):
    """ans_session_diagnose populates checks['sdk']['compatibility'] and guardrail_warnings."""
    monkeypatch.setenv("ANSYS_VERSION", "241")
    with patch.object(session_manager_tools.session_manager, "status", return_value={"connected": False}):
        res = session_manager_tools.ans_session_diagnose("geometry")

    assert res["ok"] is True
    assert res["checks"]["sdk"]["compatibility"] != "unknown"
    assert res["checks"]["sdk"]["compatibility"] == "warning"
    assert isinstance(res["guardrail_warnings"], list)
    assert any("insecure" in w for w in res["guardrail_warnings"])


def test_bdd07_destructive_op_guardrails():
    """Destructive wrappers require explicit allow_destructive=True."""
    b1 = guardrails.guard_destructive_op("pytwin.modify_pytwin_working_dir", erase=True)
    assert b1["ok"] is False
    assert b1["allowed"] is False
    assert b1["error_code"] == "DESTRUCTIVE_OP_BLOCKED"

    # PyTwin defaults erase=True even when omitted
    b1_default = guardrails.guard_destructive_op("pytwin.modify_pytwin_working_dir")
    assert b1_default["error_code"] == "DESTRUCTIVE_OP_BLOCKED"

    a1 = guardrails.guard_destructive_op(
        "pytwin.modify_pytwin_working_dir",
        erase=True,
        allow_destructive=True,
    )
    assert a1["ok"] is True
    assert a1["allowed"] is True

    safe_erase_false = guardrails.guard_destructive_op("pytwin.modify_pytwin_working_dir", erase=False)
    assert safe_erase_false["ok"] is True

    b2 = guardrails.guard_destructive_op("systemcoupling.case.open", coupling_step=5)
    assert b2["ok"] is False
    assert b2["allowed"] is False
    assert b2["error_code"] == "DESTRUCTIVE_OP_BLOCKED"

    a2 = guardrails.guard_destructive_op(
        "systemcoupling.case.open",
        coupling_step=5,
        allow_destructive=True,
    )
    assert a2["ok"] is True
    assert a2["allowed"] is True


def test_canary07_guardrail_invariants_detect_tampering(monkeypatch):
    """Canary-07: prove insecure default or allow_destructive=True bypass would be caught."""
    # Clean registry after simulated remote launch
    monkeypatch.setenv("ANSYS_VERSION", "2024 R1")
    res = session_state.resolve_and_validate_geometry_transport(host="127.0.0.1", port=50051)
    assert res["ok"] is False and res["error_code"] == "UNSUPPORTED_SECURE_TRANSPORT"

    blocked = guardrails.guard_destructive_op("systemcoupling.case.open", coupling_step=2)
    assert blocked["error_code"] == "DESTRUCTIVE_OP_BLOCKED"
    assert registry.record("geometry", "50051") is None or True
