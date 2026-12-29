"""Geometry 連線入口的共用狀態契約。"""

import asyncio
import threading
from types import SimpleNamespace

import pytest
from fastmcp import Client

from ansys_unified_mcp.core.sessions import registry
from ansys_unified_mcp.products.geometry import call_dispatch, tools
from ansys_unified_mcp.products.geometry.facade import controller
from ansys_unified_mcp.tools.session_manager_tools import ans_session_connect
from ansys_unified_mcp.tools.session_manager_tools import ans_session_disconnect
from ansys_unified_mcp.shared import mcp


def test_mcp_script_runtime_error_is_failure():
    def run_script_file(**kwargs):
        raise RuntimeError("broken")

    registry.put("geometry", "script-error", SimpleNamespace(run_script_file=run_script_file))

    async def run():
        async with Client(mcp) as client:
            result = await client.call_tool("geometry_run_script", {"script_content": "pass"})
            assert result.structured_content["ok"] is False
            assert "broken" in str(result.structured_content)

    try:
        asyncio.run(run())
    finally:
        registry.drop("geometry", "script-error")


def test_mcp_suppress_runtime_error_is_failure():
    def run_script_file(*args, **kwargs):
        raise RuntimeError("suppress broken")

    registry.put("geometry", "suppress-error", SimpleNamespace(run_script_file=run_script_file))

    async def run():
        async with Client(mcp) as client:
            result = await client.call_tool("geometry_suppress_and_hide", {"patterns": ["Bolt"]})
            assert result.structured_content["ok"] is False
            assert "suppress broken" in str(result.structured_content)

    try:
        asyncio.run(run())
    finally:
        registry.drop("geometry", "suppress-error")


def test_mcp_suppress_partial_failure_is_failure():
    values = {"ok": "yes", "matched": "2", "suppressed": "1", "hidden": "2", "failed": "suppress:Bolt"}
    registry.put("geometry", "partial-suppress", SimpleNamespace(run_script_file=lambda *a, **k: (values, None)))
    async def run():
        async with Client(mcp) as client:
            result = await client.call_tool("geometry_suppress_and_hide", {"patterns": ["Bolt"]})
            assert result.structured_content["ok"] is False
            assert "suppress:Bolt" in str(result.structured_content)
    try:
        asyncio.run(run())
    finally:
        registry.drop("geometry", "partial-suppress")


def test_spaceclaim_suppress_script_reports_partial_failure():
    from pathlib import Path
    from ansys_unified_mcp.products.geometry import call_dispatch

    script = Path(call_dispatch.__file__).parent / "spaceclaim_scripts" / "suppress_hide.ironpy"
    source = script.read_text(encoding="utf-8")
    definitions, main = source.split("try:\n    args = argsDict", 1)
    scope = {}
    exec(definitions, scope)
    body = SimpleNamespace(GetName=lambda: "Bolt", Visible=True)
    root = SimpleNamespace(GetName=lambda: "root", GetBodies=lambda: [body], Components=[])
    scope.update(argsDict={"do_hide": "1", "do_suppress": "1"}, GetRootPart=lambda: root)
    decoded = iter([["Bolt"], []])
    scope["_lines"] = lambda value: next(decoded)
    exec("try:\n    args = argsDict" + main, scope)
    assert scope["result"]["ok"] == "no"
    assert "suppress:Bolt" in scope["result"]["failed"]


def test_spaceclaim_suppress_script_no_match_fails():
    from pathlib import Path
    script = Path(call_dispatch.__file__).parent / "spaceclaim_scripts" / "suppress_hide.ironpy"
    definitions, main = script.read_text(encoding="utf-8").split("try:\n    args = argsDict", 1)
    scope = {}
    exec(definitions, scope)
    root = SimpleNamespace(GetName=lambda: "root", GetBodies=lambda: [], Components=[])
    scope.update(argsDict={}, GetRootPart=lambda: root)
    decoded = iter([["Bolt"], []])
    scope["_lines"] = lambda value: next(decoded)
    exec("try:\n    args = argsDict" + main, scope)
    assert scope["result"]["ok"] == "no"


def test_mcp_suppress_no_matches_is_failure():
    values = {"ok": "yes", "matched": "0", "suppressed": "0", "hidden": "0"}
    registry.put("geometry", "no-match", SimpleNamespace(run_script_file=lambda *a, **k: (values, None)))
    async def run():
        async with Client(mcp) as client:
            result = await client.call_tool("geometry_suppress_and_hide", {"patterns": ["Bolt*"]})
            assert result.structured_content["ok"] is False
    try:
        asyncio.run(run())
    finally:
        registry.drop("geometry", "no-match")


def test_heatsink_suppression_escapes_literal_names(monkeypatch):
    import fnmatch
    from ansys_unified_mcp.products.geometry import _geom_shared
    seen = []
    monkeypatch.setattr(call_dispatch, "_geom_suppress_hide", lambda patterns, **kwargs: seen.extend(patterns) or "✓")
    _geom_shared._suppress_hide_sources(["Bolt[1]*?"])
    assert fnmatch.fnmatchcase("Bolt[1]*?", seen[0])
    assert not fnmatch.fnmatchcase("Bolt1abc", seen[0])


def test_facade_reuse_busy_record():
    from ansys_unified_mcp.products.geometry.session_state import (
        default_local_transport_mode,
        resolve_endpoint_key,
    )
    key = resolve_endpoint_key("localhost", 51239, default_local_transport_mode())
    registry.put("geometry", key, object())
    record = registry.record("geometry", key)
    record.lock.acquire()
    try:
        assert controller.launch(port=51239)["ok"] is False
        assert registry.record("geometry", key) is record
    finally:
        record.lock.release()
        registry.drop("geometry", key)


def test_native_launch_reuse_busy_record():
    import json
    from ansys_unified_mcp.products.geometry import call_dispatch
    from ansys_unified_mcp.products.geometry.session_state import (
        default_local_transport_mode,
        resolve_endpoint_key,
    )

    key = resolve_endpoint_key("localhost", 50051, default_local_transport_mode())
    registry.put("geometry", key, object())
    record = registry.record("geometry", key)
    record.lock.acquire()
    try:
        for args in ({"port": 50051}, {}):
            response = asyncio.run(call_dispatch.call_tool("geometry_launch", args))
            assert json.loads(response[0].text)["ok"] is False
            assert registry.record("geometry", key) is record
    finally:
        record.lock.release()
        registry.drop("geometry", key)


def test_facade_pid_lookup_is_local_and_best_effort(monkeypatch, tmp_path):
    import ansys.geometry.core

    certs_dir = tmp_path / "certs"
    certs_dir.mkdir()
    monkeypatch.setenv("ANSYS_GRPC_CERTIFICATES", str(certs_dir))
    monkeypatch.setattr(ansys.geometry.core, "Modeler", lambda **kwargs: object())
    def broken_pid(port):
        raise RuntimeError("pid unavailable")
    monkeypatch.setattr(controller, "_find_pid", broken_pid)
    try:
        local = controller.launch(port=51240)
        remote = controller.launch(host="remote.example", port=51241)
        assert local["ok"] and local["pid"] is None
        assert remote["ok"] and remote["pid"] is None
    finally:
        registry.drop("geometry", "51240")
        registry.drop("geometry", "remote.example:51241:mtls")


def test_facade_registers_endpoint_before_record_can_be_replaced(monkeypatch):
    import ansys.geometry.core
    monkeypatch.setattr(ansys.geometry.core, "Modeler", lambda **kwargs: object())
    monkeypatch.setattr(controller, "_find_pid", lambda port: None)
    original_put = registry.put
    replacement = object()
    def replace_after_put(product, key, session, *args, **kwargs):
        original_put(product, key, session, *args, **kwargs)
        assert registry.record(product, key).cache.get("endpoint") == "51242"
        registry.drop(product, key)
        original_put(product, key, replacement)
    monkeypatch.setattr(registry, "put", replace_after_put)
    try:
        controller.launch(port=51242)
        assert registry.record("geometry", "51242").instance is replacement
        assert "endpoint" not in registry.record("geometry", "51242").cache
    finally:
        registry.drop("geometry", "51242")


@pytest.mark.parametrize("scan", [False, True])
def test_native_launch_registers_endpoint_atomically(monkeypatch, scan):
    import ansys.geometry.core
    monkeypatch.setattr(ansys.geometry.core, "Modeler", lambda **kwargs: object())
    class Connection:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
    monkeypatch.setattr(call_dispatch.socket, "create_connection", lambda *args, **kwargs: Connection())
    original_put = registry.put
    replacement = object()
    def replace_after_put(product, key, session, *args, **kwargs):
        original_put(product, key, session, *args, **kwargs)
        assert registry.record(product, key).cache.get("endpoint") == "50051"
        registry.drop(product, key)
        original_put(product, key, replacement)
    monkeypatch.setattr(registry, "put", replace_after_put)
    try:
        args = {} if scan else {"port": 50051}
        asyncio.run(call_dispatch.call_tool("geometry_launch", args))
        assert registry.record("geometry", "50051").instance is replacement
        assert "endpoint" not in registry.record("geometry", "50051").cache
    finally:
        registry.drop("geometry", "50051")


def test_heatsink_same_name_in_other_component_is_preserved(monkeypatch):
    from ansys_unified_mcp.products.geometry import simplify_heatsink as hs

    first = SimpleNamespace(id="b1", name="Bolt", is_surface=False,
                            parent_component=SimpleNamespace(id="c1", name="one"))
    other = SimpleNamespace(id="b2", name="Bolt", is_surface=False,
                            parent_component=SimpleNamespace(id="c2", name="two"))
    state = {id(first): False, id(other): False}
    processed = []
    design = SimpleNamespace(id="design", design_id="backend", get_all_bodies=lambda: [first, other])
    monkeypatch.setattr(call_dispatch, "_geom_get_design", lambda: design)
    monkeypatch.setattr(hs, "_find_bodies_by_name", lambda name: [first, other])
    def simplify(design, bodies, *args, **kwargs):
        processed.extend(bodies)
        return {}
    monkeypatch.setattr(hs, "_simplify_heatsink_group", simplify)
    monkeypatch.setattr(hs, "_format_heatsink_result", lambda *args: "done")
    def suppress(names, **kwargs):
        for body in (first, other):
            if body.name in names:
                state[id(body)] = True
        return "✓"
    monkeypatch.setattr(call_dispatch, "_geom_suppress_hide", suppress)
    result = hs._geom_simplify_heatsink("Bolt", all_instances=False)
    assert processed == [first]
    assert not state[id(other)]
    assert "抑制/隱藏未生效" in result


def test_safe_delete_does_not_confirm_missing_sdk_body():
    from ansys_unified_mcp.products.geometry._geom_shared import _safe_delete

    class Component:
        def search_body(self, body_id):
            return None
        def delete_body(self, body):
            return None

    body = SimpleNamespace(id="missing", is_alive=True, parent_component=Component())
    assert _safe_delete(body) is False


def test_heatsink_partial_suppress_does_not_claim_success(monkeypatch):
    import json
    from ansys_unified_mcp.products.geometry import simplify_heatsink as hs
    body = SimpleNamespace(id="body", name="Bolt", parent_component=SimpleNamespace(id="part", name="part"))
    design = SimpleNamespace(id="design", design_id="backend", get_all_bodies=lambda: [body])
    monkeypatch.setattr(call_dispatch, "_geom_get_design", lambda: design)
    monkeypatch.setattr(hs, "_resolve_heatsink_groups", lambda *args: [[body]])
    monkeypatch.setattr(hs, "_simplify_heatsink_group", lambda *a, **k: {})
    monkeypatch.setattr(hs, "_format_heatsink_result", lambda *args: "done")
    monkeypatch.setattr(hs, "_suppress_hide_sources", lambda names: (False, "suppress:Bolt"))
    result = hs._geom_simplify_heatsink("Bolt")
    data = json.loads(result)
    assert data["ok"] is False
    assert data["source_disposition"] == "not_suppressed"
    assert "抑制/隱藏未生效" in data["output"]
    assert "suppress:Bolt" in result
    assert "已抑制+隱藏" not in result


def test_mcp_heatsink_default_keep_source_suppresses_via_script(monkeypatch):
    from ansys_unified_mcp.products.geometry import simplify_heatsink as hs
    body = SimpleNamespace(id="body", name="Bolt", parent_component=SimpleNamespace(id="part", name="part"))
    design = SimpleNamespace(id="design", design_id="backend", get_all_bodies=lambda: [body])
    monkeypatch.setattr(call_dispatch, "_geom_get_design", lambda: design)
    monkeypatch.setattr(hs, "_resolve_heatsink_groups", lambda *args: [[body]])
    monkeypatch.setattr(hs, "_simplify_heatsink_group", lambda *a, **k: {})
    monkeypatch.setattr(hs, "_format_heatsink_result", lambda *args: "done")
    fake_modeler = SimpleNamespace(
        run_script_file=lambda *a, **k: ({"ok": "yes", "total_bodies": "2", "matched": "1", "suppressed": "1", "hidden": "1"}, None)
    )
    registry.put("geometry", "heatsink-suppress-ok", fake_modeler)
    async def run():
        async with Client(mcp) as client:
            result = await client.call_tool("geometry_simplify_heatsink", {"source": "Bolt"})
            data = result.structured_content
            assert data["ok"] is True
            assert data["source_disposition"] == "suppressed"
            assert "已抑制+隱藏" in data["output"]
    try:
        asyncio.run(run())
    finally:
        registry.drop("geometry", "heatsink-suppress-ok")


@pytest.mark.parametrize("failure", [False, True])
def test_mcp_heatsink_reports_incomplete_work(monkeypatch, failure):
    from ansys_unified_mcp.products.geometry import simplify_heatsink as hs
    body = SimpleNamespace(id="body", name="Bolt", parent_component=SimpleNamespace(id="part", name="part"))
    design = SimpleNamespace(id="design", design_id="backend", get_all_bodies=lambda: [body])
    monkeypatch.setattr(call_dispatch, "_geom_get_design", lambda: design)
    monkeypatch.setattr(hs, "_resolve_heatsink_groups", lambda *args: [[body]])
    def group(*args, **kwargs):
        if failure:
            raise ValueError("failed geometry")
        return {}
    monkeypatch.setattr(hs, "_simplify_heatsink_group", group)
    monkeypatch.setattr(hs, "_format_heatsink_result", lambda *args: "done")
    registry.put("geometry", "incomplete-heatsink", object())
    async def run():
        async with Client(mcp) as client:
            result = await client.call_tool("geometry_simplify_heatsink", {"source": "Bolt"})
            data = result.structured_content
            assert data["ok"] is False
            assert data["completed"] == (0 if failure else 1)
            assert data["failed"] == (1 if failure else 0)
            assert data["source_disposition"] == ("unchanged" if failure else "not_suppressed")
            assert "elapsed_s" in data
    try:
        asyncio.run(run())
    finally:
        registry.drop("geometry", "incomplete-heatsink")


def test_ram_does_not_suppress_unselected_same_name(monkeypatch):
    import json
    from ansys_unified_mcp.products.geometry import simplify_ram as ram
    selected = SimpleNamespace(name="RAM")
    other = SimpleNamespace(name="RAM")
    socket = SimpleNamespace(name="SOCKET")
    monkeypatch.setattr(call_dispatch, "_geom_get_design", lambda: object())
    monkeypatch.setattr(ram, "_find_bodies_by_name", lambda name: [selected, other] if name == "RAM" else [socket])
    monkeypatch.setattr(ram, "_bbox_m", lambda body: ((0, 0, 0), (1, 1, 1)))
    monkeypatch.setattr(ram, "_build_ram_block", lambda *args, **kwargs: {"block_min_mm": [0, 0, 0], "block_max_mm": [1, 1, 1], "block_size_mm": [1, 1, 1], "named_selection": "ns", "named_selection_created": True})
    calls = []
    monkeypatch.setattr(ram, "_suppress_hide_sources", lambda names: (calls.append(names) or True, "done"))
    result = ram._geom_simplify_ram("RAM", "SOCKET", move_to_component=False)
    assert not calls
    assert json.loads(result)["ok"] is False


def test_ram_batch_does_not_suppress_failed_pair_same_name(monkeypatch):
    import json
    from ansys_unified_mcp.products.geometry import simplify_ram as ram

    one = SimpleNamespace(name="RAM")
    two = SimpleNamespace(name="RAM")
    first_socket = SimpleNamespace(name="SOCKET")
    second_socket = SimpleNamespace(name="SOCKET")
    monkeypatch.setattr(call_dispatch, "_geom_get_design", lambda: object())
    monkeypatch.setattr(ram, "_find_bodies_by_name", lambda name: [one, two] if name == "RAM" else [first_socket, second_socket])
    monkeypatch.setattr(ram, "_pair_by_x", lambda *args, **kwargs: [(0, one, first_socket), (1, two, second_socket)])
    monkeypatch.setattr(ram, "_bbox_m", lambda body: ((0, 0, 0), (1, 1, 1)))
    def build(design, body, *args, **kwargs):
        if body is two:
            raise ValueError("failed pair")
        return {"result_body": "result", "block_size_mm": [1, 1, 1], "named_selection": "ns", "named_selection_created": True}
    monkeypatch.setattr(ram, "_build_ram_block", build)
    calls = []
    monkeypatch.setattr(ram, "_suppress_hide_sources", lambda names: (calls.append(names) or True, "done"))
    result = json.loads(ram._geom_simplify_ram_batch("RAM", "SOCKET", move_to_component=False))
    assert not calls
    assert result["ok"] is False
    assert result["completed"] == result["failed"] == 1
    assert result["source_disposition"] == "not_suppressed"


def test_mcp_heatsink_uncertain_source_deletion_is_failure(monkeypatch):
    from ansys_unified_mcp.products.geometry import simplify_heatsink as hs
    body = SimpleNamespace(id="body", name="Bolt", parent_component=SimpleNamespace(id="part", name="part"))
    design = SimpleNamespace(id="design", design_id="backend", get_all_bodies=lambda: [body])
    monkeypatch.setattr(call_dispatch, "_geom_get_design", lambda: design)
    monkeypatch.setattr(hs, "_resolve_heatsink_groups", lambda *args: [[body]])
    def group(*args, **kwargs):
        raise hs.SourceDeletionUncertain("刪除結果未知；已保留替代幾何")
    monkeypatch.setattr(hs, "_simplify_heatsink_group", group)
    registry.put("geometry", "uncertain-delete", object())
    async def run():
        async with Client(mcp) as client:
            result = await client.call_tool("geometry_simplify_heatsink", {"source": "Bolt", "keep_source": False})
            assert result.structured_content["ok"] is False
            assert "未知" in str(result.structured_content)
            assert "保留替代幾何" in str(result.structured_content)
    try:
        asyncio.run(run())
    finally:
        registry.drop("geometry", "uncertain-delete")


def test_safe_delete_confirms_sdk_state_transition():
    from ansys_unified_mcp.products.geometry._geom_shared import _safe_delete

    class Component:
        def search_body(self, body_id):
            return body if body.is_alive and body.id == body_id else None
        def delete_body(self, target):
            target.is_alive = False

    body = SimpleNamespace(id="source", is_alive=True, parent_component=Component())
    assert _safe_delete(body) is True
    assert body.is_alive is False


def test_heatsink_timeout_does_not_hide_completed_sources(monkeypatch):
    from ansys_unified_mcp.products.geometry import call_dispatch, simplify_heatsink as hs

    body = SimpleNamespace(id="body", name="Bolt", parent_component=SimpleNamespace(id="part", name="part"))
    design = SimpleNamespace(id="design", design_id="backend", get_all_bodies=lambda: [body])
    monkeypatch.setattr(call_dispatch, "_geom_get_design", lambda: design)
    monkeypatch.setattr(hs, "_resolve_heatsink_groups", lambda *args: [[body], [body]])
    calls = []
    def group(*args, **kwargs):
        if calls:
            raise TimeoutError("cancelled")
        calls.append(True)
        return {}
    monkeypatch.setattr(hs, "_simplify_heatsink_group", group)
    monkeypatch.setattr(hs, "_format_heatsink_result", lambda *args: "done")
    import json
    result = json.loads(hs._geom_simplify_heatsink("Bolt", keep_source=False))
    assert result["ok"] is False
    assert result["completed"] == 1
    assert result["completed_reports"] == ["done"]
    assert result["completed_source_deletions"] == 1
    assert result["current_group"] == 2
    assert "cancelled" in result["error"]
    assert "未回復" in result["error"]


def test_mcp_heatsink_reports_all_groups_after_cancel(monkeypatch):
    from ansys_unified_mcp.products.geometry import simplify_heatsink as hs

    groups = [[SimpleNamespace(id=f"body{i}", name="Bolt", parent_component=SimpleNamespace(id=f"part{i}", name=f"part{i}"))] for i in range(4)]
    design = SimpleNamespace(id="design", design_id="backend", get_all_bodies=lambda: [group[0] for group in groups])
    monkeypatch.setattr(call_dispatch, "_geom_get_design", lambda: design)
    monkeypatch.setattr(hs, "_resolve_heatsink_groups", lambda *args: groups)
    calls = []
    def group(*args, **kwargs):
        calls.append(True)
        if len(calls) == 1:
            raise ValueError("first group failed")
        if len(calls) == 3:
            raise TimeoutError("cancelled")
        return {}
    monkeypatch.setattr(hs, "_simplify_heatsink_group", group)
    monkeypatch.setattr(hs, "_format_heatsink_result", lambda *args: "done")
    registry.put("geometry", "groups-report", object())
    async def run():
        async with Client(mcp) as client:
            result = (await client.call_tool("geometry_simplify_heatsink", {"source": "Bolt", "keep_source": False, "all_instances": True})).structured_content
            assert result["ok"] is False
            assert result["completed"] == 1
            assert result["failed"] == 2
            assert result["unattempted"] == 1
            assert result["completed_source_deletions"] == 1
            assert [g["status"] for g in result["groups"]] == ["failed", "completed", "uncertain", "unattempted"]
            assert "first group failed" in result["groups"][0]["error"]
            assert "cancelled" in result["groups"][2]["error"]
    try:
        asyncio.run(run())
    finally:
        registry.drop("geometry", "groups-report")


@pytest.mark.parametrize("mode", ["cleanup", "cleanup_uncertain", "during", "failed", "after_last", "concurrent", "concurrent_success", "concurrent_exception", "volume_zero", "volume_error", "faces_failure", "subtract_timeout", "subtract_error", "consumed", "consumed_unknown", "face_rpc", "face_rpc_mcp", "empty_faces", "side_faces", "up_faces", "volume_nan", "volume_inf", "empty_faces_mcp", "normal_nan", "normal_posinf", "normal_neginf", "tool_alive", "tool_unknown", "refresh_sources", "refresh_missing", "backend_removed", "backend_delete_ignored", "sync_identity", "sync_volume", "sync_unknown", "sync_identity_mcp", "sync_volume_changed", "sync_volume_changed_mcp", "sync_volume_changed_after_delete", "sync_volume_ulp", "sync_root_unknown", "sync_root_missing", "keep_root_unknown", "keep_root_cleanup"])
def test_heatsink_group_cleans_candidate_at_cancelled_cleanup_stage(monkeypatch, mode):
    cancel_during_delete = mode == "during"
    multiple_sources = mode in ("during", "refresh_sources", "refresh_missing", "sync_volume_changed_after_delete")
    from ansys_unified_mcp.products.geometry import simplify_heatsink as hs

    class Quantity:
        def m_as(self, unit):
            return 1.0

    class Body:
        def __init__(self, body_id, component):
            self.id = body_id
            self.name = body_id
            self.parent_component = component
            self.volume = Quantity()
            self.is_alive = True
        def copy(self, component, name):
            candidate_id = "candidate" if self.id == "source" else "source2_copy" if self.id == "source2" else "shape"
            candidate = Body(candidate_id, component if hasattr(component, "search_body") else self.parent_component)
            bodies.append(candidate)
            return candidate
        def unite(self, others, keep_other=False):
            if mode not in ("tool_alive", "tool_unknown"):
                for other in others:
                    other.is_alive = False
            if mode in ("consumed", "consumed_unknown") and self.id == "candidate":
                others[0].is_alive = False
            if mode == "concurrent_exception" and self.id == "candidate":
                bodies.append(Body("user_added", component))
                raise RuntimeError("unite failed")
        def intersect(self, other, keep_other=False):
            if mode not in ("tool_alive", "tool_unknown"):
                other.is_alive = False
            if mode in ("volume_nan", "volume_inf"):
                self.volume = SimpleNamespace(m_as=lambda unit: float("nan") if mode == "volume_nan" else float("inf"))
            if mode == "volume_zero":
                self.volume = SimpleNamespace(m_as=lambda unit: 0)
            if mode == "volume_error":
                def fail_volume(unit):
                    raise ValueError("volume failure")
                self.volume = SimpleNamespace(m_as=fail_volume)
        def subtract(self, other, keep_other=False):
            if mode == "subtract_error":
                raise RuntimeError("subtract failure")
            raise TimeoutError("subtract timeout")

    component = SimpleNamespace(id="component", name="component")
    root_component = SimpleNamespace(id="design", name="root")
    component.search_body = lambda body_id: object() if mode in ("consumed_unknown", "tool_unknown") and body_id in ("temporary", "shape") else None
    source = Body("source", component)
    second = Body("source2", component)
    bodies = [source, second] if multiple_sources else [source]
    if mode == "sync_root_missing":
        bodies.append(Body("root_existing", root_component))
    deleted = []
    design = SimpleNamespace(id="design", design_id="backend-design", get_all_bodies=lambda: [body for body in bodies if body.is_alive or (mode == "consumed_unknown" and body.id == "temporary")])
    monkeypatch.setattr(hs, "_comp_bodies", lambda design, comp_id: [b for b in bodies if b.parent_component.id == comp_id])
    def safe_delete(body):
        deleted.append(body.id)
        if mode in ("refresh_sources", "refresh_missing"):
            assert body in bodies
            bodies.remove(body)
            if body.id == "source":
                old_second = next(item for item in bodies if item.id == "source2")
                bodies.remove(old_second)
                if mode == "refresh_sources":
                    bodies.append(Body("source2", component))
            return True
        success = not ((mode == "failed" and body.id == "source") or (mode == "cleanup_uncertain" and body.id == "candidate") or (mode == "consumed_unknown" and body.id == "temporary"))
        if success and body.id in ("source", "source2") and body in bodies and mode not in ("backend_removed", "backend_delete_ignored"):
            bodies.remove(body)
        return success
    monkeypatch.setattr(hs, "_safe_delete", safe_delete)
    monkeypatch.setattr(hs, "_bbox_m", lambda body: ((0, 0, 0), (1, 1, 1)))
    actual_planes = hs._horizontal_planes
    def planes(body, **kwargs):
        if mode in ("normal_nan", "normal_posinf", "normal_neginf") and kwargs.get("strict"):
            from ansys.geometry.core.designer.face import SurfaceType
            class Face:
                surface_type = SurfaceType.SURFACETYPE_PLANE
                def normal(self, *args):
                    value = {"normal_nan": float("nan"), "normal_posinf": float("inf"), "normal_neginf": -float("inf")}[mode]
                    return SimpleNamespace(x=0.0, y=value, z=0.0)
                def point(self, *args):
                    return SimpleNamespace(y=0.0)
            body.faces = [Face()]
            return actual_planes(body, **kwargs)
        if mode in ("face_rpc", "face_rpc_mcp") and getattr(body, "finished", False):
            from ansys.geometry.core.designer.face import SurfaceType
            class Face:
                surface_type = SurfaceType.SURFACETYPE_PLANE
                def normal(self, *args):
                    raise RuntimeError("face RPC failed")
            body.faces = [Face()]
            return actual_planes(body, **kwargs)
        if mode == "faces_failure" and body.id == "candidate" and getattr(body, "finished", False):
            raise ValueError("faces failure")
        if kwargs.get("strict"):
            if mode in ("empty_faces", "empty_faces_mcp", "side_faces"):
                return []
            if mode == "up_faces":
                return [(object(), 0.0, 1.0, True)]
        return [(object(), 0.0, 1.0, False)]
    monkeypatch.setattr(hs, "_face_area_m2", lambda face: 1.0)
    monkeypatch.setattr(hs, "_horizontal_planes", planes)
    monkeypatch.setattr(hs, "_vertical_walls", lambda body: [])
    monkeypatch.setattr(hs, "_fin_root_y", lambda *args: None)
    monkeypatch.setattr(hs, "_y_cylinders", lambda body: [])
    monkeypatch.setattr(hs, "_detect_mount_holes", lambda *args, **kwargs: [])
    monkeypatch.setattr(hs, "_select_screw_holes", lambda *args, **kwargs: ([{"cx": 0, "cz": 0, "radius": 1}] if mode in ("subtract_timeout", "subtract_error") else []))
    monkeypatch.setattr(hs, "_make_cylinder_body", lambda *args: Body("cutter", component))
    monkeypatch.setattr(hs, "_diag_corner_cylinders", lambda *args: [])
    monkeypatch.setattr(hs, "_fin_fill_rects", lambda *args: ([], "none"))
    monkeypatch.setattr(hs, "_simple_heatsink_boxes", lambda *args, **kwargs: {"plate": (None, None), "top": None, "bottom": None})
    def make_box(*args):
        box = Body("temporary", component)
        bodies.append(box)
        return box
    monkeypatch.setattr(hs, "_make_box_from_bbox", make_box)
    def progress(message):
        if mode in ("faces_failure", "face_rpc", "face_rpc_mcp") and "清除殘塊" in message:
            next(b for b in bodies if b.id == "candidate").finished = True
        if mode in ("keep_root_unknown", "keep_root_cleanup") and message.startswith("清除殘塊"):
            bodies.append(Body("user_added", root_component))
            if mode == "keep_root_cleanup":
                raise TimeoutError("cancelled")
        if mode in ("concurrent", "concurrent_success") and message.startswith("清除殘塊"):
            bodies.append(Body("user_added", component))
            if mode == "concurrent":
                raise TimeoutError("cancelled")
        if (mode in ("cleanup", "cleanup_uncertain", "consumed", "consumed_unknown") and message.startswith("清除殘塊")) or (
            cancel_during_delete and message.startswith("刪除原始 body") and "source" in deleted
        ) or (mode == "after_last" and message.startswith("原始 body 刪除後")):
            raise TimeoutError("cancelled")
    if mode in ("face_rpc_mcp", "empty_faces_mcp"):
        monkeypatch.setattr(call_dispatch, "_geom_get_design", lambda: design)
        monkeypatch.setattr(hs, "_resolve_heatsink_groups", lambda *args: [[source]])
        original_group = hs._simplify_heatsink_group
        def group(*args, **kwargs):
            kwargs["progress"] = progress
            kwargs["sync_design"] = lambda: design
            return original_group(*args, **kwargs)
        monkeypatch.setattr(hs, "_simplify_heatsink_group", group)
        registry.put("geometry", "face-rpc-test", object())
        async def run():
            async with Client(mcp) as client:
                result = await client.call_tool("geometry_simplify_heatsink", {"source": "source", "keep_source": False})
                assert result.structured_content["ok"] is False
                assert ("face RPC failed" if mode == "face_rpc_mcp" else "底面") in str(result.structured_content)
        try:
            asyncio.run(run())
        finally:
            registry.drop("geometry", "face-rpc-test")
        assert "candidate" in deleted and "source" not in deleted
        return
    if mode in ("keep_root_unknown", "keep_root_cleanup"):
        with pytest.raises((RuntimeError, TimeoutError), match="user_added"):
            hs._simplify_heatsink_group(design, [source], "result", 1, None, True, None, False, 2.5, progress=progress, sync_design=lambda: design)
        assert "user_added" not in deleted and "source" not in deleted
        return
    if mode in ("sync_identity", "sync_volume", "sync_unknown", "sync_identity_mcp", "sync_volume_changed", "sync_volume_changed_mcp", "sync_volume_changed_after_delete", "sync_volume_ulp", "sync_root_unknown", "sync_root_missing"):
        def sync_design():
            if mode in ("sync_identity", "sync_identity_mcp"):
                design.design_id = "other-design"
            elif mode in ("sync_volume", "sync_volume_changed", "sync_volume_changed_mcp", "sync_volume_ulp") or (mode == "sync_volume_changed_after_delete" and "source" in deleted):
                next(b for b in bodies if b.id == "candidate").volume = SimpleNamespace(m_as=lambda unit: 0 if mode == "sync_volume" else 1.0000000000000002 if mode == "sync_volume_ulp" else 2)
            elif mode in ("sync_unknown", "sync_root_unknown"):
                bodies.append(Body("user_added", root_component if mode == "sync_root_unknown" else component))
            elif mode == "sync_root_missing":
                bodies[:] = [b for b in bodies if b.id != "root_existing"]
            return design
        if mode in ("sync_identity_mcp", "sync_volume_changed_mcp"):
            monkeypatch.setattr(call_dispatch, "_geom_get_design", lambda: design)
            monkeypatch.setattr(hs, "_resolve_heatsink_groups", lambda *args: [[source]])
            original_group = hs._simplify_heatsink_group
            def group(*args, **kwargs):
                kwargs["sync_design"] = sync_design
                return original_group(*args, **kwargs)
            monkeypatch.setattr(hs, "_simplify_heatsink_group", group)
            registry.put("geometry", "sync-identity-test", object())
            async def run_sync_mcp():
                async with Client(mcp) as client:
                    result = await client.call_tool("geometry_simplify_heatsink", {"source": "source", "keep_source": False})
                    assert result.structured_content["ok"] is False
                    assert "未知" in str(result.structured_content)
            try:
                asyncio.run(run_sync_mcp())
            finally:
                registry.drop("geometry", "sync-identity-test")
        else:
            with pytest.raises(hs.SourceDeletionUncertain, match="未知") as exc:
                hs._simplify_heatsink_group(design, [source, second] if multiple_sources else [source], "result", 1, None, False, None, False, 2.5, sync_design=sync_design)
        if mode == "sync_volume_changed_after_delete":
            assert "確認刪除 0/2" in str(exc.value)
            assert deleted == ["source", "source2"]
        else:
            assert "source" not in deleted and "candidate" not in deleted and "user_added" not in deleted
        return
    if mode in ("backend_removed", "backend_delete_ignored"):
        backend = []
        def sync_design():
            if not backend:
                backend.extend(bodies)
            if mode == "backend_removed":
                backend[:] = [body for body in backend if body.id != "candidate"]
            bodies[:] = backend
            return design
        design.id = "design"
        with pytest.raises(RuntimeError, match="未知"):
            hs._simplify_heatsink_group(design, [source], "result", 1, None, False, None, False, 2.5,
                                        progress=progress, sync_design=sync_design)
        assert "candidate" not in deleted
        if mode == "backend_removed":
            assert "source" not in deleted
        return
    if mode == "refresh_sources":
        hs._simplify_heatsink_group(design, [source, second], "result", 1, None, False, None, False, 2.5, progress=progress, sync_design=lambda: design)
        assert deleted == ["source", "source2"]
        return
    with pytest.raises((RuntimeError, ValueError) if mode in ("failed", "concurrent_success", "concurrent_exception", "volume_zero", "volume_error", "faces_failure", "face_rpc", "subtract_error", "empty_faces", "side_faces", "up_faces", "volume_nan", "volume_inf", "normal_nan", "normal_posinf", "normal_neginf", "tool_alive", "tool_unknown", "consumed_unknown", "refresh_missing") else TimeoutError) as exc:
        hs._simplify_heatsink_group(design, [source, second] if multiple_sources else [source], "result", 1, None, mode in ("cleanup", "cleanup_uncertain"),
                                    None, False, 2.5, progress=progress, sync_design=lambda: design)
    if mode == "refresh_missing":
        assert deleted == ["source"]
        assert "未知" in str(exc.value) and "替代幾何" in str(exc.value)
    elif mode in ("volume_zero", "volume_error", "faces_failure", "face_rpc", "empty_faces", "side_faces", "up_faces", "volume_nan", "volume_inf", "normal_nan", "normal_posinf", "normal_neginf"):
        assert "candidate" in deleted and "source" not in deleted
    elif mode in ("tool_alive", "tool_unknown"):
        assert "source" not in deleted
        assert "temporary" in str(exc.value) and "未知" in str(exc.value)
    elif mode in ("subtract_timeout", "subtract_error"):
        assert "candidate" not in deleted and "source" not in deleted
        assert "cutter" in str(exc.value)
    elif mode == "consumed":
        assert "temporary" not in deleted
    elif mode == "consumed_unknown":
        assert "temporary" in str(exc.value) and "未知" in str(exc.value)
    elif mode in ("concurrent", "concurrent_success", "concurrent_exception"):
        assert "user_added" not in deleted
        assert "source" not in deleted
        assert "user_added" in str(exc.value)
    elif mode in ("cleanup", "cleanup_uncertain"):
        if mode == "cleanup_uncertain":
            assert "candidate" in str(exc.value) and "未知" in str(exc.value)
        assert "candidate" in deleted
        assert "source" not in deleted
    else:
        assert "source" in deleted and "source2" not in deleted
        assert "candidate" not in deleted
        assert "部分" in str(exc.value) or "未知" in str(exc.value)


def test_native_zero_port_is_rejected(monkeypatch):
    probes = []
    def probe(*args, **kwargs):
        probes.append(args)
        raise OSError("closed")
    monkeypatch.setattr(call_dispatch.socket, "create_connection", probe)
    for port in (0, -1, 65536):
        result = asyncio.run(tools.geometry_launch(port=port))
        assert result["ok"] is False
        assert "port" in result["error"]
        assert controller.launch(port=port)["ok"] is False
    assert probes == []


def test_nested_script_rejects_different_record():
    from ansys_unified_mcp.products.geometry.session_state import active_record

    registry.put("geometry", "nested-first", object())
    first = registry.record("geometry", "nested-first")
    registry.put("geometry", "nested-other", object())
    token = active_record.set(first)
    try:
        result = controller.run_script(script_content="pass", key="nested-other")
        assert result["ok"] is False
        assert "different_session" in result["error"]
    finally:
        active_record.reset(token)
        registry.drop("geometry", "nested-first")
        registry.drop("geometry", "nested-other")


def test_cancelled_long_work_stops_at_next_stage(monkeypatch):
    entered, release = threading.Event(), threading.Event()
    stages = []
    registry.put("geometry", "cancel-stage", SimpleNamespace(close=lambda: None))
    record = registry.record("geometry", "cancel-stage")

    def work(progress, **kwargs):
        progress("stage1")
        entered.set()
        assert release.wait(5)
        progress("stage2")
        stages.append("stage2")
        return "done"

    monkeypatch.setattr(call_dispatch, "_geom_simplify_heatsink", work)

    async def run():
        task = asyncio.create_task(call_dispatch.call_tool("geometry_simplify_heatsink", {"source": "x"}))
        try:
            assert await asyncio.to_thread(entered.wait, 2)
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            assert controller.close("cancel-stage")["ok"] is False
        finally:
            release.set()

    try:
        asyncio.run(run())
        assert stages == []
        assert record.lock.acquire(timeout=5)
        record.lock.release()
    finally:
        release.set()
        registry.drop("geometry", "cancel-stage")


def test_unified_connect_timeout_cleans_late_modeler(monkeypatch):
    import ansys.geometry.core

    entered, release, cleaned = threading.Event(), threading.Event(), threading.Event()
    calls = []

    def connect(**kwargs):
        entered.set()
        assert release.wait(8)
        return SimpleNamespace(close=lambda **options: (calls.append(options), cleaned.set()))

    monkeypatch.setattr(ansys.geometry.core, "Modeler", connect)
    try:
        result = ans_session_connect("geometry", {"port": 51242, "connect_timeout": 3})
        assert entered.is_set()
        assert result["ok"] is False
        assert "timed out" in result["error"]
        assert controller.launch(port=51243)["ok"] is False
        assert registry.get("geometry", "51242") is None
    finally:
        release.set()
    assert cleaned.wait(5)
    assert calls == [{"close_design": False}]
    assert call_dispatch.launch_lock.acquire(timeout=5)
    call_dispatch.launch_lock.release()


def test_disconnect_preserves_design_and_failure_keeps_record():
    calls = []

    def close(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            raise RuntimeError("close failed")

    registry.put("geometry", "detach-test", SimpleNamespace(close=close))
    try:
        assert ans_session_disconnect("geometry")["ok"] is False
        assert registry.get("geometry", "detach-test") is not None
        assert ans_session_disconnect("geometry")["ok"] is True
        assert registry.get("geometry", "detach-test") is None
        assert calls == [{"close_design": False}, {"close_design": False}]
    finally:
        registry.drop("geometry", "detach-test")


def test_disconnect_does_not_drop_replacement():
    started, release = threading.Event(), threading.Event()
    replacement = object()
    result = []

    def close(**kwargs):
        started.set()
        assert release.wait(5)

    registry.put("geometry", "replacement-test", SimpleNamespace(close=close))
    thread = threading.Thread(target=lambda: result.append(controller.disconnect("replacement-test")))
    thread.start()
    try:
        assert started.wait(2)
        registry.drop("geometry", "replacement-test")
        registry.put("geometry", "replacement-test", replacement)
        release.set()
        thread.join(5)
        assert not thread.is_alive()
        assert result[0]["ok"] is False
        assert registry.get("geometry", "replacement-test") is replacement
    finally:
        release.set()
        thread.join(5)
        registry.drop("geometry", "replacement-test")


def test_default_endpoint_reuses_local_alias_and_environment_port(monkeypatch):
    import ansys.geometry.core

    created = []
    monkeypatch.setenv("ANSRV_GEO_PORT", "51239")
    monkeypatch.setattr(ansys.geometry.core, "Modeler", lambda **kwargs: created.append(kwargs) or object())
    monkeypatch.setattr(controller, "_find_pid", lambda port: None)
    try:
        first = controller.launch()
        second = controller.launch(host="127.0.0.1", port=51239)
        assert first["key"] == second["key"] == "default"
        assert len(created) == 1
        assert created[0]["port"] == 51239
    finally:
        registry.drop("geometry", "default")


def test_native_explicit_tls_does_not_probe_insecure(monkeypatch, tmp_path):
    import ansys.geometry.core

    certs_dir = tmp_path / "certs"
    certs_dir.mkdir()
    monkeypatch.setenv("ANSYS_GRPC_CERTIFICATES", str(certs_dir))
    created = []
    monkeypatch.setattr(ansys.geometry.core, "Modeler", lambda **kwargs: created.append(kwargs) or object())
    monkeypatch.setattr(call_dispatch.socket, "create_connection", lambda *a, **k: (_ for _ in ()).throw(AssertionError("unexpected probe")))
    try:
        result = asyncio.run(tools.geometry_launch(port=51240, transport_mode="mtls"))
        assert result["ok"] is True
        assert created[0]["transport_mode"] == "mtls"
    finally:
        registry.drop("geometry", "localhost:51240:mtls")


def test_native_scan_uses_bounded_tcp_probe_off_event_loop(monkeypatch):
    import ansys.geometry.core

    calls = []
    event_thread = threading.get_ident()

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def open_socket(address, timeout):
        calls.append((address, timeout, threading.get_ident()))
        if address[1] != 50052:
            raise OSError("closed")
        return Connection()

    monkeypatch.setattr(call_dispatch.socket, "create_connection", open_socket)
    monkeypatch.setattr(ansys.geometry.core, "Modeler", lambda **kwargs: object())
    try:
        result = asyncio.run(tools.geometry_launch())
        assert result["ok"] is True
        assert [entry[0][1] for entry in calls] == [50051, 50052]
        assert all(timeout == 1.5 and thread != event_thread for _, timeout, thread in calls)
    finally:
        registry.drop("geometry", "50052")


def test_cancelled_connect_cleans_up_after_loop_is_closed(monkeypatch):
    import ansys.geometry.core

    started, release, cleaned = threading.Event(), threading.Event(), threading.Event()
    calls = []

    def connect(**kwargs):
        started.set()
        assert release.wait(5)
        return SimpleNamespace(close=lambda **kw: (calls.append(kw), cleaned.set()))

    monkeypatch.setattr(ansys.geometry.core, "Modeler", connect)
    loop = asyncio.new_event_loop()

    async def cancel():
        task = asyncio.create_task(call_dispatch.call_tool("geometry_launch", {"port": 51241}))
        assert await asyncio.to_thread(started.wait, 2)
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    try:
        loop.run_until_complete(cancel())
    finally:
        loop.close()
        release.set()
    assert cleaned.wait(5)
    assert calls == [{"close_design": False}]
    assert call_dispatch.launch_lock.acquire(timeout=5)
    call_dispatch.launch_lock.release()


def test_mcp_client_connect_status_and_list(monkeypatch):
    import ansys.geometry.core

    design = SimpleNamespace(name="Design", bodies=[SimpleNamespace(name="MCP Body", id="1")], components=[])
    monkeypatch.setattr(ansys.geometry.core, "Modeler", lambda **kwargs: SimpleNamespace(read_existing_design=lambda: design))
    monkeypatch.setattr(controller, "_find_pid", lambda port: None)

    async def run():
        async with Client(mcp) as client:
            connected = await client.call_tool("ans_session_connect", {"product": "geometry", "options": {"port": 51236}})
            status = await client.call_tool("geometry_status", {})
            bodies = await client.call_tool("geometry_list_bodies", {})
            assert connected.structured_content["ok"] is True
            assert status.structured_content["ok"] is True
            assert "MCP Body" in str(bodies.structured_content)

    try:
        asyncio.run(run())
    finally:
        registry.drop("geometry", "51236")


def test_default_tools_do_not_read_other_workspace():
    registry.put("geometry", "private", object(), workspace="another")
    try:
        status = asyncio.run(tools.geometry_status())
        assert status["ok"] is False
        assert registry.get("geometry", "private", workspace="another") is not None
    finally:
        registry.drop("geometry", "private", workspace="another")


def test_failed_close_keeps_record():
    def fail():
        raise RuntimeError("close failed")

    registry.put("geometry", "close-test", SimpleNamespace(close=fail))
    try:
        result = asyncio.run(tools.geometry_close())
        assert result["ok"] is False
        assert registry.record("geometry", "close-test") is not None
    finally:
        registry.drop("geometry", "close-test")


def test_cancelled_native_connect_keeps_launch_lock(monkeypatch):
    import ansys.geometry.core
    entered = threading.Event()
    release = threading.Event()
    close_calls = []

    def connect(**kwargs):
        entered.set()
        assert release.wait(5)
        return SimpleNamespace(close=lambda **options: close_calls.append(options))

    monkeypatch.setattr(ansys.geometry.core, "Modeler", connect)

    async def run():
        task = asyncio.create_task(call_dispatch.call_tool("geometry_launch", {"port": 51237}))
        try:
            assert await asyncio.to_thread(entered.wait, 2)
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            assert controller.launch(port=51238)["ok"] is False
        finally:
            release.set()
        for _ in range(100):
            if not call_dispatch.launch_lock.locked():
                break
            await asyncio.sleep(0.01)
        assert not call_dispatch.launch_lock.locked()

    asyncio.run(run())
    assert registry.get("geometry", "51237") is None
    assert close_calls == [{"close_design": False}]


def test_timed_out_worker_keeps_lease_until_it_finishes(monkeypatch):
    entered = threading.Event()
    release = threading.Event()
    modeler = SimpleNamespace(close=lambda: None)
    registry.put("geometry", "timeout-test", modeler)
    record = registry.record("geometry", "timeout-test")
    monkeypatch.setattr(call_dispatch, "_GEOM_LONG_GRACE_S", 0)

    def slow(**kwargs):
        assert call_dispatch.active_record.get() is record
        entered.set()
        assert release.wait(5)
        return "done"

    monkeypatch.setattr(call_dispatch, "_geom_simplify_heatsink", slow)

    async def run():
        try:
            result = await call_dispatch.call_tool("geometry_simplify_heatsink", {"source": "x", "timeout_s": 0.05})
            assert entered.is_set()
            assert "逾時" in result[0].text
            assert controller.close("timeout-test")["ok"] is False
            assert registry.record("geometry", "timeout-test") is record
        finally:
            release.set()

    try:
        asyncio.run(run())
    finally:
        release.set()
        assert record.lock.acquire(timeout=5)
        record.lock.release()
        registry.drop("geometry", "timeout-test")


def test_nested_script_updates_only_current_record_cache():
    first_design = SimpleNamespace(name="first", bodies=[], components=[])
    next_design = SimpleNamespace(name="next", bodies=[SimpleNamespace(name="New", id="2")], components=[])
    other_design = SimpleNamespace(name="other", bodies=[], components=[])
    first = SimpleNamespace(read_existing_design=lambda: first_design,
                            run_script_file=lambda **kwargs: ({}, next_design))
    other = SimpleNamespace(read_existing_design=lambda: other_design)
    registry.put("geometry", "script-first", first)
    first_record = registry.record("geometry", "script-first")
    registry.put("geometry", "script-other", other)
    other_record = registry.record("geometry", "script-other")
    other_record.cache["design"] = other_design
    registry.set_current("geometry", "script-first")
    try:
        result = asyncio.run(tools.geometry_run_script(script_content="pass"))
        assert result["ok"] is True
        assert first_record.cache["design"] is next_design
        assert other_record.cache["design"] is other_design
        assert "New" in str(asyncio.run(tools.geometry_list_bodies()))
    finally:
        registry.drop("geometry", "script-first")
        registry.drop("geometry", "script-other")


def test_unified_connect_is_visible_to_native_tools(monkeypatch):
    import ansys.geometry.core

    design = SimpleNamespace(name="Design", bodies=[SimpleNamespace(name="Body", id="1")], components=[])
    modeler = SimpleNamespace(read_existing_design=lambda: design)
    monkeypatch.setattr(ansys.geometry.core, "Modeler", lambda **kwargs: modeler)
    monkeypatch.setattr(controller, "_find_pid", lambda port: None)
    registry.drop("geometry", "51234")
    try:
        connected = ans_session_connect("geometry", {"port": 51234})
        assert connected["ok"]
        status = asyncio.run(tools.geometry_status())
        bodies = asyncio.run(tools.geometry_list_bodies())
        assert "未連線" not in str(status)
        assert "Body" in str(bodies)
    finally:
        registry.drop("geometry", "51234")


def test_different_hosts_are_not_reused(monkeypatch, tmp_path):
    import ansys.geometry.core

    certs_dir = tmp_path / "certs"
    certs_dir.mkdir()
    monkeypatch.setenv("ANSYS_GRPC_CERTIFICATES", str(certs_dir))
    created = []

    def make_modeler(**kwargs):
        modeler = SimpleNamespace(options=kwargs)
        created.append(modeler)
        return modeler

    monkeypatch.setattr(ansys.geometry.core, "Modeler", make_modeler)
    monkeypatch.setattr(controller, "_find_pid", lambda port: None)
    registry.drop("geometry", "51235")
    try:
        assert controller.launch(port=51235, host="first")["ok"]
        assert controller.launch(port=51235, host="second")["ok"]
        assert len(created) == 2
    finally:
        registry.drop("geometry", "first:51235:mtls")
        registry.drop("geometry", "second:51235:mtls")


def test_geometry_status_is_non_blocking_when_record_busy_or_launching():
    import json

    assert not call_dispatch.launch_lock.locked()
    # 1. Disconnected & idle
    idle_tool = asyncio.run(tools.geometry_status())
    assert idle_tool["ok"] is False
    assert idle_tool["connected"] is False
    assert idle_tool["launching"] is False
    assert idle_tool["launch_in_progress"] is False

    # 2. Disconnected while launch_lock is held (launch / stuck cleanup in progress)
    assert call_dispatch.launch_lock.acquire(blocking=False)
    try:
        launching_tool = asyncio.run(tools.geometry_status())
        launching_direct = json.loads(
            asyncio.run(call_dispatch.call_tool("geometry_status", {}))[0].text
        )
        assert launching_tool["ok"] is False
        assert launching_tool["connected"] is False
        assert launching_tool["launching"] is True
        assert launching_tool["launch_in_progress"] is True
        assert launching_direct == launching_tool
    finally:
        call_dispatch.launch_lock.release()

    # 3. Connected while record.lock is held by an active long-running operation
    registry.put("geometry", "busy-status", object())
    record = registry.record("geometry", "busy-status")
    assert record.lock.acquire(blocking=False)
    try:
        busy_status = asyncio.run(tools.geometry_status())
        assert busy_status["ok"] is True
        assert busy_status["connected"] is True
        assert busy_status["busy"] is True
        assert busy_status["launching"] is False
        assert busy_status["launch_in_progress"] is False
        assert busy_status["current_key"] == "busy-status"
        assert busy_status["keys"] == ["busy-status"]
        assert registry.record("geometry", "busy-status") is record

        # Also check launch_in_progress=True when launch_lock is simultaneously held
        assert call_dispatch.launch_lock.acquire(blocking=False)
        try:
            both_status = controller.status()
            assert both_status["ok"] is True
            assert both_status["busy"] is True
            assert both_status["launching"] is True
            assert both_status["launch_in_progress"] is True
        finally:
            call_dispatch.launch_lock.release()
    finally:
        record.lock.release()
        registry.drop("geometry", "busy-status")


def test_modeler_handshake_uses_connect_timeout_and_applies_rpc_timeout_after(monkeypatch):
    import ansys.geometry.core

    seen = []

    def make_modeler(**kwargs):
        seen.append(dict(kwargs))
        return SimpleNamespace(_grpc_client=SimpleNamespace(_grpc_health_timeout=kwargs["timeout"]))

    monkeypatch.setattr(ansys.geometry.core, "Modeler", make_modeler)
    monkeypatch.setattr(controller, "_find_pid", lambda port: None)
    try:
        res_facade = controller.launch(port=51245, connect_timeout=7, rpc_timeout=240)
        assert res_facade["ok"] is True
        assert seen[0]["timeout"] == 7
        assert registry.get("geometry", "51245")._grpc_client._grpc_health_timeout == 240

        res_native = asyncio.run(
            call_dispatch.call_tool(
                "geometry_launch",
                {"port": 51246, "connect_timeout": 9, "rpc_timeout": 300},
            )
        )
        assert "已連線" in res_native[0].text
        assert seen[1]["timeout"] == 9
        assert registry.get("geometry", "51246")._grpc_client._grpc_health_timeout == 300
    finally:
        registry.drop("geometry", "51245")
        registry.drop("geometry", "51246")


def test_late_modeler_hung_close_does_not_deadlock_launch_lock(monkeypatch):
    import ansys.geometry.core
    from ansys_unified_mcp.products.geometry import session_state

    started = threading.Event()
    release_connect = threading.Event()
    release_close = threading.Event()

    def connect(**kwargs):
        started.set()
        assert release_connect.wait(5)
        return SimpleNamespace(close=lambda **kw: release_close.wait(5))

    monkeypatch.setattr(session_state, "_CLOSE_CLEANUP_TIMEOUT_S", 0.05)
    monkeypatch.setattr(ansys.geometry.core, "Modeler", connect)

    async def run():
        task = asyncio.create_task(call_dispatch.call_tool("geometry_launch", {"port": 51247}))
        try:
            assert await asyncio.to_thread(started.wait, 2)
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            assert call_dispatch.launch_lock.locked()
        finally:
            release_connect.set()
        for _ in range(100):
            if not call_dispatch.launch_lock.locked():
                break
            await asyncio.sleep(0.02)
        assert not call_dispatch.launch_lock.locked()

    try:
        asyncio.run(run())
    finally:
        release_connect.set()
        release_close.set()
        registry.drop("geometry", "51247")


def test_geometry_run_script_forwards_server_traceback_and_ascii_safety(tmp_path):
    from pathlib import Path

    captured_sources = []

    def fake_run_script_file(file_path, script_args=None, import_design=True, api_version=None):
        source = Path(file_path).read_text(encoding="utf-8")
        source.encode("ascii")  # Wrapper file itself must remain pure ASCII
        captured_sources.append(source)
        scope = {}
        exec(compile(source, file_path, "exec"), scope)
        return scope.get("result", {}), None

    registry.put("geometry", "script-tb", SimpleNamespace(run_script_file=fake_run_script_file))
    try:
        # 1. Script content with partial result + non-ASCII exception
        bad_script = (
            "# -*- coding: utf-8 -*-\n"
            "# 中文註解\n"
            "result = {'partial': 'ok'}\n"
            "def boom():\n"
            "    raise ValueError('中文錯誤訊息')\n"
            "boom()\n"
        )
        async def run_mcp():
            async with Client(mcp) as client:
                return await client.call_tool(
                    "geometry_run_script",
                    {"script_content": bad_script, "import_design": False},
                )

        mcp_res = asyncio.run(run_mcp()).structured_content
        assert mcp_res["ok"] is False
        assert "ValueError" in mcp_res["error"]
        assert "Traceback" in mcp_res["traceback"]
        assert "boom" in mcp_res["traceback"]
        assert mcp_res["values"] == {"partial": "ok"}
        assert "__mcp_error__" not in mcp_res["values"]
        assert "__mcp_traceback__" not in mcp_res["values"]

        # 2. Script file path with SyntaxError
        bad_file = tmp_path / "broken_script.py"
        bad_file.write_text("def broken(:\n    pass\n", encoding="utf-8")
        file_res = controller.run_script(script_path=str(bad_file), import_design=False)
        assert file_res["ok"] is False
        assert "SyntaxError" in file_res["error"]
        assert "broken_script.py" in file_res["traceback"]
        assert "__mcp_error__" not in file_res["values"]
        assert "__mcp_traceback__" not in file_res["values"]
    finally:
        registry.drop("geometry", "script-tb")


def test_geometry_run_script_rejects_invalid_extension_and_oversized_file(tmp_path):
    calls = []

    def fake_run_script_file(**kwargs):
        calls.append(kwargs)
        return ({"ext": "ok"}, None)

    registry.put("geometry", "script-validate", SimpleNamespace(run_script_file=fake_run_script_file))
    try:
        env_file = tmp_path / ".env"
        env_file.write_text("API_SECRET=super_secret_token\n", encoding="utf-8")
        env_res = controller.run_script(script_path=str(env_file), import_design=False)
        assert env_res["ok"] is False
        assert env_res.get("security_block") == "restricted"
        assert "super_secret_token" not in str(env_res)
        assert "traceback" not in env_res

        noext_file = tmp_path / "plain_script"
        noext_file.write_text("API_SECRET=super_secret_token\n", encoding="utf-8")
        noext_res = controller.run_script(script_path=str(noext_file), import_design=False)
        assert noext_res["ok"] is False
        assert "副檔名" in noext_res["error"]
        assert "super_secret_token" not in str(noext_res)
        assert "traceback" not in noext_res

        txt_file = tmp_path / "secret.txt"
        txt_file.write_text("PASSWORD=1234\n", encoding="utf-8")
        txt_res = controller.run_script(script_path=str(txt_file), import_design=False)
        assert txt_res["ok"] is False
        assert "副檔名" in txt_res["error"]
        assert "PASSWORD" not in str(txt_res)

        oversized = tmp_path / "huge.py"
        oversized.write_bytes(b"x = 1\n" + b" " * (2 * 1024 * 1024))
        size_res = controller.run_script(script_path=str(oversized), import_design=False)
        assert size_res["ok"] is False
        assert "過大" in size_res["error"]
        assert calls == []

        sc_file = tmp_path / "macro.ScScript"
        sc_file.write_text("result = {'ext': 'ok'}", encoding="utf-8")
        ok_res = controller.run_script(script_path=str(sc_file), import_design=False)
        assert ok_res["ok"] is True
        assert ok_res["values"] == {"ext": "ok"}
        assert len(calls) == 1
    finally:
        registry.drop("geometry", "script-validate")


def test_geometry_run_script_check_script_warn_and_strict_mode(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr("ansys_unified_mcp.core.script_guard._AUDIT_LOG_DIR", tmp_path / "audit")

    def fake_run_script_file(**kwargs):
        calls.append(kwargs)
        return ({"done": "yes"}, None)

    registry.put("geometry", "script-guard-test", SimpleNamespace(run_script_file=fake_run_script_file))
    try:
        # 1. Valid geometry script passes in warn mode
        monkeypatch.setattr("ansys_unified_mcp.core.script_guard._MODE", "warn")
        ok_res = controller.run_script(script_content="result = {'done': 'yes'}", import_design=False)
        assert ok_res["ok"] is True
        assert len(calls) == 1

        # 2. Strict mode blocks dangerous script_content and script_path before execution
        monkeypatch.setattr("ansys_unified_mcp.core.script_guard._MODE", "strict")
        blocked_res = controller.run_script(
            script_content="import subprocess\nsubprocess.run(['whoami'])",
            import_design=False,
        )
        assert blocked_res["ok"] is False
        assert "blocked by security guard" in blocked_res["error"]
        assert "subprocess" in blocked_res["error"]

        bad_py = tmp_path / "evil.py"
        bad_py.write_text("import shutil\nshutil.rmtree('/tmp')", encoding="utf-8")
        mcp_blocked = asyncio.run(tools.geometry_run_script(script_path=str(bad_py), import_design=False))
        assert mcp_blocked["ok"] is False
        assert "blocked by security guard" in mcp_blocked["error"]
        assert "shutil" in mcp_blocked["error"]
        assert len(calls) == 1
    finally:
        registry.drop("geometry", "script-guard-test")


def test_geometry_run_script_cleans_tempfile_when_write_raises(monkeypatch, tmp_path):
    from ansys_unified_mcp.products.geometry import facade

    created_paths = []
    closed_flags = []

    class FailingTempFile:
        def __init__(self, path):
            self.name = str(path)
            path.write_text("", encoding="ascii")
            created_paths.append(path)

        def write(self, _data):
            raise OSError("simulated disk full")

        def close(self):
            closed_flags.append(True)

    monkeypatch.setattr(
        facade.tempfile,
        "NamedTemporaryFile",
        lambda *args, **kwargs: FailingTempFile(tmp_path / "temp_wrapper.py"),
    )
    registry.put("geometry", "script-write-fail", SimpleNamespace(run_script_file=lambda **kw: ({}, None)))
    try:
        res = controller.run_script(script_content="result = {'x': 1}", import_design=False)
        assert res["ok"] is False
        assert "simulated disk full" in res["error"]
        assert closed_flags == [True]
        assert len(created_paths) == 1
        assert not created_paths[0].exists()
    finally:
        registry.drop("geometry", "script-write-fail")


def test_geometry_launch_handles_explicit_none_timeouts_and_cleanup_on_put_failure(monkeypatch):
    import ansys.geometry.core
    from ansys_unified_mcp.products.geometry import facade

    seen = []

    def make_modeler(**kwargs):
        seen.append(dict(kwargs))
        return SimpleNamespace(_grpc_client=SimpleNamespace(_grpc_health_timeout=kwargs["timeout"]))

    monkeypatch.setattr(ansys.geometry.core, "Modeler", make_modeler)
    monkeypatch.setattr(controller, "_find_pid", lambda port: None)

    try:
        res_native = asyncio.run(
            call_dispatch.call_tool(
                "geometry_launch",
                {"port": 51248, "connect_timeout": None, "rpc_timeout": None},
            )
        )
        assert "已連線" in res_native[0].text
        assert seen[0]["timeout"] == 30
        assert registry.get("geometry", "51248")._grpc_client._grpc_health_timeout == 180

        res_facade = controller.launch(port=51249, connect_timeout=None, rpc_timeout=None)
        assert res_facade["ok"] is True
        assert seen[1]["timeout"] == 30
        assert registry.get("geometry", "51249")._grpc_client._grpc_health_timeout == 180

        cleaned = []
        monkeypatch.setattr(call_dispatch, "cleanup_late_modeler", lambda m: cleaned.append(("native", m)))
        monkeypatch.setattr(facade, "cleanup_late_modeler", lambda m: cleaned.append(("facade", m)))
        monkeypatch.setattr(registry, "put", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("put failed")))

        fail_facade = controller.launch(port=51250)
        assert fail_facade["ok"] is False
        assert "put failed" in fail_facade["error"]

        fail_native = asyncio.run(call_dispatch.call_tool("geometry_launch", {"port": 51251}))
        assert "put failed" in fail_native[0].text

        class _ScanConn:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        monkeypatch.setattr(
            call_dispatch.socket,
            "create_connection",
            lambda addr, timeout=None: _ScanConn() if addr[1] == 50051 else (_ for _ in ()).throw(OSError("closed")),
        )
        fail_scan = asyncio.run(call_dispatch.call_tool("geometry_launch", {}))
        assert "未偵測到 SpaceClaim 服務" in fail_scan[0].text
        assert [tag for tag, _ in cleaned] == ["facade", "native", "native"]
    finally:
        for key in ("51248", "51249", "51250", "51251"):
            registry.drop("geometry", key)


def test_geometry_import_file_blocks_dotenv_and_restricted_paths(tmp_path):
    import json

    env_file = tmp_path / ".env"
    env_file.write_text("SECRET=1", encoding="utf-8")

    res_tool = asyncio.run(tools.geometry_import_file(str(env_file)))
    assert res_tool["ok"] is False
    assert res_tool["security_block"] == "restricted"

    res_dispatch = asyncio.run(call_dispatch.call_tool("geometry_import_file", {"file_path": str(env_file)}))
    payload = json.loads(res_dispatch[0].text)
    assert payload["ok"] is False
    assert payload["security_block"] == "restricted"

    res_lic = asyncio.run(tools.geometry_import_file(str(tmp_path / "license.lic")))
    assert res_lic["ok"] is False
    assert res_lic["security_block"] == "restricted"


def test_geometry_sync_calls_and_spaceclaim_run_script_offload_off_event_loop(monkeypatch):
    """Sync geometry calls (primitives, non-heatsink simplification) and spaceclaim_run_script run off the event loop."""
    event_thread = threading.get_ident()
    seen_threads: list[tuple[str, int]] = []

    def fake_read_design():
        seen_threads.append(("primitive", threading.get_ident()))
        return SimpleNamespace(name="Design", bodies=[SimpleNamespace(name="B1", id="1")], components=[])

    def fake_run_script_file(file_path, script_args=None):
        seen_threads.append(("simplification", threading.get_ident()))
        return ({"ok": "yes", "total_bodies": "1", "matched": "1", "suppressed": "1", "hidden": "1"}, None)

    modeler = SimpleNamespace(
        read_existing_design=fake_read_design,
        run_script_file=fake_run_script_file,
    )
    registry.put("geometry", "offload-test", modeler)
    try:
        bodies_res = asyncio.run(tools.geometry_list_bodies())
        assert bodies_res["ok"] is True
        suppress_res = asyncio.run(tools.geometry_suppress_and_hide(patterns=["B1"]))
        assert suppress_res["ok"] is True
    finally:
        registry.drop("geometry", "offload-test")

    def fake_headless(**kwargs):
        seen_threads.append(("spaceclaim_headless", threading.get_ident()))
        return {"ok": True, "dry_run": True}

    monkeypatch.setattr(controller, "run_spaceclaim_headless", fake_headless)
    sc_res = asyncio.run(tools.spaceclaim_run_script(script_content="print(1)", dry_run=True))
    assert sc_res["ok"] is True

    assert [tag for tag, _ in seen_threads] == ["primitive", "simplification", "spaceclaim_headless"]
    assert all(tid != event_thread for _, tid in seen_threads)


def test_shared_structured_envelope_and_partial_failure_contract():
    """structured_envelope / as_envelope support verified & partial_failure=True keeping ok=True."""
    from ansys_unified_mcp.shared import as_envelope, error_envelope, structured_envelope

    partial = structured_envelope(False, partial_failure=True, failed_items=["c1"], warnings=["partial"])
    assert partial["ok"] is True
    assert partial["verified"] is True
    assert partial["partial_failure"] is True
    assert partial["failed_items"] == ["c1"]
    assert partial["warnings"] == ["partial"]

    err = error_envelope("failed")
    assert err["ok"] is False
    assert err["verified"] is False
    assert err["partial_failure"] is False

    norm_partial = as_envelope({"partial_failure": True, "failed_items": ["item1"], "warnings": ["warn"]})
    assert norm_partial["ok"] is True
    assert norm_partial["partial_failure"] is True


def test_geometry_primitives_volume_verification_and_export_exact_path(tmp_path, monkeypatch):
    """create_block/create_cylinder/create_enclosure verify body.volume > 0; geometry_export moves to caller path."""
    import json
    from types import SimpleNamespace
    from ansys_unified_mcp.products.geometry import batch_executor, dispatch_primitives

    vol_state = {"val": 0.0}

    def fake_extrude_sketch(name, sketch, distance):
        return SimpleNamespace(name=name, id=name, volume=vol_state["val"])

    def fake_export_to_step(dir_path):
        p = tmp_path / "sdk_generated" / "DefaultDesign.stp"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("ISO-10303-21;STEP;", encoding="utf-8")
        return str(p)

    target_body = SimpleNamespace(
        name="Chip",
        id="b1",
        volume=1e-6,
        bounding_box=SimpleNamespace(
            min_corner=SimpleNamespace(x=SimpleNamespace(m_as=lambda u: 0.0), y=SimpleNamespace(m_as=lambda u: 0.0), z=SimpleNamespace(m_as=lambda u: 0.0)),
            max_corner=SimpleNamespace(x=SimpleNamespace(m_as=lambda u: 0.01), y=SimpleNamespace(m_as=lambda u: 0.01), z=SimpleNamespace(m_as=lambda u: 0.01)),
        ),
    )
    fake_design = SimpleNamespace(
        name="Design",
        bodies=[target_body],
        get_all_bodies=lambda: [target_body],
        extrude_sketch=fake_extrude_sketch,
        export_to_step=fake_export_to_step,
    )

    monkeypatch.setattr(dispatch_primitives, "_geom_get_design", lambda: fake_design)
    monkeypatch.setattr(call_dispatch, "_geom_get_design", lambda: fake_design, raising=False)
    monkeypatch.setattr(
        dispatch_primitives,
        "_make_box_from_bbox",
        lambda d, name, mn, mx: SimpleNamespace(
            name=name,
            volume=vol_state["val"],
            subtract=lambda other, keep_other=False: None,
        ),
    )
    registry.put("geometry", "waveb1-prim", SimpleNamespace())
    try:
        # 1. Zero volume fails verification
        vol_state["val"] = 0.0
        bad_blk = json.loads(asyncio.run(call_dispatch.call_tool("geometry_create_block", {"name": "ZeroBlk"}))[0].text)
        assert bad_blk["ok"] is False
        assert bad_blk["verified"] is False

        bad_enc = json.loads(asyncio.run(call_dispatch.call_tool("geometry_create_enclosure", {"target_body_name": "Chip"}))[0].text)
        assert bad_enc["ok"] is False
        assert bad_enc["verified"] is False

        # 2. Positive volume succeeds verification
        vol_state["val"] = 2.5e-5
        ok_cyl = json.loads(asyncio.run(call_dispatch.call_tool("geometry_create_cylinder", {"name": "Cyl1", "radius": 0.01, "height": 0.02}))[0].text)
        assert ok_cyl["ok"] is True
        assert ok_cyl["verified"] is True
        assert ok_cyl["volume_m3"] == pytest.approx(2.5e-5)

        ok_enc = json.loads(asyncio.run(call_dispatch.call_tool("geometry_create_enclosure", {"target_body_name": "Chip", "enclosure_name": "Fluid"}))[0].text)
        assert ok_enc["ok"] is True
        assert ok_enc["verified"] is True

        # 3. Export moves SDK output to exact caller-specified path
        monkeypatch.setattr(dispatch_primitives.security_middleware, "guard_path", lambda p, access_type="write": p)
        exact_out = tmp_path / "custom_out" / "my_part.step"
        ok_exp = json.loads(asyncio.run(call_dispatch.call_tool("geometry_export", {"file_path": str(exact_out), "format": "step"}))[0].text)
        assert ok_exp["ok"] is True
        assert ok_exp["verified"] is True
        assert exact_out.is_file()

        # 4. Export fails when SDK does not produce the file
        fake_design.export_to_step = lambda d: None
        missing_out = tmp_path / "custom_out" / "missing.step"
        bad_exp = json.loads(asyncio.run(call_dispatch.call_tool("geometry_export", {"file_path": str(missing_out), "format": "step"}))[0].text)
        assert bad_exp["ok"] is False
        assert bad_exp["verified"] is False

        # 5. batch_executor reads structured envelopes & propagates partial_failure / failure
        async def fake_sub_call(op_name, params):
            from mcp.types import TextContent
            if op_name == "op_partial":
                return [TextContent(type="text", text=json.dumps({"ok": True, "verified": True, "partial_failure": True, "failed_items": ["b1"], "warnings": ["w"]}))]
            if op_name == "op_fail":
                return [TextContent(type="text", text=json.dumps({"ok": False, "verified": False, "error": "geom failed"}))]
            return [TextContent(type="text", text=json.dumps({"ok": True, "verified": True, "partial_failure": False}))]

        monkeypatch.setattr(call_dispatch, "call_tool", fake_sub_call)
        batch_res = asyncio.run(
            batch_executor.execute_batch(
                [{"operation": "op_partial", "args": {}}, {"operation": "op_ok", "args": {}}],
                stop_on_error=True,
            )
        )
        assert batch_res["ok"] is True
        assert batch_res["partial_failure"] is True
        assert batch_res["failed_items"] == [{"step": 1, "operation": "op_partial", "detail": "b1"}]

        batch_fail = asyncio.run(
            batch_executor.execute_batch(
                [{"operation": "op_fail", "args": {}}, {"operation": "op_ok", "args": {}}],
                stop_on_error=True,
            )
        )
        assert batch_fail["ok"] is False
        assert batch_fail["verified"] is False
        assert batch_fail["failed"] == 1
    finally:
        registry.drop("geometry", "waveb1-prim")


def test_geometry_simplification_sets_partial_failure_flag():
    """midsurface, defeature, and imprint_contacts report partial_failure=True when failed/incomplete > 0."""
    import json

    def fake_run_script_file(file_path, script_args=None):
        name = str(file_path)
        if "midsurface" in name:
            return ({"ok": "yes", "selected_count": "2", "success": "1", "skipped": "0", "failed": "1", "incomplete": "0", "metrics": json.dumps([{"name": "B2", "status": "FAIL", "reason": "thick"}])}, None)
        if "imprint" in name:
            return ({"ok": "yes", "failed": "0", "incomplete": "1", "imprint_warning": "partial imprint"}, None)
        return ({"ok": "yes", "failed": "1", "incomplete": "0"}, None)

    modeler = SimpleNamespace(run_script_file=fake_run_script_file)
    registry.put("geometry", "waveb1-simp", modeler)
    try:
        mid = json.loads(asyncio.run(call_dispatch.call_tool("geometry_midsurface", {}))[0].text)
        assert mid["ok"] is True
        assert mid["partial_failure"] is True
        assert mid["failed_items"]

        imp = json.loads(asyncio.run(call_dispatch.call_tool("geometry_imprint_contacts", {}))[0].text)
        assert imp["ok"] is True
        assert imp["partial_failure"] is True
        assert imp["warnings"]

        df = json.loads(asyncio.run(call_dispatch.call_tool("geometry_defeature_features", {}))[0].text)
        assert df["ok"] is True
        assert df["partial_failure"] is True
    finally:
        registry.drop("geometry", "waveb1-simp")
