import asyncio
import json
import threading

from fastmcp import Client

from ansys_unified_mcp.core.sessions import registry
from ansys_unified_mcp.products.mechanical import api, session_ops, tools
from ansys_unified_mcp.products.mechanical.facade import PRODUCT, MechanicalController


def test_connection_mcp_uses_selected_record_and_structured_status(monkeypatch):
    controller = MechanicalController()
    monkeypatch.setattr(session_ops, 'controller', controller)
    calls = []

    class Session:
        def __init__(self, name):
            self.name = name

        def run_python_script(self, script):
            calls.append(self.name)
            registry.set_current(PRODUCT, 'second')
            return json.dumps({'status': 'error', 'output': 'Script error: failure'})

    registry.put(PRODUCT, 'first', Session('first'))
    registry.put(PRODUCT, 'second', Session('second'))
    registry.set_current(PRODUCT, 'first')

    async def call():
        async with Client(tools.mcp) as client:
            return await client.call_tool('mechanical_check_connection', {})

    try:
        result = asyncio.run(call()).structured_content
        assert result['ok'] is False
        assert result['status'] == 'error'
        assert result['current'] == 'first'
        assert calls == ['first']
    finally:
        registry.drop(PRODUCT, 'first')
        registry.drop(PRODUCT, 'second')


def test_timeout_forwarding_and_lease(monkeypatch):
    controller = MechanicalController()
    monkeypatch.setattr(session_ops, 'controller', controller)
    monkeypatch.setattr(api, 'controller', controller)
    entered, finish = threading.Event(), threading.Event()

    class Session:
        def run_python_script(self, script):
            if script == 'pass':
                return ''
            entered.set()
            finish.wait(3)
            return json.dumps({'status': 'success', 'output': ''})

    registry.put(PRODUCT, 'timeout-test', Session())
    try:
        result = api._run('print(1)', timeout=0.05)
        assert result.status == 'unknown'
        assert entered.is_set()
        record, reason = registry.acquire_live(PRODUCT, 'timeout-test')
        assert record is None and reason == 'busy'
    finally:
        finish.set()
        registry.drop(PRODUCT, 'timeout-test')


def test_public_none_uses_default_timeout(monkeypatch):
    calls = []
    monkeypatch.setattr(session_ops.controller, 'run_script', lambda *args, **kwargs: calls.append(kwargs))
    session_ops.run_mechanical_script('pass')
    session_ops.run_mechanical_script('pass', None)
    session_ops.run_mechanical_script('pass', 0)
    assert calls == [{}, {}, {'timeout': 0}]
