#!/usr/bin/env python3
"""ANSYS MCP Server — Geometry call_tool 統一分派入口與相容門面。

驅動層: Geometry -> ansys-geometry-core (PyAnsys Geometry) gRPC
"""

import asyncio
import concurrent.futures
import contextvars
import json
import logging
import os
import socket
import threading
import time
from typing import Any, Callable

import anyio
from mcp.types import TextContent

from ansys_unified_mcp.core.security_middleware import (
    SecurityGatePermissionError,
    security_middleware,
)
from ansys_unified_mcp.core.sessions import registry
from ansys_unified_mcp.products.geometry.session_state import (
    DEFAULT_CONNECT_TIMEOUT,
    DEFAULT_HOST,
    active_record,
    apply_rpc_timeout,
    cleanup_late_modeler,
    endpoint_key,
    launch_lock,
    resolve_and_validate_geometry_transport,
    resolve_endpoint_key,
)
from ansys_unified_mcp.shared import as_envelope, structured_envelope

from ._geom_shared import (
    _SIMPLIFIED_PROTECT,
    _bbox_m,
    _bottom_face_by_y,
    _find_bodies_by_name,
    _make_box_from_bbox,
    _mm,
    _normalize_bbox_bounds,
    _safe_delete,
    _source_body_name,
    _suppress_hide_sources,
    compute_bbox_iou,
    compute_com_distance,
    compute_continuous_geometry_metrics,
)
from .dispatch_primitives import (
    _geom_create_block,
    _geom_create_cylinder,
    _geom_create_enclosure,
    _geom_create_sphere,
    _geom_get_bounding_box,
    _geom_get_design,
    _geom_run_script,
    _geom_sketch_and_extrude,
    _handle_primitive_tool,
)
from .dispatch_simplification import (
    _BGA_ARRAY_SCRIPT,
    _DEFEATURE_SCRIPT,
    _IMPRINT_CONTACTS_SCRIPT,
    _MIDSURFACE_SCRIPT,
    _RM_GROUP_SCRIPT,
    _SCREENSHOT_FORMATS,
    _SCREENSHOT_SCRIPT,
    _SCREENSHOT_VIEWS,
    _SUPPRESS_HIDE_SCRIPT,
    _geom_create_bga_array,
    _geom_create_hole_groups,
    _geom_defeature_features,
    _geom_imprint_contacts,
    _geom_midsurface,
    _geom_screenshot,
    _geom_suppress_hide,
    _handle_simplification_tool,
)
from .schemas import ALL_TOOLS, GEOMETRY_TOOLS
from .simplify_heatsink import (
    HEATSINK_DENSITY_PRESETS,
    SourceDeletionUncertain,
    _HS_BOTTOM_AREA_RATIO,
    _HS_CONE_MAX_HALF_ANGLE,
    _HS_EPS,
    _HS_ROOT_FILLET_M,
    _body_density,
    _comp_bodies,
    _detect_mount_holes,
    _diag_corner_cylinders,
    _face_area_m2,
    _face_extent,
    _fin_fill_rects,
    _fin_root_y,
    _format_heatsink_result,
    _geom_simplify_heatsink,
    _hole_plate_span,
    _horizontal_planes,
    _level_areas,
    _main_bottom_plane,
    _make_cylinder_body,
    _master_key,
    _q_m,
    _resolve_heatsink_groups,
    _select_screw_holes,
    _simple_heatsink_boxes,
    _simplify_heatsink_group,
    _split_by_gap,
    _verify_boolean_tree,
    _vertical_walls,
    _y_cylinders,
)
from .simplify_ram import (
    _build_ram_block,
    _geom_simplify_ram,
    _geom_simplify_ram_batch,
    _pair_by_x,
)

logger = logging.getLogger("ansys-mcp")

_active_key = contextvars.ContextVar("geometry_active_key", default=None)
_lease_handoff = contextvars.ContextVar("geometry_lease_handoff", default=None)
_launch_handoff = contextvars.ContextVar("geometry_launch_handoff", default=None)

_GEOM_LONG_LOCK = threading.Lock()
_GEOM_LONG_GRACE_S = 60.0

__all__ = [
    "ALL_TOOLS",
    "GEOMETRY_TOOLS",
    "HEATSINK_DENSITY_PRESETS",
    "SourceDeletionUncertain",
    "_BGA_ARRAY_SCRIPT",
    "_DEFEATURE_SCRIPT",
    "_GEOM_LONG_GRACE_S",
    "_GEOM_LONG_LOCK",
    "_HS_BOTTOM_AREA_RATIO",
    "_HS_CONE_MAX_HALF_ANGLE",
    "_HS_EPS",
    "_HS_ROOT_FILLET_M",
    "_IMPRINT_CONTACTS_SCRIPT",
    "_MIDSURFACE_SCRIPT",
    "_RM_GROUP_SCRIPT",
    "_SCREENSHOT_FORMATS",
    "_SCREENSHOT_SCRIPT",
    "_SCREENSHOT_VIEWS",
    "_SIMPLIFIED_PROTECT",
    "_SUPPRESS_HIDE_SCRIPT",
    "_active_key",
    "_bbox_m",
    "_body_density",
    "_bottom_face_by_y",
    "_build_ram_block",
    "_call_tool_impl",
    "_comp_bodies",
    "_detect_mount_holes",
    "_diag_corner_cylinders",
    "_face_area_m2",
    "_face_extent",
    "_fin_fill_rects",
    "_fin_root_y",
    "_find_bodies_by_name",
    "_format_heatsink_result",
    "_geom_create_bga_array",
    "_geom_create_block",
    "_geom_create_cylinder",
    "_geom_create_enclosure",
    "_geom_create_hole_groups",
    "_geom_create_sphere",
    "_geom_defeature_features",
    "_geom_get_bounding_box",
    "_geom_get_design",
    "_geom_imprint_contacts",
    "_geom_midsurface",
    "_geom_run_script",
    "_geom_screenshot",
    "_geom_simplify_heatsink",
    "_geom_simplify_ram",
    "_geom_simplify_ram_batch",
    "_geom_sketch_and_extrude",
    "_geom_suppress_hide",
    "_hole_plate_span",
    "_horizontal_planes",
    "_launch_handoff",
    "_lease_handoff",
    "_level_areas",
    "_main_bottom_plane",
    "_make_box_from_bbox",
    "_make_cylinder_body",
    "_master_key",
    "_mm",
    "_normalize_bbox_bounds",
    "_pair_by_x",
    "_q_m",
    "_resolve_heatsink_groups",
    "_run_geom_long",
    "_safe_delete",
    "_select_screw_holes",
    "_simple_heatsink_boxes",
    "_simplify_heatsink_group",
    "_source_body_name",
    "_split_by_gap",
    "_suppress_hide_sources",
    "_verify_boolean_tree",
    "_vertical_walls",
    "_y_cylinders",
    "active_record",
    "apply_rpc_timeout",
    "call_tool",
    "cleanup_late_modeler",
    "compute_bbox_iou",
    "compute_com_distance",
    "compute_continuous_geometry_metrics",
    "endpoint_key",
    "launch_lock",
    "resolve_and_validate_geometry_transport",
    "resolve_endpoint_key",
]


async def _run_geom_long(fn: Callable[[Callable[[str], None]], Any], timeout_s: float,
                         notify: Callable[[str], None] | None = None, label: str = "geometry 工作") -> dict[str, Any]:
    """於工作執行緒執行同步的長時間 geometry 工作，避免阻塞 event loop，並提供逾時與進度。"""
    if not _GEOM_LONG_LOCK.acquire(blocking=False):
        return structured_envelope(
            ok=False,
            verified=False,
            error="另一個長時間 geometry 工作仍在執行（可能是先前逾時、正在收尾者），請稍候再試",
        )
    t0 = time.monotonic()
    cancelled = threading.Event()

    def progress(msg: str) -> None:
        elapsed = time.monotonic() - t0
        if cancelled.is_set() or elapsed > timeout_s:
            raise TimeoutError(f"{label}超過逾時 {timeout_s:.0f}s，於「{msg}」前中止（已執行 {elapsed:.0f}s）")
        logger.info(f"[{label} {elapsed:6.1f}s] {msg}")
        if notify:
            try:
                notify(f"[{elapsed:.0f}s] {msg}")
            except Exception as e:
                logger.debug(f"進度回報失敗: {e}")

    record = active_record.get()
    handoff = _lease_handoff.get()
    context = contextvars.copy_context()

    def _job():
        try:
            return context.run(fn, progress)
        finally:
            _GEOM_LONG_LOCK.release()
            if record is not None and handoff is not None:
                record.lock.release()

    if handoff is not None:
        handoff[0] = True
    try:
        fut = asyncio.get_running_loop().run_in_executor(None, _job)
    except BaseException:
        if handoff is not None:
            handoff[0] = False
        _GEOM_LONG_LOCK.release()
        raise
    try:
        done, _pending = await asyncio.wait({fut}, timeout=timeout_s + _GEOM_LONG_GRACE_S)
    except asyncio.CancelledError:
        cancelled.set()
        fut.add_done_callback(lambda f: f.cancelled() or not f.exception()
                              or logger.warning(f"{label}（取消後背景收尾）: {f.exception()}"))
        raise
    if not done:
        cancelled.set()
        fut.add_done_callback(lambda f: f.cancelled() or not f.exception()
                              or logger.warning(f"{label}（逾時後背景收尾）: {f.exception()}"))
        return structured_envelope(
            ok=False,
            verified=False,
            error=(
                f"{label}逾時（>{timeout_s + _GEOM_LONG_GRACE_S:.0f}s），背景工作仍在執行，當前階段及幾何狀態未知；"
                f"已要求工作於下一個階段邊界中止；來源與替代幾何狀態尚未確認，詳見背景收尾日誌。"
                f"完成前其他長時間工作會被拒絕"
            ),
        )
    result = fut.result()
    elapsed_s = round(time.monotonic() - t0, 1)
    if isinstance(result, dict):
        return {**result, "elapsed_s": elapsed_s}
    try:
        structured = json.loads(result)
    except (TypeError, ValueError):
        structured = None
    if isinstance(structured, dict):
        structured["elapsed_s"] = elapsed_s
        return structured
    env = as_envelope(result)
    env["elapsed_s"] = elapsed_s
    if "output" in env:
        env["output"] = f"{env['output']}\n（耗時 {elapsed_s:.1f}s）"
    return env


async def _handle_geometry_launch(arguments: dict[str, Any]) -> dict[str, Any]:
    """Connect or auto-scan SpaceClaim/Discovery Modeler via PyAnsys Geometry."""
    loop = asyncio.get_event_loop()
    port = arguments.get("port")
    resolved = resolve_and_validate_geometry_transport(
        host=arguments.get("host", DEFAULT_HOST),
        port=port,
        transport_mode=arguments.get("transport_mode"),
        connect_timeout=arguments.get("connect_timeout"),
        ansys_version=arguments.get("ansys_version"),
    )
    if not resolved["ok"]:
        err_extra = (
            {"recovery_action": resolved["recovery_action"]}
            if resolved.get("recovery_action")
            else {}
        )
        return structured_envelope(
            ok=False,
            verified=False,
            error_code=resolved["error_code"],
            error=resolved["error"],
            **err_extra,
        )

    try:
        from ansys.geometry.core import Modeler
    except ImportError as exc:
        return structured_envelope(
            ok=False,
            verified=False,
            error_code="DEPENDENCY_MISSING",
            error=f"ansys-geometry-core is not installed: {exc}",
        )

    host = resolved["host"]
    transport_mode = resolved["transport_mode"]
    connect_timeout = resolved["connect_timeout"]
    raw_rpc_val = arguments.get("rpc_timeout")
    rpc_timeout = int(180 if raw_rpc_val is None else raw_rpc_val)

    def _tcp_ping(h, p):
        try:
            with socket.create_connection((h, int(p)), timeout=1.5):
                return True
        except OSError:
            return False

    async def _connect_modeler(h, p, tm, to):
        outcome = concurrent.futures.Future()
        decision = threading.Event()
        accepted = [False]

        def worker():
            modeler = None
            try:
                modeler = Modeler(host=h, port=int(p), transport_mode=tm, timeout=to)
                outcome.set_result(modeler)
            except BaseException as exc:
                outcome.set_exception(exc)
            finally:
                decision.wait()
                if not accepted[0]:
                    try:
                        cleanup_late_modeler(modeler)
                    finally:
                        launch_lock.release()

        loop.run_in_executor(None, worker)
        wrapped = asyncio.wrap_future(outcome)
        wrapped.add_done_callback(lambda done: None if done.cancelled() else done.exception())
        try:
            modeler = await asyncio.wait_for(asyncio.shield(wrapped), timeout=connect_timeout)
            accepted[0] = True
            return modeler
        except Exception:
            if outcome.done() and outcome.exception() is not None:
                accepted[0] = True
            raise
        finally:
            if not accepted[0]:
                _launch_handoff.get()[0] = True
            decision.set()

    if port is not None:
        try:
            modeler = await _connect_modeler(host, port, transport_mode, connect_timeout)
            apply_rpc_timeout(modeler, rpc_timeout)
            key = resolve_endpoint_key(host, port, transport_mode)
            try:
                registry.put("geometry", key, modeler, cache={"endpoint": endpoint_key(host, port, transport_mode)})
            except Exception:
                await anyio.to_thread.run_sync(cleanup_late_modeler, modeler)
                raise
            return structured_envelope(
                ok=True,
                verified=True,
                host=host,
                port=int(port),
                transport_mode=transport_mode,
                key=key,
                output=f"已連線 SpaceClaim ({host}:{port})",
            )
        except Exception as e:
            return structured_envelope(
                ok=False,
                verified=False,
                host=host,
                port=int(port),
                error=f"連線 SpaceClaim ({host}:{port}) 失敗: {e}",
            )

    scan_ports = [50051, 50052, 50053, 50054, 50055]
    for scan_port in scan_ports:
        key = resolve_endpoint_key(host, scan_port, transport_mode)
        if registry.record("geometry", key) is not None:
            record, reason = registry.acquire_live("geometry", key)
            if record is None:
                return structured_envelope(
                    ok=False,
                    verified=False,
                    error=f"Geometry session unavailable: {reason}",
                )
            try:
                registry.set_current("geometry", key)
                return structured_envelope(
                    ok=True,
                    verified=True,
                    host=host,
                    port=scan_port,
                    transport_mode=transport_mode,
                    key=key,
                    output=f"已連線 SpaceClaim ({host}:{scan_port})",
                )
            finally:
                record.lock.release()
        if not await anyio.to_thread.run_sync(_tcp_ping, host, scan_port):
            continue
        try:
            modeler = await _connect_modeler(host, scan_port, transport_mode, connect_timeout)
            apply_rpc_timeout(modeler, rpc_timeout)
            try:
                registry.put("geometry", key, modeler, cache={"endpoint": endpoint_key(host, scan_port, transport_mode)})
            except Exception:
                await anyio.to_thread.run_sync(cleanup_late_modeler, modeler)
                raise
            logger.info(f"Connected to SpaceClaim on port {scan_port}")
            return structured_envelope(
                ok=True,
                verified=True,
                host=host,
                port=scan_port,
                transport_mode=transport_mode,
                key=key,
                output=f"已連線 SpaceClaim ({host}:{scan_port})",
            )
        except Exception as e:
            logger.warning(f"Port {scan_port} failed: {e}")
            if _launch_handoff.get()[0]:
                return structured_envelope(
                    ok=False,
                    verified=False,
                    host=host,
                    port=scan_port,
                    error=f"連線 SpaceClaim ({host}:{scan_port}) 逾時；連線工作仍在執行。",
                )
            continue

    hint_root = os.environ.get("AWP_ROOT251") or r"<ANSYS_ROOT>\v251"
    dll_hint_path = os.path.join(hint_root, "Addins", "ApiServer", "Presentation.ApiServerAddIn.dll")
    return structured_envelope(
        ok=False,
        verified=False,
        error=(
            "未偵測到 SpaceClaim 服務（已掃描 50051-50055）。\n\n"
            "請在 SpaceClaim Script Editor 執行啟動腳本：\n"
            "  import System.Reflection, System\n"
            "  asm = System.Reflection.Assembly.LoadFrom(\n"
            f"    r'{dll_hint_path}')\n"
            "  addon = System.Activator.CreateInstance(asm.GetType('Presentation.ApiServerAddIn.ApiServerAddIn'))\n"
            "  addon.Initialize(); addon.Connect()\n"
        ),
    )


def _as_text_content(payload: Any) -> list[TextContent]:
    if isinstance(payload, dict):
        return [TextContent(type="text", text=json.dumps(payload, ensure_ascii=False))]
    return [TextContent(type="text", text=str(payload))]


async def _call_tool_impl(name: str, arguments: dict[str, Any],
                          progress: Callable[[str], None] | None = None) -> list[TextContent]:
    """Plain dispatcher invoked directly by the thin tools/ wrappers (Geometry only)."""
    result: Any = structured_envelope(ok=False, verified=False, error=f"未知工具: {name}")
    try:
        if name == "geometry_launch":
            result = await _handle_geometry_launch(arguments)
        elif name.startswith("geometry_"):
            if active_record.get() is None:
                result = structured_envelope(
                    ok=False,
                    verified=False,
                    error="Geometry 未連線，請先執行 geometry_launch",
                )
            else:
                handled = await anyio.to_thread.run_sync(
                    _handle_primitive_tool, name, arguments, _active_key.get()
                )
                if handled is None:
                    handled = await _handle_simplification_tool(name, arguments, progress, _run_geom_long)
                if handled is not None:
                    result = handled
        else:
            result = structured_envelope(ok=False, verified=False, error=f"未知工具: {name}")
    except Exception as exc:
        logger.exception(f"Tool [{name}] failed")
        result = structured_envelope(ok=False, verified=False, error=f"錯誤 [{name}]: {exc}")

    return _as_text_content(result)


async def call_tool(name: str, arguments: dict[str, Any],
                    progress: Callable[[str], None] | None = None) -> list[TextContent]:
    """固定本次操作的連線；逾時背景工作自行保留並釋放 lease。"""
    if name == "geometry_status":
        from ansys_unified_mcp.products.geometry import controller

        status_key = arguments.get("key") if isinstance(arguments, dict) else None
        return _as_text_content(controller.status(key=status_key))

    if name == "geometry_launch":
        if not launch_lock.acquire(blocking=False):
            return _as_text_content(structured_envelope(ok=False, verified=False, error="Geometry connection is busy."))
        handoff = [False]
        handoff_token = _launch_handoff.set(handoff)
        try:
            resolved = resolve_and_validate_geometry_transport(
                host=arguments.get("host", DEFAULT_HOST),
                port=arguments.get("port"),
                transport_mode=arguments.get("transport_mode"),
                connect_timeout=arguments.get("connect_timeout"),
                ansys_version=arguments.get("ansys_version"),
            )
            if not resolved["ok"]:
                err_extra = (
                    {"recovery_action": resolved["recovery_action"]}
                    if resolved.get("recovery_action")
                    else {}
                )
                return _as_text_content(
                    structured_envelope(
                        ok=False,
                        verified=False,
                        error_code=resolved["error_code"],
                        error=resolved["error"],
                        **err_extra,
                    )
                )
            port = arguments.get("port")
            eff_host = resolved["host"]
            eff_mode = resolved["transport_mode"]
            if port is not None:
                try:
                    key = resolve_endpoint_key(eff_host, port, eff_mode)
                except (TypeError, ValueError, OverflowError) as exc:
                    return _as_text_content(
                        structured_envelope(
                            ok=False,
                            verified=False,
                            error_code="INVALID_ARGUMENTS",
                            error=str(exc),
                        )
                    )
                if registry.record("geometry", key) is not None:
                    record, reason = registry.acquire_live("geometry", key)
                    if record is None:
                        return _as_text_content(structured_envelope(ok=False, verified=False, error=f"Geometry session unavailable: {reason}"))
                    try:
                        registry.set_current("geometry", key)
                        return _as_text_content(
                            structured_envelope(
                                ok=True,
                                verified=True,
                                host=eff_host,
                                port=int(port),
                                transport_mode=eff_mode,
                                key=key,
                                output=f"已連線 SpaceClaim ({eff_host}:{port})",
                            )
                        )
                    finally:
                        record.lock.release()
            result = await _call_tool_impl(name, arguments, progress)
            return _as_text_content(result) if isinstance(result, (str, dict)) else result
        finally:
            _launch_handoff.reset(handoff_token)
            if not handoff[0]:
                launch_lock.release()

    if name == "geometry_import_file" and isinstance(arguments, dict):
        raw_path = arguments.get("file_path", "")
        if not raw_path or not str(raw_path).strip():
            return _as_text_content(structured_envelope(ok=False, verified=False, error="file_path 不得為空。"))
        try:
            security_middleware.guard_path(os.path.abspath(raw_path), access_type="read")
        except SecurityGatePermissionError as exc:
            return _as_text_content(security_middleware.format_security_error(exc))

    key = registry.current_key("geometry")
    if key is None:
        return _as_text_content(structured_envelope(ok=False, verified=False, error="Geometry 未連線，請先執行 geometry_launch"))
    record, reason = registry.acquire_live("geometry", key)
    if record is None:
        return _as_text_content(structured_envelope(ok=False, verified=False, error=f"Geometry session unavailable: {reason}"))
    handoff = [False]
    record_token = active_record.set(record)
    key_token = _active_key.set(key)
    handoff_token = _lease_handoff.set(handoff)
    try:
        return await _call_tool_impl(name, arguments, progress)
    finally:
        _lease_handoff.reset(handoff_token)
        _active_key.reset(key_token)
        active_record.reset(record_token)
        if not handoff[0]:
            record.lock.release()
