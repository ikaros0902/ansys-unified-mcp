from unittest.mock import MagicMock
import asyncio
import math
import threading

import ansys.fluent.core as pyfluent

from ansys_unified_mcp.core.sessions import SessionRegistry, registry
from ansys_unified_mcp.products.fluent.facade import FluentController


def test_pid_failure_does_not_turn_a_registered_connection_into_failure(monkeypatch):
    registry.clear_all()
    session = object()
    monkeypatch.setattr(pyfluent, "connect_to_fluent", lambda **kwargs: session)
    from ansys_unified_mcp.bridges.connection_manager import connection_manager

    monkeypatch.setattr(connection_manager, "find_pid_by_port", MagicMock(side_effect=RuntimeError("denied")))
    result = FluentController().launch(port=12345)
    assert result["ok"] is True
    assert result["pid"] is None
    assert registry.get("fluent") is session
    registry.clear_all()


def test_launch_passes_supported_fluent_path(monkeypatch, tmp_path):
    registry.clear_all()
    from ansys_unified_mcp.config import config

    exe = tmp_path / "fluent.exe"
    exe.touch()
    monkeypatch.setattr(config, "available", True)
    monkeypatch.setattr(config, "fluent_exe", exe)
    launch = MagicMock(return_value=object())
    monkeypatch.setattr(pyfluent, "launch_fluent", launch)
    result = FluentController().launch()
    assert result["ok"] is True
    assert launch.call_args.kwargs["fluent_path"] == str(exe)
    assert "fluent_exe" not in launch.call_args.kwargs
    registry.clear_all()


def test_cleanup_does_not_close_replacement(monkeypatch):
    sessions = SessionRegistry()
    original = MagicMock()
    replacement = MagicMock()
    sessions.put("fluent", "12345", original, owned=True)
    close = sessions.close

    def replace_before_close(*args, **kwargs):
        sessions.drop("fluent", "12345")
        sessions.put("fluent", "12345", replacement)
        return close(*args, **kwargs)

    monkeypatch.setattr(sessions, "close", replace_before_close)
    sessions.cleanup_owned()
    replacement.exit.assert_not_called()
    assert sessions.get("fluent", "12345") is replacement


def test_registry_put_sets_and_replaces_initial_cache():
    sessions = SessionRegistry()
    instance = object()
    sessions.put("geometry", "endpoint", instance, cache={"endpoint": "first"})
    assert sessions.record("geometry", "endpoint").cache == {"endpoint": "first"}
    sessions.put("geometry", "endpoint", instance, cache={"endpoint": "second"})
    assert sessions.record("geometry", "endpoint").cache == {"endpoint": "second"}
    sessions.put("geometry", "endpoint", instance)
    assert sessions.record("geometry", "endpoint").cache == {}


def test_manager_connection_is_visible_to_native_status_and_detaches(monkeypatch):
    from ansys_unified_mcp.connection.session_manager import AnsSessionManager
    from ansys_unified_mcp.products.fluent.call_dispatch import call_tool

    registry.clear_all()
    session = MagicMock()
    session.get_fluent_version.return_value = "test"
    monkeypatch.setattr(pyfluent, "connect_to_fluent", lambda **kwargs: session)
    manager = AnsSessionManager()
    assert manager.connect("fluent", port=51001)["ok"]
    status = asyncio.run(call_tool("fluent_status", {}))[0].text
    assert "test" in status
    assert manager.disconnect("fluent")["ok"]
    session.exit.assert_not_called()
    registry.clear_all()


def test_endpoints_with_same_port_are_distinct(monkeypatch):
    registry.clear_all()
    connect = MagicMock(side_effect=[object(), object()])
    monkeypatch.setattr(pyfluent, "connect_to_fluent", connect)
    controller = FluentController()
    first = controller.launch(port=51002, ip="first.example", insecure_mode=True)
    second = controller.launch(port=51002, ip="second.example", insecure_mode=True)
    assert first["ok"] and second["ok"]
    assert first["key"] != second["key"]
    assert connect.call_count == 2
    registry.clear_all()


def test_timeout_does_not_publish_late_connection(monkeypatch):
    registry.clear_all()
    started, release = threading.Event(), threading.Event()
    session = MagicMock()

    def connect(**kwargs):
        started.set()
        release.wait(3)
        return session

    monkeypatch.setattr(pyfluent, "connect_to_fluent", connect)
    controller = FluentController()
    result = controller.launch(port=51003, connect_timeout=0.05)
    assert started.is_set() and not result["ok"]
    assert not controller.launch(port=51003, connect_timeout=0.05)["ok"]
    release.set()
    for _ in range(100):
        if not controller._pending:
            break
        threading.Event().wait(0.01)
    assert not controller._pending
    assert registry.get("fluent") is None
    session.exit.assert_not_called()


def test_native_launch_and_manager_status_use_same_record(monkeypatch):
    from ansys_unified_mcp.products.fluent.tools import fluent_launch, fluent_status
    from ansys_unified_mcp.tools.session_manager_tools import ans_session_disconnect, ans_session_status

    registry.clear_all()
    session = MagicMock()
    session.get_fluent_version.return_value = "mock-version"
    monkeypatch.setattr(pyfluent, "connect_to_fluent", lambda **kwargs: session)
    assert asyncio.run(fluent_launch(port=51004, ip="remote.example", insecure_mode=True))["ok"]
    assert ans_session_status("fluent")["connected"]
    assert "mock-version" in asyncio.run(fluent_status())["output"]
    assert ans_session_disconnect("fluent")["ok"]
    session.exit.assert_not_called()
    registry.clear_all()


def test_connect_without_valid_port_never_launches(monkeypatch):
    from ansys_unified_mcp.tools.session_manager_tools import ans_session_connect

    launch = MagicMock()
    monkeypatch.setattr(pyfluent, "launch_fluent", launch)
    assert not ans_session_connect("fluent")["ok"]
    assert not ans_session_connect("fluent", {"port": 0})["ok"]
    launch.assert_not_called()


def test_same_endpoint_connect_is_reserved_until_worker_finishes(monkeypatch):
    registry.clear_all()
    started, release = threading.Event(), threading.Event()
    connect = MagicMock(side_effect=lambda **kwargs: (started.set(), release.wait(3), object())[2])
    monkeypatch.setattr(pyfluent, "connect_to_fluent", connect)
    controller = FluentController()
    result = []
    thread = threading.Thread(target=lambda: result.append(controller.launch(port=51005, ip="remote.example", insecure_mode=True)))
    thread.start()
    assert started.wait(2)
    assert not FluentController().launch(port=51005, ip="remote.example", insecure_mode=True)["ok"]
    release.set()
    thread.join(3)
    assert not thread.is_alive() and result[0]["ok"]
    assert connect.call_count == 1
    registry.clear_all()


def test_busy_record_blocks_disconnect_and_native_exit():
    from ansys_unified_mcp.products.fluent.call_dispatch import call_tool

    registry.clear_all()
    session = MagicMock()
    registry.put("fluent", "busy", session, owned=True)
    record, reason = registry.acquire_live("fluent", "busy")
    assert reason is None
    try:
        assert not FluentController().disconnect()["ok"]
        assert "busy" in asyncio.run(call_tool("fluent_exit", {}))[0].text
        session.exit.assert_not_called()
    finally:
        record.lock.release()
        registry.clear_all()


def test_owned_native_exit_closes_session():
    from ansys_unified_mcp.products.fluent.tools import fluent_exit

    registry.clear_all()
    session = MagicMock()
    registry.put("fluent", "owned", session, owned=True)
    assert asyncio.run(fluent_exit())["ok"]
    session.exit.assert_called_once_with()
    assert registry.get("fluent") is None


def test_meshing_session_rejects_solver_operation():
    from ansys_unified_mcp.products.fluent.tools import fluent_read_case

    registry.clear_all()
    session = object()
    registry.put("fluent", "meshing", session)
    result = asyncio.run(fluent_read_case("case.cas"))
    assert not result["ok"]
    registry.clear_all()


def test_cancelled_native_launch_cannot_publish_late(monkeypatch):
    from ansys_unified_mcp.products.fluent.call_dispatch import call_tool

    registry.clear_all()
    started, release = threading.Event(), threading.Event()
    session = MagicMock()

    def connect(**kwargs):
        started.set()
        release.wait(3)
        return session

    monkeypatch.setattr(pyfluent, "connect_to_fluent", connect)

    async def scenario():
        task = asyncio.create_task(call_tool("fluent_launch", {"port": 51006, "connect_timeout": 2}))
        assert await asyncio.to_thread(started.wait, 2)
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        release.set()
        for _ in range(200):
            if not FluentController._pending:
                break
            await asyncio.sleep(0.01)

    asyncio.run(scenario())
    assert not FluentController._pending
    assert registry.get("fluent") is None
    session.exit.assert_not_called()


def test_workspace_and_tls_modes_are_isolated(monkeypatch, tmp_path):
    registry.clear_all()
    connect = MagicMock(side_effect=[object(), object(), object()])
    monkeypatch.setattr(pyfluent, "connect_to_fluent", connect)
    for name in ("ca.crt", "client.crt", "client.key"):
        (tmp_path / name).write_text("test certificate material")
    controller = FluentController()
    first = controller.launch(port=51007, ip="remote.example", certificates_folder=str(tmp_path))
    second = controller.launch(port=51007, ip="remote.example", insecure_mode=True)
    third = controller.launch(port=51007, ip="remote.example", insecure_mode=True, workspace="other")
    assert all(result["ok"] for result in (first, second, third))
    assert first["key"] != second["key"]
    assert connect.call_count == 3
    assert len(registry.keys("fluent")) == 2
    assert len(registry.keys("fluent", workspace="other")) == 1
    registry.clear_all()


def test_real_mcp_entry_points_share_attached_session(monkeypatch):
    from fastmcp import Client

    import ansys_unified_mcp.products.fluent.tools  # noqa: F401
    import ansys_unified_mcp.tools.session_manager_tools  # noqa: F401
    from ansys_unified_mcp.shared import mcp

    registry.clear_all()
    session = MagicMock()
    session.get_fluent_version.return_value = "test-version"
    connect = MagicMock(return_value=session)
    monkeypatch.setattr(pyfluent, "connect_to_fluent", connect)

    async def scenario():
        async with Client(mcp) as client:
            connected = await client.call_tool(
                "ans_session_connect", {"product": "fluent", "options": {"port": 51008, "host": "remote.example", "insecure_mode": True}}
            )
            status = await client.call_tool("fluent_status", {})
            reused = await client.call_tool("fluent_launch", {"port": 51008, "ip": "remote.example", "insecure_mode": True})
            detached = await client.call_tool("fluent_exit", {})
            after = await client.call_tool("ans_session_status", {"product": "fluent"})
            assert connected.structured_content["ok"]
            assert "test-version" in str(status.structured_content)
            assert reused.structured_content["ok"]
            assert detached.structured_content["ok"]
            assert not after.structured_content["ok"]

    try:
        asyncio.run(scenario())
        session.exit.assert_not_called()
        assert connect.call_count == 1
    finally:
        registry.clear_all()


def test_local_connection_uses_sdk_local_transport(monkeypatch):
    registry.clear_all()
    connect = MagicMock(return_value=object())
    monkeypatch.setattr(pyfluent, "connect_to_fluent", connect)
    monkeypatch.setattr(FluentController, "_find_pid", lambda self, port: None)
    assert FluentController().launch(port=51009)["ok"]
    assert connect.call_args.kwargs["allow_remote_host"] is False
    assert connect.call_args.kwargs["insecure_mode"] is False
    registry.clear_all()


def test_invalid_options_do_not_reuse_or_start_connection(monkeypatch):
    registry.clear_all()
    connect = MagicMock(return_value=object())
    monkeypatch.setattr(pyfluent, "connect_to_fluent", connect)
    controller = FluentController()
    assert controller.launch(port=51010, ip="remote.example", insecure_mode=True)["ok"]
    for timeout in (math.nan, math.inf, -1, 0, True, "30"):
        assert not controller.launch(port=51010, ip="remote.example", insecure_mode=True, connect_timeout=timeout)["ok"]
    assert not controller.launch(port=51010, ip="remote.example", insecure_mode=True, certificates_folder="certs")["ok"]
    assert not controller.launch(port=51010, host="", insecure_mode=True)["ok"]
    assert connect.call_count == 1
    registry.clear_all()


def test_environment_certificate_folder_is_part_of_endpoint(monkeypatch, tmp_path):
    registry.clear_all()
    connect = MagicMock(side_effect=[object(), object()])
    monkeypatch.setattr(pyfluent, "connect_to_fluent", connect)
    first_dir = tmp_path / "first"
    second_dir = tmp_path / "second"
    for folder in (first_dir, second_dir):
        folder.mkdir()
        for name in ("ca.crt", "client.crt", "client.key"):
            (folder / name).write_text("test certificate material")
    controller = FluentController()
    monkeypatch.setenv("ANSYS_GRPC_CERTIFICATES", str(first_dir))
    first = controller.launch(port=51011, ip="remote.example")
    monkeypatch.setenv("ANSYS_GRPC_CERTIFICATES", str(second_dir))
    second = controller.launch(port=51011, ip="remote.example")
    assert first["ok"] and second["ok"] and first["key"] != second["key"]
    assert connect.call_count == 2
    assert [call.kwargs["certificates_folder"] for call in connect.call_args_list] == [
        str(first_dir.resolve()), str(second_dir.resolve())
    ]
    registry.clear_all()


def test_timed_out_attach_allows_bounded_retry_without_late_publish(monkeypatch):
    registry.clear_all()
    started, release = threading.Event(), threading.Event()
    sessions = [MagicMock(), MagicMock()]
    calls = []

    def connect(**kwargs):
        index = len(calls)
        calls.append(index)
        started.set()
        release.wait(3)
        return sessions[index]

    monkeypatch.setattr(pyfluent, "connect_to_fluent", connect)
    controller = FluentController()
    assert not controller.launch(port=51012, ip="remote.example", insecure_mode=True, connect_timeout=0.05)["ok"]
    assert started.is_set()
    assert not controller.launch(port=51012, ip="remote.example", insecure_mode=True, connect_timeout=0.05)["ok"]
    assert calls == [0, 1]
    assert not controller.launch(port=51012, ip="remote.example", insecure_mode=True, connect_timeout=0.05)["ok"]
    assert calls == [0, 1]
    release.set()
    for _ in range(200):
        if not controller._pending and not controller._inflight_attach:
            break
        threading.Event().wait(0.01)
    assert not controller._inflight_attach
    assert registry.get("fluent") is None
    for session in sessions:
        session.exit.assert_not_called()



def test_mcp_password_changes_require_new_authenticated_connection(monkeypatch, caplog):
    from fastmcp import Client

    import ansys_unified_mcp.products.fluent.tools  # noqa: F401
    import ansys_unified_mcp.tools.session_manager_tools  # noqa: F401
    from ansys_unified_mcp.shared import mcp

    registry.clear_all()
    passwords = [None, "", "first-test-secret", "second-test\nsecret"]
    calls = []

    def connect(**kwargs):
        calls.append(kwargs["password"])
        if kwargs["password"] == passwords[-1]:
            raise RuntimeError("authentication failed: " + repr(kwargs["password"]) + kwargs["password"])
        return MagicMock()

    monkeypatch.setattr(pyfluent, "connect_to_fluent", connect)

    async def scenario():
        async with Client(mcp) as client:
            responses = []
            for password in [*passwords[:3], passwords[2], passwords[3]]:
                result = await client.call_tool(
                    "ans_session_connect",
                    {"product": "fluent", "options": {"port": 51011, "host": "remote.example", "insecure_mode": True, "password": password}},
                )
                responses.append(result.structured_content)
            assert all(response["ok"] for response in responses[:4])
            assert not responses[4]["ok"]
            assert responses[4]["error"] == "Fluent connection failed."
            assert repr(passwords[3]) not in str(responses)
            assert len({response["key"] for response in responses[:3]}) == 3
            assert responses[2]["key"] == responses[3]["key"]
            assert all(secret not in str(responses) for secret in passwords[2:])

    try:
        asyncio.run(scenario())
        assert calls == passwords
        assert all(secret not in caplog.text for secret in passwords[2:])
        assert repr(passwords[3]) not in caplog.text
    finally:
        registry.clear_all()



def test_attach_worker_limit_is_shared_across_workspace_and_credentials(monkeypatch, tmp_path):
    registry.clear_all()
    release = threading.Event()
    calls = []
    sessions = []

    def connect(**kwargs):
        calls.append(kwargs)
        session = MagicMock()
        sessions.append(session)
        release.wait(3)
        return session

    monkeypatch.setattr(pyfluent, "connect_to_fluent", connect)
    for name in ("ca.crt", "client.crt", "client.key"):
        (tmp_path / name).write_text("test certificate material")
    controller = FluentController()
    common = {"port": 51013, "ip": "remote.example", "connect_timeout": 0.05}
    try:
        first = controller.launch(**common, insecure_mode=True, workspace="first", password="one")
        second = controller.launch(**common, certificates_folder=str(tmp_path), workspace="second", password="two")
        third = controller.launch(**common, insecure_mode=True, workspace="third", password="three")
        assert not first["ok"] and not second["ok"] and not third["ok"]
        assert "workers are still running" in third["error"]
        assert len(calls) == 2
    finally:
        release.set()
        for _ in range(200):
            if not controller._inflight_attach:
                break
            threading.Event().wait(0.01)
    assert not controller._inflight_attach
    assert all(not registry.keys("fluent", workspace=name) for name in ("first", "second", "third"))
    registry.clear_all()
    for session in sessions:
        session.exit.assert_not_called()



def test_thread_start_failure_rolls_back_reservation(monkeypatch):
    registry.clear_all()
    controller = FluentController()
    connect = MagicMock(return_value=MagicMock())
    monkeypatch.setattr(pyfluent, "connect_to_fluent", connect)
    with monkeypatch.context() as patch:
        patch.setattr(threading.Thread, "start", MagicMock(side_effect=RuntimeError("sensitive failure")))
        failed = controller.launch(port=51014, ip="remote.example", insecure_mode=True)
    assert not failed["ok"]
    assert "sensitive failure" not in str(failed)
    assert not controller._pending and not controller._inflight_attach
    try:
        assert controller.launch(port=51014, ip="remote.example", insecure_mode=True)["ok"]
        assert connect.call_count == 1
    finally:
        registry.clear_all()



def test_mcp_rejects_invalid_timeout_before_reservation_or_worker(monkeypatch):
    from fastmcp import Client

    import ansys_unified_mcp.tools.session_manager_tools  # noqa: F401
    from ansys_unified_mcp.products.fluent.facade import controller
    from ansys_unified_mcp.shared import mcp

    registry.clear_all()
    connect = MagicMock(return_value=MagicMock())
    monkeypatch.setattr(pyfluent, "connect_to_fluent", connect)
    started_workers = []
    original_start = threading.Thread.start

    def track_start(thread):
        if thread.name == "fluent-connect":
            started_workers.append(thread)
        return original_start(thread)

    monkeypatch.setattr(threading.Thread, "start", track_start)

    async def scenario():
        async with Client(mcp) as client:
            for timeout in (threading.TIMEOUT_MAX * 2, float("inf"), float("nan"), "invalid"):
                response = await client.call_tool(
                    "ans_session_connect",
                    {"product": "fluent", "options": {"port": 51015, "host": "remote.example", "insecure_mode": True, "connect_timeout": timeout}},
                )
                assert response.structured_content["ok"] is False
                assert "connect_timeout" in response.structured_content["error"]
                assert not controller._pending and not controller._inflight_attach
                assert not registry.keys("fluent")
                connect.assert_not_called()
                assert not started_workers

    try:
        asyncio.run(scenario())
    finally:
        registry.clear_all()


def test_fluent_probe_auto_drops_stale_session_and_offloads_sync_rpc(monkeypatch):
    """Fluent probe_fn detects dead sessions (scheme_eval / health_check), auto-drops them, and offloads sync calls."""
    from types import SimpleNamespace
    from ansys_unified_mcp.products.fluent.call_dispatch import call_tool

    registry.clear_all()
    event_thread = threading.get_ident()
    rpc_threads: list[int] = []

    # 1. Dead scheme_eval session in call_tool -> probed on probe_pool and auto-dropped
    dead_session = SimpleNamespace(
        setup=True,
        scheme_eval=SimpleNamespace(string_eval=lambda expr: (_ for _ in ()).throw(ConnectionError("dead"))),
        get_fluent_version=lambda: "25.1",
    )
    registry.put("fluent", "dead-scheme", dead_session)
    res_dead = asyncio.run(call_tool("fluent_status", {}))[0].text
    assert "未連線" in res_dead
    assert registry.get("fluent", "dead-scheme") is None

    # 2. health_check() fallback when scheme_eval is absent
    unhealthy_hc = SimpleNamespace(setup=True, health_check=lambda: False)
    registry.put("fluent", "dead-hc", unhealthy_hc)
    res_hc = asyncio.run(call_tool("fluent_status", {}))[0].text
    assert "未連線" in res_hc
    assert registry.get("fluent", "dead-hc") is None

    # 3. Live session executes sync gRPC call off the event loop thread
    def live_version():
        rpc_threads.append(threading.get_ident())
        return "25.1.0"

    live_session = SimpleNamespace(
        setup=True,
        scheme_eval=SimpleNamespace(string_eval=lambda expr: "25.1.0"),
        get_fluent_version=live_version,
    )
    registry.put("fluent", "live-offload", live_session)
    res_live = asyncio.run(call_tool("fluent_status", {}))[0].text
    assert "25.1.0" in res_live
    assert len(rpc_threads) == 1
    assert rpc_threads[0] != event_thread

    # 4. launch() probes existing session and reconnects when stale
    stale = SimpleNamespace(scheme_eval=SimpleNamespace(string_eval=lambda expr: (_ for _ in ()).throw(RuntimeError("stale"))))
    fresh = MagicMock()
    controller = FluentController()
    # Inject stale session directly under computed key via launch first, then break it
    monkeypatch.setattr(pyfluent, "connect_to_fluent", lambda **kwargs: stale)
    first = controller.launch(port=51099)
    assert first["ok"] is True
    monkeypatch.setattr(pyfluent, "connect_to_fluent", lambda **kwargs: fresh)
    second = controller.launch(port=51099)
    assert second["ok"] is True
    assert registry.get("fluent", first["key"]) is fresh
    registry.clear_all()


def test_fluent_residuals_empty_array_and_iterate_convergence(monkeypatch):
    """fluent_get_residuals handles empty lists without IndexError; fluent_iterate reports residuals & converged."""
    import json
    from types import SimpleNamespace
    from ansys_unified_mcp.products.fluent.call_dispatch import call_tool

    registry.clear_all()
    state = {"residuals": {"continuity": [], "x-velocity": [1e-2, 2e-4]}, "iterated": []}

    class FakeSession:
        setup = True
        scheme_eval = SimpleNamespace(string_eval=lambda expr: "ok")
        solution = SimpleNamespace(
            monitors=SimpleNamespace(get_residuals=lambda: state["residuals"]),
            run_calculation=SimpleNamespace(iterate=lambda iter_count: state["iterated"].append(iter_count)),
        )

    registry.put("fluent", "res-test", FakeSession())
    try:
        # 1. Partial empty residual list must not raise IndexError
        r1 = json.loads(asyncio.run(call_tool("fluent_get_residuals", {}))[0].text)
        assert r1["ok"] is True
        assert r1["verified"] is True
        assert r1["residuals"] == {"x-velocity": 2e-4}
        assert r1["empty_equations"] == ["continuity"]

        # 2. All empty residual lists -> ok=True, verified=False, has_residuals=False
        state["residuals"] = {"continuity": []}
        r2 = json.loads(asyncio.run(call_tool("fluent_get_residuals", {}))[0].text)
        assert r2["ok"] is True
        assert r2["verified"] is False
        assert r2["has_residuals"] is False

        # 3. fluent_iterate returns latest residuals and convergence flag
        state["residuals"] = {"continuity": [1e-1, 4e-4], "energy": [1e-2, 5e-7]}
        it_ok = json.loads(asyncio.run(call_tool("fluent_iterate", {"iterations": 25}))[0].text)
        assert it_ok["ok"] is True
        assert it_ok["verified"] is True
        assert it_ok["converged"] is True
        assert it_ok["residuals"] == {"continuity": 4e-4, "energy": 5e-7}

        # 4. Non-finite residual during iterate fails cleanly
        state["residuals"] = {"continuity": [float("nan")]}
        it_nan = json.loads(asyncio.run(call_tool("fluent_iterate", {"iterations": 10}))[0].text)
        assert it_nan["ok"] is False
        assert it_nan["verified"] is False
        assert it_nan["converged"] is False
    finally:
        registry.clear_all()


def test_fluent_udf_missing_file_zone_and_phase_return_structured_failure(tmp_path):
    """fluent_load_udf and fluent_hook_udf return ok=False, verified=False on missing files, zones, or phases."""
    import json
    from types import SimpleNamespace
    from ansys_unified_mcp.products.fluent.call_dispatch import call_tool

    registry.clear_all()

    class FakeBC:
        def get_state(self):
            return {"phase": {"air": {"momentum": {}}}}

    fake_session = SimpleNamespace(
        setup=SimpleNamespace(boundary_conditions={"inlet": FakeBC()}),
        scheme_eval=SimpleNamespace(string_eval=lambda expr: "ok"),
    )
    registry.put("fluent", "udf-err", fake_session)
    try:
        missing_src = tmp_path / "does_not_exist.c"
        r_load = json.loads(asyncio.run(call_tool("fluent_load_udf", {"source_file": str(missing_src)}))[0].text)
        assert r_load["ok"] is False
        assert r_load["verified"] is False
        assert "error" in r_load

        r_zone = json.loads(
            asyncio.run(call_tool("fluent_hook_udf", {"zone_name": "no_zone", "profile_name": "p1"}))[0].text
        )
        assert r_zone["ok"] is False
        assert r_zone["verified"] is False

        r_phase = json.loads(
            asyncio.run(call_tool("fluent_hook_udf", {"zone_name": "inlet", "phase_name": "water", "profile_name": "p1"}))[0].text
        )
        assert r_phase["ok"] is False
        assert r_phase["verified"] is False
    finally:
        registry.clear_all()
