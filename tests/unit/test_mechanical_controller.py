"""Smoke tests for the Mechanical controller (products/mechanical.py).

Guards the SessionRegistry-based session lifecycle and the run_script()
timeout wrapper (core/timeout.py). A fake session is injected directly into
the registry so these tests run without ansys-mechanical-core or a live
Mechanical instance.

The fake session's ``run_python_script`` actually executes the wrapper script
with the real Python ``exec`` (the wrapper controller.run_script() builds is
plain CPython-compatible code — it only uses sys.stdout capture, io.open, and
exec — so this exercises the real temp-file round trip without needing
IronPython or a live Mechanical process).
"""

from __future__ import annotations

import time

import pytest

from ansys_unified_mcp.core.sessions import registry
from ansys_unified_mcp.products.mechanical.facade import MechanicalController, PRODUCT


class FakeMechanicalSession:
    """Stand-in for a PyMechanical session bound via mech.connect_to_mechanical()."""

    def __init__(self, sleep_seconds: float = 0.0):
        self.version = "2026 R1"
        self.sleep_seconds = sleep_seconds
        self.scripts_run: list[str] = []

    def run_python_script(self, script: str):
        self.scripts_run.append(script)
        if self.sleep_seconds and script != "pass":
            time.sleep(self.sleep_seconds)
        if script == "pass":
            return ""
        import ast

        tree = ast.parse(script)
        namespace = {}
        exec(compile(ast.Module(body=tree.body[:-1], type_ignores=[]), "<remote>", "exec"), namespace)
        return eval(compile(ast.Expression(tree.body[-1].value), "<remote>", "eval"), namespace)  # noqa: S102 - trusted, test-only fixture script


@pytest.fixture
def controller():
    for key in list(registry.keys(PRODUCT)):
        registry.drop(PRODUCT, key)
    yield MechanicalController()
    for key in list(registry.keys(PRODUCT)):
        registry.drop(PRODUCT, key)


def test_not_connected_paths(controller):
    assert controller.is_connected() is False
    assert controller.status() == {"connected": False, "sessions": [], "current": None}

    result = controller.run_script("print(1)")
    assert result == "Error: Not connected to Mechanical (session lost or closed)."

    result = controller.disconnect()
    assert result == {"ok": True, "note": "No such session."}


def test_run_script_success_via_registry(controller):
    fake = FakeMechanicalSession()
    registry.put(PRODUCT, "10000", fake)

    assert controller.is_connected() is True
    assert controller.status()["sessions"] == ["10000"]

    out = controller.run_script('print("hello from mechanical")', key="10000")
    assert out == "hello from mechanical\n"
    assert len(fake.scripts_run) == 4  # 兩次獨立探活及一次腳本


def test_script_preserves_user_globals_without_wrapper_leaks(controller):
    import ast

    class PersistentSession(FakeMechanicalSession):
        def __init__(self):
            super().__init__()
            self.namespace = {}

        def run_python_script(self, script):
            if script == "pass":
                return ""
            tree = ast.parse(script)
            exec(compile(ast.Module(body=tree.body[:-1], type_ignores=[]), "<remote>", "exec"), self.namespace)
            return eval(compile(ast.Expression(tree.body[-1].value), "<remote>", "eval"), self.namespace)

    fake = PersistentSession()
    registry.put(PRODUCT, "scope", fake)
    assert controller.run_script("bytes = 7\n_mcp_execute_script = 'user'", key="scope").status == "success"
    result = controller.run_script("print(bytes, _mcp_execute_script)", key="scope")
    assert result.status == "success"
    assert str(result) == "7 user\n"
    assert fake.namespace["_mcp_execute_script"] == "user"


def test_shadowed_builtins_do_not_break_script_wrapper(controller):
    import ast

    class PersistentSession(FakeMechanicalSession):
        def __init__(self):
            super().__init__()
            self.namespace = {}

        def run_python_script(self, script):
            if script == 'pass':
                return ''
            tree = ast.parse(script)
            return eval(compile(ast.Expression(tree.body[-1].value), '<remote>', 'eval'), self.namespace)

    fake = PersistentSession()
    registry.put(PRODUCT, 'shadow', fake)
    assert controller.run_script('globals = compile = eval = __import__ = None\nvalue = 42').status == 'success'
    result = controller.run_script('print(value)')
    assert result.status == 'success'
    assert str(result) == '42\n'
    assert all(fake.namespace[name] is None for name in ('globals', 'compile', 'eval', '__import__'))


def test_fastmcp_shadowed_import_persists(controller, monkeypatch):
    import ast
    import asyncio
    from fastmcp import Client
    from ansys_unified_mcp.products.mechanical import session_ops, tools

    class PersistentSession(FakeMechanicalSession):
        def __init__(self):
            super().__init__()
            self.namespace = {}
        def run_python_script(self, script):
            if script == 'pass':
                return ''
            tree = ast.parse(script)
            return eval(compile(ast.Expression(tree.body[-1].value), '<remote>', 'eval'), self.namespace)

    fake = PersistentSession()
    registry.put(PRODUCT, 'mcp-shadow', fake)
    monkeypatch.setattr(session_ops, 'controller', controller)
    async def call():
        async with Client(tools.mcp) as client:
            first = await client.call_tool('mechanical_run_script', {'script': '__import__ = None\nvalue = 42'})
            second = await client.call_tool('mechanical_run_script', {'script': 'print(value)'})
            return first, second
    first, second = asyncio.run(call())
    assert first.structured_content['ok'] is True
    assert second.structured_content['ok'] is True
    assert second.structured_content['output'] == '42\n'
    assert fake.namespace['__import__'] is None


def test_invalid_timeout_does_not_probe_or_keep_lease(controller):
    import math
    import threading
    fake = FakeMechanicalSession()
    registry.put(PRODUCT, 'invalid', fake)
    for timeout in (True, math.nan, math.inf, threading.TIMEOUT_MAX * 2):
        result = controller.run_script('pass', timeout=timeout)
        assert result.status == 'error'
        assert fake.scripts_run == []
        record, reason = registry.acquire_live(PRODUCT, 'invalid')
        assert reason is None
        record.lock.release()


def test_status_distinguishes_dead_and_busy(controller):
    class Dead(FakeMechanicalSession):
        def run_python_script(self, script):
            raise RuntimeError('dead')

    fake = Dead()
    registry.put(PRODUCT, 'dead', fake)
    result = controller.status()
    assert result['connected'] is False
    assert result['sessions'] == ['dead']
    record, reason = registry.acquire_live(PRODUCT, 'dead')
    assert reason is None
    try:
        assert controller.status()['connected'] is None
    finally:
        record.lock.release()


def test_fastmcp_rejects_invalid_timeout_before_probe(controller, monkeypatch):
    import asyncio
    from fastmcp import Client
    from ansys_unified_mcp.products.mechanical import session_ops, tools

    fake = FakeMechanicalSession()
    registry.put(PRODUCT, 'invalid-mcp', fake)
    monkeypatch.setattr(session_ops, 'controller', controller)

    async def call():
        async with Client(tools.mcp) as client:
            return await client.call_tool('mechanical_run_script', {'script': 'pass', 'timeout_seconds': 1e30})

    response = asyncio.run(call())
    assert response.structured_content['ok'] is False, response.structured_content
    assert fake.scripts_run == []


def test_fastmcp_null_and_nan_transport_are_indistinguishable(controller, monkeypatch):
    import asyncio
    from fastmcp import Client
    from ansys_unified_mcp.products.mechanical import session_ops, tools

    fake = FakeMechanicalSession()
    registry.put(PRODUCT, 'null-mcp', fake)
    monkeypatch.setattr(session_ops, 'controller', controller)
    received = []
    original = controller.run_script
    def capture(*args, **kwargs):
        received.append(kwargs.get('timeout', 'default'))
        return original(*args, **kwargs)
    monkeypatch.setattr(controller, 'run_script', capture)

    async def call():
        async with Client(tools.mcp) as client:
            descriptions = {tool.name: tool.description for tool in await client.list_tools()}
            assert 'serialize' in descriptions['mechanical_run_script']
            assert 'null' in descriptions['mechanical_run_script']
            for value in (None, float('nan'), float('inf')):
                response = await client.call_tool('mechanical_run_script', {'script': 'pass', 'timeout_seconds': value})
                assert response.structured_content['ok'] is True
    asyncio.run(call())
    assert received == ['default', 'default', 'default']


def test_shared_timeout_rejects_invalid_without_submission():
    import math
    import threading
    import pytest
    from ansys_unified_mcp.core.timeout import run_with_timeout

    called = []
    for timeout in (True, math.nan, math.inf, threading.TIMEOUT_MAX * 2):
        with pytest.raises(ValueError):
            run_with_timeout(lambda: called.append(True), timeout=timeout)
    assert called == []


def test_configured_pim_blocks_original_sdk_connector(controller, monkeypatch):
    import ansys.mechanical.core as mech
    from ansys.mechanical.core import mechanical as sdk

    called = []
    def connector(**kwargs):
        called.append(kwargs)
    connector.__module__ = 'ansys.mechanical.core.mechanical'
    monkeypatch.setattr(mech, 'connect_to_mechanical', connector)
    monkeypatch.setattr(sdk, '_HAS_ANSYS_PIM', True)
    monkeypatch.setattr(sdk, 'pypim', type('Pim', (), {'is_configured': staticmethod(lambda: True)})(), raising=False)
    result = controller.connect(port=12345)
    assert result['ok'] is False
    assert 'PyPIM' in result['error']
    assert called == []


def test_invalid_timeout_releases_existing_lease(controller):
    fake = FakeMechanicalSession()
    registry.put(PRODUCT, 'held', fake)
    record, reason = registry.acquire_live(PRODUCT, 'held')
    assert reason is None
    result = controller.run_script('pass', timeout=float('nan'), _record=record)
    assert result.status == 'error'
    assert fake.scripts_run == []
    acquired, reason = registry.acquire_live(PRODUCT, 'held')
    assert reason is None
    acquired.lock.release()


def test_script_tool_does_not_probe_before_run(controller, monkeypatch):
    from ansys_unified_mcp.products.mechanical import session_ops

    fake = FakeMechanicalSession()
    registry.put(PRODUCT, "tool", fake)
    monkeypatch.setattr(session_ops, "controller", controller)
    monkeypatch.setattr(session_ops, "_check_conn", lambda: {"ok": False, "error": "false disconnected"})
    result = session_ops.run_mechanical_script("print('ok')")
    assert result["ok"] is True
    assert result["output"] == "ok\n"


def test_fastmcp_script_keeps_selected_lease_and_reports_busy(controller, monkeypatch):
    import asyncio
    from fastmcp import Client
    from ansys_unified_mcp.products.mechanical import session_ops, tools

    first = FakeMechanicalSession()
    second = FakeMechanicalSession()
    registry.put(PRODUCT, "first", first)
    registry.put(PRODUCT, "second", second)
    registry.set_current(PRODUCT, "first")
    monkeypatch.setattr(session_ops, "controller", controller)
    probe = controller._probe_session

    def switch_current(instance):
        registry.set_current(PRODUCT, "second")
        return probe(instance)

    monkeypatch.setattr(controller, "_probe_session", switch_current)

    async def call():
        async with Client(tools.mcp) as client:
            return await client.call_tool("mechanical_run_script", {"script": "print('selected')"})

    response = asyncio.run(call())
    assert response.structured_content["ok"] is True
    assert any(script != "pass" for script in first.scripts_run)
    assert second.scripts_run == []
    registry.set_current(PRODUCT, "first")
    record, reason = registry.acquire_live(PRODUCT, "first")
    assert reason is None
    try:
        response = asyncio.run(call())
        assert response.structured_content["ok"] is False
        assert "busy" in str(response.structured_content).lower()
        assert registry.get(PRODUCT, "first") is first
    finally:
        record.lock.release()


def test_fastmcp_dead_probe_drops_original_record_after_current_changes(controller, monkeypatch):
    import asyncio
    from fastmcp import Client
    from ansys_unified_mcp.products.mechanical import session_ops, tools

    monkeypatch.setattr(session_ops, 'controller', controller)
    async def call():
        async with Client(tools.mcp) as client:
            return await client.call_tool('mechanical_run_script', {'script': 'pass'})

    for owned in (False, True):
        first, second = FakeMechanicalSession(), FakeMechanicalSession()
        registry.put(PRODUCT, 'dead-a', first, owned=owned)
        registry.put(PRODUCT, 'live-b', second, make_current=False)
        registry.set_current(PRODUCT, 'dead-a')
        def fail_after_switch(instance):
            assert instance is first
            registry.set_current(PRODUCT, 'live-b')
            return False
        monkeypatch.setattr(controller, '_probe_session', fail_after_switch)
        response = asyncio.run(call())
        assert response.structured_content['ok'] is False
        assert registry.get(PRODUCT, 'live-b') is second
        assert registry.current_key(PRODUCT) == 'live-b'
        assert registry.get(PRODUCT, 'dead-a') is (first if owned else None)
        registry.drop(PRODUCT, 'dead-a')
        registry.drop(PRODUCT, 'live-b')


def test_dead_probe_does_not_remove_replacement(controller, monkeypatch):
    original, replacement = FakeMechanicalSession(), FakeMechanicalSession()
    registry.put(PRODUCT, 'same-key', original)
    def replace_before_failure(instance):
        assert instance is original
        registry.drop(PRODUCT, 'same-key')
        registry.put(PRODUCT, 'same-key', replacement)
        return False
    monkeypatch.setattr(controller, '_probe_session', replace_before_failure)
    record, reason = controller._acquire_probed()
    assert record is None and reason == 'dead'
    assert registry.get(PRODUCT, 'same-key') is replacement
    acquired, reason = registry.acquire_live(PRODUCT, 'same-key')
    assert reason is None
    acquired.lock.release()


def test_script_wrapper_on_ironpython(controller, tmp_path):
    import json
    import subprocess
    from pathlib import Path

    ipy = Path(r"C:\Program Files\ANSYS Inc\v251\commonfiles\IronPython\ipy.exe")
    if not ipy.exists():
        import pytest
        pytest.skip("ANSYS IronPython unavailable")

    fake = FakeMechanicalSession()
    registry.put(PRODUCT, "ironpython", fake)
    for source in (
        "bytes = 7\n_mcp_execute_script = 'user'\nglobals = compile = eval = __import__ = None\nvalue = 42",
        "print('hello')\nprint(u'\\u4e2d\\u6587')\nprint(bytes, _mcp_execute_script, value)",
        "raise ValueError('failure')",
    ):
        controller.run_script(source, key="ironpython")
    wrappers = [script for script in fake.scripts_run if script != "pass"]
    path = tmp_path / "ironpython_wrapper.py"
    path.write_text(
        "g = {}\nfor source in " + repr(wrappers) + ":\n print(eval(compile(source, '<rpc>', 'eval'), g))\n",
        encoding="ascii",
    )
    run = subprocess.run([str(ipy), str(path)], capture_output=True, text=True, encoding="utf-8")
    assert run.returncode == 0, run.stderr
    results = [json.loads(line) for line in run.stdout.splitlines()]
    assert [item["status"] for item in results] == ["success", "success", "error"]
    assert "hello\n中文\n" in results[1]["output"]
    assert all(value in results[1]["output"] for value in ("7", "user", "42"))
    assert "failure" in results[2]["output"]


def test_run_script_timeout_returns_error_promptly(controller):
    """A hung underlying call must not block the caller past the timeout budget."""
    fake = FakeMechanicalSession(sleep_seconds=0.3)
    registry.put(PRODUCT, "10000", fake)

    started = time.monotonic()
    out = controller.run_script("print('slow')", key="10000", timeout=0.05)
    elapsed = time.monotonic() - started

    assert out.startswith("Error:")
    assert "timeout" in out.lower()
    # The caller must get control back close to the timeout budget, not after
    # the full 0.3s the underlying call actually takes.
    assert elapsed < 0.3



def test_script_timeout_keeps_owned_lease_until_rpc_finishes(controller):
    import threading

    started = threading.Event()
    finish = threading.Event()

    class Session:
        exited = False

        def run_python_script(self, script):
            if script == "pass":
                return ""
            started.set()
            assert finish.wait(5)
            return '{"status":"success","output":""}'

        def exit(self):
            self.exited = True

    session = Session()
    registry.put(PRODUCT, "19009", session, owned=True)
    try:
        result = controller.run_script("pass", key="19009", timeout=0.05)
        assert started.is_set()
        assert result.status == "unknown"
        record, reason = registry.acquire_live(PRODUCT, "19009")
        assert record is None and reason == "busy"
        assert not session.exited
        finish.set()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            record, reason = registry.acquire_live(PRODUCT, "19009")
            if record is not None:
                record.lock.release()
                break
            time.sleep(0.01)
        assert record is not None
        assert not session.exited
    finally:
        finish.set()
        registry.drop(PRODUCT, "19009")


def test_disconnect_drops_session(controller):
    fake = FakeMechanicalSession()
    registry.put(PRODUCT, "10000", fake)

    result = controller.disconnect(key="10000")
    assert result == {"ok": True, "message": "Disconnected."}
    assert controller.is_connected(key="10000") is False


def test_connect_without_package_reports_clean_error(controller, monkeypatch):
    """When ansys-mechanical-core is not importable, connect() must not raise."""
    import builtins

    real_import = builtins.__import__

    def _blocked_import(name, *args, **kwargs):
        if name == "ansys.mechanical.core":
            raise ImportError("simulated: ansys-mechanical-core not installed")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", _blocked_import)

    result = controller.connect(port=10000)
    assert result == {"ok": False, "error": "ansys-mechanical-core not installed."}


def test_run_script_no_timeout_bypasses_guard(controller):
    """When timeout is None or <= 0, run_script should execute directly without timeout guard."""
    fake = FakeMechanicalSession(sleep_seconds=0.05)
    registry.put(PRODUCT, "10000", fake)

    out = controller.run_script("print('no-timeout')", key="10000", timeout=None)
    assert out == "no-timeout\n"

    out_zero = controller.run_script("print('zero-timeout')", key="10000", timeout=0)
    assert out_zero == "zero-timeout\n"


def test_resolve_target_port_pid_fallback(controller, monkeypatch):
    """指定 PID 不得回退至全域掃描的其他程序。"""
    from ansys_unified_mcp.bridges.connection_manager import connection_manager

    monkeypatch.setattr(connection_manager, "get_registered_instances", lambda: [])
    monkeypatch.setattr(connection_manager, "scan_for_mechanical_grpc", lambda: 10000)
    port, err = controller._resolve_target_port(port=None, pid=99999)
    assert port is None
    assert err


def test_connect_rejects_failed_rpc_without_replacing_current(controller, monkeypatch):
    import ansys.mechanical.core as mechanical
    from ansys_unified_mcp.core.sessions import registry

    old = object()
    registry.put("mechanical", "old", old)
    monkeypatch.setattr(controller, "_resolve_target_port", lambda port, pid: (10000, None))

    class Broken:
        def run_python_script(self, script):
            raise RuntimeError("RPC unavailable")

    monkeypatch.setattr(mechanical, "connect_to_mechanical", lambda **kwargs: Broken())
    result = controller.connect(port=10000)
    assert result["ok"] is False
    assert registry.current_key("mechanical") == "old"
    assert registry.get("mechanical", "10000") is None


def test_connect_checks_pid_and_forces_local_host(controller, monkeypatch):
    import ansys.mechanical.core as mechanical
    from ansys_unified_mcp.core.sessions import registry

    monkeypatch.setenv("PYMECHANICAL_IP", "remote.example")
    monkeypatch.setattr(controller, "_resolve_target_port", lambda port, pid: (10000, None))
    calls = []

    class Session:
        def run_python_script(self, script):
            return "42" if "GetCurrentProcess" in script else "Connected! Analyses: 0"

    monkeypatch.setattr(mechanical, "connect_to_mechanical", lambda **kwargs: calls.append(kwargs) or Session())
    result = controller.connect(pid=41)
    assert result["ok"] is False
    assert calls == [{"port": 10000, "connect_timeout": 5.0, "ip": "127.0.0.1"}]
    assert registry.get("mechanical", "10000") is None


def test_dead_session_is_replaced_only_after_fresh_identity(controller, monkeypatch):
    import ansys.mechanical.core as mechanical
    from ansys_unified_mcp.core.sessions import registry

    class Dead:
        def run_python_script(self, script):
            raise RuntimeError("disconnected")

    class Fresh:
        def run_python_script(self, script):
            return "42" if "GetCurrentProcess" in script else "Connected! Analyses: 0"

    old = Dead()
    registry.put("mechanical", "10000", old)
    monkeypatch.setattr(controller, "_resolve_target_port", lambda port, pid: (10000, None))
    monkeypatch.setattr(mechanical, "connect_to_mechanical", lambda **kwargs: Fresh())
    result = controller.connect(port=10000)
    assert result["ok"] is True
    assert registry.get("mechanical", "10000") is not old


def test_endpoint_timeout_reserves_only_its_endpoint(controller, monkeypatch):
    import threading

    import ansys.mechanical.core as mechanical
    import ansys_unified_mcp.products.mechanical.facade as facade

    started = threading.Event()
    finish = threading.Event()
    completed = threading.Event()

    class Session:
        def run_python_script(self, script):
            return "42" if "GetCurrentProcess" in script else "Connected! Analyses: 0"

    def connect(**kwargs):
        if kwargs["port"] == 10000:
            started.set()
            finish.wait(5)
            completed.set()
        return Session()

    monkeypatch.setattr(facade, "_CONNECT_PROBE_TIMEOUT", 0.05)
    monkeypatch.setattr(mechanical, "connect_to_mechanical", connect)
    result = controller.connect(port=10000)
    assert started.is_set()
    assert result["ok"] is False
    assert controller.connect(port=10000)["ok"] is False
    assert controller.connect(port=10001)["ok"] is True
    finish.set()
    assert completed.wait(2)
    import time
    deadline = time.monotonic() + 2
    while "10000" in facade._RESERVATIONS and time.monotonic() < deadline:
        time.sleep(0.01)
    assert "10000" not in facade._RESERVATIONS
    assert "10001" not in facade._RESERVATIONS


def test_failed_replacement_preserves_dead_current(controller, monkeypatch):
    import ansys.mechanical.core as mechanical
    from ansys_unified_mcp.core.sessions import registry

    class Dead:
        def run_python_script(self, script):
            raise RuntimeError("disconnected")

    old = Dead()
    registry.put("mechanical", "10000", old)
    monkeypatch.setattr(mechanical, "connect_to_mechanical", lambda **kwargs: Dead())
    assert controller.connect(port=10000)["ok"] is False
    assert registry.current_key("mechanical") == "10000"
    assert registry.get("mechanical", "10000") is old


def test_probe_timeout_keeps_record_busy_until_worker_finishes(controller, monkeypatch):
    import threading

    import ansys_unified_mcp.products.mechanical.facade as facade
    from ansys_unified_mcp.core.sessions import registry

    finish = threading.Event()
    completed = threading.Event()

    class Slow:
        def run_python_script(self, script):
            finish.wait(5)
            completed.set()
            return ""

    monkeypatch.setattr(facade, "_CONNECT_PROBE_TIMEOUT", 0.05)
    registry.put("mechanical", "10000", Slow())
    assert controller.is_connected() is False
    record, reason = registry.acquire_live("mechanical", "10000")
    assert record is None and reason == "busy"
    finish.set()
    assert completed.wait(2)


def test_localhost_alias_respects_local_session_lease(controller, monkeypatch):
    import ansys.mechanical.core as mechanical
    from ansys_unified_mcp.core.sessions import registry

    registry.put("mechanical", "10000", object())
    record = registry.record("mechanical", "10000")
    assert record.lock.acquire(blocking=False)
    monkeypatch.setenv("PYMECHANICAL_IP", "localhost")
    monkeypatch.setattr(mechanical, "connect_to_mechanical", lambda **kwargs: pytest.fail("unexpected SDK call"))
    try:
        assert controller.connect(port=10000)["ok"] is False
    finally:
        record.lock.release()


def test_legacy_localhost_key_migrates_after_identity(controller, monkeypatch):
    from ansys_unified_mcp.core.sessions import registry

    class Session:
        def run_python_script(self, script):
            return "42" if "GetCurrentProcess" in script else "Connected! Analyses: 0"

    session = Session()
    registry.put("mechanical", "localhost:10000", session)
    monkeypatch.setenv("PYMECHANICAL_IP", "127.0.0.1")
    monkeypatch.setattr(controller, "_pid_has_ipv4_listener", lambda pid, port: True)
    result = controller.connect(port=10000)
    assert result["ok"] is True
    assert registry.get("mechanical", "10000") is session
    assert registry.get("mechanical", "localhost:10000") is None
    assert registry.current_key("mechanical") == "10000"


def test_conflicting_localhost_records_are_not_merged(controller, monkeypatch):
    from ansys_unified_mcp.core.sessions import registry

    registry.put("mechanical", "localhost:10000", object())
    registry.put("mechanical", "10000", object())
    monkeypatch.setenv("PYMECHANICAL_IP", "localhost")
    assert controller.connect(port=10000)["ok"] is False
    assert set(registry.keys("mechanical")) == {"localhost:10000", "10000"}


def test_first_connect_returns_fresh_analysis_info(controller, monkeypatch):
    import ansys.mechanical.core as mechanical

    calls = []

    class Session:
        def run_python_script(self, script):
            calls.append(script)
            if "GetCurrentProcess" in script:
                return "42"
            return "Connected! Analyses: 1\\n  [0] Static (StaticStructural)"

    kwargs_seen = []
    monkeypatch.setattr(
        mechanical, "connect_to_mechanical",
        lambda **kwargs: kwargs_seen.append(kwargs) or Session(),
    )
    result = controller.connect(port=10000)
    assert result["ok"] is True
    assert result["info"] == "Connected! Analyses: 1\\n  [0] Static (StaticStructural)"
    assert kwargs_seen[0]["connect_timeout"] == 5.0
    assert len(calls) == 2


def test_connect_probes_preserve_remote_globals(controller, monkeypatch):
    import ast
    import sys
    from types import SimpleNamespace
    import ansys.mechanical.core as mechanical

    process = SimpleNamespace(GetCurrentProcess=lambda: SimpleNamespace(Id=42))
    monkeypatch.setitem(sys.modules, 'System', SimpleNamespace(Diagnostics=SimpleNamespace(Process=process)))
    analysis = SimpleNamespace(Name='Static', AnalysisType='StaticStructural')
    model = SimpleNamespace(Analyses=[analysis])
    ext = SimpleNamespace(DataModel=SimpleNamespace(Project=SimpleNamespace(Model=model)))

    class Session:
        def __init__(self):
            self.namespace = {'ExtAPI': ext, 'System': 'user-system', 'model': 'user-model'}
        def run_python_script(self, script):
            tree = ast.parse(script)
            exec(compile(ast.Module(body=tree.body[:-1], type_ignores=[]), '<remote>', 'exec'), self.namespace)
            return eval(compile(ast.Expression(tree.body[-1].value), '<remote>', 'eval'), self.namespace)

    session = Session()
    monkeypatch.setattr(mechanical, 'connect_to_mechanical', lambda **kwargs: session)
    result = controller.connect(port=10000)
    assert result['ok'] is True
    assert session.namespace['System'] == 'user-system'
    assert session.namespace['model'] == 'user-model'
    assert controller.connect(port=10000)['ok'] is True
    assert session.namespace['System'] == 'user-system'
    assert session.namespace['model'] == 'user-model'


def test_connect_probe_scripts_on_ironpython(controller, monkeypatch, tmp_path):
    import subprocess
    from pathlib import Path
    import ansys.mechanical.core as mechanical

    ipy = Path(r'C:\Program Files\ANSYS Inc\v251\commonfiles\IronPython\ipy.exe')
    if not ipy.exists():
        import pytest
        pytest.skip('ANSYS IronPython unavailable')
    scripts = []
    class Session:
        def run_python_script(self, script):
            scripts.append(script)
            return '42' if 'GetCurrentProcess' in script else 'Connected! Analyses: 0'
    monkeypatch.setattr(mechanical, 'connect_to_mechanical', lambda **kwargs: Session())
    assert controller.connect(port=10000)['ok'] is True
    path = tmp_path / 'probe_ironpython.py'
    path.write_text(
        "class Obj(object): pass\n"
        "ext = Obj(); ext.DataModel = Obj(); ext.DataModel.Project = Obj()\n"
        "ext.DataModel.Project.Model = Obj(); ext.DataModel.Project.Model.Analyses = []\n"
        "g = {'ExtAPI': ext, 'System': 'user-system', 'model': 'user-model', '__import__': None}\n"
        "for source in " + repr(scripts) + ":\n"
        " result = eval(compile(source, '<probe>', 'eval'), g)\n"
        "assert g['System'] == 'user-system' and g['model'] == 'user-model'\n"
        "assert g['__import__'] is None\n"
        "assert result.startswith('Connected! Analyses: 0')\n",
        encoding='ascii',
    )
    run = subprocess.run([str(ipy), str(path)], capture_output=True, text=True, encoding='utf-8')
    assert run.returncode == 0, run.stderr


def test_localhost_sdk_is_forced_to_ipv4(controller, monkeypatch):
    import ansys.mechanical.core as mechanical

    calls = []

    class Session:
        def run_python_script(self, script):
            return "42" if "GetCurrentProcess" in script else "Connected! Analyses: 0"

    monkeypatch.setenv("PYMECHANICAL_IP", "localhost")
    monkeypatch.setattr(mechanical, "connect_to_mechanical", lambda **kwargs: calls.append(kwargs) or Session())
    assert controller.connect(port=10000)["ok"] is True
    assert calls == [{"port": 10000, "ip": "127.0.0.1", "connect_timeout": 5.0}]


def test_pid_and_localhost_share_busy_lease(controller, monkeypatch):
    from ansys_unified_mcp.core.sessions import registry

    registry.put("mechanical", "localhost:10000", object())
    record = registry.record("mechanical", "localhost:10000")
    assert record.lock.acquire(blocking=False)
    monkeypatch.setattr(controller, "_resolve_target_port", lambda port, pid: (10000, None))
    try:
        result = controller.connect(pid=42)
        assert result["ok"] is False
        assert "busy" in result["error"]
    finally:
        record.lock.release()


@pytest.mark.parametrize("port", [-1, 0, 65536, True, 1.5, "5000"])
def test_invalid_explicit_ports_rejected(controller, port):
    result = controller.connect(port=port)
    assert result["ok"] is False
    assert "port" in result["error"].lower()


@pytest.mark.parametrize("pid", [-1, 0, 4294967296, True, 1.5, "42"])
def test_invalid_explicit_pids_rejected(controller, pid):
    result = controller.connect(port=5000, pid=pid)
    assert result["ok"] is False
    assert "pid" in result["error"].lower()


def test_failed_owned_probe_preserves_sdk_handle(controller, monkeypatch):
    import gc
    import ansys.mechanical.core as mechanical
    from ansys.mechanical.core.mechanical import Mechanical

    exits = []

    class OwnedMechanical(Mechanical):
        _cleanup_on_exit = True
        def run_python_script(self, script):
            raise RuntimeError("transient RPC failure")
        def exit(self, force=False):
            exits.append(force)

    session = object.__new__(OwnedMechanical)
    registry.put(PRODUCT, "10000", session, owned=True)
    class Fresh:
        def run_python_script(self, script):
            return "42" if "GetCurrentProcess" in script else "Connected! Analyses: 0"

    monkeypatch.setattr(mechanical, "connect_to_mechanical", lambda **kwargs: Fresh())
    result = controller.connect(port=10000)
    del session
    gc.collect()
    assert result["ok"] is False
    assert registry.record(PRODUCT, "10000").owned
    assert exits == []
    assert controller._acquire_probed("10000")[0] is None
    assert registry.record(PRODUCT, "10000").owned
    assert exits == []


def test_completed_endpoint_reservations_are_removed(controller, monkeypatch):
    import ansys.mechanical.core as mechanical
    import ansys_unified_mcp.products.mechanical.facade as facade

    monkeypatch.setattr(mechanical, "connect_to_mechanical", lambda **kwargs: FakeMechanicalSession())
    for port in range(12000, 12020):
        controller.connect(port=port)
    assert not any(str(port) in facade._RESERVATIONS for port in range(12000, 12020))


def test_disconnect_owned_preserves_sdk_handle(controller):
    import gc
    from ansys.mechanical.core.mechanical import Mechanical

    exits = []

    class OwnedMechanical(Mechanical):
        _cleanup_on_exit = True
        def exit(self, force=False):
            exits.append(force)

    registry.put(PRODUCT, "19002", object.__new__(OwnedMechanical), owned=True)
    result = controller.disconnect("19002")
    gc.collect()
    assert result["ok"] is False
    assert registry.record(PRODUCT, "19002").owned
    assert exits == []


def test_run_script_failure_preserves_owned_record(controller, monkeypatch):
    class Session:
        def run_python_script(self, script):
            if script == "pass":
                return ""
            raise RuntimeError("transient script RPC error")

    session = Session()
    registry.put(PRODUCT, "19003", session, owned=True)
    result = controller.run_script("print(1)", key="19003")
    assert "transient script RPC error" in result
    assert registry.record(PRODUCT, "19003").instance is session
    assert registry.record(PRODUCT, "19003").owned


def test_launch_collision_retains_both_records(controller, monkeypatch):
    import ansys.mechanical.core as mechanical

    class Session:
        _port = 19004
        version = "test"

    existing = object()
    launched = Session()
    registry.put(PRODUCT, "19004", existing)
    monkeypatch.setattr(mechanical, "launch_mechanical", lambda **kwargs: launched)
    result = controller.launch()
    assert result["ok"] is False
    assert registry.record(PRODUCT, "19004").instance is existing
    assert registry.record(PRODUCT, result["key"]).instance is launched
    assert registry.record(PRODUCT, result["key"]).owned


def test_concurrent_launch_is_serialized_by_reservation_lock(controller, monkeypatch):
    """Concurrent launch() calls are serialized by _RESERVATIONS so duplicate instances cannot spawn."""
    import threading
    from concurrent.futures import ThreadPoolExecutor
    import ansys.mechanical.core as mechanical
    import ansys_unified_mcp.products.mechanical.facade as facade

    started = threading.Event()
    release = threading.Event()
    calls = []

    class Session:
        _port = 19005
        version = "test"

    def launch(**kwargs):
        calls.append(kwargs)
        started.set()
        assert release.wait(5)
        return Session()

    monkeypatch.setattr(mechanical, "launch_mechanical", launch)
    monkeypatch.setattr(controller, "_find_pid", lambda port: None)

    with ThreadPoolExecutor(max_workers=2) as pool:
        first_fut = pool.submit(controller.launch)
        assert started.wait(2)
        second_res = controller.launch()
        assert second_res["ok"] is False
        assert "in progress" in second_res["error"].lower()
        release.set()
        first_res = first_fut.result(timeout=5)

    assert first_res["ok"] is True
    assert len(calls) == 1
    assert "launch" not in facade._RESERVATIONS


def test_launch_timeout_cleans_up_late_orphan_session(controller, monkeypatch):
    """Timed-out launch() retains reservation until worker finishes and exits late orphan session."""
    import threading
    import ansys.mechanical.core as mechanical
    import ansys_unified_mcp.products.mechanical.facade as facade

    started = threading.Event()
    release = threading.Event()
    exited = threading.Event()

    class OrphanSession:
        _port = 19006
        version = "test"

        def exit(self):
            exited.set()

    def slow_launch(**kwargs):
        started.set()
        assert release.wait(5)
        return OrphanSession()

    monkeypatch.setattr(facade, "_LAUNCH_TIMEOUT", 0.05)
    monkeypatch.setattr(mechanical, "launch_mechanical", slow_launch)

    res = controller.launch()
    assert started.is_set()
    assert res["ok"] is False
    assert "launch" in facade._RESERVATIONS
    assert controller.launch()["ok"] is False  # busy while timed-out worker runs

    release.set()
    assert exited.wait(3)
    deadline = time.monotonic() + 2
    while "launch" in facade._RESERVATIONS and time.monotonic() < deadline:
        time.sleep(0.01)
    assert "launch" not in facade._RESERVATIONS
    assert registry.get(PRODUCT, "19006") is None


def test_launch_registration_failure_cleans_up_orphan_session(controller, monkeypatch):
    """If registry.put fails after launch_mechanical returns, the orphan session is closed."""
    import ansys.mechanical.core as mechanical

    exited = []

    class OrphanSession:
        _port = 19007
        version = "test"

        def exit(self):
            exited.append(True)

    monkeypatch.setattr(mechanical, "launch_mechanical", lambda **kwargs: OrphanSession())
    monkeypatch.setattr(registry, "put", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("put failed")))

    res = controller.launch()
    assert res["ok"] is False
    assert exited == [True]


def test_api_check_connection_avoids_duplicate_probe_roundtrip(controller, monkeypatch):
    """api._check_connection() + api._run() must take only 2 gRPC round-trips (1 probe + 1 script)."""
    from ansys_unified_mcp.products.mechanical import api

    fake = FakeMechanicalSession()
    registry.put(PRODUCT, "19008", fake)
    monkeypatch.setattr(api, "controller", controller)

    assert api._check_connection() is None
    assert fake.scripts_run == []  # No gRPC probe during _check_connection()

    out = api._run("print('two-trips')")
    assert out == "two-trips\n"
    assert len(fake.scripts_run) == 2
    assert fake.scripts_run[0] == "pass"


def test_api_run_checks_script_result_status(controller, monkeypatch):
    """api._run detects non-success MechanicalScriptResult.status even if stdout looks like JSON."""
    from ansys_unified_mcp.products.mechanical import api
    from ansys_unified_mcp.products.mechanical.facade import MechanicalScriptResult

    monkeypatch.setattr(api, "controller", controller)
    monkeypatch.setattr(controller, "run_script", lambda script, timeout=None: MechanicalScriptResult('{"ok": true}', "error"))
    res_err = api._run("print(1)")
    assert res_err.status == "error"
    parsed_err = api._parse_mechanical_output(res_err)
    assert parsed_err["ok"] is False
    assert parsed_err["verified"] is False

    monkeypatch.setattr(controller, "run_script", lambda script, timeout=None: MechanicalScriptResult("", "unknown"))
    res_unk = api._run("print(1)")
    assert res_unk.status == "unknown"
    parsed_unk = api._parse_mechanical_output(res_unk)
    assert parsed_unk["ok"] is False
    assert parsed_unk["verified"] is False


def test_solve_analysis_verifies_solution_status(monkeypatch):
    """solve_analysis rejects non-solved Solution.Status (SolveRequired, SolveFailed) and passes Done/Solved."""
    import json
    from ansys_unified_mcp.products.mechanical import api, solution_ops

    monkeypatch.setattr(api, "_check_connection", lambda: None)

    monkeypatch.setattr(api, "_run", lambda s, timeout=None: json.dumps({"ok": True, "solution_status": "SolutionStatusType.Done", "message": "Solve complete."}))
    ok_res = solution_ops.solve_analysis()
    assert ok_res["ok"] is True
    assert ok_res["verified"] is True

    for bad_status in ("SolutionStatusType.SolveRequired", "ObjectState.SolveFailed", "Unknown"):
        monkeypatch.setattr(api, "_run", lambda s, timeout=None, st=bad_status: json.dumps({"ok": True, "solution_status": st, "message": f"Solve complete. Status: {st}"}))
        bad_res = solution_ops.solve_analysis()
        assert bad_res["ok"] is False
        assert bad_res["verified"] is False


def test_tune_cfl_mesh_returns_estimate_only_without_fake_verified(monkeypatch):
    """tune_cfl_mesh computes target element size and explicitly sets estimate_only=True, verified=False."""
    import json
    from types import SimpleNamespace
    from ansys_unified_mcp.products.mechanical import api, mesh_ops

    captured_scripts: list[str] = []

    class FakeMesh:
        Nodes = 1200
        Elements = 800

    fake_ext_api = SimpleNamespace(
        DataModel=SimpleNamespace(Project=SimpleNamespace(Model=SimpleNamespace(Mesh=FakeMesh())))
    )

    def run_in_fake_env(script, timeout=None):
        captured_scripts.append(script)
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            exec(script, {"ExtAPI": fake_ext_api})
        return buf.getvalue()

    monkeypatch.setattr(api, "_check_connection", lambda: None)
    monkeypatch.setattr(api, "_run", run_in_fake_env)

    res = mesh_ops.tune_cfl_mesh(target_timestep=1e-7)
    assert "Mesh verified" not in captured_scripts[0]
    assert res["ok"] is True
    assert res["estimate_only"] is True
    assert res["verified"] is False
    assert res["target_element_size_mm"] == pytest.approx(0.5)
    assert res["cfl_diagnostic"]["estimate_only"] is True

    bad = mesh_ops.tune_cfl_mesh(target_timestep=0.0)
    assert bad["ok"] is False
    assert bad["verified"] is False


def test_assign_materials_from_bom_exact_priority_and_ambiguous_rejection(monkeypatch):
    """assign_materials_from_bom prefers exact match and flags multi-target substring matches without corrupting."""
    import io
    from contextlib import redirect_stdout
    from types import SimpleNamespace
    from ansys_unified_mcp.products.mechanical import api, solution_ops

    class FakeBody:
        def __init__(self, name: str):
            self.Name = name
            self.Material = "Unassigned"

    bodies = [FakeBody("Chip"), FakeBody("Chip_Heatsink"), FakeBody("Plate_A"), FakeBody("Plate_B")]
    fake_ext_api = SimpleNamespace(
        DataModel=SimpleNamespace(
            Project=SimpleNamespace(
                Model=SimpleNamespace(
                    Geometry=SimpleNamespace(GetChildren=lambda cat, rec: bodies)
                )
            )
        )
    )

    def run_in_fake_env(script, timeout=None):
        buf = io.StringIO()
        with redirect_stdout(buf):
            exec(
                script,
                {
                    "ExtAPI": fake_ext_api,
                    "DataModelObjectCategory": SimpleNamespace(Body="Body"),
                },
            )
        return buf.getvalue()

    monkeypatch.setattr(api, "_check_connection", lambda: None)
    monkeypatch.setattr(api, "_run", run_in_fake_env)

    res = solution_ops.assign_materials_from_bom(
        bom_items=[
            {"body_name": "Chip", "material_name": "Silicon"},
            {"body_name": "Plate", "material_name": "Aluminum"},
            {"body_name": "NoSuchBody", "material_name": "Copper"},
        ]
    )
    assert res["ok"] is True
    assert res["partial_failure"] is True
    assert res["assigned_count"] == 1
    assert bodies[0].Material == "Silicon"
    assert bodies[1].Material == "Unassigned"
    assert bodies[2].Material == "Unassigned"
    assert bodies[3].Material == "Unassigned"
    assert len(res["ambiguous"]) == 1
    assert sorted(res["ambiguous"][0]["candidates"]) == ["Plate_A", "Plate_B"]

    # If all items are ambiguous, ok must be False
    res_all_amb = solution_ops.assign_materials_from_bom(
        bom_items=[{"body_name": "Plate", "material_name": "Aluminum"}]
    )
    assert res_all_amb["ok"] is False
    assert res_all_amb["verified"] is False


def test_boundary_ops_verify_named_selection_ids_count(monkeypatch):
    """All NamedSelection-based boundary_ops verify Location.Ids.Count > 0 before adding BCs."""
    import io
    from contextlib import redirect_stdout
    from types import SimpleNamespace
    from ansys_unified_mcp.products.mechanical import api, boundary_ops

    added_bcs: list[str] = []

    class FakeBC:
        def __init__(self, kind: str):
            self.kind = kind
            self.Location = None
            self.DefineBy = None
            self.Magnitude = SimpleNamespace(Output=SimpleNamespace(SetDiscreteValue=lambda i, q: None))
            comp = SimpleNamespace(Output=SimpleNamespace(SetDiscreteValue=lambda i, q: None))
            self.XComponent = comp
            self.YComponent = comp
            self.ZComponent = comp
            self.XRotation = comp
            self.YRotation = comp
            self.ZRotation = comp
            added_bcs.append(kind)

    class FakeAnalysis:
        AddFixedSupport = lambda self: FakeBC("FixedSupport")
        AddForce = lambda self: FakeBC("Force")
        AddPressure = lambda self: FakeBC("Pressure")
        AddFrictionlessSupport = lambda self: FakeBC("FrictionlessSupport")
        AddDisplacement = lambda self: FakeBC("Displacement")
        AddRemoteDisplacement = lambda self: FakeBC("RemoteDisplacement")
        AddRemoteForce = lambda self: FakeBC("RemoteForce")
        AddMoment = lambda self: FakeBC("Moment")

    ns_empty = SimpleNamespace(Name="NS_Empty", Location=SimpleNamespace(Ids=SimpleNamespace(Count=0)))
    ns_valid = SimpleNamespace(Name="NS_Valid", Location=SimpleNamespace(Ids=SimpleNamespace(Count=3)))

    fake_ext_api = SimpleNamespace(
        DataModel=SimpleNamespace(
            Project=SimpleNamespace(
                Model=SimpleNamespace(
                    Analyses=[FakeAnalysis()],
                    GetChildren=lambda cat, rec: [ns_empty, ns_valid],
                )
            )
        )
    )

    def run_in_fake_env(script, timeout=None):
        buf = io.StringIO()
        with redirect_stdout(buf):
            exec(
                script,
                {
                    "ExtAPI": fake_ext_api,
                    "DataModelObjectCategory": SimpleNamespace(NamedSelection="NS"),
                    "LoadDefineBy": SimpleNamespace(Components="Components"),
                    "Quantity": lambda v, u: (v, u),
                },
            )
        return buf.getvalue()

    monkeypatch.setattr(api, "_check_connection", lambda: None)
    monkeypatch.setattr(api, "_run", run_in_fake_env)

    bc_calls = [
        lambda ns: boundary_ops.add_fixed_support(ns),
        lambda ns: boundary_ops.add_force(ns, fx_n=10.0),
        lambda ns: boundary_ops.add_pressure(ns, magnitude_pa=100.0),
        lambda ns: boundary_ops.add_frictionless_support(ns),
        lambda ns: boundary_ops.add_displacement(ns, x_mm=0.0),
        lambda ns: boundary_ops.add_remote_displacement(ns, x_mm=0.0),
        lambda ns: boundary_ops.add_remote_force(ns, fx_n=5.0),
        lambda ns: boundary_ops.add_moment(ns, mz_nm=2.0),
    ]

    for call in bc_calls:
        res_empty = call("NS_Empty")
        assert res_empty["ok"] is False
        assert res_empty["verified"] is False
        assert res_empty["entity_count"] == 0
    assert added_bcs == []

    for call in bc_calls:
        res_ok = call("NS_Valid")
        assert res_ok["ok"] is True
        assert res_ok["verified"] is True
        assert res_ok["entity_count"] == 3
    assert len(added_bcs) == 8

