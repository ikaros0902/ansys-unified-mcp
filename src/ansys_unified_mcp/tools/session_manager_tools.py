# -*- coding: utf-8 -*-
"""統一跨產品 Session 管理 MCP 工具層。

將 ``connection/session_manager.py`` 的 ``AnsSessionManager``（統一連線門面）
接線為實際可呼叫的 MCP 工具。本模組僅做薄包裝：將呼叫轉送至
``session_manager`` 對應方法，再以 ``as_envelope`` 正規化回傳信封，不重新
實作任何連線邏輯。

**為何用 ``options: dict`` 而非具名參數或 ``**kwargs``**：
FastMCP 的工具簽名會被轉換為 JSON Schema 供客戶端呼叫，不支援 ``**kwargs``
（裝飾階段即拋 ``ValueError``）。四個產品的 controller 參數集合彼此互斥、
聯集起來多達十餘個（port/pid/batch/host/transport_mode/connect_timeout/
processors/cwd/ip/password/project_path/ini_timeout/key/shutdown），若展開
成具名可選參數會讓單一工具簽名充斥大量「其他產品才用得到」的無關欄位，
反而降低可讀性。改用單一 ``options`` 字典由呼叫端依 ``product`` 自行填入
對應產品的原生參數名稱，再於本層展開為關鍵字引數透傳給
``session_manager``，貼合其既有 ``**kwargs`` 委派設計。

支援產品：mechanical, geometry, fluent, optislang。
"""

from __future__ import annotations

from functools import partial
import importlib.metadata
import importlib
import os
from pathlib import Path
from typing import Any, Optional, cast

import anyio

from ansys_unified_mcp.core.pyansys_guardrails import evaluate_sdk_compatibility
from ansys_unified_mcp.shared import mcp, as_envelope as _envelope, _VISIBILITY_STATE_KEY
from ansys_unified_mcp.schemas import (
    CaptureScreenshotInput,
    SessionLifecycleInput,
    validate_flat_pydantic,
)
from ansys_unified_mcp.connection.session_manager import session_manager


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def ans_session_diagnose(product: str) -> dict:
    """Check product installation, SDK packages, and registered sessions in read-only mode.

    This tool does not start a product or change any model.
    Transport, script, model, and license status stay unknown without live probing.
    """
    normalized = product.strip().lower()
    products = {
        "mechanical": ("ANSYS_MECHANICAL", Path("aisol") / "bin" / "winx64" / "AnsysWBU.exe", "ansys-mechanical-core", "ansys.mechanical.core"),
        "geometry": ("ANSYS_SPACECLAIM_EXE", Path("scdm") / "SpaceClaim.exe", "ansys-geometry-core", "ansys.geometry.core"),
        "fluent": ("ANSYS_FLUENT", Path("fluent") / "ntbin" / "win64" / "fluent.exe", "ansys-fluent-core", "ansys.fluent.core"),
        "optislang": ("ANSYS_OPTISLANG_EXE", Path("optiSLang") / "optislang.exe", "ansys-optislang-core", "ansys.optislang.core"),
    }
    spec = products.get(normalized)
    if spec is None:
        return _envelope({"ok": False, "error": f"不支援的產品: {normalized}"})

    exe_env, exe_suffix, sdk_name, sdk_module = spec
    configured_exe = os.environ.get(exe_env)
    root_value = os.environ.get("ANSYS_ROOT")
    version = os.environ.get("ANSYS_VERSION", "").strip()
    root = Path(root_value) if root_value else None
    if root and version and root.name.lower() != f"v{version}".lower():
        root = root / f"v{version}"
    executable = Path(configured_exe) if configured_exe else (root / exe_suffix if root else None)
    install_check = {
        "status": "available" if executable and executable.is_file() else "missing_or_unconfigured",
        "path": str(executable) if executable else None,
        "selected_release": version or None,
    }

    import_error = None
    try:
        sdk_version = importlib.metadata.version(sdk_name)
        distribution_status = "installed"
        try:
            importlib.import_module(sdk_module)
            import_status = "imported"
        except Exception as exc:
            import_status = "failed"
            import_error = f"{type(exc).__name__}: {exc}"
    except importlib.metadata.PackageNotFoundError:
        distribution_status = "missing"
        sdk_version = None
        import_status = "not_attempted"
        import_error = None
    compat = evaluate_sdk_compatibility(
        normalized,
        sdk_name=sdk_name,
        sdk_version=sdk_version,
        ansys_version=version or None,
    )
    sdk_check = {
        "package": sdk_name,
        "module": sdk_module,
        "distribution_status": distribution_status,
        "import_status": import_status,
        "version": sdk_version,
        "compatibility": compat["compatibility"],
        "advisories": compat["advisories"],
    }
    if import_error:
        sdk_check["import_error"] = import_error

    try:
        registered = session_manager.status(normalized)
    except Exception as exc:
        registered = {"error": f"{type(exc).__name__}: {exc}"}

    return _envelope(
        {
            "ok": True,
            "product": normalized,
            "guardrail_warnings": compat["guardrail_warnings"],
            "checks": {
                "installation": install_check,
                "sdk": sdk_check,
                "registered_session": registered,
                "transport": {"status": "unknown", "reason": "未執行連線探測"},
                "script": {"status": "unknown", "reason": "診斷不執行宿主腳本"},
                "model": {"status": "unknown", "reason": "未讀取活動文件或分析狀態"},
                "license": {"status": "unknown", "reason": "未啟動求解器或查詢授權"},
            },
        }
    )


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True})
@validate_flat_pydantic(SessionLifecycleInput)
def ans_session_connect(product: str, options: dict[str, Any] | None = None) -> dict:
    """Connect to an active ANSYS product session.

    Pass native arguments in options for mechanical (port, pid),
    geometry or fluent (port, host, connect_timeout),
    or optislang (project_path, ini_timeout).

    Args:
        product: Target product ('mechanical', 'geometry', 'fluent', or 'optislang').
        options: Optional native controller arguments.
    """
    result = session_manager.connect(product, **(options or {}))
    return _envelope(result)


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True})
@validate_flat_pydantic(SessionLifecycleInput)
def ans_session_launch(product: str, options: dict[str, Any] | None = None) -> dict:
    """Start a new ANSYS product session through one common interface.

    Args:
        product: Target product ('mechanical', 'geometry', 'fluent', or 'optislang').
        options: Optional native controller arguments.
    """
    result = session_manager.launch(product, **(options or {}))
    return _envelope(result)


@mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True})
@validate_flat_pydantic(SessionLifecycleInput)
def ans_session_status(product: str, options: dict[str, Any] | None = None) -> dict:
    """Read the current connection status for one ANSYS product.

    Args:
        product: Target product ('mechanical', 'geometry', 'fluent', or 'optislang').
        options: Optional native status arguments.
    """
    result = session_manager.status(product, **(options or {}))
    return _envelope(result)


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True})
@validate_flat_pydantic(SessionLifecycleInput)
def ans_session_disconnect(product: str, options: dict[str, Any] | None = None) -> dict:
    """Close the active connection for one ANSYS product.

    Args:
        product: Target product ('mechanical', 'geometry', 'fluent', or 'optislang').
        options: Optional native disconnect arguments.
    """
    result = session_manager.disconnect(product, **(options or {}))
    return _envelope(result)




# 方案 D：per-session 工具可見性合法 product 域。
# common 工具恆可見 (不列入可選集)，"core" 代表僅保留通用核心工具，
# "workflow" 為跨產品高階工況域，"sound" 為聲學基準工具域。
_VALID_VISIBILITY_PRODUCTS = frozenset(
    {
        "core",
        "mechanical",
        "fluent",
        "geometry",
        "workbench",
        "optislang",
        "dpf",
        "dyna",
        "mapdl",
        "aedt",
        "icepak",
        "optics",
        "systems",
        "granta",
        "sherlock",
        "rocky",
        "motorcad",
        "aqwa",
        "chemkin",
        "sound",
        "workflow",
    }
)


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
async def ans_session_set_workspace(products: list[str] | None = None) -> dict:
    """Set the visible tool subset for the current session.

    Use this tool to limit list_tools output to selected products and common core tools.
    Pass "core" to hide all product tools and keep only common core tools visible.
    This setting affects only the current session.

    Args:
        products: List of visible product names. Valid values are "core", "workflow",
            and "sound". Other valid values are "mechanical", "fluent", "geometry",
            "workbench", "optislang", "dpf", "dyna", "mapdl", "aedt", "icepak",
            "optics", "systems", "granta", "sherlock", "rocky", "motorcad", "aqwa",
            and "chemkin". Pass None or an empty list to show all tools again.

    Returns:
        Envelope dict with {"ok": True, "visible_products": [...]} on success,
        or {"ok": False, "error": ...} if a product name is invalid.
    """
    from fastmcp.server.dependencies import get_context

    requested = [p.strip().lower() for p in (products or []) if p and p.strip()]
    invalid = [p for p in requested if p not in _VALID_VISIBILITY_PRODUCTS]
    if invalid:
        return _envelope(
            {
                "ok": False,
                "error": f"非法 product 名稱: {invalid}；合法值: {sorted(_VALID_VISIBILITY_PRODUCTS)}",
            }
        )
    try:
        ctx = get_context()
    except Exception:
        return _envelope({"ok": False, "error": "無法取得 session context (非 MCP request 期間呼叫)"})

    # 空清單 -> 清除限制 (set_state None 即解除過濾)；Context.set_state 為 async，
    # 且值必須 JSON-serializable，故存 list (非 set)
    target_val = requested if requested else None
    await ctx.set_state(_VISIBILITY_STATE_KEY, target_val)

    # 雙軌持久化：針對 in-memory Client / STDIO 等無持久 session_id 之 transport，同步寫入連線層 lifespan_context
    req_ctx = getattr(ctx, "request_context", None)
    if req_ctx is not None:
        lifespan_ctx = getattr(req_ctx, "lifespan_context", None)
        if isinstance(lifespan_ctx, dict):
            lifespan_ctx[_VISIBILITY_STATE_KEY] = target_val

    return _envelope({"ok": True, "visible_products": sorted(requested)})


@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
@validate_flat_pydantic(CaptureScreenshotInput)
async def ans_capture_screenshot(
    product: str = "mechanical",
    file_path: str = "",
    view: str = "iso",
    target_name: Optional[str] = None,
    width: int = 1920,
    height: int = 1080,
    return_image: bool = True,
    options: Optional[dict[str, Any]] = None,
) -> dict:
    """Capture a screenshot from mechanical, geometry, spaceclaim, fluent, dpf, or dyna.

    Args:
        product: Product name (mechanical, geometry, spaceclaim, fluent, dpf, dyna, or lsdyna).
        file_path: Output image path. Leave empty to use a default path under .runtime/screenshots.
        view: Camera view name (iso, front, back, top, bottom, left, right, or current).
        target_name: Optional Mechanical tree object name (for example, Total Deformation).
        width: Image width in pixels. Default is 1920.
        height: Image height in pixels. Default is 1080.
        return_image: Set True to check the image file and return its status.
        options: Optional product-specific arguments dictionary.
    """
    prod = (product or "").strip().lower()
    opts = dict(options or {})

    if prod == "mechanical":
        from ansys_unified_mcp.products.mechanical.tools import mechanical_screenshot

        return _envelope(
            await anyio.to_thread.run_sync(  # type: ignore[attr-defined]
                partial(
                    mechanical_screenshot,
                    file_path=file_path or "mechanical_screenshot.png",
                    target_name=target_name,
                    analysis_index=int(opts.get("analysis_index", 0)),
                    view=view,
                    fit=bool(opts.get("fit", True)),
                    width=width,
                    height=height,
                    background=str(opts.get("background", "white")),
                    capture_type=str(opts.get("capture_type", "image_and_legend")),
                    return_image=return_image,
                )
            )
        )

    if prod in ("geometry", "spaceclaim"):
        from ansys_unified_mcp.core.screenshot_helper import resolve_screenshot_path
        from ansys_unified_mcp.products.geometry.tools import geometry_screenshot

        target_path = file_path or str(resolve_screenshot_path("", "geometry_screenshot.png"))
        res = await geometry_screenshot(
            file_path=target_path,
            image_format=cast(Any, opts.get("image_format")),
            fit=bool(opts.get("fit", True)),
            view=view,
            bodies=cast(Any, opts.get("bodies")),
            return_image=return_image,
        )
        if hasattr(res, "structured_content") and isinstance(res.structured_content, dict):
            return _envelope(res.structured_content)
        return _envelope(res)

    if prod == "fluent":
        from ansys_unified_mcp.products.fluent.tools import fluent_screenshot

        return _envelope(
            await fluent_screenshot(
                file_path=file_path or "fluent_screenshot.png",
                view=view,
                width=width,
                height=height,
                return_image=return_image,
            )
        )

    if prod == "dpf":
        rst_path = opts.get("rst_path")
        if not rst_path:
            return _envelope({"ok": False, "error": "DPF screenshot requires options['rst_path']."})
        from ansys_unified_mcp.products.dpf.tools import dpf_screenshot

        return _envelope(
            await anyio.to_thread.run_sync(  # type: ignore[attr-defined]
                partial(
                    dpf_screenshot,
                    rst_path=str(rst_path),
                    file_path=file_path or "dpf_screenshot.png",
                    result_type=str(opts.get("result_type", "stress")),
                    copy_to_sandbox=bool(opts.get("copy_to_sandbox", True)),
                    return_image=return_image,
                )
            )
        )

    if prod in ("dyna", "lsdyna"):
        d3plot_path = opts.get("d3plot_path")
        if not d3plot_path:
            return _envelope({"ok": False, "error": "LS-DYNA screenshot requires options['d3plot_path']."})
        from ansys_unified_mcp.products.dyna.tools import dyna_screenshot

        return _envelope(
            await anyio.to_thread.run_sync(  # type: ignore[attr-defined]
                partial(
                    dyna_screenshot,
                    d3plot_path=str(d3plot_path),
                    file_path=file_path or "dyna_screenshot.png",
                    fringe_component=int(opts.get("fringe_component", 9)),
                    view=view,
                    state=int(opts.get("state", -1)),
                    dry_run=bool(opts.get("dry_run", False)),
                    timeout=float(opts.get("timeout", 120.0)),
                    return_image=return_image,
                )
            )
        )

    return _envelope(
        {
            "ok": False,
            "error": (
                f"不支援截圖的產品模組: '{product}'；"
                "支援 mechanical / geometry / spaceclaim / fluent / dpf / dyna"
            ),
        }
    )
