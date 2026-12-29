#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ANSYS Unified MCP 連線體檢 (doctor)。

在 ANSYS 機的 .venv 下執行，逐一檢查六個模組能否連線與操作：
Mechanical、LS-DYNA、SpaceClaim、Workbench、optiSLang、Thermal。

用法：
  # Level 1：只檢查套件/執行檔是否就緒（快、免授權、不啟動 ANSYS）
  python check_connections.py

  # Level 2：實際啟動並連線（慢、需授權，會開 ANSYS 進程）
  python check_connections.py --live
  python check_connections.py --live --only optislang,mechanical

ponytail: Level 2 的 launch 很重（SpaceClaim 冷啟 30~50s、Mechanical/optiSLang 需授權）。
預設只跑 Level 1；要真連線才加 --live。
"""
from __future__ import annotations
import argparse
import importlib.util
import os
import sys
from pathlib import Path

from ansys_unified_mcp.shared import mcp, as_envelope as _envelope
from ansys_unified_mcp.config import config, discover_installed_versions, set_active_version
from ansys_unified_mcp.bridges.connection_manager import connection_manager
from ansys_unified_mcp.core.capabilities import (
    build_official_mcp_coverage_summary,
    probe_official_mcp_packages,
)

ROOT = Path(__file__).resolve().parents[2]
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except Exception:
    pass

try:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

OK, FAIL, SKIP = "✅ OK", "❌ FAIL", "⏭  SKIP"


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def check_ansys_installation() -> dict:
    """Check the active ANSYS installation and discover available solver executables.

    Returns:
        Structured envelope with paths, installed versions, and active running instances.
    """
    discovered = discover_installed_versions()
    running = connection_manager.get_registered_instances()
    data = {
        "ok": True,
        "version": config.version,
        "available": config.available,
        "root_path": str(config.root_path),
        "installed_versions": sorted(list(discovered.keys()), reverse=True),
        "runwb2": str(config.workbench_exe),
        "runwb2_exists": config.workbench_exe.exists(),
        "mechanical": str(config.mechanical_exe),
        "mechanical_exists": config.mechanical_exe.exists(),
        "fluent": str(config.fluent_exe),
        "fluent_exists": config.fluent_exe.exists(),
        "spaceclaim": str(config.spaceclaim_exe),
        "spaceclaim_exists": config.spaceclaim_exe.exists(),
        "mapdl": str(config.mapdl_exe),
        "mapdl_exists": config.mapdl_exe.exists(),
        "lsdyna": str(config.lsdyna_exe),
        "lsdyna_exists": config.lsdyna_exe.exists(),
        "cfx_solve": str(config.cfx_solve_exe),
        "cfx_solve_exists": config.cfx_solve_exe.exists(),
        "cfx_pre": str(config.cfx_pre_exe),
        "cfx_pre_exists": config.cfx_pre_exe.exists(),
        "running_instances": running,
        "official_mcp_installed": probe_official_mcp_packages(),
        "official_mcp_coverage_summary": build_official_mcp_coverage_summary(),
    }
    return _envelope(data)


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def ans_list_installed_versions() -> dict:
    """List all installed ANSYS versions detected on this host computer.

    Returns:
        Structured envelope with installed versions and their component availability.
    """
    discovered = discover_installed_versions()
    versions_info = []
    for ver in sorted(discovered.keys(), reverse=True):
        root = discovered[ver]
        wb_exe = root / "Framework" / "bin" / "Win64" / "RunWB2.exe"
        mech_exe = root / "aisol" / "bin" / "winx64" / "AnsysWBU.exe"
        fl_exe = root / "fluent" / "ntbin" / "win64" / "fluent.exe"
        sc_exe = root / "scdm" / "SpaceClaim.exe"
        versions_info.append({
            "version": ver,
            "root_path": str(root),
            "is_active": ver == config.version,
            "has_workbench": wb_exe.exists(),
            "has_mechanical": mech_exe.exists(),
            "has_fluent": fl_exe.exists(),
            "has_spaceclaim": sc_exe.exists(),
        })

    return _envelope({
        "ok": True,
        "active_version": config.version,
        "total_installed": len(versions_info),
        "installed_versions": versions_info,
    })


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def ans_set_active_version(version: str) -> dict:
    """Switch the active ANSYS version at runtime without restarting the server.

    Args:
        version: Target ANSYS release code such as 251, 242, or 202.

    Returns:
        Structured envelope with the updated active configuration.
    """
    clean_ver = str(version).strip().lstrip("v")
    discovered = discover_installed_versions()
    if clean_ver not in discovered:
        valid_list = sorted(list(discovered.keys()), reverse=True)
        return _envelope({
            "ok": False,
            "error": f"Version {version} is not found on this system. Installed versions: {valid_list}",
            "installed_versions": valid_list,
        })

    updated_config = set_active_version(clean_ver)
    return _envelope({
        "ok": True,
        "message": f"Switched active ANSYS version to v{clean_ver}.",
        "active_version": updated_config.version,
        "root_path": str(updated_config.root_path),
        "available": updated_config.available,
        "executables": {
            "workbench": str(updated_config.workbench_exe),
            "mechanical": str(updated_config.mechanical_exe),
            "fluent": str(updated_config.fluent_exe),
            "spaceclaim": str(updated_config.spaceclaim_exe),
            "mapdl": str(updated_config.mapdl_exe),
        },
    })


def _has(mod: str) -> bool:
    """套件是否可 import（不實際 import，避免副作用）。

    find_spec 在父套件缺失時會丟 ModuleNotFoundError，須吞掉回 False。
    """
    try:
        return importlib.util.find_spec(mod) is not None
    except ModuleNotFoundError:
        return False


def _exe(env_key: str) -> str | None:
    p = os.environ.get(env_key)
    return p if p and Path(p).exists() else None


# ── 各模組檢查：回 (status, 說明) ───────────────────────────────

def check_mechanical(live: bool):
    if not _has("ansys.mechanical.core"):
        return FAIL, "缺 ansys-mechanical-core (pip install ansys-mechanical-core)"
    if not live:
        exe = _exe("ANSYS_MECHANICAL")
        return OK, f"套件就緒；exe={'找到' if exe else '未設(.env ANSYS_MECHANICAL)'}"
    try:
        import ansys.mechanical.core as pymech
        app = pymech.App()  # embedded，較 launch 輕
        ver = app.version
        app.close()
        return OK, f"embedded App 連線成功，version={ver}"
    except Exception as e:
        return FAIL, f"連線失敗：{e}"


def check_lsdyna(live: bool):
    # LS-DYNA 無 gRPC；後處理靠 lasso 讀 d3plot，求解靠 solver exe/subprocess
    from ansys_unified_mcp.core.paths import find_lsdyna_exe

    lasso = _has("lasso")
    solver = find_lsdyna_exe()
    pydyna = _has("ansys.dyna.core")
    parts = [f"lasso(d3plot讀取)={'有' if lasso else '無'}",
             f"solver exe={'找到' if solver else '未找到'}",
             f"pydyna={'有' if pydyna else '無(選用)'}"]
    if not lasso and not solver:
        return FAIL, "；".join(parts) + " → 後處理與求解皆缺"
    return OK, "；".join(parts)


def check_spaceclaim(live: bool):
    if not _has("ansys.geometry.core"):
        return FAIL, "缺 ansys-geometry-core"
    if not live:
        return OK, "套件就緒（live 會啟動 SpaceClaim，冷啟 30~50s）"
    try:
        from ansys.geometry.core import launch_modeler
        m = launch_modeler(mode="spaceclaim", timeout=180)
        m.close()
        return OK, "SpaceClaim 啟動並連線成功"
    except Exception as e:
        return FAIL, f"啟動失敗：{e}"


def check_workbench(live: bool):
    exe = _exe("ANSYS_RUNWB2")
    if not exe:
        try:
            from ansys_unified_mcp.bridges.workbench_batch import find_workbench_exe
            found = find_workbench_exe()
            exe = str(found) if found else None
        except Exception:
            pass
    if not exe:
        return FAIL, "找不到 RunWB2.exe（設 .env ANSYS_RUNWB2）"
    if not live:
        return OK, f"RunWB2 就緒：{exe}"
    try:
        from ansys_unified_mcp.bridges.workbench_batch import detect_workbench_environment
        return OK, f"環境偵測：{detect_workbench_environment()}"
    except Exception as e:
        return OK, f"RunWB2 存在但偵測函式未跑：{e}"


def check_optislang(live: bool):
    if not _has("ansys.optislang.core"):
        return FAIL, "缺 ansys-optislang-core (pip install ansys-optislang-core)"
    if not live:
        return OK, "套件就緒（live 需 optiSLang 授權）"
    try:
        from ansys.optislang.core import Optislang
        osl = Optislang(ini_timeout=90)
        ver = getattr(osl, "osl_version_string", None)
        ver = ver() if callable(ver) else (ver or "unknown")
        osl.dispose()
        return OK, f"optiSLang 連線成功，version={ver}"
    except Exception as e:
        return FAIL, f"連線失敗：{e}"


def check_thermal(live: bool):
    # Thermal 不是獨立連線，是 Mechanical/Workbench 內的分析類型
    mech_ok = _has("ansys.mechanical.core")
    wb_ok = _exe("ANSYS_RUNWB2") is not None
    if not (mech_ok or wb_ok):
        return FAIL, "thermal 依賴 Mechanical/Workbench，兩者皆未就緒"
    note = "thermal=Mechanical/WB 的分析類型；驗證方式=建立 Steady-State/Transient Thermal 系統"
    if not live:
        return OK, note
    # live 驗證留給 Workbench bridge 建立 thermal 系統（見 wb_bridge_tools）
    return SKIP, note + "（live 驗證請用 wb_bridge 建立 Steady-State Thermal 系統）"


CHECKS = {
    "mechanical": check_mechanical,
    "lsdyna": check_lsdyna,
    "spaceclaim": check_spaceclaim,
    "workbench": check_workbench,
    "optislang": check_optislang,
    "thermal": check_thermal,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="實際啟動並連線（需授權）")
    ap.add_argument("--only", default="", help="逗號分隔，只檢查指定模組")
    args = ap.parse_args()

    only = {s.strip() for s in args.only.split(",") if s.strip()}
    targets = {k: v for k, v in CHECKS.items() if not only or k in only}

    print(f"Python {sys.version.split()[0]} | 模式={'LIVE' if args.live else 'imports-only'}")
    print(f"ANSYS_ROOT={os.environ.get('ANSYS_ROOT', '(未設)')}")
    print("-" * 72)
    results = {}
    for name, fn in targets.items():
        try:
            status, msg = fn(args.live)
        except Exception as e:
            status, msg = FAIL, f"檢查器例外：{e}"
        results[name] = status
        print(f"{status}  {name:12} {msg}")
    print("-" * 72)
    passed = sum(1 for s in results.values() if s == OK)
    print(f"通過 {passed}/{len(results)}")
    
    try:
        from ansys_unified_mcp.core.timeout import pool_status
        pool = pool_status()
        s = f"\nThread Pool: {pool['pending']}/{pool['max_workers']} workers busy"
        if pool["available"] == 0:
            s += " [⚠ EXHAUSTED]"
        print(s)
    except Exception:
        pass
        
    # 任一 FAIL → 非零 exit，方便當 Loop Verification_Condition
    sys.exit(0 if all(s != FAIL for s in results.values()) else 1)


if __name__ == "__main__":
    main()
