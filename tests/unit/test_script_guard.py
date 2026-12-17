# -*- coding: utf-8 -*-
"""Unit tests for ScriptGuard AST inspection, IronPython 2.7 tolerance, and ASCII enforcement."""

from __future__ import annotations

import pytest

from ansys_unified_mcp.core import script_guard
from ansys_unified_mcp.core.script_guard import check_headless_boundary, check_script


def test_ast_blocks_aliased_and_dynamic_execution(monkeypatch: pytest.MonkeyPatch) -> None:
    """AST inspection catches aliased imports, from-imports, getattr, importlib, and eval."""
    monkeypatch.setattr(script_guard, "_MODE", "strict")

    obfuscated_cases = [
        "import os as my_os\nmy_os.system('calc.exe')\n",
        "from os import popen as run_cmd\nrun_cmd('whoami')\n",
        "import subprocess as sp\nsp.run(['dir'])\n",
        "import importlib as il\nil.import_module('os')\n",
        "mod = __builtins__\ngetattr(mod, 'eval')('1+1')\n",
        "open('/etc/passwd', 'r').read()\n",
    ]
    for code in obfuscated_cases:
        is_safe, warnings = check_script(code, context="test.ast")
        assert is_safe is False, f"Expected AST block for: {code!r}"
        assert warnings


def test_ast_catches_gui_popups_with_aliased_import(monkeypatch: pytest.MonkeyPatch) -> None:
    """GUI blocking detection catches aliased messagebox imports when block_gui_popups=True."""
    monkeypatch.setattr(script_guard, "_MODE", "strict")
    is_safe, warnings = check_script(
        "from tkinter import messagebox as mb\nmb.showinfo('Hi', 'Done')\n",
        context="test.gui",
        block_gui_popups=True,
    )
    assert is_safe is False
    assert any("GUI-blocking" in w for w in warnings)


def test_ironpython_27_print_statement_graceful_handling(monkeypatch: pytest.MonkeyPatch) -> None:
    """IronPython 2.7 syntax must not false-fail benign scripts, yet still catch unsafe imports."""
    monkeypatch.setattr(script_guard, "_MODE", "strict")

    benign_ipy = "print 'Hello SpaceClaim'\nx = 1 + 2\n"
    is_safe, warnings = check_script(benign_ipy, context="test.ipy.ok")
    assert is_safe is True
    assert warnings == []

    unsafe_ipy = "print 'hi'\nimport os as _o\n_o.system('dir')\n"
    is_safe_bad, warnings_bad = check_script(unsafe_ipy, context="test.ipy.bad")
    assert is_safe_bad is False
    assert any("Dangerous call pattern" in w for w in warnings_bad)


def test_non_ascii_warn_vs_strict_enforcement(monkeypatch: pytest.MonkeyPatch) -> None:
    """BDD Scenario 2: non-ASCII warns in warn mode and blocks in strict mode or require_ascii=True."""
    script_with_cjk = "# 中文註解\nx = 1\n"

    monkeypatch.setattr(script_guard, "_MODE", "warn")
    is_safe_warn, warnings_warn = check_script(script_with_cjk, context="test.ascii.warn")
    assert is_safe_warn is True
    assert any("Non-ASCII" in w for w in warnings_warn)

    is_safe_req, warnings_req = check_script(
        script_with_cjk,
        context="test.ascii.explicit",
        require_ascii=True,
    )
    assert is_safe_req is False
    assert any("strictly ASCII" in w for w in warnings_req)

    monkeypatch.setattr(script_guard, "_MODE", "strict")
    is_safe_strict, warnings_strict = check_script(script_with_cjk, context="test.ascii.strict")
    assert is_safe_strict is False
    assert any("Non-ASCII" in w for w in warnings_strict)


def test_non_python_apdl_check_skips_ast_and_headless_rejects_empty() -> None:
    """APDL/TUI scripts can opt out of Python AST check; empty headless scripts fail."""
    is_safe, warnings = check_script("/PREP7\nET,1,SOLID70\n", check_python_ast=False)
    assert is_safe is True
    assert warnings == []

    empty_ok, empty_warnings = check_headless_boundary("   ")
    assert empty_ok is False
    assert empty_warnings


def test_canary_blocks_bare_exec_obfuscated_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    """Canary: bare exec(...) with obfuscated string concat is flagged in warn mode and blocked in strict mode."""
    payload = 'exec("im" + "port os; os.sys" + "tem(\'calc\')")'

    monkeypatch.setattr(script_guard, "_MODE", "warn")
    is_safe_warn, warnings_warn = check_script(payload, context="test.canary.exec.warn")
    assert is_safe_warn is False
    assert any("exec" in w for w in warnings_warn)

    monkeypatch.setattr(script_guard, "_MODE", "strict")
    is_safe_strict, warnings_strict = check_script(payload, context="test.canary.exec.strict")
    assert is_safe_strict is False
    assert any("exec" in w for w in warnings_strict)
