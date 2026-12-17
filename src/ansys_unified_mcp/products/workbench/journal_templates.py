"""Workbench 子模組共用的執行解析器、內嵌腳本與 WBJN/APDL 範本組裝工具。"""
from __future__ import annotations

import json
import sys
import textwrap
from pathlib import Path
from typing import Any, Callable

from ansys_unified_mcp.bridges import transport as _transport
from ansys_unified_mcp.core.security_middleware import security_middleware
from ansys_unified_mcp.products.workbench import controller as _default_controller

_TOOLS_MODULE = "ansys_unified_mcp.products.workbench.tools"
_DEFAULT_SEND_COMMAND = _transport.send_command
_DEFAULT_RUN_PROCESS = _transport.run_process
_DEFAULT_CONTROLLER = _default_controller


def resolve_tools_attr(name: str, getter: Callable[[], Any]) -> Any:
    """從 workbench.tools 解析測試可能覆寫的屬性，否則使用動態預設讀取器。"""
    tools_mod = sys.modules.get(_TOOLS_MODULE)
    if tools_mod is not None and name in tools_mod.__dict__:
        return tools_mod.__dict__[name]
    return getter()


def resolve_send_command() -> Callable[..., dict[str, Any]]:
    """解析目前有效的 Workbench 橋接命令傳送函式。"""
    tools_mod = sys.modules.get(_TOOLS_MODULE)
    if tools_mod is not None:
        patched = getattr(tools_mod, "_send_command", None)
        if patched is not None and patched is not _DEFAULT_SEND_COMMAND:
            return patched
    return _transport.send_command


def resolve_controller() -> Any:
    """解析目前有效的 PyWorkbench 控制器物件（保留測試 monkeypatch 相容性）。"""
    tools_mod = sys.modules.get(_TOOLS_MODULE)
    if tools_mod is not None:
        patched = getattr(tools_mod, "controller", None)
        if patched is not None and patched is not _DEFAULT_CONTROLLER:
            return patched
    return _default_controller


def resolve_workbench_command(journal_file: Path, batch: bool = True) -> list[str]:
    """組裝 RunWB2 命令參數列，並相容 tools 模組的 RUNWB2 / _workbench_command 覆寫。"""
    tools_mod = sys.modules.get(_TOOLS_MODULE)
    if tools_mod is not None and "_workbench_command" in tools_mod.__dict__:
        custom_fn = tools_mod.__dict__["_workbench_command"]
        if custom_fn is not _transport.workbench_command:
            return custom_fn(journal_file, batch=batch)
    cmd = _transport.workbench_command(journal_file, batch=batch)
    if tools_mod is not None and "RUNWB2" in tools_mod.__dict__:
        cmd = [str(tools_mod.__dict__["RUNWB2"]), *cmd[1:]]
    return cmd


def run_guarded_process(args: list[str], cwd: Path, timeout_seconds: int) -> dict[str, Any]:
    """透過統一安全中介層檢核命令與 Session 0 後執行子程序。"""
    prepared_cmd, prepared_env = security_middleware.guard_command(
        args,
        check_session=True,
        inject_headless=False,
    )
    tools_mod = sys.modules.get(_TOOLS_MODULE)
    run_fn = getattr(tools_mod, "_run_process", None) if tools_mod is not None else None
    if run_fn is not None and run_fn is not _DEFAULT_RUN_PROCESS:
        return run_fn(prepared_cmd, cwd, timeout_seconds)
    return _transport.run_process(prepared_cmd, cwd, timeout_seconds, env=prepared_env)


def build_spaceclaim_live_script(script: str, system_name: str = "") -> str:
    """組裝送往活體 SpaceClaim 視窗執行的 Workbench IronPython 腳本（純 ASCII）。"""
    return f"""import traceback

def run():
    target_system = None
    system_name = u{ascii(system_name)}
    
    if system_name:
        for s in GetAllSystems():
            if s.Name == system_name:
                target_system = s
                break
    else:
        for s in GetAllSystems():
            if s.GetContainer(ComponentName="Geometry"):
                target_system = s
                break
                
    if not target_system:
        raise RuntimeError("No system with a Geometry component was found")
        
    geometry = target_system.GetContainer(ComponentName="Geometry")
    geometry.Edit(IsSpaceClaimGeometry=True, Interactive=True)
    geometry.SendCommand(Language="Python", Command=u{ascii(script)})

try:
    run()
    print("SUCCESS")
except Exception as e:
    print("ERROR: " + str(e))
    print(traceback.format_exc())
"""


def build_mechanical_live_script(script: str, system_name: str = "", timeout_seconds: int = 120) -> str:
    """組裝透過 Workbench 橋接器執行 Mechanical ACT 並擷取輸出的腳本（純 ASCII）。"""
    act_prefix = """import sys
import traceback
import codecs
import json
import os
try:
    import __builtin__ as builtins
except:
    import builtins

class OutputCapture:
    def __init__(self):
        self.output = []
    def write(self, value):
        self.output.append(value)
    def flush(self):
        pass

capture = OutputCapture()
original_stdout = sys.stdout
status = {"ok": True, "exception": ""}
sys.stdout = capture
try:
    exec(USER_SCRIPT_LITERAL, builtins.globals())
except:
    status["ok"] = False
    status["exception"] = traceback.format_exc()
finally:
    sys.stdout = original_stdout
    status["output"] = u"".join(capture.output)
    output_path = """.replace("USER_SCRIPT_LITERAL", "u" + ascii(script))
    act_suffix = """
    with codecs.open(output_path + '.pending', 'w', 'utf-8') as output_file:
        output_file.write(u'' + json.dumps(status, ensure_ascii=True))
    os.rename(output_path + '.pending', output_path)
"""
    act_prefix = "def _run_mechanical_capture():\n" + textwrap.indent(act_prefix, "    ")
    act_suffix = textwrap.indent(act_suffix, "    ") + "\n_run_mechanical_capture()\n"
    return f"""import traceback
import os
import time
import tempfile
import codecs
import json

def run():
    target_system = None
    system_name = u{ascii(system_name)}
    for system in GetAllSystems():
        if system_name and system.Name != system_name:
            continue
        if system.GetContainer(ComponentName="Model"):
            target_system = system
            break
    if not target_system:
        raise RuntimeError("No system with a Model component was found")
    model = target_system.GetContainer(ComponentName="Model")
    model.Edit(Interactive=True)
    temp_dir = tempfile.mkdtemp(prefix="mech_out_")
    temp_file = os.path.join(temp_dir, "output.txt")
    try:
        act_source = {ascii(act_prefix)} + 'u' + json.dumps(temp_file, ensure_ascii=True) + {ascii(act_suffix)}
        builtins_expr = '(__builtins__ if __builtins__.__class__ is {{}}.__class__ else __builtins__.__dict__)'
        wrapped_script = 'exec(' + builtins_expr + '["compile"](' + json.dumps(act_source, ensure_ascii=True) + ', "<mechanical-capture>", "exec"), ' + builtins_expr + '["globals"](), {{}})'
        model.SendCommand(Language="Python", Command=wrapped_script)
        for _ in range({timeout_seconds} * 2):
            if os.path.exists(temp_file):
                with codecs.open(temp_file, 'r', 'utf-8') as output_file:
                    result = json.load(output_file)
                return result
            time.sleep(0.5)
        raise RuntimeError("Timed out waiting for Mechanical output in " + str({timeout_seconds}) + " seconds.")
    finally:
        if os.path.exists(temp_file):
            os.remove(temp_file)
        if os.path.exists(temp_file + '.pending'):
            os.remove(temp_file + '.pending')
        os.rmdir(temp_dir)

try:
    result = run()
except BaseException:
    result = {{"ok": False, "output": "", "exception": traceback.format_exc()}}
print("__MECHANICAL_RESULT__" + json.dumps(result, ensure_ascii=True))
"""


def parse_mechanical_live_result(result: Any) -> dict[str, Any]:
    """驗證並解析 execute_mechanical_script_live 的 Workbench 橋接回傳。"""
    if not isinstance(result, dict) or type(result.get("success")) is not bool:
        return {"ok": False, "error": "Invalid Workbench bridge response"}
    if result["success"] is False:
        return {"ok": False, "error": "Workbench bridge command failed"}

    marker = "__MECHANICAL_RESULT__"
    bridge_output = result.get("output")
    lines = bridge_output.splitlines() if isinstance(bridge_output, str) else []
    payloads = [line[len(marker):] for line in lines if line.startswith(marker)]
    try:
        payload = json.loads(payloads[-1]) if len(payloads) == 1 else None
    except (TypeError, ValueError):
        payload = None
    if (
        not isinstance(payload, dict)
        or type(payload.get("ok")) is not bool
        or not isinstance(payload.get("output"), str)
        or not isinstance(payload.get("exception"), str)
    ):
        return {"ok": False, "error": "Invalid Mechanical result from Workbench"}
    payload = {key: payload[key] for key in ("ok", "output", "exception")}
    if payload["ok"] and payload["exception"]:
        return {"ok": False, "error": "Invalid Mechanical result from Workbench"}
    if not payload["ok"]:
        payload["error"] = payload["exception"] or "Mechanical execution failed"
    return payload


def build_create_analysis_system_journal(
    *,
    analysis_key: str,
    candidates: list[dict[str, str]],
    geometry_file: str,
    refresh_model: bool,
    project_file: Path,
    log_file: Path,
    marker: str,
) -> str:
    """組裝建立通用 Workbench 分析系統的批次 WBJN 腳本（純 ASCII）。"""
    geometry_literal = repr(geometry_file)
    model_fallback_line = "        model = None\n"
    refresh_line = "        model.Refresh()\n" if refresh_model else ""
    return f"""# encoding: utf-8
import traceback

log = open({str(log_file)!r}, "w")

def w(message):
    log.write(str(message) + "\\n")
    log.flush()

def resolve_template(candidates):
    errors = []
    for candidate in candidates:
        name = candidate.get("template_name", "")
        solver = candidate.get("solver", "")
        try:
            if solver:
                return GetTemplate(TemplateName=name, Solver=solver), name, solver
            return GetTemplate(TemplateName=name), name, solver
        except Exception as e:
            errors.append(name + "|" + solver + "|" + str(e))
    raise RuntimeError("No matching Workbench template. Tried: " + "; ".join(errors))

try:
    Reset()
    ClearMessages()
    template, used_name, used_solver = resolve_template({json.dumps(candidates, ensure_ascii=False)})
    system = template.CreateSystem()
    if {bool(geometry_file)!r}:
        geometry = system.GetContainer(ComponentName="Geometry")
        geometry.SetFile(FilePath={geometry_literal})
    try:
        model = system.GetContainer(ComponentName="Model")
{refresh_line if refresh_model else model_fallback_line}    except Exception:
        model = None
    Save(FilePath={str(project_file)!r}, Overwrite=True)
    w("Analysis type: " + {analysis_key!r})
    w("Template: " + used_name + " (" + used_solver + ")")
    w("Project saved: " + {str(project_file)!r})
    for message in GetMessages():
        try:
            w("%s: %s" % (message.MessageType, message.Summary))
        except:
            w(str(message))
    w("{marker}")
except Exception:
    w("ERROR")
    w(traceback.format_exc())
    raise
finally:
    log.close()
"""


def build_steady_thermal_journal(
    *,
    geom_line: str,
    refresh_model: bool,
    project_file: Path,
    log_file: Path,
    marker: str,
) -> str:
    """組裝建立穩態熱分析系統的批次 WBJN 腳本（純 ASCII）。"""
    indented_geom = textwrap.indent(textwrap.dedent(geom_line), "    ") if geom_line else ""
    refresh_line = "    model.Refresh()\n" if refresh_model else ""
    return f"""# encoding: utf-8
import traceback

log = open({str(log_file)!r}, "w")

def w(message):
    log.write(str(message) + "\\n")
    log.flush()

try:
    Reset()
    ClearMessages()
    template = GetTemplate(TemplateName="Steady-State Thermal", Solver="ANSYS")
    system = template.CreateSystem()
{indented_geom}    model = system.GetContainer(ComponentName="Model")
{refresh_line}    Save(FilePath={str(project_file)!r}, Overwrite=True)
    w("Project saved: " + {str(project_file)!r})
    for message in GetMessages():
        try:
            w("%s: %s" % (message.MessageType, message.Summary))
        except:
            w(str(message))
    w("{marker}")
except Exception:
    w("ERROR")
    w(traceback.format_exc())
    raise
finally:
    log.close()
"""


def build_thermal_bar_apdl(result_txt: Path) -> str:
    """組裝熱傳導桿示範案例的 APDL 輸入檔內容（純 ASCII）。"""
    return f"""/TITLE,Workbench MCP thermal bar demo
/PREP7
ET,1,SOLID70
MP,KXX,1,45
BLOCK,0,0.1,0,0.02,0,0.02
ESIZE,0.005
VMESH,ALL
FINISH

/SOLU
ANTYPE,STATIC
NSEL,S,LOC,X,0
D,ALL,TEMP,100
NSEL,S,LOC,X,0.1
D,ALL,TEMP,20
ALLSEL,ALL
SOLVE
FINISH

/POST1
SET,LAST
ALLSEL,ALL
/OUTPUT,{str(result_txt.with_suffix('')).replace(chr(92), '/')!r},txt
PRNSOL,TEMP
/OUTPUT
FINISH
"""


def build_thermal_bar_journal(inp: Path, wbpj: Path, log_file: Path, marker: str) -> str:
    """組裝驅動熱傳導桿 APDL 示範的 WBJN 腳本（純 ASCII）。"""
    return f"""# encoding: utf-8
import traceback

log = open({str(log_file)!r}, "w")

def w(message):
    log.write(str(message) + "\\n")
    log.flush()

try:
    Reset()
    ClearMessages()
    template = GetTemplate(TemplateName="Mechanical APDL")
    system = template.CreateSystem()
    setup = system.GetContainer(ComponentName="Setup")
    setup.AddInputFile(FilePath={str(inp)!r})
    Save(FilePath={str(wbpj)!r}, Overwrite=True)
    Update()
    Save(FilePath={str(wbpj)!r}, Overwrite=True)
    w("Project saved: " + {str(wbpj)!r})
    w("{marker}")
except Exception:
    w("ERROR")
    w(traceback.format_exc())
    raise
finally:
    log.close()
"""


def parse_thermal_bar_temperatures(result_txt: Path) -> list[float]:
    """從 PRNSOL,TEMP 輸出檔萃取節點溫度清單。"""
    temp_text = result_txt.read_text(encoding="utf-8", errors="replace") if result_txt.exists() else ""
    temps: list[float] = []
    for line in temp_text.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0].isdigit():
            try:
                temps.append(float(parts[1]))
            except ValueError:
                pass
    return temps
