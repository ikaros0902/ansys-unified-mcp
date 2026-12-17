"""統一執行期安全防護中介層 (Runtime Security Middleware)。

整合三層防護閘門供所有產品 Facade 與工具層統一呼叫：
1. ScriptGuard (`check_script`): Python AST 結構檢查、高風險模組/動態查找、GUI 彈窗與純 ASCII 檢核。
2. PermissionGate (`PermissionGate`): 反向工程與授權命令防護（白名單唯讀 `lmutil lmstat`）、路徑限制與敏感檔案阻斷。
3. InteractiveDesktopGuard (`InteractiveDesktopGuard`): Windows Session 0 隔離攔截與無頭環境變數注入。
"""

from __future__ import annotations

import inspect
import shlex
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

from ansys_unified_mcp.core.jobs.interactive_desktop_guard import (
    InteractiveDesktopGuard,
    SessionZeroExecutionError,
)
from ansys_unified_mcp.core.permission_gate import (
    PermissionGate,
    SecurityGatePermissionError,
    permission_gate as default_permission_gate,
)
from ansys_unified_mcp.core.script_guard import check_script


def _invoke_script_checker(
    checker: Callable[..., Tuple[bool, List[str]]],
    script: str,
    *,
    context: str,
    block_gui_popups: bool,
    check_python_ast: bool,
    require_ascii: Optional[bool],
) -> Tuple[bool, List[str]]:
    """相容預設 check_script 與測試替身（例如僅接收 (script, context) 的 mock）。"""
    if checker is check_script:
        return check_script(
            script,
            context=context,
            block_gui_popups=block_gui_popups,
            check_python_ast=check_python_ast,
            require_ascii=require_ascii,
        )

    try:
        sig = inspect.signature(checker)
        params = sig.parameters
        accepts_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
        kwargs: Dict[str, Any] = {}
        candidates = {
            "context": context,
            "block_gui_popups": block_gui_popups,
            "check_python_ast": check_python_ast,
            "require_ascii": require_ascii,
        }
        for key, val in candidates.items():
            if accepts_varkw or key in params:
                kwargs[key] = val
        return checker(script, **kwargs)
    except (TypeError, ValueError):
        return checker(script, context=context)


class ExecutionSecurityMiddleware:
    """整合 ScriptGuard、PermissionGate 與 InteractiveDesktopGuard 的執行期中介。"""

    def __init__(
        self,
        gate: Optional[PermissionGate] = None,
        desktop_guard: Optional[InteractiveDesktopGuard] = None,
    ) -> None:
        self.permission_gate = gate or default_permission_gate
        self.desktop_guard = desktop_guard or InteractiveDesktopGuard()

    def guard_script(
        self,
        script: str,
        *,
        context: str = "",
        block_gui_popups: bool = False,
        check_python_ast: bool = True,
        require_ascii: Optional[bool] = None,
        checker: Optional[Callable[..., Tuple[bool, List[str]]]] = None,
    ) -> Tuple[bool, List[str]]:
        """於腳本送入 ANSYS / IronPython 執行前執行靜態結構、GUI 與純 ASCII 安全檢查。"""
        target_checker = checker or check_script
        return _invoke_script_checker(
            target_checker,
            script,
            context=context,
            block_gui_popups=block_gui_popups,
            check_python_ast=check_python_ast,
            require_ascii=require_ascii,
        )

    def guard_path(
        self,
        path: Union[str, Path],
        *,
        access_type: str = "read",
        enforce_allowed_roots: bool = False,
    ) -> Path:
        """檢核路徑是否觸及敏感系統目錄、私密憑證 (.ssh/.aws) 或授權相關副檔名。"""
        if enforce_allowed_roots:
            return self.permission_gate.check_path(path, access_type=access_type)
        return self.permission_gate.check_path_restrictions(path)

    def has_headless_flags(
        self,
        command: Sequence[str],
        binary_name: Optional[str] = None,
    ) -> bool:
        """檢查命令列是否已明確提供該 ANSYS 執行檔對應之無頭靜默旗標。"""
        if not command:
            return False
        bname = (binary_name or self.desktop_guard.extract_binary_name(list(command))).lower()
        args_lower = [str(arg).strip().lower() for arg in command[1:]]

        if any(tok in bname for tok in ("ansysedt", "opticstudio")):
            has_ng = "-ng" in args_lower
            has_batch = any(
                flag in args_lower
                for flag in ("-batchsolve", "-batchextract", "-runscriptandexit")
            )
            return has_ng and has_batch

        if any(tok in bname for tok in ("runwb2", "ansyswbu", "mechanical")):
            has_interactive = "-i" in args_lower or "--interactive" in args_lower
            has_batch = "-b" in args_lower or "-batch" in args_lower
            return has_batch and not has_interactive

        if "spaceclaim" in bname:
            return any(arg in {"/headless=true", "/headless=1"} for arg in args_lower)

        return False

    def guard_command(
        self,
        command: Union[str, Sequence[str]],
        *,
        env: Optional[Dict[str, str]] = None,
        check_session: bool = True,
        session_id: Optional[int] = None,
        inject_headless: bool = False,
        allow_headless_in_session_zero: bool = False,
    ) -> Tuple[List[str], Dict[str, str]]:
        """於啟動子程序前執行 PermissionGate 與 Session 0 安全查驗並注入防護環境變數。"""
        if isinstance(command, str):
            cmd_list = shlex.split(command, posix=(sys.platform != "win32"))
        else:
            cmd_list = [str(part) for part in command]

        if not cmd_list:
            raise ValueError("Command cannot be empty")

        self.permission_gate.check_command(cmd_list)

        bname = self.desktop_guard.extract_binary_name(cmd_list)
        effective_check_session = check_session
        if (
            effective_check_session
            and allow_headless_in_session_zero
            and self.has_headless_flags(cmd_list, binary_name=bname)
        ):
            effective_check_session = False

        # 僅於 AEDT / OpticStudio 執行檔時注入預設 -ng -BatchSolve -Distributed 旗標，避免污染 SpaceClaim / MAPDL / RunWB2 命令參數
        should_inject_aedt_flags = inject_headless and (
            "ansysedt" in bname or "opticstudio" in bname
        )

        return self.desktop_guard.ensure_safe_execution(
            cmd_list,
            env=env,
            check_session=effective_check_session,
            session_id=session_id,
            inject_headless=should_inject_aedt_flags,
        )

    def guard_binary_launch(
        self,
        binary_name: str,
        *,
        requires_gui: bool = True,
        env: Optional[Dict[str, str]] = None,
        session_id: Optional[int] = None,
        has_headless_flags: bool = False,
    ) -> Dict[str, str]:
        """於啟動會話型執行檔（例如 Launch Mechanical / Workbench）前檢核權限與 Session 0。"""
        self.permission_gate.check_command([binary_name])

        if requires_gui and not has_headless_flags:
            if self.desktop_guard.is_gui_binary(binary_name):
                self.desktop_guard.validate_session(binary_name, session_id=session_id)
            else:
                sid = (
                    self.desktop_guard.get_current_session_id()
                    if session_id is None
                    else session_id
                )
                if sid == 0:
                    guidance = self.desktop_guard.get_session_zero_guidance(binary_name)
                    raise SessionZeroExecutionError(
                        binary_name=binary_name,
                        session_id=0,
                        guidance=guidance,
                    )

        return self.desktop_guard.inject_environment(env)

    @staticmethod
    def format_security_error(exc: Exception) -> Dict[str, Any]:
        """將安全閘門或 Session 0 例外轉換為標準錯誤信封與修復建議。"""
        from ansys_unified_mcp.shared import error_envelope

        if isinstance(exc, SessionZeroExecutionError):
            actions = [exc.guidance] if exc.guidance else None
            return error_envelope(
                str(exc),
                suggested_actions=actions,
                security_block="session_zero",
                binary_name=exc.binary_name,
            )

        if isinstance(exc, SecurityGatePermissionError):
            actions = [exc.remediation] if getattr(exc, "remediation", None) else None
            return error_envelope(
                str(exc),
                suggested_actions=actions,
                security_block=getattr(exc, "category", "restricted"),
            )

        return error_envelope(str(exc), security_block="security_error")


SecurityMiddleware = ExecutionSecurityMiddleware
security_middleware = ExecutionSecurityMiddleware()


__all__ = [
    "ExecutionSecurityMiddleware",
    "SecurityMiddleware",
    "security_middleware",
    "SecurityGatePermissionError",
    "SessionZeroExecutionError",
    "PermissionGate",
    "InteractiveDesktopGuard",
    "check_script",
]
