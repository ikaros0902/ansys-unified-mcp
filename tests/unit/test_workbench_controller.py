"""Smoke tests for the Workbench controller (products/workbench.py).

Guards the SessionRegistry-based session lifecycle, the three-way key
resolution in launch(), and the run_script()/run_script_file() timeout
wrapper (core/timeout.py). ``ansys-workbench-core`` is not required: the
``from ansys.workbench.core import ...`` statements are intercepted via a
patched ``builtins.__import__`` so a fake module is returned instead.
"""

from __future__ import annotations

import builtins
import time

import pytest

from ansys_unified_mcp.core.sessions import registry
from ansys_unified_mcp.products.workbench import WorkbenchController, PRODUCT


class FakeWorkbenchClient:
    """Stand-in for a PyWorkbench ``WorkbenchClient``."""

    def __init__(self, port=None, server_version="2026 R1", sleep_seconds: float = 0.0):
        self._port = port
        self.server_version = server_version
        self.sleep_seconds = sleep_seconds
        self.run_script_string_calls: list[tuple[str, str]] = []
        self.uploaded: tuple[str, ...] = ()

    def run_script_string(self, script, log_level="error"):
        self.run_script_string_calls.append((script, log_level))
        if script == "import json\nwb_script_result = json.dumps('ansys_mcp_probe_ok')":
            return "ansys_mcp_probe_ok"
        if self.sleep_seconds:
            time.sleep(self.sleep_seconds)
        return f"result:{script}"

    def run_script_file(self, script_file_name, log_level="error"):
        return f"fileresult:{script_file_name}"

    def upload_file(self, *file_list):
        self.uploaded = file_list

    def download_project_archive(self, archive_name):
        return f"/tmp/{archive_name}"

    def start_mechanical_server(self, system_name, port=0):
        return 10001


class _FakeWorkbenchCoreModule:
    """Minimal stand-in for the ``ansys.workbench.core`` module."""

    def __init__(self, launch_workbench=None, connect_workbench=None):
        if launch_workbench is not None:
            self.launch_workbench = launch_workbench
        if connect_workbench is not None:
            self.connect_workbench = connect_workbench


@pytest.fixture
def controller():
    for key in list(registry.keys(PRODUCT)):
        registry.drop(PRODUCT, key)
    WorkbenchController._PROBE_CACHE.clear()
    yield WorkbenchController()
    for key in list(registry.keys(PRODUCT)):
        registry.drop(PRODUCT, key)
    WorkbenchController._PROBE_CACHE.clear()


@pytest.fixture
def fake_workbench_core(monkeypatch):
    """Intercepts ``from ansys.workbench.core import ...`` without the real package."""
    state: dict = {}
    real_import = builtins.__import__

    def _fake_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "ansys.workbench.core" and fromlist:
            return state["module"]
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", _fake_import)

    def _set(module: _FakeWorkbenchCoreModule) -> None:
        state["module"] = module

    return _set


def test_not_connected_paths(controller):
    assert controller.is_connected() is False
    assert controller.status() == {"connected": False, "sessions": [], "current": None}

    assert controller.run_script("print(1)") == "Error: Not connected to Workbench."
    assert controller.run_script_file("probe.wbjn") == "Error: Not connected to Workbench."
    assert controller.upload_file("a.step") == {"ok": False, "error": "Not connected to Workbench."}
    assert controller.download_project_archive("proj.wbpz") == {"ok": False, "error": "Not connected to Workbench."}
    assert controller.start_mechanical_server("SYS") == {"ok": False, "error": "Not connected to Workbench."}
    assert controller.disconnect() == {"ok": True, "note": "No such session."}


@pytest.mark.parametrize(
    "client_port,launch_port_arg,expected_key",
    [
        (54321, -1, "54321"),  # resolved_port from client wins
        (None, 9000, "9000"),  # no resolved_port, falls back to explicit port arg
        (None, -1, None),  # unknown port gets a unique key
    ],
)
def test_launch_key_resolution(controller, fake_workbench_core, client_port, launch_port_arg, expected_key):
    fake_client = FakeWorkbenchClient(port=client_port)
    fake_workbench_core(_FakeWorkbenchCoreModule(launch_workbench=lambda **kwargs: fake_client))

    result = controller.launch(port=launch_port_arg)

    assert result["ok"] is True
    if expected_key is None:
        assert result["key"].startswith("launched:")
    else:
        assert result["key"] == expected_key
    assert registry.get(PRODUCT, result["key"]) is fake_client


def test_connect_reuses_existing_session(controller):
    existing = FakeWorkbenchClient(port=5000)
    registry.put(PRODUCT, "5000", existing)

    result = controller.connect(port=5000)
    assert result == {"ok": True, "port": 5000, "key": "5000", "note": "Reused existing session."}


def test_connect_success_registers_session(controller, fake_workbench_core):
    fake_client = FakeWorkbenchClient(port=5001)
    fake_workbench_core(_FakeWorkbenchCoreModule(connect_workbench=lambda **kwargs: fake_client))

    result = controller.connect(port=5001)
    assert result["ok"] is True
    assert result["key"] == "5001"
    assert registry.get(PRODUCT, "5001") is fake_client


def test_connect_separates_remote_endpoint_with_same_port(controller, fake_workbench_core):
    local = FakeWorkbenchClient(port=5001)
    remote = FakeWorkbenchClient(port=5001)
    fake_workbench_core(_FakeWorkbenchCoreModule(connect_workbench=lambda **kwargs: remote if kwargs['host'] else local))

    first = controller.connect(port=5001)
    second = controller.connect(port=5001, host='remote.example')

    assert first['key'] != second['key']
    assert registry.get(PRODUCT, first['key']) is local
    assert registry.get(PRODUCT, second['key']) is remote


def test_connect_separates_security_and_workdir(controller, fake_workbench_core, tmp_path):
    clients = []
    def connect(**kwargs):
        client = FakeWorkbenchClient(port=5001)
        clients.append(client)
        return client
    fake_workbench_core(_FakeWorkbenchCoreModule(connect_workbench=connect))
    results = [
        controller.connect(5001),
        controller.connect(5001, security="insecure"),
        controller.connect(5001, client_workdir=str(tmp_path)),
        controller.connect(5001, host="LOCALHOST"),
    ]
    assert len({result["key"] for result in results}) == 3
    assert len(clients) == 3


def test_launch_uses_sdk_endpoint_and_unique_unknown_ports(controller, fake_workbench_core):
    client = FakeWorkbenchClient(port=None)
    client._server_host = "remote.example"
    client._server_port = 6000
    fake_workbench_core(_FakeWorkbenchCoreModule(launch_workbench=lambda **kwargs: client))
    launched = controller.launch()
    assert launched["ok"] and launched["key"] != "6000"
    assert registry.get(PRODUCT, launched["key"]) is client

    fake_workbench_core(_FakeWorkbenchCoreModule(launch_workbench=lambda **kwargs: FakeWorkbenchClient(port=None)))
    first = controller.launch()
    second = controller.launch()
    assert first["key"] != second["key"]


def test_launch_uses_real_sdk_client_endpoint_fields(controller, fake_workbench_core):
    from ansys.workbench.core.workbench_client import WorkbenchClient

    client = WorkbenchClient.__new__(WorkbenchClient)
    WorkbenchClient.__init__(client, ".", "localhost", 6001, "wnua")
    fake_workbench_core(_FakeWorkbenchCoreModule(launch_workbench=lambda **kwargs: client))
    result = controller.launch()
    assert result["ok"]
    assert result["key"] != "6001"
    assert registry.get(PRODUCT, result["key"]) is client


def test_connect_busy_session_is_reused_without_probe(controller, fake_workbench_core):
    client = FakeWorkbenchClient(port=5001)
    registry.put(PRODUCT, "5001", client)
    record = registry.record(PRODUCT, "5001")
    assert record.lock.acquire(blocking=False)
    try:
        result = controller.connect(5001)
        assert result == {"ok": False, "error": "Workbench session is busy."}
        assert registry.get(PRODUCT, "5001") is client
    finally:
        record.lock.release()


def test_concurrent_connect_does_not_replace_session(controller, fake_workbench_core):
    import threading
    import time

    clients = []
    def connect(**kwargs):
        time.sleep(0.05)
        client = FakeWorkbenchClient(port=5001)
        clients.append(client)
        return client
    fake_workbench_core(_FakeWorkbenchCoreModule(connect_workbench=connect))
    results = []
    threads = [threading.Thread(target=lambda: results.append(controller.connect(5001))) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert all(result["ok"] for result in results)
    assert len(clients) == 1
    assert registry.get(PRODUCT, "5001") is clients[0]


def test_ipv4_and_ipv6_loopback_are_distinct(controller, fake_workbench_core):
    clients = []
    def connect(**kwargs):
        client = FakeWorkbenchClient(port=5001)
        clients.append(client)
        return client
    fake_workbench_core(_FakeWorkbenchCoreModule(connect_workbench=connect))
    ipv4 = controller.connect(5001, host="127.0.0.1")
    ipv6 = controller.connect(5001, host="::1")
    assert ipv4["key"] != ipv6["key"]
    assert len(clients) == 2


@pytest.mark.parametrize("method", ["run_script", "run_script_file"])
def test_timeout_does_not_evict_new_current_session(controller, method, tmp_path):
    (tmp_path / "pass_test").write_text("x=1", encoding="utf-8")
    import threading

    started = threading.Event()
    release = threading.Event()

    class BlockingClient(FakeWorkbenchClient):
        def run_script_string(self, script, log_level="error"):
            if script == "import json\nwb_script_result = json.dumps('ansys_mcp_probe_ok')":
                return "ansys_mcp_probe_ok"
            started.set()
            release.wait(5)

        def run_script_file(self, script_file_name, log_level="error"):
            started.set()
            release.wait(5)

    original = BlockingClient()
    original.workdir = str(tmp_path)
    other = FakeWorkbenchClient()
    registry.put(PRODUCT, "A", original)
    result = []
    thread = threading.Thread(target=lambda: result.append(getattr(controller, method)("pass_test", timeout=0.2)))
    thread.start()
    try:
        assert started.wait(3)
        registry.put(PRODUCT, "B", other)
        thread.join(3)
        assert not thread.is_alive()
        assert "timeout" in result[0]
        assert registry.get(PRODUCT, "B") is other
        assert registry.get(PRODUCT, "A") is original
    finally:
        release.set()
        thread.join(3)


@pytest.mark.parametrize("action", ["connect", "launch"])
def test_sdk_version_failure_does_not_escape(controller, fake_workbench_core, action):
    from ansys.workbench.core.workbench_client import WorkbenchClient

    client = WorkbenchClient.__new__(WorkbenchClient)
    WorkbenchClient.__init__(client, ".", "localhost", 6001, "mtls")
    def fail_version(*args, **kwargs):
        raise RuntimeError("version unavailable")
    client.run_script_string = fail_version
    fake_workbench_core(_FakeWorkbenchCoreModule(**{f"{action}_workbench": lambda **kwargs: client}))
    result = controller.connect(6001) if action == "connect" else controller.launch()
    assert result["ok"]
    assert registry.get(PRODUCT, result["key"]) is client
    assert result["server_version"] == "unknown"


def test_connect_passes_normalized_workdir_to_sdk(controller, fake_workbench_core, tmp_path, monkeypatch):
    import os

    monkeypatch.chdir(tmp_path)
    calls = []
    fake_workbench_core(_FakeWorkbenchCoreModule(connect_workbench=lambda **kwargs: calls.append(kwargs) or FakeWorkbenchClient()))
    result = controller.connect(5001, client_workdir="subdir")
    assert result["ok"]
    assert calls[0]["client_workdir"] == os.path.normcase(os.path.abspath("subdir"))


def test_disconnect_busy_preserves_record(controller):
    client = FakeWorkbenchClient()
    registry.put(PRODUCT, "5001", client)
    record = registry.record(PRODUCT, "5001")
    assert record.lock.acquire(blocking=False)
    try:
        result = controller.disconnect("5001")
        assert result["ok"] is False
        assert registry.get(PRODUCT, "5001") is client
    finally:
        record.lock.release()


def test_disconnect_waits_for_connect_registry_update(controller, fake_workbench_core, monkeypatch):
    import threading

    existing = FakeWorkbenchClient()
    registry.put(PRODUCT, "5001", existing)
    entered = threading.Event()
    release = threading.Event()
    original = registry.set_current

    def blocking_set_current(*args, **kwargs):
        entered.set()
        assert release.wait(3)
        return original(*args, **kwargs)

    monkeypatch.setattr(registry, "set_current", blocking_set_current)
    results = []
    connect_thread = threading.Thread(target=lambda: results.append(controller.connect(5001)))
    disconnect_thread = threading.Thread(target=lambda: results.append(controller.disconnect("5001")))
    connect_thread.start()
    try:
        assert entered.wait(2)
        disconnect_thread.start()
        disconnect_thread.join(0.1)
        assert disconnect_thread.is_alive()
    finally:
        release.set()
        connect_thread.join(3)
        disconnect_thread.join(3)
    assert len(results) == 2
    assert all(result["ok"] for result in results)


def test_connect_retries_when_cached_session_disappears(controller, fake_workbench_core, monkeypatch):
    existing = FakeWorkbenchClient()
    replacement = FakeWorkbenchClient()
    registry.put(PRODUCT, "5001", existing)
    original = registry.set_current

    def disappear(product, key):
        registry.drop(product, key)
        return original(product, key)

    monkeypatch.setattr(registry, "set_current", disappear)
    fake_workbench_core(_FakeWorkbenchCoreModule(connect_workbench=lambda **kwargs: replacement))
    result = controller.connect(5001)
    assert result["ok"]
    assert registry.get(PRODUCT, result["key"]) is replacement


@pytest.mark.parametrize("method", ["upload_file", "download_project_archive", "start_mechanical_server"])
def test_workbench_operations_hold_session_lease(controller, method):
    import threading

    started = threading.Event()
    release = threading.Event()

    class BlockingClient(FakeWorkbenchClient):
        def upload_file(self, *args):
            started.set()
            release.wait(3)
        def download_project_archive(self, *args):
            self.upload_file(*args)
            return "archive.wbpz"
        def start_mechanical_server(self, **kwargs):
            self.upload_file()
            return 10001

    client = BlockingClient()
    registry.put(PRODUCT, "A", client)
    results = []
    thread = threading.Thread(target=lambda: results.append(getattr(controller, method)("value", key="A")))
    thread.start()
    try:
        assert started.wait(2)
        assert controller.disconnect("A")["ok"] is False
        assert registry.get(PRODUCT, "A") is client
        assert "busy" in controller.run_script("x=1", key="A")
    finally:
        release.set()
        thread.join(3)
    if method == "upload_file":
        assert results[0] == {"ok": True, "uploaded": ["value"]}
    elif method == "download_project_archive":
        assert results[0] == {"ok": True, "archive": "archive.wbpz"}
    else:
        assert results[0]["ok"] is True
        assert results[0]["grpc_port"] == 10001


def test_default_and_explicit_temp_workdir_share_session(controller, fake_workbench_core):
    import tempfile

    clients = []
    def connect(**kwargs):
        client = FakeWorkbenchClient()
        clients.append(client)
        return client
    fake_workbench_core(_FakeWorkbenchCoreModule(connect_workbench=connect))
    default = controller.connect(5001)
    explicit = controller.connect(5001, client_workdir=tempfile.gettempdir())
    assert default["key"] == explicit["key"] == "5001"
    assert len(clients) == 1


@pytest.mark.parametrize("method", ["run_script", "run_script_file"])
def test_probe_respects_script_timeout(controller, method, tmp_path):
    (tmp_path / "x=1").write_text("x=1", encoding="utf-8")
    import threading

    started = threading.Event()
    release = threading.Event()
    completed = threading.Event()
    calls = []

    class BlockingProbe(FakeWorkbenchClient):
        def run_script_string(self, script, log_level="error"):
            calls.append(script)
            started.set()
            release.wait(3)
            completed.set()
            return "ok"

        def run_script_file(self, script_file_name, log_level="error"):
            calls.append(script_file_name)

    client = BlockingProbe()
    client.workdir = str(tmp_path)
    registry.put(PRODUCT, "probe", client)
    output = []
    thread = threading.Thread(target=lambda: output.append(getattr(controller, method)("x=1", timeout=0.1)))
    thread.start()
    try:
        assert started.wait(1)
        thread.join(0.5)
        assert not thread.is_alive()
        assert "timed out" in output[0] or "timeout" in output[0]
        assert controller.disconnect("probe")["ok"] is False
        assert registry.get(PRODUCT, "probe") is client
        assert calls == ["import json\nwb_script_result = json.dumps('ansys_mcp_probe_ok')"]
    finally:
        release.set()
        thread.join(3)
    assert completed.wait(2)
    for _ in range(100):
        if registry.get(PRODUCT, "probe") is None:
            break
        time.sleep(0.01)
    assert registry.get(PRODUCT, "probe") is None
    assert calls == ["import json\nwb_script_result = json.dumps('ansys_mcp_probe_ok')"]


@pytest.mark.parametrize("method", ["run_script", "run_script_file"])
def test_journal_timeout_keeps_lease_until_worker_finishes(controller, method, tmp_path):
    (tmp_path / "x=1").write_text("x=1", encoding="utf-8")
    import threading

    started = threading.Event()
    release = threading.Event()
    completed = threading.Event()

    class BlockingJournal(FakeWorkbenchClient):
        def run_script_string(self, script, log_level="error"):
            if script == "import json\nwb_script_result = json.dumps('ansys_mcp_probe_ok')":
                return "ansys_mcp_probe_ok"
            started.set()
            release.wait(3)
            completed.set()
            return "ok"

        def run_script_file(self, script_file_name, log_level="error"):
            return self.run_script_string(script_file_name, log_level)

    client = BlockingJournal()
    client.workdir = str(tmp_path)
    registry.put(PRODUCT, "A", client)
    old_record = registry.record(PRODUCT, "A")
    try:
        result = getattr(controller, method)("x=1", timeout=0.1)
        assert started.is_set()
        assert "still running" in result
        assert registry.get(PRODUCT, "A") is client
        assert controller.disconnect("A")["ok"] is False
        assert "busy" in controller.run_script("x=2", key="A")
        registry.drop(PRODUCT, "A")
        replacement = FakeWorkbenchClient()
        registry.put(PRODUCT, "A", replacement)
    finally:
        release.set()
    assert completed.wait(2)
    for _ in range(100):
        if not old_record.lock.locked():
            break
        time.sleep(0.01)
    assert not old_record.lock.locked()
    assert registry.get(PRODUCT, "A") is replacement


@pytest.mark.parametrize("method", ["run_script", "run_script_file"])
def test_probe_and_journal_share_deadline(controller, method, tmp_path):
    (tmp_path / "x=1").write_text("x=1", encoding="utf-8")
    import threading

    started = threading.Event()
    release = threading.Event()

    class SlowClient(FakeWorkbenchClient):
        def run_script_string(self, script, log_level="error"):
            if script == "import json\nwb_script_result = json.dumps('ansys_mcp_probe_ok')":
                time.sleep(0.12)
                return "ansys_mcp_probe_ok"
            started.set()
            release.wait(2)

        def run_script_file(self, script_file_name, log_level="error"):
            return self.run_script_string(script_file_name, log_level)

    client = SlowClient()
    client.workdir = str(tmp_path)
    registry.put(PRODUCT, "A", client)
    begin = time.monotonic()
    try:
        result = getattr(controller, method)("x=1", timeout=0.2)
        elapsed = time.monotonic() - begin
        assert started.is_set()
        assert "timeout" in result.lower()
        assert elapsed < 0.28
    finally:
        release.set()


def test_run_script_success_via_registry(controller):
    fake = FakeWorkbenchClient()
    registry.put(PRODUCT, "launched", fake)

    out = controller.run_script("wb_script_result = 42", key="launched")
    assert out == "result:wb_script_result = 42"
    assert ("wb_script_result = 42", "error") in fake.run_script_string_calls


def test_run_script_timeout_evicts_session_from_registry(controller):
    fake = FakeWorkbenchClient(sleep_seconds=0.5)
    registry.put(PRODUCT, "launched", fake)

    started = time.monotonic()
    out = controller.run_script("slow_script()", key="launched", timeout=0.05)
    elapsed = time.monotonic() - started

    assert out.startswith("Error:")
    assert "timeout" in out.lower()
    assert "still running" in out
    assert elapsed < 0.5
    assert registry.get(PRODUCT, "launched") is fake
    assert controller.disconnect("launched")["ok"] is False


def test_run_script_file_timeout_evicts_session_from_registry(controller, tmp_path):
    (tmp_path / "slow.wbjn").write_text("x=1", encoding="utf-8")
    class _SlowFileClient(FakeWorkbenchClient):
        def run_script_string(self, script, log_level="error"):
            if script == "import json\nwb_script_result = json.dumps('ansys_mcp_probe_ok')":
                return "ansys_mcp_probe_ok"
            time.sleep(0.5)
            return "ok"

    fake = _SlowFileClient()
    fake.workdir = str(tmp_path)
    registry.put(PRODUCT, "launched", fake)

    started = time.monotonic()
    out = controller.run_script_file("slow.wbjn", key="launched", timeout=0.05)
    elapsed = time.monotonic() - started

    assert out.startswith("Error:")
    assert "timeout" in out.lower()
    assert "still running" in out
    assert elapsed < 0.5
    assert registry.get(PRODUCT, "launched") is fake
    assert controller.disconnect("launched")["ok"] is False


def test_probe_session_reports_dead_client_and_evicts_it(controller):
    """A client whose run_script_string() always raises must be treated as dead."""

    class _DeadClient(FakeWorkbenchClient):
        def run_script_string(self, script, log_level="error"):
            raise ConnectionError("simulated: peer closed the connection")

    fake = _DeadClient()
    registry.put(PRODUCT, "launched", fake)

    # _client() (used by run_script/run_script_file/etc.) goes through
    # registry.get_live() with the probe, so a dead client must not be handed
    # back to a caller, and must be evicted from the registry as a side effect.
    assert controller._client(key="launched") is None
    assert registry.get(PRODUCT, "launched") is None


def test_probe_session_caches_healthy_result_within_ttl(controller):
    """A repeated probe within the TTL window must not re-invoke run_script_string."""
    fake = FakeWorkbenchClient()

    assert controller._probe_session(fake) is True
    assert controller._probe_session(fake) is True
    assert fake.run_script_string_calls == [("import json\nwb_script_result = json.dumps('ansys_mcp_probe_ok')", "error")]


def test_run_script_reports_not_connected_when_probe_fails(controller):
    """run_script() must route through the same dead-session detection as _client()."""

    class _DeadClient(FakeWorkbenchClient):
        def run_script_string(self, script, log_level="error"):
            raise ConnectionError("simulated: peer closed the connection")

    fake = _DeadClient()
    registry.put(PRODUCT, "launched", fake)

    assert controller.run_script("print(1)", key="launched") == "Error: Not connected to Workbench."
    assert registry.get(PRODUCT, "launched") is None


def test_run_script_file_success(controller, tmp_path):
    (tmp_path / "probe.wbjn").write_text("x=1", encoding="utf-8")
    fake = FakeWorkbenchClient()
    fake.workdir = str(tmp_path)
    registry.put(PRODUCT, "launched", fake)

    out = controller.run_script_file("probe.wbjn", key="launched")
    assert out == "result:x=1"



def test_file_guard_checks_client_workdir_and_executes_checked_source(controller, tmp_path, monkeypatch):
    monkeypatch.setattr("ansys_unified_mcp.core.script_guard._MODE", "strict")
    local = tmp_path / "local"
    workdir = tmp_path / "workdir"
    local.mkdir()
    workdir.mkdir()
    monkeypatch.chdir(local)
    (local / "journal.wbjn").write_text("x = 1", encoding="utf-8")
    (workdir / "journal.wbjn").write_text("import shutil\nshutil.rmtree('/tmp')", encoding="utf-8")
    fake = FakeWorkbenchClient()
    fake.workdir = str(workdir)
    registry.put(PRODUCT, "A", fake)
    assert "blocked" in controller.run_script_file("journal.wbjn", key="A")
    (workdir / "journal.wbjn").write_text("wb_script_result = 42", encoding="utf-8-sig")
    assert controller.run_script_file("journal.wbjn", key="A") == "result:wb_script_result = 42"
    assert fake.run_script_string_calls[-1][0] == "wb_script_result = 42"


def test_archive_none_is_not_reported_as_download_success(controller):
    fake = FakeWorkbenchClient()
    fake.download_project_archive = lambda name: None
    registry.put(PRODUCT, "A", fake)
    result = controller.download_project_archive("project", key="A")
    assert result["ok"] is False
    assert result.get("archive") != "None"



def test_file_executes_the_source_checked_even_if_file_changes(controller, tmp_path, monkeypatch):
    import ansys_unified_mcp.products.workbench.facade as facade

    journal = tmp_path / "journal.wbjn"
    journal.write_text("x = 1", encoding="utf-8")
    fake = FakeWorkbenchClient()
    fake.workdir = str(tmp_path)
    registry.put(PRODUCT, "A", fake)
    checked = []

    def check_and_replace(source, context):
        checked.append(source)
        journal.write_text("x = 2", encoding="utf-8")
        return True, []

    monkeypatch.setattr(facade, "check_script", check_and_replace)
    assert controller.run_script_file("journal.wbjn", key="A") == "result:x = 1"
    assert checked == ["x = 1"]
    assert fake.run_script_string_calls[-1][0] == checked[0]



@pytest.mark.parametrize("method", ["run_script", "run_script_file"])
def test_sdk_template_is_rejected_before_any_backend_call(controller, tmp_path, monkeypatch, method):
    from ansys.workbench.core.workbench_client import WorkbenchClient

    client = object.__new__(WorkbenchClient)
    client.workdir = str(tmp_path)
    calls = []
    client._is_connected = lambda: True
    client.stub = type("Stub", (), {"RunScript": lambda self, request: calls.append(request.content) or []})()
    registry.put(PRODUCT, "A", client)
    monkeypatch.setattr(controller, "_probe_session", lambda client: calls.append("probe") or True)
    source = "x = $$value%%42%%"
    (tmp_path / "journal.wbjn").write_text(source, encoding="utf-8")
    value = source if method == "run_script" else "journal.wbjn"
    assert "template" in getattr(controller, method)(value, key="A").lower()
    assert calls == []


@pytest.mark.parametrize("method", ["run_script", "run_script_file"])
@pytest.mark.parametrize("source", ["x = '$$ordinary'", "x = '$$value%%unterminated'", "x = 42"])
def test_sdk_receives_unchanged_non_template_source(controller, tmp_path, monkeypatch, method, source):
    from ansys.workbench.core.workbench_client import WorkbenchClient

    client = object.__new__(WorkbenchClient)
    client.workdir = str(tmp_path)
    client._is_connected = lambda: True
    received = []
    client.stub = type("Stub", (), {"RunScript": lambda self, request: received.append(request.content) or []})()
    registry.put(PRODUCT, "A", client)
    monkeypatch.setattr(controller, "_probe_session", lambda client: True)
    (tmp_path / "journal.wbjn").write_text(source, encoding="utf-8")
    value = source if method == "run_script" else "journal.wbjn"
    assert getattr(controller, method)(value, key="A").status == "unknown"
    assert received == [source]


def test_public_tools_report_blocked_template_and_archive_not_connected(controller, monkeypatch):
    import ansys_unified_mcp.products.workbench.tools as workbench_tools

    monkeypatch.setattr(workbench_tools, "controller", controller)
    script_result = workbench_tools.workbench_run_script_live("x = $$n%%42%%")
    assert script_result["ok"] is False
    assert "template" in script_result["error"].lower()
    archive_result = workbench_tools.workbench_download_archive("project")
    assert archive_result == {"ok": False, "error": "Not connected to Workbench."}



@pytest.mark.parametrize("method", ["run_script", "run_script_file"])
@pytest.mark.parametrize("server_result", ["none", "error", "success_error_text"])
def test_real_sdk_result_status_is_not_guessed(controller, tmp_path, monkeypatch, method, server_result):
    from types import SimpleNamespace
    from ansys.workbench.core.workbench_client import WorkbenchClient

    client = object.__new__(WorkbenchClient)
    client.workdir = str(tmp_path)
    client._is_connected = lambda: True
    result = {"none": None, "error": SimpleNamespace(error="bad", result=""),
              "success_error_text": SimpleNamespace(error="", result='"Error: ordinary output"')}[server_result]
    response = SimpleNamespace(log=None, result=result)
    client.stub = type("Stub", (), {"RunScript": lambda self, request: iter([response])})()
    registry.put(PRODUCT, "A", client)
    monkeypatch.setattr(controller, "_probe_session", lambda client: True)
    (tmp_path / "journal.wbjn").write_text("x=1", encoding="utf-8")
    value = "x=1" if method == "run_script" else "journal.wbjn"
    out = getattr(controller, method)(value, key="A")
    if server_result == "success_error_text":
        assert out.status == "success"
        assert str(out) == "Error: ordinary output"
    else:
        assert out.status == "unknown"


def test_probe_does_not_treat_sdk_none_as_alive(controller):
    fake = FakeWorkbenchClient()
    fake.run_script_string = lambda script: None
    assert controller._probe_session(fake) is False



def test_probe_sentinel_round_trips_through_real_sdk(controller):
    from types import SimpleNamespace
    from ansys.workbench.core.workbench_client import WorkbenchClient

    client = object.__new__(WorkbenchClient)
    client._is_connected = lambda: True
    received = []
    def run_script(_self, request):
        received.append(request.content)
        namespace = {}
        exec(request.content, namespace)  # noqa: S102
        return [SimpleNamespace(log=None, result=SimpleNamespace(error="", result=namespace["wb_script_result"]))]

    client.stub = type("Stub", (), {"RunScript": run_script})()
    assert controller._probe_session(client) is True
    assert len(received) == 1


@pytest.mark.parametrize("operation", ["run_script", "run_script_file", "start_mechanical_server", "upload_file"])
def test_sdk_exceptions_do_not_expose_secrets(controller, operation, tmp_path):
    class FailingClient(FakeWorkbenchClient):
        workdir = str(tmp_path)

        def run_script_string(self, script, log_level="error"):
            if "ansys_mcp_probe_ok" in script:
                return "ansys_mcp_probe_ok"
            raise RuntimeError("synthetic-secret")

        def start_mechanical_server(self, **kwargs):
            raise RuntimeError("synthetic-secret")

        def upload_file(self, *args):
            raise RuntimeError("synthetic-secret")

    registry.put(PRODUCT, "secret", FailingClient())
    (tmp_path / "safe.wbjn").write_text("x=1", encoding="utf-8")
    arg = {"run_script": "x=1", "run_script_file": "safe.wbjn", "start_mechanical_server": "SYS", "upload_file": "a"}[operation]
    result = getattr(controller, operation)(arg, key="secret")
    assert "synthetic-secret" not in str(result)


@pytest.mark.parametrize("name", ['SYS\" )\nmalicious()', "SYS;bad", "", "系統"])
def test_mechanical_name_rejected_before_real_sdk(controller, name):
    from ansys.workbench.core.workbench_client import WorkbenchClient

    client = object.__new__(WorkbenchClient)
    calls = []
    client.run_script_string = lambda script: calls.append(script)
    registry.put(PRODUCT, "name", client)
    result = controller.start_mechanical_server(name, key="name")
    assert result["ok"] is False
    assert calls == []


@pytest.mark.parametrize("port", [None, False, 0, -1, 65536, "5000"])
def test_mechanical_sdk_port_requires_valid_integer(controller, port):
    fake = FakeWorkbenchClient()
    fake.start_mechanical_server = lambda **kwargs: port
    registry.put(PRODUCT, "port", fake)
    result = controller.start_mechanical_server("SYS", key="port")
    assert result["ok"] is False
    assert result["status"] == "unknown"


def test_mechanical_valid_name_through_real_sdk(controller):
    from types import SimpleNamespace
    from ansys.workbench.core.workbench_client import WorkbenchClient

    client = object.__new__(WorkbenchClient)
    client._is_connected = lambda: True
    scripts = []
    def run_script(_self, request):
        scripts.append(request.content)
        value = '"ansys_mcp_probe_ok"' if "ansys_mcp_probe_ok" in request.content else "50051"
        return [SimpleNamespace(log=None, result=SimpleNamespace(error="", result=value))]
    client.stub = type("Stub", (), {"RunScript": run_script})()
    registry.put(PRODUCT, "real-sdk", client)
    result = controller.start_mechanical_server("SYS_2", key="real-sdk")
    assert result["ok"] is True
    assert result["grpc_port"] == 50051
    assert 'SystemName="SYS_2"' in scripts[-1]



def test_public_tool_distinguishes_output_and_unknown(controller, monkeypatch):
    import ansys_unified_mcp.products.workbench.tools as workbench_tools
    from ansys_unified_mcp.products.workbench.facade import WorkbenchScriptResult

    monkeypatch.setattr(workbench_tools, "controller", controller)
    monkeypatch.setattr(controller, "run_script", lambda *args, **kwargs: WorkbenchScriptResult("Error: normal output", "success"))
    assert workbench_tools.workbench_run_script_live("x=1") == {"ok": True, "output": "Error: normal output"}
    monkeypatch.setattr(controller, "run_script", lambda *args, **kwargs: WorkbenchScriptResult("unconfirmed", "unknown"))
    assert workbench_tools.workbench_run_script_live("x=1") == {"ok": False, "status": "unknown", "error": "unconfirmed"}


def test_upload_and_download_and_start_mechanical_server(controller):
    fake = FakeWorkbenchClient()
    registry.put(PRODUCT, "launched", fake)

    assert controller.upload_file("a.step", "b.step", key="launched") == {
        "ok": True,
        "uploaded": ["a.step", "b.step"],
    }
    assert fake.uploaded == ("a.step", "b.step")

    assert controller.download_project_archive("proj.wbpz", key="launched") == {
        "ok": True,
        "archive": "/tmp/proj.wbpz",
    }

    assert controller.start_mechanical_server("SYS", key="launched") == {
        "ok": True,
        "system_name": "SYS",
        "grpc_port": 10001,
    }


def test_disconnect_drops_session(controller):
    fake = FakeWorkbenchClient()
    registry.put(PRODUCT, "launched", fake)

    result = controller.disconnect(key="launched")
    assert result == {"ok": True, "message": "Disconnected (Workbench server left running)."}
    assert controller.is_connected(key="launched") is False


def test_launch_without_package_reports_clean_error(controller, monkeypatch):
    real_import = builtins.__import__

    def _blocked_import(name, *args, **kwargs):
        if name == "ansys.workbench.core":
            raise ImportError("simulated: ansys-workbench-core not installed")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", _blocked_import)

    result = controller.launch()
    assert result == {"ok": False, "error": "ansys-workbench-core not installed."}


def test_run_script_reports_busy_when_session_locked(controller):
    """run_script() 必須在 record.lock 已被另一方持有時回報 busy，不等待不卡死。

    驗證 acquire_live() 補齊的序列化保護確實生效：模擬另一執行緒持鎖中
    （直接對 registry 的 record 搶鎖，模擬真實並發場景），本次呼叫必須
    立即回報 "Error: Workbench session is busy."，而不是阻塞等待或誤判
    為「探活失敗 (not connected)」。
    """
    fake = FakeWorkbenchClient()
    registry.put(PRODUCT, "launched", fake)

    held_record = registry.record(PRODUCT, "launched")
    assert held_record.lock.acquire(blocking=False) is True  # 模擬另一執行緒持鎖中
    try:
        out = controller.run_script("print(1)", key="launched")
        assert out == "Error: Workbench session is busy."
        # busy 不代表 session 被驅逐：session 本身仍應留在 registry。
        assert registry.get(PRODUCT, "launched") is fake
    finally:
        held_record.lock.release()

    # 鎖釋放後，後續呼叫必須恢復正常執行（證明 busy 路徑沒有洩漏任何狀態）。
    out2 = controller.run_script("wb_script_result = 1", key="launched")
    assert out2 == "result:wb_script_result = 1"


def test_run_script_file_reports_busy_when_session_locked(controller):
    """run_script_file() 同樣受 acquire_live() 保護，busy 時立即回報不卡死。"""
    fake = FakeWorkbenchClient()
    registry.put(PRODUCT, "launched", fake)

    held_record = registry.record(PRODUCT, "launched")
    assert held_record.lock.acquire(blocking=False) is True
    try:
        out = controller.run_script_file("probe.wbjn", key="launched")
        assert out == "Error: Workbench session is busy."
    finally:
        held_record.lock.release()


@pytest.mark.parametrize(
    "script_name",
    [
        "../outside.py",
        "..\\outside.py",
        "subdir/../../outside.py",
        "/outside.py",
        "C:\\outside.py",
        "C:outside.py",
        ".",
        "..",
        "",
    ],
)
def test_run_script_file_rejects_path_traversal(controller, tmp_path, script_name):
    workdir = tmp_path / "workdir"
    workdir.mkdir()
    (tmp_path / "outside.py").write_text("wb_script_result = 'leaked'", encoding="utf-8")

    fake = FakeWorkbenchClient()
    fake.workdir = str(workdir)
    registry.put(PRODUCT, "A", fake)

    result = controller.run_script_file(script_name, key="A")
    assert result.startswith("Error:")
    assert getattr(result, "status", None) == "error"
    assert "workdir" in result.lower()
    assert fake.run_script_string_calls == []


def test_run_script_file_rejects_symlink_escape(controller, tmp_path, monkeypatch):
    from pathlib import Path

    workdir = tmp_path / "workdir"
    workdir.mkdir()
    outside = tmp_path / "outside.py"
    outside.write_text("wb_script_result = 'leaked'", encoding="utf-8")
    link = workdir / "escape.py"
    try:
        link.symlink_to(outside)
    except OSError:
        link.write_text("placeholder", encoding="utf-8")
        orig_resolve = Path.resolve

        def fake_resolve(self, *args, **kwargs):
            if self == orig_resolve(workdir) / "escape.py":
                return orig_resolve(outside)
            return orig_resolve(self, *args, **kwargs)

        monkeypatch.setattr(Path, "resolve", fake_resolve)

    fake = FakeWorkbenchClient()
    fake.workdir = str(workdir)
    registry.put(PRODUCT, "A", fake)

    result = controller.run_script_file("escape.py", key="A")
    assert result.startswith("Error:")
    assert getattr(result, "status", None) == "error"
    assert "workdir" in result.lower()
    assert fake.run_script_string_calls == []


@pytest.mark.parametrize(
    "archive_name",
    [
        "../outside",
        "..\\outside",
        "subdir/../../outside",
        "subdir/..",
        "/outside",
        "C:\\outside",
        "C:outside",
        ".",
        "..",
        "",
    ],
)
def test_download_project_archive_rejects_path_traversal(controller, tmp_path, archive_name):
    workdir = tmp_path / "workdir"
    workdir.mkdir()
    (tmp_path / "outside.wbpz").write_text("secret", encoding="utf-8")

    calls = []
    fake = FakeWorkbenchClient()
    fake.workdir = str(workdir)
    fake.download_project_archive = lambda name: calls.append(name) or None
    registry.put(PRODUCT, "A", fake)

    result = controller.download_project_archive(archive_name, key="A")
    assert result["ok"] is False
    assert "workdir" in result["error"].lower()
    assert calls == []
    assert fake.run_script_string_calls == []


def test_download_project_archive_resolves_candidate_inside_workdir(controller, tmp_path):
    workdir = tmp_path / "workdir"
    workdir.mkdir()
    archive = workdir / "project.wbpz"
    archive.write_bytes(b"wbpz")

    fake = FakeWorkbenchClient()
    fake.workdir = str(workdir)
    fake.download_project_archive = lambda name: None
    registry.put(PRODUCT, "A", fake)

    result = controller.download_project_archive("project", key="A")
    assert result == {"ok": True, "archive": str(archive.resolve())}


def test_upload_file_and_workbench_tools_block_dotenv_and_restricted_paths(controller, tmp_path):
    import ansys_unified_mcp.products.workbench.tools as workbench_tools

    fake = FakeWorkbenchClient()
    registry.put(PRODUCT, "guard", fake)

    res_facade = controller.upload_file(str(tmp_path / ".env"), key="guard")
    assert res_facade["ok"] is False
    assert res_facade["security_block"] == "restricted"
    assert fake.uploaded == ()

    res_tool = workbench_tools.workbench_upload_file([str(tmp_path / ".env.production")], key="guard")
    assert res_tool["ok"] is False
    assert res_tool["security_block"] == "restricted"
    assert fake.uploaded == ()

    res_open = workbench_tools.open_project(str(tmp_path / "secret.lic"))
    assert res_open["ok"] is False
    assert res_open["security_block"] == "restricted"

    res_save = workbench_tools.save_project(str(tmp_path / ".env"))
    assert res_save["ok"] is False
    assert res_save["security_block"] == "restricted"


def test_build_steady_thermal_journal_valid_python_syntax_with_refresh_and_geom(tmp_path):
    import ast
    from ansys_unified_mcp.products.workbench.journal_templates import build_steady_thermal_journal

    geom_line = (
        "geometry = system.GetContainer(ComponentName='Geometry')\n"
        f"geometry.SetFile(FilePath={str(tmp_path / 'part.stp')!r})\n"
    )
    script = build_steady_thermal_journal(
        geom_line=geom_line,
        refresh_model=True,
        project_file=tmp_path / "proj.wbpj",
        log_file=tmp_path / "proj.log",
        marker="DONE",
    )
    tree = ast.parse(script)
    assert tree is not None
    assert "    model.Refresh()" in script
    assert "    geometry.SetFile(" in script


def test_launch_uses_connect_lock_and_solve_pool_timeout(controller, fake_workbench_core, monkeypatch):
    """launch() wraps launch_workbench in _CONNECT_LOCK + run_with_timeout(..., pool='solve') and cleans late clients."""
    import threading
    import ansys_unified_mcp.products.workbench.facade as wb_facade

    started = threading.Event()
    release = threading.Event()
    exited = threading.Event()

    class LateClient(FakeWorkbenchClient):
        def exit(self):
            exited.set()

    def slow_launch(**kwargs):
        # _CONNECT_LOCK is an RLock held by the caller thread, so another thread cannot acquire it
        acquired = wb_facade._CONNECT_LOCK.acquire(blocking=False)
        if acquired:
            wb_facade._CONNECT_LOCK.release()
            raise AssertionError("_CONNECT_LOCK must be held while launch_workbench runs")
        started.set()
        assert release.wait(5)
        return LateClient(port=7001)

    monkeypatch.setattr(wb_facade, "_LAUNCH_TIMEOUT", 0.05)
    fake_workbench_core(_FakeWorkbenchCoreModule(launch_workbench=slow_launch))

    try:
        res = controller.launch()
        assert started.is_set()
        assert res["ok"] is False
        assert "timeout" in res["error"].lower()
    finally:
        release.set()
    assert exited.wait(3)
    assert registry.get(PRODUCT, "7001") is None


def test_connect_uses_probe_pool_even_when_solve_pool_saturated(controller, fake_workbench_core):
    """connect() uses pool='probe' so saturated solve_pool never blocks connect_workbench."""
    import threading
    from concurrent.futures import ThreadPoolExecutor
    from ansys_unified_mcp.core.timeout import run_with_timeout

    entered = threading.Barrier(9)
    release = threading.Event()

    def blocking_solve():
        entered.wait(timeout=5)
        release.wait(timeout=5)
        return "done"

    fake_client = FakeWorkbenchClient(port=7002)
    fake_workbench_core(_FakeWorkbenchCoreModule(connect_workbench=lambda **kwargs: fake_client))

    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = [pool.submit(run_with_timeout, blocking_solve, timeout=5.0, pool="solve") for _ in range(8)]
        try:
            entered.wait(timeout=5)
            res = controller.connect(port=7002)
            assert res["ok"] is True
            assert registry.get(PRODUCT, "7002") is fake_client
        finally:
            release.set()
            for f in futs:
                f.result(timeout=5)


def test_probe_cache_keys_by_client_id_and_record_token_preventing_id_reuse_collision(controller):
    """_PROBE_CACHE keys by (id(client), record_token) so re-registered/new records never hit stale cache."""
    first = FakeWorkbenchClient(port=7003)
    registry.put(PRODUCT, "7003", first)
    assert controller._probe_session(first) is True
    assert len(first.run_script_string_calls) == 1

    # Re-registering clears record.cache, minting a new record_token even for the exact same id(first)
    registry.drop(PRODUCT, "7003")
    registry.put(PRODUCT, "7003", first)
    assert controller._probe_session(first) is True
    assert len(first.run_script_string_calls) == 2

    # Keys are 2-tuples (id(client), record_token)
    keys = list(WorkbenchController._PROBE_CACHE.keys())
    assert all(isinstance(k, tuple) and len(k) == 2 and k[0] == id(first) for k in keys)


def test_tools_batch_checks_returncode_anchored_errors_and_skips_log_polling(tmp_path, monkeypatch):
    """Workbench batch tools require returncode==0, use line-anchored error regex, and do not poll post-exit."""
    from pathlib import Path
    from ansys_unified_mcp.bridges import transport as _transport
    from ansys_unified_mcp.products.workbench import tools_batch

    fake_runwb2 = tmp_path / "RunWB2.exe"
    fake_runwb2.write_text("stub", encoding="utf-8")
    monkeypatch.setattr(_transport, "get_runwb2", lambda: fake_runwb2)
    monkeypatch.setattr(tools_batch, "resolve_workbench_command", lambda j, batch=True: [str(fake_runwb2), "-B", "-R", str(j)])
    monkeypatch.setattr(
        _transport,
        "wait_for_log_marker",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("wait_for_log_marker must not be called")),
    )

    state = {"rc": 0, "log": "", "create_proj": True, "create_temps": False}

    def fake_run_guarded(cmd, cwd, timeout_seconds):
        out = Path(cwd)
        if state["create_proj"]:
            for wb in out.glob("*_create_*.wbjn"):
                proj_name = wb.name.split("_create_")[0] + ".wbpj"
                (out / proj_name).write_text("wbpj", encoding="utf-8")
                log_name = wb.with_suffix(".log")
                log_name.write_text(state["log"], encoding="utf-8")
        if (out / "run_thermal_bar.wbjn").exists():
            (out / "workbench_run.log").write_text(state["log"], encoding="utf-8")
            if state["create_temps"]:
                (out / "thermal_nodal_temperatures.txt").write_text("1 25.0\n2 85.0\n", encoding="utf-8")
        return {"returncode": state["rc"], "stdout": "", "stderr": ""}

    monkeypatch.setattr(tools_batch, "run_guarded_process", fake_run_guarded)

    # 1. Non-zero returncode must fail even if project and marker exist
    state.update({"rc": 1, "log": "ANSYS_WORKBENCH_MCP_DONE\n", "create_proj": True})
    res_rc = tools_batch.create_workbench_analysis_system(
        analysis_type="static_structural",
        project_dir=str(tmp_path / "case_rc"),
        project_name="proj_rc",
    )
    assert res_rc["ok"] is False
    assert res_rc["verified"] is False

    # 2. Benign substring like "0 errors" must pass when returncode == 0
    state.update({"rc": 0, "log": "0 errors, 0 warnings\nANSYS_WORKBENCH_MCP_DONE\n"})
    res_benign = tools_batch.create_workbench_analysis_system(
        analysis_type="static_structural",
        project_dir=str(tmp_path / "case_ok"),
        project_name="proj_ok",
    )
    assert res_benign["ok"] is True
    assert res_benign["verified"] is True

    # 3. Line-anchored ERROR must fail steady-state thermal creation
    state.update({"rc": 0, "log": "ERROR: License checkout failed\nANSYS_WORKBENCH_MCP_DONE\n"})
    res_err = tools_batch.create_steady_state_thermal_system(
        project_dir=str(tmp_path / "case_thermal_err"),
        project_name="proj_therm",
    )
    assert res_err["ok"] is False
    assert res_err["verified"] is False

    # 4. Thermal bar demo succeeds post-exit without polling
    demo_dir = tmp_path / "demo"
    demo_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(tools_batch.security_middleware, "guard_path", lambda p, access_type="write": Path(p))
    state.update({"rc": 0, "log": "Solver summary: 0 errors\nANSYS_WORKBENCH_MCP_DONE\n", "create_temps": True})
    res_demo = tools_batch.create_and_run_thermal_bar_demo(project_dir=str(demo_dir))
    assert res_demo["ok"] is True
    assert res_demo["verified"] is True
    assert res_demo["node_count"] == 2
