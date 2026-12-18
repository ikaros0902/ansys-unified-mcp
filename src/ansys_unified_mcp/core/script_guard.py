"""腳本執行前的安全檢查與審計日誌。

方案 A：偵測 + 警告 + 日誌，不阻擋執行。
在 ANSYS_MCP_SCRIPT_GUARD=strict 時升級為阻擋模式（包含純 ASCII 強制阻斷）。
結合正則快速掃描與 Python `ast.parse` 結構檢查，並對 IronPython 2.7 語法提供容錯退回。
針對無頭批次執行環境（Headless/Batch），額外提供 check_headless_boundary 防範 GUI 模態阻塞彈窗。
"""

from __future__ import annotations

import ast
import logging
import os
import re
import time
from pathlib import Path
from typing import Optional

from ansys_unified_mcp.core.paths import resolve_runtime_dir

logger = logging.getLogger(__name__)

# 高風險 import 模組黑名單
_BLOCKED_IMPORTS = {
    "subprocess", "shutil", "ctypes", "socket", "http",
    "urllib", "requests", "ftplib", "smtplib", "paramiko",
}

# os 模組中具高風險命令執行能力的符號
_DANGEROUS_OS_ATTRS = {
    "system", "popen", "execl", "execle", "execlp", "execlpe",
    "execv", "execve", "execvp", "execvpe",
    "spawnl", "spawnle", "spawnlp", "spawnlpe",
    "spawnv", "spawnve", "spawnvp", "spawnvpe",
    "fork", "kill",
}

# 高風險內建或動態屬性符號
_DANGEROUS_BUILTINS = {"eval", "exec", "compile", "__import__"}

# 高風險函式呼叫模式
_DANGEROUS_PATTERNS = [
    re.compile(r"\bos\s*\.\s*system\s*\("),
    re.compile(r"\bos\s*\.\s*popen\s*\("),
    re.compile(r"\bos\s*\.\s*exec\w*\s*\("),
    re.compile(r"\b__import__\s*\("),
    re.compile(r"\beval\s*\("),
    re.compile(r"\bexec\s*\("),
    re.compile(r"\bcompile\s*\("),
    re.compile(r"\bopen\s*\([^)]*['\"]\/etc"),  # Unix 敏感路徑
]

# 無頭環境 (Headless/Batch) 嚴禁出現之 GUI 阻塞或人機互動呼叫 (CADWorld 邊界防護)
_GUI_BLOCKING_PATTERNS = [
    re.compile(r"\bMessageBox\s*\.\s*Show\s*\("),
    re.compile(r"\bSystem\.Windows\.Forms\.MessageBox\b"),
    re.compile(r"\bctypes\.windll\.user32\.MessageBox\w*\s*\("),
    re.compile(r"(?<![.\w])input\s*\("),
    re.compile(r"(?<![.\w])raw_input\s*\("),
    re.compile(r"\bpyautogui\s*\."),
    re.compile(r"\bxdotool\b"),
    re.compile(r"\btkinter\.messagebox\b"),
]

_PY2_PRINT_RE = re.compile(r"^([ \t]*)print[ \t]+(?!\()([^\r\n]+)$", re.MULTILINE)
_PY2_EXCEPT_RE = re.compile(r"^([ \t]*except\s+[^:\r\n]+),\s*([A-Za-z_]\w*)\s*:", re.MULTILINE)

_AUDIT_LOG_DIR: Optional[Path] = None


def _audit_log_dir() -> Path:
    """Resolve script audit log directory dynamically at call time."""
    if _AUDIT_LOG_DIR is not None:
        return Path(_AUDIT_LOG_DIR)
    return Path(
        os.environ.get(
            "ANSYS_MCP_AUDIT_DIR",
            resolve_runtime_dir() / "logs" / "script_audit",
        )
    )

_IMPORT_ENV_MODE = os.environ.get("ANSYS_MCP_SCRIPT_GUARD", "warn")  # warn | strict | off
_MODE = _IMPORT_ENV_MODE


def _get_mode() -> str:
    """動態取得目前檢查模式，同時相容 monkeypatch._MODE 與環境變數切換。"""
    if _MODE != _IMPORT_ENV_MODE:
        return str(_MODE).strip().lower()
    return os.environ.get("ANSYS_MCP_SCRIPT_GUARD", _MODE).strip().lower() or "warn"


def _strip_comments(script: str) -> str:
    """去除單行註解 (# ...)，避免註解內的示範關鍵字誤傷腳本檢查。"""
    cleaned_lines = []
    for line in script.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        if "#" in line:
            parts = line.split("#", 1)
            prefix = parts[0]
            if (prefix.count('"') % 2 == 0) and (prefix.count("'") % 2 == 0):
                cleaned_lines.append(prefix)
                continue
        cleaned_lines.append(line)
    return "\n".join(cleaned_lines)


def _find_first_non_ascii(script: str) -> Optional[tuple[int, int, str, int]]:
    """尋找腳本中第一個非 ASCII 字元，回傳 (行號, 欄號, 字元, Unicode 碼位)。"""
    for line_no, line in enumerate(script.splitlines(), start=1):
        for col_no, ch in enumerate(line, start=1):
            code = ord(ch)
            if code > 127:
                return line_no, col_no, ch, code
    return None


def _dotted_name(node: ast.AST) -> str:
    """將 Attribute / Name 節點還原為點號連接名稱。"""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = _dotted_name(node.value)
        return f"{prefix}.{node.attr}" if prefix else node.attr
    return ""


def _normalize_ironpython_for_ast(script: str) -> str:
    """將常見 IronPython 2.7 / Python 2 語句正規化為可被 CPython ast.parse 解析的形式。"""
    normalized = _PY2_PRINT_RE.sub(r"\1print(\2)", script)
    normalized = _PY2_EXCEPT_RE.sub(r"\1 as \2:", normalized)
    return normalized


def _parse_ast_trees(script: str) -> list[ast.AST]:
    """解析腳本為 AST 樹清單；遇 IronPython 2.7 語法時優雅退回逐行/正規化解析。"""
    try:
        return [ast.parse(script)]
    except SyntaxError:
        pass

    normalized = _normalize_ironpython_for_ast(script)
    try:
        return [ast.parse(normalized)]
    except SyntaxError:
        pass

    # 逐行退回：防止單行 Python 2 語法（如 exec ... in ...）掩護後方惡意 AST 節點
    trees: list[ast.AST] = []
    for raw_line in normalized.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        try:
            trees.append(ast.parse(stripped))
        except SyntaxError:
            continue
    return trees


def _inspect_ast(script: str) -> tuple[list[str], bool]:
    """執行 Python AST 結構化安全檢查，回傳 (warnings, gui_blocked)。"""
    warnings: list[str] = []
    gui_blocked = False
    os_aliases: set[str] = set()
    importlib_aliases: set[str] = set()
    builtins_aliases: set[str] = {"builtins", "__builtin__"}
    dangerous_names: set[str] = set()
    gui_aliases: set[str] = set()

    trees = _parse_ast_trees(script)
    for tree in trees:
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".")[0]
                    bound_name = alias.asname or root_mod
                    if root_mod in _BLOCKED_IMPORTS:
                        warnings.append(f"High-risk import detected: {root_mod}")
                    if alias.name == "os":
                        os_aliases.add(bound_name)
                    elif alias.name == "importlib":
                        importlib_aliases.add(bound_name)
                    elif alias.name in {"builtins", "__builtin__"}:
                        builtins_aliases.add(bound_name)
                    elif alias.name in {"pyautogui", "tkinter.messagebox"}:
                        gui_aliases.add(alias.asname or alias.name)
                        gui_blocked = True
                        warnings.append(f"GUI-blocking call detected in headless script: {alias.name}")

            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                root_mod = module.split(".")[0]
                if root_mod in _BLOCKED_IMPORTS:
                    warnings.append(f"High-risk import detected: {root_mod}")
                for alias in node.names:
                    bound_name = alias.asname or alias.name
                    if module == "os" and alias.name in _DANGEROUS_OS_ATTRS:
                        warnings.append(f"Dangerous os import detected: from os import {alias.name}")
                        dangerous_names.add(bound_name)
                    elif module in {"builtins", "__builtin__"} and alias.name in (_DANGEROUS_BUILTINS | {"exec"}):
                        warnings.append(f"Dangerous builtin import detected: {alias.name}")
                        dangerous_names.add(bound_name)
                    elif module == "importlib" and alias.name == "import_module":
                        dangerous_names.add(bound_name)
                    elif (module == "tkinter" and alias.name == "messagebox") or (
                        module == "System.Windows.Forms" and alias.name == "MessageBox"
                    ):
                        gui_aliases.add(bound_name)
                        gui_blocked = True
                        warnings.append(f"GUI-blocking call detected in headless script: {module}.{alias.name}")

            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    fname = node.func.id
                    if fname in _DANGEROUS_BUILTINS or fname in dangerous_names:
                        warnings.append(f"Dangerous call pattern (AST): {fname}()")
                    elif fname in {"input", "raw_input"}:
                        gui_blocked = True
                        warnings.append(f"GUI-blocking call detected in headless script: {fname}()")
                    elif fname == "open" and node.args:
                        first = node.args[0]
                        if isinstance(first, ast.Constant) and isinstance(first.value, str):
                            if first.value.startswith("/etc"):
                                warnings.append(f"Dangerous call pattern (AST): open({first.value!r})")
                    elif fname == "getattr" and len(node.args) >= 2:
                        attr_arg = node.args[1]
                        if isinstance(attr_arg, ast.Constant) and isinstance(attr_arg.value, str):
                            if attr_arg.value in (_DANGEROUS_OS_ATTRS | _DANGEROUS_BUILTINS | {"exec", "import_module"}):
                                warnings.append(
                                    f"Dangerous dynamic attribute lookup (AST): getattr(..., {attr_arg.value!r})"
                                )

                elif isinstance(node.func, ast.Attribute):
                    dotted = _dotted_name(node.func)
                    parts = dotted.split(".") if dotted else []
                    root_name = parts[0] if parts else ""
                    attr = node.func.attr

                    if root_name in os_aliases and attr in _DANGEROUS_OS_ATTRS:
                        warnings.append(f"Dangerous call pattern (AST): {dotted}()")
                    elif root_name in importlib_aliases and attr == "import_module":
                        warnings.append(f"Dangerous dynamic import (AST): {dotted}()")
                    elif root_name in builtins_aliases and attr in (_DANGEROUS_BUILTINS | {"exec"}):
                        warnings.append(f"Dangerous call pattern (AST): {dotted}()")
                    elif (
                        dotted.endswith("MessageBox.Show")
                        or root_name == "pyautogui"
                        or dotted.startswith("tkinter.messagebox.")
                        or root_name in gui_aliases
                    ):
                        gui_blocked = True
                        warnings.append(f"GUI-blocking call detected in headless script: {dotted}()")

    return warnings, gui_blocked


def check_script(
    script: str,
    context: str = "",
    block_gui_popups: bool = False,
    *,
    check_python_ast: bool = True,
    require_ascii: Optional[bool] = None,
) -> tuple[bool, list[str]]:
    """檢查腳本安全性。回傳 (is_safe, warnings)。

    Args:
        script: 待檢查的腳本字串
        context: 調用上下文說明（記錄於日誌）
        block_gui_popups: 若為 True，一旦檢測到 GUI 模態阻塞呼叫即視為 unsafe (is_safe=False)
        check_python_ast: 是否執行 Python AST 結構檢查（APDL / cfile 等非 Python 腳本可傳 False）
        require_ascii: 是否強制阻斷非 ASCII 字元；None 時依模式決定（strict 模式阻斷，warn 模式警告）
    """
    mode = _get_mode()
    if mode == "off":
        return True, []

    warnings: list[str] = []
    seen_warnings: set[str] = set()

    def _add_warning(msg: str) -> None:
        if msg not in seen_warnings:
            seen_warnings.add(msg)
            warnings.append(msg)

    clean_code = _strip_comments(script)
    security_violation = False
    gui_blocked = False

    # 1. 檢查危險 import（正則）
    for line in clean_code.splitlines():
        stripped = line.strip()
        for mod in _BLOCKED_IMPORTS:
            if re.search(rf"\bimport\s+{mod}\b", stripped) or re.search(rf"\bfrom\s+{mod}\b", stripped):
                _add_warning(f"High-risk import detected: {mod}")
                security_violation = True

    # 2. 檢查危險函式（正則）
    for pattern in _DANGEROUS_PATTERNS:
        match = pattern.search(clean_code)
        if match:
            _add_warning(f"Dangerous call pattern: {match.group()}")
            security_violation = True

    # 3. 檢查 GUI 模態阻塞呼叫（正則）
    for pattern in _GUI_BLOCKING_PATTERNS:
        match = pattern.search(clean_code)
        if match:
            _add_warning(f"GUI-blocking call detected in headless script: {match.group()}")
            gui_blocked = True
            security_violation = True

    # 4. Python AST 結構檢查（捕捉別名 import、getattr 動態查找、from os import system 等）
    if check_python_ast:
        ast_warnings, ast_gui_blocked = _inspect_ast(script)
        for msg in ast_warnings:
            _add_warning(msg)
            security_violation = True
        if ast_gui_blocked:
            gui_blocked = True

    # 5. 非 ASCII 字元檢查（IronPython / ACT / APDL 腳本規範）
    ascii_violation_unsafe = False
    non_ascii = _find_first_non_ascii(script)
    if non_ascii is not None:
        line_no, col_no, ch, code = non_ascii
        _add_warning(
            f"Non-ASCII character {ch!r} (U+{code:04X}) found at line {line_no}:{col_no}. "
            "All ANSYS embedded scripts must use strictly ASCII characters."
        )
        enforce_ascii = require_ascii if require_ascii is not None else (mode == "strict")
        if enforce_ascii:
            ascii_violation_unsafe = True

    is_safe = (not security_violation) and (not ascii_violation_unsafe)

    if block_gui_popups and gui_blocked:
        is_safe = False

    if warnings:
        logger.warning(
            "Script guard [%s]: %d warnings in %s: %s",
            mode, len(warnings), context, "; ".join(warnings),
        )

    # 審計日誌
    _audit_log(script, context, warnings)

    if mode == "strict" and not is_safe:
        return False, warnings

    return is_safe, warnings


def check_headless_boundary(script: str, context: str = "headless") -> tuple[bool, list[str]]:
    """專為無頭執行環境設計的硬性邊界檢查。

    拒絕空腳本，並強制阻斷任何 GUI 模態彈窗、pyautogui 或使用者互動輸入。
    """
    if not script or not script.strip():
        return False, ["Empty headless script is prohibited"]

    return check_script(script, context=context, block_gui_popups=True)


def _audit_log(script: str, context: str, warnings: list[str]) -> None:
    """將腳本執行記錄寫入審計日誌。"""
    try:
        audit_dir = _audit_log_dir()
        audit_dir.mkdir(parents=True, exist_ok=True)
        ts = time.strftime("%Y%m%d_%H%M%S")
        log_file = audit_dir / f"audit_{ts}.log"
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(f"=== {time.strftime('%Y-%m-%d %H:%M:%S')} | {context} ===\n")
            if warnings:
                f.write(f"WARNINGS: {'; '.join(warnings)}\n")
            f.write(script[:2000])  # 只記前 2000 字元
            f.write("\n\n")
    except Exception:
        pass
