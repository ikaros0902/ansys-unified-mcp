import json
import subprocess
from pathlib import Path

import pytest
from ansys_unified_mcp.products.workbench import tools

IPY = Path(r'C:\Program Files\ANSYS Inc\v251\commonfiles\IronPython\ipy.exe')

@pytest.mark.skipif(not IPY.exists(), reason='ANSYS IronPython unavailable')
@pytest.mark.parametrize('script,ok,output', [
    ("print('errors: 0')", True, 'errors: 0\n'),
    ("print('  x  ')", True, '  x  \n'),
    ("original_stdout = None\nprint('ok')", True, 'ok\n'),
    ("print('before')\nraise ValueError('bad')", False, 'before\n'),
    ("print(u'中文')\nprint(r'C:\\new\\test')", True, '中文\nC:\\new\\test\n'),
])
def test_ironpython_workbench_result(monkeypatch, tmp_path, script, ok, output):
    def send(command, timeout, script, transport):
        stub = '''import sys\nclass Model(object):\n def Edit(self, Interactive): pass\n def SendCommand(self, Language, Command):\n  before = sys.stdout\n  exec(Command, {})\n  assert sys.stdout is before\nclass System(object):\n Name = "SYS"\n def GetContainer(self, ComponentName): return Model()\ndef GetAllSystems(): return [System()]\n'''
        path = tmp_path / 'wb.py'
        path.write_text(stub + script, encoding='ascii')
        run = subprocess.run([str(IPY), str(path)], capture_output=True, text=True, encoding='utf-8')
        assert run.returncode == 0, run.stderr
        return {'success': True, 'output': run.stdout}
    monkeypatch.setattr(tools, '_send_command', send)
    result = tools.execute_mechanical_script_live(script, 'SYS', 8)
    assert result['ok'] is ok
    assert result['output'] == output
    if not ok:
        assert 'ValueError' in result['exception']


@pytest.mark.skipif(not IPY.exists(), reason="ANSYS IronPython unavailable")
@pytest.mark.parametrize("stub, expected", [
    ("def GetAllSystems(): return []\n", "No system"),
    ("""class Model(object):
 def Edit(self, Interactive): pass
 def SendCommand(self, Language, Command): raise RuntimeError("send failed")
class System(object):
 Name = "SYS"
 def GetContainer(self, ComponentName): return Model()
def GetAllSystems(): return [System()]
""", "send failed"),
])
def test_ironpython_workbench_failures(monkeypatch, tmp_path, stub, expected):
    def send(command, timeout, script, transport):
        path = tmp_path / "wb_failure.py"
        path.write_text(stub + script, encoding="ascii")
        run = subprocess.run([str(IPY), str(path)], capture_output=True, text=True, encoding="utf-8")
        assert run.returncode == 0, run.stderr
        return {"success": True, "output": run.stdout}

    monkeypatch.setattr(tools, "_send_command", send)
    result = tools.execute_mechanical_script_live("pass", "SYS", 8)
    assert result["ok"] is False
    assert expected in result["exception"]


def test_bridge_failure_is_failure(monkeypatch):
    monkeypatch.setattr(tools, "_send_command", lambda *args, **kwargs: {"success": False, "error": "bridge failed"})
    result = tools.execute_mechanical_script_live("pass")
    assert result["ok"] is False
    assert result["error"] == "Workbench bridge command failed"


@pytest.mark.skipif(not IPY.exists(), reason="ANSYS IronPython unavailable")
def test_ironpython_persistent_namespace(monkeypatch, tmp_path):
    scripts = []
    def send(command, timeout, script, transport):
        scripts.append(script)
        return {"success": True, "output": '__MECHANICAL_RESULT__{"ok":true,"output":"","exception":""}'}
    monkeypatch.setattr(tools, "_send_command", send)
    tools.execute_mechanical_script_live("print(capture, original_stdout, _run_mechanical_capture)\ncapture = 41\noriginal_stdout = 42\npersistent = 43\nglobals = compile = object = BaseException = 7", "SYS", 8)
    tools.execute_mechanical_script_live("print(capture, original_stdout, persistent)", "SYS", 8)
    stub = """import json
import sys
act_globals = {"capture": 10, "original_stdout": 11, "_run_mechanical_capture": 12}
class Model(object):
 def Edit(self, Interactive): pass
 def SendCommand(self, Language, Command):
  before = sys.stdout
  exec(Command, act_globals)
  assert sys.stdout is before
class System(object):
 Name = "SYS"
 def GetContainer(self, ComponentName): return Model()
def GetAllSystems(): return [System()]
"""
    path = tmp_path / "persistent.py"
    path.write_text(stub + "\n".join(scripts), encoding="ascii")
    run = subprocess.run([str(IPY), str(path)], capture_output=True, text=True, encoding="utf-8")
    assert run.returncode == 0, run.stderr
    payloads = [json.loads(line.split("__MECHANICAL_RESULT__", 1)[1]) for line in run.stdout.splitlines() if line.startswith("__MECHANICAL_RESULT__")]
    assert len(payloads) == 2
    assert all(payload["ok"] for payload in payloads)
    assert all(value in payloads[0]["output"] for value in ("10", "11", "12"))
    assert "41" in payloads[1]["output"]
    assert "42" in payloads[1]["output"]
    assert "43" in payloads[1]["output"]


@pytest.mark.parametrize("output", [None, 123, ["bad"], "secret malformed payload"])
def test_malformed_bridge_output_is_safe(monkeypatch, output):
    monkeypatch.setattr(tools, "_send_command", lambda *args, **kwargs: {"success": True, "output": output})
    result = tools.execute_mechanical_script_live("pass")
    assert result == {"ok": False, "error": "Invalid Mechanical result from Workbench"}


@pytest.mark.parametrize("result", [{"success": "false", "output": '__MECHANICAL_RESULT__{"ok":true,"output":"","exception":""}'}, {"secret": "private"}, None])
def test_invalid_bridge_status(monkeypatch, result):
    monkeypatch.setattr(tools, "_send_command", lambda *args, **kwargs: result)
    assert tools.execute_mechanical_script_live("pass") == {"ok": False, "error": "Invalid Workbench bridge response"}


def test_mechanical_script_routes_to_workbench_queue(monkeypatch):
    from ansys_unified_mcp.bridges import transport
    monkeypatch.setattr(transport.workbench_socket, "send_request", lambda *args, **kwargs: pytest.fail("Mechanical socket was used"))
    monkeypatch.setattr(transport.workbench_filequeue, "_send_command", lambda *args, **kwargs: {"success": True, "output": '__MECHANICAL_RESULT__{"ok":true,"output":"","exception":""}'})
    assert tools.execute_mechanical_script_live("pass")["ok"] is True


def test_invalid_bridge_status_through_fastmcp(monkeypatch):
    import asyncio
    from fastmcp import Client

    monkeypatch.setattr(tools, "_send_command", lambda *args, **kwargs: {"success": "false", "output": '__MECHANICAL_RESULT__{"ok":true,"output":"","exception":""}'})

    async def call():
        async with Client(tools.mcp) as client:
            return await client.call_tool("execute_mechanical_script_live", {"script": "pass"})

    response = asyncio.run(call())
    assert response.structured_content == {"ok": False, "error": "Invalid Workbench bridge response"}


def test_failed_bridge_response_does_not_leak(monkeypatch):
    monkeypatch.setattr(tools, "_send_command", lambda *args, **kwargs: {"success": False, "private": "synthetic-secret"})
    result = tools.execute_mechanical_script_live("pass")
    assert result == {"ok": False, "error": "Workbench bridge command failed"}


def test_contradictory_status_through_fastmcp(monkeypatch):
    import asyncio
    from fastmcp import Client

    monkeypatch.setattr(tools, "_send_command", lambda *args, **kwargs: {"success": True, "output": '__MECHANICAL_RESULT__{"ok":true,"output":"","exception":"synthetic-secret"}'})

    async def call():
        async with Client(tools.mcp) as client:
            return await client.call_tool("execute_mechanical_script_live", {"script": "pass"})

    response = asyncio.run(call())
    assert response.structured_content == {"ok": False, "error": "Invalid Mechanical result from Workbench"}


def test_extra_payload_fields_through_fastmcp(monkeypatch):
    import asyncio
    from fastmcp import Client

    monkeypatch.setattr(tools, "_send_command", lambda *args, **kwargs: {"success": True, "output": '__MECHANICAL_RESULT__{"ok":true,"output":"done","exception":"","private":"synthetic-secret","error":"synthetic-secret"}'})

    async def call():
        async with Client(tools.mcp) as client:
            return await client.call_tool("execute_mechanical_script_live", {"script": "pass"})

    response = asyncio.run(call())
    assert response.structured_content == {"ok": True, "output": "done", "exception": ""}
