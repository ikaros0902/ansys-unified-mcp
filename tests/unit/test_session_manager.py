"""Unit tests for ansys_unified_mcp.connection.session_manager.AnsSessionManager.

純測試委派邏輯是否正確路由至對應產品的 controller，不測試各 controller 內部連線細節
（那些已由 tests/test_mechanical_controller.py、tests/test_optislang_controller.py 等覆蓋）。
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from ansys_unified_mcp.connection.session_manager import AnsSessionManager


@pytest.fixture
def manager():
    return AnsSessionManager()


def test_connect_dispatches_to_mechanical_controller(manager):
    """connect(product='mechanical', ...) 應委派至 MechanicalController.connect，並透傳參數。"""
    mock_controller = MagicMock()
    mock_controller.connect.return_value = {"ok": True, "port": 10000, "pid": 123}
    with patch("ansys_unified_mcp.products.mechanical.facade.controller", mock_controller):
        result = manager.connect("mechanical", port=10000, pid=456)

    mock_controller.connect.assert_called_once_with(port=10000, pid=456)
    assert result == {"ok": True, "port": 10000, "pid": 123}


def test_connect_dispatches_to_optislang_controller(manager):
    """connect(product='optislang', ...) 應委派至 OptislangController.connect。"""
    mock_controller = MagicMock()
    mock_controller.connect.return_value = {"ok": True, "version": "2026 R1"}
    with patch("ansys_unified_mcp.products.optislang.facade.controller", mock_controller):
        result = manager.connect("optislang", project_path="my_project.opf")

    mock_controller.connect.assert_called_once_with(project_path="my_project.opf")
    assert result == {"ok": True, "version": "2026 R1"}


def test_connect_geometry_and_fluent_dispatch_to_launch(manager):
    """geometry/fluent 無獨立 connect，connect() 應委派至對應 controller 的 launch()。"""
    mock_geo = MagicMock()
    mock_geo.launch.return_value = {"ok": True, "port": 50051, "pid": 789}
    with patch("ansys_unified_mcp.products.geometry.facade.controller", mock_geo):
        result = manager.connect("geometry", port=50051)
    mock_geo.launch.assert_called_once_with(port=50051)
    assert result == {"ok": True, "port": 50051, "pid": 789}

    mock_fluent = MagicMock()
    mock_fluent.launch.return_value = {"ok": True, "port": 50052}
    with patch("ansys_unified_mcp.products.fluent.facade.controller", mock_fluent):
        result = manager.connect("fluent", port=50052)
    mock_fluent.launch.assert_called_once_with(port=50052)
    assert result == {"ok": True, "port": 50052}


def test_launch_dispatches_to_mechanical_controller(manager):
    """launch(product='mechanical', ...) 應委派至 MechanicalController.launch。"""
    mock_controller = MagicMock()
    mock_controller.launch.return_value = {"ok": True, "key": "launched"}
    with patch("ansys_unified_mcp.products.mechanical.facade.controller", mock_controller):
        result = manager.launch("mechanical", batch=True)

    mock_controller.launch.assert_called_once_with(batch=True)
    assert result == {"ok": True, "key": "launched"}


def test_launch_optislang_dispatches_to_connect(manager):
    """optiSLang 無獨立 launch，launch() 應委派至其 connect()（進程啟動與連線同一步）。"""
    mock_controller = MagicMock()
    mock_controller.connect.return_value = {"ok": True, "version": "2026 R1"}
    with patch("ansys_unified_mcp.products.optislang.facade.controller", mock_controller):
        result = manager.launch("optislang", project_path="")

    mock_controller.connect.assert_called_once_with(project_path="")
    assert result == {"ok": True, "version": "2026 R1"}


def test_status_dispatches_per_product(manager):
    """status() 應依 product 委派至對應 controller 的 status()。"""
    mock_controller = MagicMock()
    mock_controller.status.return_value = {"connected": True}
    with patch("ansys_unified_mcp.products.optislang.facade.controller", mock_controller):
        result = manager.status("optislang")
    mock_controller.status.assert_called_once_with()
    assert result == {"connected": True}


def test_disconnect_dispatches_to_correct_method_name_per_product(manager):
    """disconnect() 需對應各產品不同的中斷連線方法名稱（disconnect/close/exit）。"""
    mock_geo = MagicMock()
    mock_geo.disconnect.return_value = {"ok": True, "message": "Geometry session closed."}
    with patch("ansys_unified_mcp.products.geometry.facade.controller", mock_geo):
        result = manager.disconnect("geometry")
    mock_geo.disconnect.assert_called_once_with()
    assert result == {"ok": True, "message": "Geometry session closed."}

    mock_fluent = MagicMock()
    mock_fluent.exit.return_value = {"ok": True, "message": "Fluent session terminated."}
    with patch("ansys_unified_mcp.products.fluent.facade.controller", mock_fluent):
        result = manager.disconnect("fluent")
    mock_fluent.exit.assert_called_once_with()
    assert result == {"ok": True, "message": "Fluent session terminated."}


def test_unsupported_product_returns_error_envelope(manager):
    """未知產品名稱應回傳標準失敗信封，而非拋出例外或 KeyError。"""
    for method in (manager.connect, manager.launch, manager.status, manager.disconnect):
        result = method("unknown_product")
        assert result["ok"] is False
        assert "不支援" in result["error"]


def test_session_registry_extract_port_handles_workbench_hashed_key():
    """SessionRegistry._extract_port 應支援 'port:sha256_hex' 與 'host:port' 格式。"""
    from ansys_unified_mcp.core.sessions import SessionRegistry

    assert SessionRegistry._extract_port("9885:abcdef", None) == 9885
    assert SessionRegistry._extract_port("127.0.0.1:9885", None) == 9885
    assert SessionRegistry._extract_port("9885", None) == 9885
    assert SessionRegistry._extract_port("0:abcdef", None) is None
    assert SessionRegistry._extract_port("70000:abcdef", None) is None


def test_dual_pool_probe_isolation():
    """Saturating solve_pool (8 workers) must not block or exhaust probe_pool (4 workers)."""
    import threading
    from concurrent.futures import ThreadPoolExecutor
    from ansys_unified_mcp.core.timeout import (
        BlockingCallTimeout,
        pool_status,
        run_with_timeout,
    )

    entered = threading.Barrier(9)  # 8 workers + test thread
    release = threading.Event()
    on_timeout_calls: list[str] = []

    def blocking_solve():
        entered.wait(timeout=5)
        release.wait(timeout=5)
        return "solve_done"

    with ThreadPoolExecutor(max_workers=8) as callers:
        solve_futures = [
            callers.submit(run_with_timeout, blocking_solve, timeout=5.0, pool="solve")
            for _ in range(8)
        ]
        try:
            entered.wait(timeout=5)
            snap = pool_status()
            assert snap["solve"]["pending"] == 8
            assert snap["solve"]["available"] == 0
            assert snap["probe"]["available"] == 4

            # A 9th solve call must immediately fail with BlockingCallTimeout (solve pool exhausted)
            with pytest.raises(BlockingCallTimeout, match="solve"):
                run_with_timeout(lambda: "overflow", timeout=1.0, pool="solve")

            # Probe pool remains completely isolated and unblocked
            assert run_with_timeout(lambda: "probe_ok", timeout=1.0, pool="probe") == "probe_ok"

            # Verify on_timeout callback runs on TimeoutError and can unblock channel
            unblocked = threading.Event()

            def hung_probe():
                unblocked.wait(timeout=5)
                return "late"

            with pytest.raises(BlockingCallTimeout):
                run_with_timeout(
                    hung_probe,
                    timeout=0.05,
                    pool="probe",
                    on_timeout=lambda: (on_timeout_calls.append("aborted"), unblocked.set()),
                )
            assert on_timeout_calls == ["aborted"]
            assert unblocked.is_set()
        finally:
            release.set()
            for fut in solve_futures:
                assert fut.result(timeout=5) == "solve_done"

    after = pool_status()
    assert after["solve"]["pending"] == 0
    assert after["probe"]["pending"] == 0


def test_ans_capture_screenshot_offloads_sync_handlers_off_event_loop(tmp_path):
    """ans_capture_screenshot must offload sync mechanical/dpf/dyna screenshot handlers."""
    import asyncio
    import threading
    from unittest.mock import patch
    from ansys_unified_mcp.tools.session_manager_tools import ans_capture_screenshot

    event_thread = threading.get_ident()
    seen_threads: list[int] = []

    def fake_dyna(**kwargs):
        seen_threads.append(threading.get_ident())
        return {"ok": True, "product": "dyna", "file_path": str(tmp_path / "dyna.png")}

    with patch("ansys_unified_mcp.products.dyna.tools.dyna_screenshot", side_effect=fake_dyna):
        res = asyncio.run(
            ans_capture_screenshot(
                product="dyna",
                file_path=str(tmp_path / "dyna.png"),
                options={"d3plot_path": str(tmp_path / "d3plot"), "dry_run": True},
            )
        )
    assert res["ok"] is True
    assert len(seen_threads) == 1
    assert seen_threads[0] != event_thread
