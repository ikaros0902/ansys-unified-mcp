"""驗證 Workbench 與 Mechanical 之間的腳本文字傳遞。"""

import ast
import contextlib
import io
import sys
import tempfile

import pytest

from ansys_unified_mcp.products.workbench import tools


@pytest.mark.parametrize(
    ("script", "expected"),
    [
        ("print('hello')", "hello"),
        ("print(ExtAPI)", "host context"),
        ("print(r'C:\\new\\test')", r"C:\new\test"),
        ("print(\"'''\")\nprint('user_script')", "'''\nuser_script"),
        ("print('中文')", "中文"),
        ("print('before')\nraise ValueError('bad')", "before"),
    ],
)
def test_mechanical_script_round_trip(monkeypatch, tmp_path, script, expected):
    captured = {}
    old_stdout = sys.stdout

    class Model:
        def Edit(self, Interactive):
            assert Interactive is True

        def SendCommand(self, Language, Command):
            assert Language == "Python"
            assert Command.isascii()
            ast.parse(Command)
            captured["act"] = Command
            exec(Command, {"ExtAPI": "host context"})
            assert sys.stdout is old_stdout

    class System:
        Name = "SYS"

        def GetContainer(self, ComponentName):
            assert ComponentName == "Model"
            return Model()

    def send(command, timeout, script, transport):
        assert command == "execute_script"
        assert timeout == 8.0
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            redirected = sys.stdout
            # SendCommand 應還原呼叫當時的 stdout。
            nonlocal old_stdout
            old_stdout = redirected
            exec(script, {"GetAllSystems": lambda: [System()]})
        return {"success": True, "output": output.getvalue()}

    temp_root = tmp_path / "中文資料"
    temp_root.mkdir()
    existing = temp_root / "mech_out_existing.txt"
    existing.write_text("keep", encoding="utf-8")
    monkeypatch.setattr(tempfile, "tempdir", str(temp_root))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(tools, "_send_command", send)
    monkeypatch.setattr(tools, "_format_bridge_result", lambda result: result)
    monkeypatch.setattr(tools, "_envelope", lambda result: result)
    result = tools.execute_mechanical_script_live(script, "SYS", 8)
    assert expected in result["output"]
    assert result["ok"] is ("raise ValueError" not in script)
    assert "act" in captured
    assert existing.read_text(encoding="utf-8") == "keep"
    assert list(temp_root.iterdir()) == [existing]
