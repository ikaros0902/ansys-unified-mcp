#!/usr/bin/env python3
"""ANSYS MCP Server — Fluent call_tool 分派實作。

驅動層: Fluent → ansys-fluent-core (PyFluent) gRPC

此模組由 drivers/sim_impl.py 拆分而來（原為 geometry + fluent 共用的單一檔案），
現歸位至 products/fluent/，僅保留 Fluent 相關的工具定義、全域 session 與分派邏輯。
"""

import asyncio
import json
import logging
import math
import os
import sys
import threading
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Callable

import anyio
from mcp.types import Tool, TextContent

from ansys_unified_mcp.core.security_middleware import (
    SecurityGatePermissionError,
    security_middleware,
)
from ansys_unified_mcp.shared import error_envelope, structured_envelope

# ===================================================================
# MCP-TUI 自動對映器（Skill 聯動）
# ===================================================================
map_mcp_call = None  # type: ignore[assignment]
get_mapping_report = None  # type: ignore[assignment]
reset_mapper = None  # type: ignore[assignment]

logger = logging.getLogger("ansys-mcp")

from ansys_unified_mcp.core.sessions import registry
from ansys_unified_mcp.products.fluent.facade import controller

# ---------------------------------------------------------------------------
# Global sessions (backed by SessionRegistry)
# ---------------------------------------------------------------------------
# ===================================================================
# TOOLS
# ===================================================================

FLUENT_TOOLS = [
    Tool(name="fluent_launch", description="啟動 Fluent solver 或連線現有例項",
         inputSchema={"type": "object", "properties": {
             "processors": {"type": "integer", "default": 4, "description": "啟動新例項時的處理器數量"},
             "cwd": {"type": "string", "description": "啟動新例項時的工作目錄"},
             "port": {"type": "integer", "description": "連線現有 Fluent 例項的埠號，不填則啟動新例項"},
             "ip": {"type": "string", "default": "127.0.0.1", "description": "連線現有例項的 IP 地址"},
             "password": {"type": "string", "description": "gRPC連線密碼（連線遠端/非localhost時提供）"},
             "insecure_mode": {"type": "boolean", "default": False, "description": "停用 TLS"},
             "certificates_folder": {"type": "string", "description": "TLS 憑證目錄"},
             "connect_timeout": {"type": "integer", "default": 30, "description": "連線超時時間（秒），預設30秒，超時自動中斷"}}}),
    Tool(name="fluent_read_case", description="載入 .cas 算例檔案",
         inputSchema={"type": "object", "properties": {"file_path": {"type": "string"}}, "required": ["file_path"]}),
    Tool(name="fluent_read_mesh", description="載入 .msh 網格檔案",
         inputSchema={"type": "object", "properties": {"file_path": {"type": "string"}}, "required": ["file_path"]}),
    Tool(name="fluent_set_solver", description="設定求解器（湍流模型/能量/瞬態）",
         inputSchema={"type": "object", "properties": {
             "viscous_model": {"type": "string", "enum": ["laminar", "k-epsilon", "k-omega", "sst", "spalart-allmaras"]},
             "energy": {"type": "boolean"}, "transient": {"type": "boolean"}}}),
    Tool(name="fluent_set_boundary", description="設定邊界條件",
         inputSchema={"type": "object", "properties": {
             "zone": {"type": "string"}, "bc_type": {"type": "string"}, "params": {"type": "object"}},
             "required": ["zone", "bc_type"]}),
    Tool(name="fluent_set_material", description="設定區域材料",
         inputSchema={"type": "object", "properties": {"zone": {"type": "string"}, "material": {"type": "string"}},
             "required": ["zone", "material"]}),
    Tool(name="fluent_initialize", description="初始化流場（hybrid/standard）",
         inputSchema={"type": "object", "properties": {"method": {"type": "string", "enum": ["hybrid", "standard"], "default": "hybrid"}}}),
    Tool(name="fluent_iterate", description="迭代計算",
         inputSchema={"type": "object", "properties": {"iterations": {"type": "integer", "default": 100}}, "required": ["iterations"]}),
    Tool(name="fluent_get_residuals", description="獲取殘差值", inputSchema={"type": "object", "properties": {}}),
    Tool(name="fluent_save", description="儲存 case/data",
         inputSchema={"type": "object", "properties": {"prefix": {"type": "string"}}, "required": ["prefix"]}),
    Tool(name="fluent_tui", description="執行 Fluent TUI 命令",
         inputSchema={"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}),
    Tool(name="fluent_status", description="Fluent 連線狀態", inputSchema={"type": "object", "properties": {}}),
    Tool(name="fluent_load_udf", description="載入 UDF（自動處理 Windows 磁碟機代號路徑問題，解釋並驗證成功）",
         inputSchema={"type": "object", "properties": {
             "source_file": {"type": "string", "description": "UDF 原始檔絕對路徑（如 E:/path/to/file.c）"},
             "compile": {"type": "boolean", "default": False, "description": "是否編譯（預設 False 即解釋執行）"}},
             "required": ["source_file"]}),
    Tool(name="fluent_hook_udf", description="將已載入的 UDF profile 掛鉤到邊界條件",
         inputSchema={"type": "object", "properties": {
             "zone_name": {"type": "string", "description": "邊界條件區域名稱"},
             "phase_name": {"type": "string", "default": "water", "description": "多相流相名稱"},
             "profile_name": {"type": "string", "description": "UDF profile 函式名"},
             "momentum_field": {"type": "string", "default": "mass_flux", "description": "動量場型別（mass_flux/mass_flow_rate）"}},
             "required": ["zone_name", "profile_name"]}),
    Tool(name="fluent_list_udfs", description="列出已載入的 UDF 和邊界條件掛鉤狀態",
         inputSchema={"type": "object", "properties": {
             "zone_name": {"type": "string", "description": "檢查指定區域的 UDF 掛鉤狀態（可選）"}}}),
    Tool(name="fluent_exit", description="關閉 Fluent", inputSchema={"type": "object", "properties": {}}),
    Tool(name="fluent_get_script", description="獲取當前 MCP 操作序列對應的 .jou 指令碼（Skill 聯動：自動累積 MCP→TUI 對映）",
         inputSchema={"type": "object", "properties": {}}),
    Tool(name="fluent_get_mapping_report", description="獲取 MCP 到 TUI 的完整對映報告",
         inputSchema={"type": "object", "properties": {}}),
    Tool(name="fluent_reset_mapper", description="重置 TUI 對映器（清除歷史記錄）",
         inputSchema={"type": "object", "properties": {}}),
    Tool(name="fluent_screenshot", description="擷取已連線 Fluent 圖形視窗截圖為 PNG 影像檔",
         inputSchema={"type": "object", "properties": {
             "file_path": {"type": "string", "default": "fluent_screenshot.png", "description": "輸出 PNG 影像路徑"},
             "view": {"type": "string", "default": "iso", "description": "視角名稱（如 iso, front, top, current）"},
             "width": {"type": "integer", "default": 1920, "description": "影像寬度像素"},
             "height": {"type": "integer", "default": 1080, "description": "影像高度像素"}}}),
]

ALL_TOOLS = FLUENT_TOOLS


def _extract_latest_residuals(s: Any) -> dict[str, Any]:
    """安全提取 Fluent 各方程最新殘差，防護空陣列 IndexError 與 NaN/Inf。"""
    residuals: dict[str, float] = {}
    empty_equations: list[str] = []
    non_finite: list[str] = []
    has_nan_inf = False

    monitors = getattr(getattr(s, "solution", None), "monitors", None)
    get_res = getattr(monitors, "get_residuals", None)
    if not callable(get_res):
        return {
            "residuals": residuals,
            "empty_equations": empty_equations,
            "non_finite": non_finite,
            "has_nan_inf": False,
            "available": False,
        }

    raw = get_res()
    if not isinstance(raw, Mapping):
        return {
            "residuals": residuals,
            "empty_equations": empty_equations,
            "non_finite": non_finite,
            "has_nan_inf": False,
            "available": False,
        }

    for eq, series in raw.items():
        eq_name = str(eq)
        last_val: Any
        if isinstance(series, (list, tuple)) or (
            hasattr(series, "__len__")
            and hasattr(series, "__getitem__")
            and not isinstance(series, (str, bytes, Mapping))
        ):
            if len(series) == 0:
                empty_equations.append(eq_name)
                continue
            last_val = series[-1]
        elif isinstance(series, (int, float)) and not isinstance(series, bool):
            last_val = series
        else:
            last_val = series

        try:
            num = float(last_val)
        except (TypeError, ValueError):
            text_val = str(last_val).strip().lower()
            if any(tok in text_val for tok in ("nan", "inf", "#ind", "#qnan")):
                has_nan_inf = True
                non_finite.append(eq_name)
            continue

        if not math.isfinite(num):
            has_nan_inf = True
            non_finite.append(eq_name)
            continue
        residuals[eq_name] = num

    return {
        "residuals": residuals,
        "empty_equations": empty_equations,
        "non_finite": non_finite,
        "has_nan_inf": has_nan_inf,
        "available": True,
    }


def _check_fluent_converged(s: Any, residuals: dict[str, float], has_nan_inf: bool) -> bool:
    """根據求解器回報或預設殘差門檻 (energy <= 1e-6, 其餘 <= 1e-3) 判斷是否收斂。"""
    if has_nan_inf or not residuals:
        return False

    sol = getattr(s, "solution", None)
    for owner in (sol, getattr(sol, "monitors", None)):
        fn = getattr(owner, "is_converged", None)
        if callable(fn):
            try:
                flag = fn()
                if isinstance(flag, bool):
                    return flag
            except Exception:
                pass

    for eq, val in residuals.items():
        limit = 1e-6 if ("energy" in eq.lower() or "enthalpy" in eq.lower()) else 1e-3
        if not (0.0 <= val <= limit):
            return False
    return True


def _execute_fluent_session_tool(
    name: str,
    arguments: dict[str, Any],
    s: Any,
    record: Any,
    session_key: str | None,
) -> dict[str, Any]:
    """在背景執行緒執行同步 PyFluent gRPC 操作，回傳結構化字典信封。"""
    payload: dict[str, Any] = structured_envelope(True, verified=True)
    if name == "fluent_read_case":
        case_path = str(security_middleware.guard_path(os.path.abspath(arguments["file_path"]), access_type="read"))
        s.file.read(file_type="case", file_name=case_path)
        payload = structured_envelope(
            True,
            verified=True,
            file_path=arguments["file_path"],
            output=f"已載入: {arguments['file_path']}",
        )
    elif name == "fluent_read_mesh":
        mesh_path = str(security_middleware.guard_path(os.path.abspath(arguments["file_path"]), access_type="read"))
        s.file.read(file_type="mesh", file_name=mesh_path)
        payload = structured_envelope(
            True,
            verified=True,
            file_path=arguments["file_path"],
            output=f"已載入網格: {arguments['file_path']}",
        )
    elif name == "fluent_set_solver":
        changes = []
        if "viscous_model" in arguments:
            s.setup.models.viscous.model = arguments["viscous_model"]
            changes.append(f"湍流={arguments['viscous_model']}")
        if "energy" in arguments:
            s.setup.models.energy.enabled = arguments["energy"]
            changes.append(f"能量={'on' if arguments['energy'] else 'off'}")
        if "transient" in arguments:
            s.setup.general.time = "transient" if arguments["transient"] else "steady"
            changes.append(f"求解={'瞬態' if arguments['transient'] else '穩態'}")
        msg = f"求解器: {', '.join(changes)}" if changes else "無變更"
        payload = structured_envelope(True, verified=True, changes=changes, output=msg)
    elif name == "fluent_set_boundary":
        s.setup.boundary_conditions.set_zone_type(zone_name=arguments["zone"], zone_type=arguments["bc_type"])
        for k, v in arguments.get("params", {}).items():
            try:
                s.setup.boundary_conditions.set_zone_property(zone_name=arguments["zone"], property_name=k, value=v)
            except Exception:
                s.tui.execute(f"/define/boundary-conditions/set/fluid {arguments['zone']} {k} {v}")
        payload = structured_envelope(
            True,
            verified=True,
            zone=arguments["zone"],
            bc_type=arguments["bc_type"],
            output=f"邊界 '{arguments['zone']}' → {arguments['bc_type']}",
        )
    elif name == "fluent_set_material":
        s.setup.cell_zone_conditions.set_zone_property(zone_name=arguments["zone"], property_name="material", value=arguments["material"])
        payload = structured_envelope(
            True,
            verified=True,
            zone=arguments["zone"],
            material=arguments["material"],
            output=f"區域 '{arguments['zone']}' 材料 → {arguments['material']}",
        )
    elif name == "fluent_initialize":
        m = arguments.get("method", "hybrid")
        s.solution.initialization.hybrid_initialize() if m == "hybrid" else s.solution.initialization.standard_initialize()
        payload = structured_envelope(True, verified=True, method=m, output=f"已完成 {m} 初始化")
    elif name == "fluent_iterate":
        iters = arguments["iterations"]
        s.solution.run_calculation.iterate(iter_count=iters)
        try:
            res_info = _extract_latest_residuals(s)
        except Exception as exc:
            res_info = {
                "residuals": {},
                "empty_equations": [],
                "non_finite": [],
                "has_nan_inf": False,
                "residual_error": str(exc),
            }
        residuals = res_info["residuals"]
        has_nan_inf = res_info["has_nan_inf"]
        if has_nan_inf:
            payload = error_envelope(
                f"Fluent 迭代出現 NaN/Inf 殘差: {res_info['non_finite']}",
                verified=False,
                iterations=iters,
                residuals=residuals,
                converged=False,
                is_converged=False,
                non_finite=res_info["non_finite"],
            )
        else:
            converged = _check_fluent_converged(s, residuals, has_nan_inf)
            has_residuals = len(residuals) > 0
            warnings_list = []
            if res_info["empty_equations"]:
                warnings_list.append(f"空殘差序列: {res_info['empty_equations']}")
            if res_info.get("residual_error"):
                warnings_list.append(f"無法讀取迭代殘差: {res_info['residual_error']}")
            payload = structured_envelope(
                True,
                verified=has_residuals,
                warnings=warnings_list or None,
                iterations=iters,
                residuals=residuals,
                converged=converged,
                is_converged=converged,
                empty_equations=res_info["empty_equations"],
                output=f"已完成 {iters} 步迭代 | converged={converged}",
            )
    elif name == "fluent_get_residuals":
        try:
            res_info = _extract_latest_residuals(s)
        except Exception as exc:
            return error_envelope(f"讀取殘差失敗: {exc}", verified=False)
        residuals = res_info["residuals"]
        empty_equations = res_info["empty_equations"]
        if res_info["has_nan_inf"]:
            payload = error_envelope(
                f"殘差包含 NaN/Inf: {res_info['non_finite']}",
                verified=False,
                residuals=residuals,
                has_residuals=bool(residuals),
                empty_equations=empty_equations,
                non_finite=res_info["non_finite"],
            )
        else:
            has_residuals = len(residuals) > 0
            output = ("殘差:\n" + "\n".join(f"  {eq}: {v}" for eq, v in residuals.items())) if residuals else "無資料"
            warnings_list = [f"空殘差序列已略過: {empty_equations}"] if empty_equations else None
            payload = structured_envelope(
                True,
                verified=has_residuals,
                warnings=warnings_list,
                residuals=residuals,
                has_residuals=has_residuals,
                empty_equations=empty_equations,
                output=output,
            )
    elif name == "fluent_save":
        prefix = str(security_middleware.guard_path(os.path.abspath(arguments["prefix"]), access_type="write"))
        s.file.write(file_type="case-data", file_name=prefix)
        payload = structured_envelope(
            True,
            verified=True,
            prefix=prefix,
            output=f"已儲存: {prefix}.cas/dat",
        )
    elif name == "fluent_tui":
        cmd = arguments["command"]
        is_safe, warnings = security_middleware.guard_script(
            cmd,
            context="fluent.tui",
            check_python_ast=False,
        )
        if not is_safe:
            raise SecurityGatePermissionError(
                "Script blocked by security guard: " + "; ".join(warnings),
                category="script_guard",
                remediation="Remove restricted TUI commands or review the security guard warnings before retrying.",
            )
        try:
            tui_res = s.tui.execute(cmd) or "TUI 已執行"
        except AttributeError:
            tui_res = s.scheme_eval.string_eval(f"(ti-menu-load-string \"{cmd}\")") or "TUI 已執行"
        payload = structured_envelope(True, verified=True, command=cmd, output=str(tui_res))
    elif name == "fluent_load_udf":
        src = str(security_middleware.guard_path(os.path.abspath(arguments["source_file"]), access_type="read"))
        if not os.path.exists(src):
            payload = error_envelope(f"UDF 原始檔不存在: {src}", verified=False, source_file=src)
        else:
            if arguments.get("compile"):
                cmd = f'/define/user-defined/compiled-functions compile "libudf" "{src}" "" ""'
                eval_out = s.scheme_eval.string_eval(f'(ti-menu-load-string "{cmd}")')
                if isinstance(eval_out, str) and any(
                    m in eval_out.lower() for m in ("error:", "fatal error", "cannot open", "compilation failed")
                ):
                    payload = error_envelope(
                        f"UDF 編譯失敗: {eval_out.strip()}",
                        verified=False,
                        source_file=src,
                        compiled=True,
                    )
                else:
                    payload = structured_envelope(
                        True,
                        verified=True,
                        source_file=src,
                        compiled=True,
                        output=f"UDF 已編譯: {src} (libudf)",
                    )
            else:
                cmd = f"/define/user-defined/interpreted-functions {src}"
                eval_out = s.scheme_eval.string_eval(f'(ti-menu-load-string "{cmd}")')
                s.scheme_eval.string_eval('(ti-menu-load-string "")')
                s.scheme_eval.string_eval('(ti-menu-load-string "")')
                if isinstance(eval_out, str) and any(
                    m in eval_out.lower() for m in ("error:", "fatal error", "cannot open", "parse error")
                ):
                    payload = error_envelope(
                        f"UDF 解釋失敗: {eval_out.strip()}",
                        verified=False,
                        source_file=src,
                        compiled=False,
                    )
                else:
                    payload = structured_envelope(
                        True,
                        verified=True,
                        source_file=src,
                        compiled=False,
                        output=f"UDF 已解釋: {src}",
                    )
    elif name == "fluent_hook_udf":
        zone = arguments["zone_name"]
        phase = arguments.get("phase_name", "water")
        profile = arguments["profile_name"]
        field = arguments.get("momentum_field", "mass_flux")
        bc_map = s.setup.boundary_conditions
        if hasattr(bc_map, "keys"):
            try:
                zone_keys = list(bc_map.keys())
                if isinstance(zone_keys, list) and zone not in zone_keys:
                    return error_envelope(
                        f"未找到邊界條件區域 '{zone}'",
                        verified=False,
                        zone_name=zone,
                        available_zones=[str(k) for k in zone_keys],
                    )
            except Exception:
                pass
        try:
            bc = bc_map[zone]
        except (KeyError, IndexError, TypeError, LookupError) as exc:
            return error_envelope(f"未找到邊界條件區域 '{zone}': {exc}", verified=False, zone_name=zone)
        if bc is None:
            return error_envelope(f"未找到邊界條件區域 '{zone}'", verified=False, zone_name=zone)
        st = bc.get_state()
        phase_dict = st.get("phase", {}) if isinstance(st, Mapping) else {}
        phase_keys = list(phase_dict.keys()) if isinstance(phase_dict, Mapping) else []
        matched = [k for k in phase_keys if phase.lower() in str(k).lower()]
        if not matched:
            payload = error_envelope(
                f"未找到相 '{phase}'，可用相: {phase_keys}",
                verified=False,
                zone_name=zone,
                phase_name=phase,
                available_phases=phase_keys,
            )
        else:
            pkey = matched[0]
            bc.set_state({
                "phase": {
                    pkey: {
                        "momentum": {
                            field: {
                                "option": "profile",
                                "profile_name": profile,
                                "field_name": profile,
                            }
                        }
                    }
                }
            })
            payload = structured_envelope(
                True,
                verified=True,
                zone_name=zone,
                phase_name=pkey,
                profile_name=profile,
                momentum_field=field,
                output=f"UDF '{profile}' 已掛鉤到 {zone} / {pkey} / {field}",
            )
    elif name == "fluent_list_udfs":
        zone_arg = arguments.get("zone_name")
        hooks: list[dict[str, str]] = []
        if zone_arg:
            bc_map = s.setup.boundary_conditions
            if hasattr(bc_map, "keys"):
                try:
                    zone_keys = list(bc_map.keys())
                    if isinstance(zone_keys, list) and zone_arg not in zone_keys:
                        return error_envelope(
                            f"未找到邊界條件區域 '{zone_arg}'",
                            verified=False,
                            zone_name=zone_arg,
                        )
                except Exception:
                    pass
            try:
                bc = bc_map[zone_arg]
            except (KeyError, IndexError, TypeError, LookupError) as exc:
                return error_envelope(f"未找到邊界條件區域 '{zone_arg}': {exc}", verified=False, zone_name=zone_arg)
            if bc is None:
                return error_envelope(f"未找到邊界條件區域 '{zone_arg}'", verified=False, zone_name=zone_arg)
            st = bc.get_state()
            lines = [f"區域 '{zone_arg}' UDF 掛鉤狀態:"]
            for pk, pv in st.get("phase", {}).items():
                mom = pv.get("momentum", {})
                for field_name in ["mass_flux", "mass_flow_rate"]:
                    if field_name in mom:
                        fv = mom[field_name]
                        if isinstance(fv, dict) and fv.get("option") == "profile":
                            pname = str(fv.get("profile_name", ""))
                            hooks.append({"zone": zone_arg, "phase": str(pk), "field": field_name, "profile": pname})
                            lines.append(f"  {pk}/{field_name}: profile='{pname}'")
            msg = "\n".join(lines) if len(lines) > 1 else f"區域 '{zone_arg}' 無 UDF 掛鉤"
            payload = structured_envelope(True, verified=True, zone_name=zone_arg, hooks=hooks, output=msg)
        else:
            lines = ["已載入區域及其掛鉤狀態:"]
            for zone_name in s.setup.boundary_conditions:
                try:
                    bc = s.setup.boundary_conditions[zone_name]
                    st = bc.get_state()
                    for pk, pv in st.get("phase", {}).items():
                        mom = pv.get("momentum", {})
                        for fn in ["mass_flux", "mass_flow_rate"]:
                            if fn in mom:
                                fv = mom[fn]
                                if isinstance(fv, dict) and fv.get("option") == "profile":
                                    pname = str(fv.get("profile_name", "none"))
                                    hooks.append({"zone": str(zone_name), "phase": str(pk), "field": fn, "profile": pname})
                                    lines.append(f"  {zone_name}/{pk}/{fn}: {pname}")
                except Exception:
                    pass
            msg = "\n".join(lines) if len(lines) > 1 else "無 UDF 掛鉤"
            payload = structured_envelope(True, verified=True, hooks=hooks, output=msg)
    elif name == "fluent_status":
        ver = str(s.get_fluent_version())
        payload = structured_envelope(
            True,
            verified=True,
            version=ver,
            output=f"Fluent 已連線 | 版本: {ver}",
        )
    elif name == "fluent_screenshot":
        from ansys_unified_mcp.core.screenshot_helper import resolve_screenshot_path

        out_path = resolve_screenshot_path(
            arguments.get("file_path", ""), "fluent_screenshot.png"
        )
        view = str(arguments.get("view", "iso") or "iso").strip()
        width = int(arguments.get("width", 1920) or 1920)
        height = int(arguments.get("height", 1080) or 1080)
        warnings_list: list[str] = []
        if view.lower() != "current":
            try:
                s.tui.execute(f"/views/restore-view {view}")
            except Exception as view_exc:
                warnings_list.append(f"視角套用略過: {view_exc}")
        s.tui.execute(f"/display/set/picture/x-resolution {width}")
        s.tui.execute(f"/display/set/picture/y-resolution {height}")
        s.tui.execute("/display/set/picture/driver png")
        s.tui.execute(f'/display/save-picture "{out_path.as_posix()}"')
        payload = structured_envelope(
            True,
            verified=True,
            warnings=warnings_list or None,
            product="fluent",
            file_path=str(out_path),
            view=view,
            width=width,
            height=height,
        )
    elif name == "fluent_exit":
        if record.owned:
            s.exit()
        registry.drop_if_record("fluent", session_key, record)
        payload = structured_envelope(
            True,
            verified=True,
            owned=bool(record.owned),
            output="Fluent 已關閉" if record.owned else "Fluent 已解除綁定",
        )

    # --- MCP-TUI 自動對映（Skill 聯動） ---
    if map_mcp_call:
        map_mcp_call(name, arguments)

    return payload


async def call_tool(name: str, arguments: dict[str, Any],
                    progress: Callable[[str], None] | None = None) -> list[TextContent]:
    """Plain dispatcher invoked directly by the thin tools/ wrappers (Fluent only).

    progress: 保留與 geometry 版本一致的簽名，但 Fluent 分支目前不使用階段進度回呼。
    """
    payload: dict[str, Any]
    record = None
    reason = None
    _fluent_session = None
    session_key = registry.current_key("fluent")
    if name.startswith("fluent_") and name not in {
        "fluent_launch", "fluent_get_script", "fluent_get_mapping_report", "fluent_reset_mapper"
    }:
        if session_key is not None:
            probe_fn = None if name == "fluent_exit" else controller._probe_session
            record, reason = await anyio.to_thread.run_sync(
                lambda: registry.acquire_live("fluent", session_key, probe_fn=probe_fn)
            )
        else:
            reason = "not_connected"
        if record is not None:
            _fluent_session = record.instance

    try:
        # ==================== FLUENT ====================
        if name == "fluent_launch":
            cancel = threading.Event()
            try:
                outcome = await asyncio.to_thread(controller.launch, **arguments, _cancel=cancel)
            except asyncio.CancelledError:
                with controller._pending_lock:
                    cancel.set()
                raise
            if outcome["ok"]:
                payload = structured_envelope(
                    True,
                    verified=True,
                    key=outcome["key"],
                    output=f"Fluent 已連線 ({outcome['key']})",
                )
            else:
                payload = error_envelope(
                    outcome["error"],
                    verified=False,
                    tool=name,
                )

        elif name.startswith("fluent_"):
            # --- MCP-TUI 對映器查詢工具（無需 Fluent 會話） ---
            if name == "fluent_get_script":
                if get_mapping_report:
                    payload = structured_envelope(True, verified=True, output=get_mapping_report())
                else:
                    payload = error_envelope("MCP-TUI 對映器未載入（Skill 指令碼目錄不存在）", verified=False)
            elif name == "fluent_get_mapping_report":
                if get_mapping_report:
                    payload = structured_envelope(True, verified=True, output=get_mapping_report())
                else:
                    payload = error_envelope("MCP-TUI 對映器未載入（Skill 指令碼目錄不存在）", verified=False)
            elif name == "fluent_reset_mapper":
                if reset_mapper:
                    reset_mapper()
                    payload = structured_envelope(True, verified=True, output="✓ TUI 對映器已重置")
                else:
                    payload = error_envelope("MCP-TUI 對映器未載入（Skill 指令碼目錄不存在）", verified=False)

            elif reason == "busy":
                payload = error_envelope("Fluent session is busy.", verified=False)
            elif _fluent_session is None:
                payload = error_envelope("Fluent 未連線，請先執行 fluent_launch", verified=False)
            elif name not in {"fluent_status", "fluent_exit", "fluent_tui", "fluent_screenshot"} and not hasattr(_fluent_session, "setup"):
                payload = error_envelope("此 Fluent session 不支援 solver 操作。", verified=False)
            else:
                payload = await anyio.to_thread.run_sync(
                    _execute_fluent_session_tool,
                    name,
                    arguments,
                    _fluent_session,
                    record,
                    session_key,
                )

        else:
            payload = error_envelope(f"未知工具: {name}", verified=False)

    except Exception as exc:
        logger.exception(f"Tool [{name}] failed")
        payload = error_envelope(f"{name}: {exc}", verified=False)

    finally:
        if record is not None:
            record.lock.release()

    return [TextContent(type="text", text=json.dumps(payload, ensure_ascii=False))]
