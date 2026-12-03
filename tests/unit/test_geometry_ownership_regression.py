import pytest
from types import SimpleNamespace


def test_ram_unite_failed_cleanup_stops(monkeypatch):
    from ansys_unified_mcp.products.geometry import simplify_ram as ram
    class Body:
        def __init__(self, name):
            self.id = name
        def unite(self, *args, **kwargs):
            raise RuntimeError('unite failed')
    made = []
    def create(*args, **kwargs):
        body = Body('base' if not made else 'top')
        made.append(body)
        return body
    monkeypatch.setattr(ram, '_bbox_m', lambda body: ((0, 0, 0), (1, 2 if body == 'ram' else 1, 1)))
    monkeypatch.setattr(ram, '_make_box_from_bbox', create)
    monkeypatch.setattr(ram, '_safe_delete', lambda body: body.id != 'top')
    with pytest.raises(RuntimeError, match='top'):
        ram._build_ram_block(None, 'ram', 'socket', 0, 'result', 'ns')
    assert len(made) == 2


def test_heatsink_schema_does_not_promise_automatic_suppression():
    from ansys_unified_mcp.products.geometry.call_dispatch import GEOMETRY_TOOLS
    tool = next(tool for tool in GEOMETRY_TOOLS if tool.name == 'geometry_simplify_heatsink')
    assert '預設保留並設定 Suppress' not in tool.description


@pytest.mark.parametrize('cleanup_ok', [True, False])
def test_ram_second_box_failure_cleans_base(monkeypatch, cleanup_ok):
    from ansys_unified_mcp.products.geometry import simplify_ram as ram
    base = SimpleNamespace(id='base')
    made = []
    def create(*args, **kwargs):
        if made:
            raise RuntimeError('box creation failed')
        made.append(base)
        return base
    deleted = []
    monkeypatch.setattr(ram, '_bbox_m', lambda body: ((0, 0, 0), (1, 2 if body == 'ram' else 1, 1)))
    monkeypatch.setattr(ram, '_make_box_from_bbox', create)
    monkeypatch.setattr(ram, '_safe_delete', lambda body: deleted.append(body.id) or cleanup_ok)
    with pytest.raises(RuntimeError, match='box creation failed' if cleanup_ok else 'base'):
        ram._build_ram_block(None, 'ram', 'socket', 0, 'result', 'ns')
    assert deleted == ['base']


def test_ram_second_box_rpc_failure_reports_unknown_server_result(monkeypatch):
    from ansys_unified_mcp.products.geometry import simplify_ram as ram
    component = SimpleNamespace(id='component-1', name='target')
    base = SimpleNamespace(id='base')
    server_bodies = []
    deleted = []
    def create(*args, **kwargs):
        if not server_bodies:
            server_bodies.append(base)
            return base
        server_bodies.append(SimpleNamespace(id='server-top', name='result_tmp_top'))
        raise RuntimeError('response failed')
    monkeypatch.setattr(ram, '_bbox_m', lambda body: ((0, 0, 0), (1, 2 if body == 'ram' else 1, 1)))
    monkeypatch.setattr(ram, '_make_box_from_bbox', create)
    monkeypatch.setattr(ram, '_safe_delete', lambda body: deleted.append(body.id) or True)
    with pytest.raises(RuntimeError) as exc:
        ram._build_ram_block(None, 'ram', 'socket', 0, 'result', 'ns', target=component)
    assert 'result_tmp_top' in str(exc.value)
    assert 'component-1' in str(exc.value)
    assert '未知' in str(exc.value)
    assert deleted == ['base']
    assert server_bodies[1].id == 'server-top'


@pytest.mark.parametrize('failed_field', ['normal', 'point', 'area'])
def test_horizontal_planes_strict_propagates_rpc_failure(failed_field):
    from ansys.geometry.core.designer.face import SurfaceType
    from ansys_unified_mcp.products.geometry import simplify_heatsink as hs
    class Face:
        surface_type = SurfaceType.SURFACETYPE_PLANE
        def normal(self, *args):
            if failed_field == 'normal':
                raise RuntimeError('normal RPC failed')
            return SimpleNamespace(x=0, y=1, z=0)
        def point(self, *args):
            if failed_field == 'point':
                raise RuntimeError('point RPC failed')
            return SimpleNamespace(y=0)
        @property
        def area(self):
            if failed_field == 'area':
                raise RuntimeError('area RPC failed')
            return 1
    body = SimpleNamespace(faces=[Face()])
    assert hs._horizontal_planes(body) == []
    with pytest.raises(RuntimeError, match=failed_field):
        hs._horizontal_planes(body, strict=True)


@pytest.mark.parametrize("mode", ["consumed", "present", "error", "duplicate", "cross_component"])
def test_boolean_observation_uses_refreshed_tree(mode):
    from ansys_unified_mcp.products.geometry import simplify_heatsink as hs

    def body(body_id, parent_id):
        return SimpleNamespace(id=body_id, parent_component=SimpleNamespace(id=parent_id), is_alive=True)

    old_tool = body("tool", "root")
    source = body("source", "component")
    result = body("result", "component")
    current = [source, result]
    if mode == "present":
        current.append(body("tool", "root"))
    elif mode == "duplicate":
        current.append(body("result", "component"))
    elif mode == "cross_component":
        current.append(body("tool", "other"))

    def get_all_bodies():
        if mode == "error":
            raise RuntimeError("tree unavailable")
        return current

    design = SimpleNamespace(get_all_bodies=get_all_bodies)
    if mode == "consumed":
        observed = hs._verify_boolean_tree(design, [("tool", "root")], [("source", "component"), ("result", "component")])
        assert observed[("result", "component")] is result
        assert old_tool.is_alive is True
    else:
        with pytest.raises(RuntimeError, match="未知"):
            hs._verify_boolean_tree(design, [("tool", "root")], [("source", "component"), ("result", "component")])
