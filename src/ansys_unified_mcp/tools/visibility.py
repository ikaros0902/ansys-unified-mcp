# -*- coding: utf-8 -*-
"""Per-session 工具可見性 (方案 D).

在單一 all-profile FastMCP server 下，讓不同 session 依其宣告的 product 偏好
看到不同的工具子集，藉此壓低單一 session 的工具可見集 (context 占用)，同時
不需要多進程、不需要為每個 workspace mount 子 server。

掛接方式：FastMCP ``Middleware.on_list_tools`` (協議層正確掛點，涵蓋 MCP
client 的 list_tools 請求路徑)。篩選只對回傳清單取子集，不改動全域工具註冊，
也完全不碰 ``shared.ALIAS_REGISTRY`` 的別名解析鏈 (別名解析在 shared 層的
list/call/get 包裝，與本層正交)。

分類依據：工具的來源模組 (``FunctionTool.fn.__module__``)，比工具名稱前綴
精確。因 ``on_list_tools`` 階段僅拿得到協議層 Tool (無 ``fn``)，故於啟動時
以 FunctionTool 建立一次性 ``name -> product`` 權威映射，middleware 依名稱查表。
"""

from __future__ import annotations

import contextvars
from contextlib import contextmanager
import importlib
import logging
import os
from typing import Any, Iterable, Iterator, Optional, Sequence, Set

from fastmcp.server.middleware import Middleware

_VISIBILITY_LOGGER = logging.getLogger("ansys-unified-mcp.visibility")

# Active startup profile tracked for WorkspaceVisibilityMiddleware.
_ACTIVE_PROFILE: str = "core"


def set_active_profile(profile: str) -> str:
    """Record the active server startup profile."""
    global _ACTIVE_PROFILE
    normalized = (profile or "core").strip().lower() or "core"
    _ACTIVE_PROFILE = normalized
    return _ACTIVE_PROFILE


def get_active_profile() -> str:
    """Return the active server startup profile."""
    return _ACTIVE_PROFILE


# Resident core tools exposed under the default "core" profile (<= 20 tools).
CORE_RESIDENT_TOOLS: frozenset[str] = frozenset(
    {
        "check_ansys_installation",
        "ans_list_installed_versions",
        "ans_set_active_version",
        "submit_simulation_job",
        "get_simulation_status",
        "tail_simulation_log",
        "abort_simulation_job",
        "ans_session_diagnose",
        "ans_session_connect",
        "ans_session_launch",
        "ans_session_status",
        "ans_session_disconnect",
        "ans_session_set_workspace",
        "ans_capture_screenshot",
        "ans_list_domain_tools",
        "ans_call_domain_tool",
    }
)

# Product-to-module map aligned with DOMAIN_MODULE_MAP and _load_server_modules for
# lazy on-demand product loading when a session expands its workspace under "core".
PRODUCT_MODULE_MAP: dict[str, tuple[str, ...]] = {
    "mechanical": ("ansys_unified_mcp.products.mechanical.tools",),
    "fluent": ("ansys_unified_mcp.products.fluent.tools",),
    "geometry": ("ansys_unified_mcp.products.geometry.tools",),
    "workbench": ("ansys_unified_mcp.products.workbench.tools",),
    "optislang": ("ansys_unified_mcp.products.optislang.tools",),
    "dpf": ("ansys_unified_mcp.products.dpf.tools",),
    "dyna": ("ansys_unified_mcp.products.dyna.tools",),
    "mapdl": ("ansys_unified_mcp.products.mapdl.tools",),
    "aedt": ("ansys_unified_mcp.products.aedt.tools",),
    "icepak": ("ansys_unified_mcp.products.icepak.tools",),
    "optics": ("ansys_unified_mcp.products.optics.tools",),
    "systems": ("ansys_unified_mcp.products.systems.tools",),
    "granta": ("ansys_unified_mcp.products.granta.tools",),
    "sherlock": ("ansys_unified_mcp.products.sherlock.tools",),
    "rocky": ("ansys_unified_mcp.products.rocky.tools",),
    "motorcad": ("ansys_unified_mcp.products.motorcad.tools",),
    "aqwa": ("ansys_unified_mcp.products.aqwa.tools",),
    "chemkin": ("ansys_unified_mcp.products.chemkin.tools",),
    "sound": ("ansys_unified_mcp.tools.sound_tools",),
    "workflow": ("ansys_unified_mcp.tools.intent_tools",),
}


def _ensure_products_loaded(products: Iterable[str]) -> None:
    """Lazily import product tool modules requested by a session workspace."""
    for prod in products:
        modules = PRODUCT_MODULE_MAP.get(prod, ())
        for mod in modules:
            try:
                importlib.import_module(mod)
            except Exception as exc:
                _VISIBILITY_LOGGER.debug("Lazy import notice for %s (%s): %s", prod, mod, exc)

# Internal context flag allowing Meta-Router discovery to bypass default-hidden filtering.
INTERNAL_DISCOVERY_VAR: contextvars.ContextVar[bool] = contextvars.ContextVar(
    "ansys_mcp_internal_discovery",
    default=False,
)


@contextmanager
def internal_discovery() -> Iterator[None]:
    """Temporarily bypass default-hidden and workspace filtering for internal discovery."""
    token = INTERNAL_DISCOVERY_VAR.set(True)
    try:
        yield
    finally:
        INTERNAL_DISCOVERY_VAR.reset(token)

# 控制是否於頂層 list_tools 暴露離線工具 / 單模板包裝工具的環境變數。
EXPOSE_OFFLINE_TOOLS_ENV = "ANSYS_MCP_EXPOSE_OFFLINE_TOOLS"

# 預設對頂層 list_tools 隱藏的離線模組（仍可透過 ans_call_domain_tool 按需呼叫）。
DEFAULT_HIDDEN_MODULES = frozenset(
    {
        "ansys_unified_mcp.tools.docs_tools",
        "ansys_unified_mcp.tools.apikb_tools",
        "ansys_unified_mcp.tools.sound_tools",
        "ansys_unified_mcp.products.workbench.tools_batch",
        "ansys_unified_mcp.tools.intent_tools",
    }
)

# 預設對頂層 list_tools 隱藏的個別工具（含 legacy_bridge 的 demo 與單模板建立包裝；
# 不隱藏任何有狀態 session / script / project 連線工具）。
DEFAULT_HIDDEN_TOOLS = frozenset(
    {
        "create_thermal_bar_demo_live",
        "create_steady_state_thermal_system_live",
        "create_transient_thermal_system_live",
        "create_static_structural_system_live",
        "create_transient_structural_system_live",
        "create_modal_analysis_system_live",
        "create_harmonic_response_system_live",
        "create_response_spectrum_system_live",
        "create_random_vibration_system_live",
        "create_cfx_flow_system_live",
        "create_fluent_flow_system_live",
    }
)


def should_expose_offline_tools() -> bool:
    """回傳目前環境是否於頂層 list_tools 暴露預設隱藏的離線工具。"""
    return os.environ.get(EXPOSE_OFFLINE_TOOLS_ENV, "0").strip() == "1"


def is_default_hidden(tool_name: str, module: str = "") -> bool:
    """判斷工具是否屬於預設隱藏集合（依工具名或來源模組）。"""
    return tool_name in DEFAULT_HIDDEN_TOOLS or (module in DEFAULT_HIDDEN_MODULES)

# 跨域通用工具所屬的來源模組 (一律可見，不受 workspace 篩選)。
_COMMON_MODULES = frozenset(
    {
        "ansys_unified_mcp.tools.connection_tools",
        "ansys_unified_mcp.tools.docs_tools",
        "ansys_unified_mcp.tools.apikb_tools",
        "ansys_unified_mcp.tools.sentinel_tools",
        "ansys_unified_mcp.tools.session_manager_tools",
        "ansys_unified_mcp.tools.meta_router_tools",
    }
)

# 聲學基準計算工具，歸類為獨立的 "sound" 域。
_SOUND_MODULE = "ansys_unified_mcp.tools.sound_tools"

# 高階工況 workflow 工具 (跨產品編排)，歸類為獨立的 "workflow" 域。
_WORKFLOW_MODULE = "ansys_unified_mcp.tools.intent_tools"

# 通用工具恆可見的域名稱。
COMMON_PRODUCT = "common"


def product_of_module(module: str) -> str:
    """由來源模組字串判定所屬 product 域。

    回傳如 ``"mechanical"`` / ``"fluent"`` / ``"geometry"`` / ``"workbench"``
    / ``"optislang"`` / ``"dpf"`` / ``"sound"`` / ``"workflow"`` / ``"common"``。
    無法判定時一律歸為 ``common`` (從寬可見，避免誤隱藏)。
    """
    module = module or ""
    if module in _COMMON_MODULES:
        return COMMON_PRODUCT
    if module == _SOUND_MODULE:
        return "sound"
    if module == _WORKFLOW_MODULE:
        return "workflow"
    prefix = "ansys_unified_mcp.products."
    if module.startswith(prefix):
        name = module[len(prefix):].split(".", 1)[0]
        if name:
            return name
    return COMMON_PRODUCT


class WorkspaceVisibilityMiddleware(Middleware):
    """依 session 宣告的 product 偏好過濾 ``list_tools`` 回傳清單。

    - session 未宣告偏好 (state 未設或為空)：回全集 (向後相容)。
    - 已宣告：保留 ``common`` 工具與落在偏好集合內的工具。

    name->product 映射採延遲建立 (lazy)：首次 ``on_list_tools`` 時所有工具均已
    註冊完成，據當下 FunctionTool 快照建表並快取。
    """

    def __init__(self, mcp: Any, state_key: str) -> None:
        super().__init__()
        self._mcp = mcp
        self._state_key = state_key
        self._name_to_product: Optional[dict[str, str]] = None
        self._name_to_module: Optional[dict[str, str]] = None
        self._last_registry_size: int = 0

    def _ensure_map(self) -> dict[str, str]:
        """以 shared.TOOL_REGISTRY (name -> fn) 同步建立 name->product 與 name->module 映射。

        不在 ``on_list_tools`` 內 await FastMCP 的 async 取工具 API，避免 middleware
        chain 重入導致的 coroutine 處理錯誤。首次呼叫或工具數量變動時重建並快取。
        """
        try:
            from ansys_unified_mcp.shared import TOOL_REGISTRY

            current_size = len(TOOL_REGISTRY)
            if (
                self._name_to_product is None
                or self._name_to_module is None
                or current_size != self._last_registry_size
            ):
                mapping: dict[str, str] = {}
                mod_mapping: dict[str, str] = {}
                for name, fn in TOOL_REGISTRY.items():
                    module = getattr(fn, "__module__", "") or ""
                    mapping[name] = product_of_module(module)
                    mod_mapping[name] = module
                self._name_to_product = mapping
                self._name_to_module = mod_mapping
                self._last_registry_size = current_size
        except Exception:
            if self._name_to_product is None:
                self._name_to_product = {}
            if self._name_to_module is None:
                self._name_to_module = {}
        return self._name_to_product

    async def _visible_products(self, context: Any) -> Optional[Set[str]]:
        fctx = getattr(context, "fastmcp_context", None)
        if fctx is None:
            return None
        try:
            # Context.get_state 為 async，須 await；非 request 期間或未設定回 None
            products = await fctx.get_state(self._state_key)
            if products:
                return set(products)
        except Exception:
            pass

        # 連線層 Fallback (支援 in-memory Client 與無 session header 之 STDIO)
        req_ctx = getattr(fctx, "request_context", None)
        if req_ctx is not None:
            lifespan_ctx = getattr(req_ctx, "lifespan_context", None)
            if isinstance(lifespan_ctx, dict) and self._state_key in lifespan_ctx:
                val = lifespan_ctx[self._state_key]
                return set(val) if val else None

        return None

    async def on_list_tools(self, context: Any, call_next: Any) -> Sequence[Any]:
        if INTERNAL_DISCOVERY_VAR.get():
            return await call_next(context)

        visible = await self._visible_products(context)
        explicit_products = {p for p in (visible or set()) if p != "core"}

        # Under lazy profiles (e.g. "core"), import requested product modules before
        # call_next() so the provider snapshot includes newly registered tools.
        if explicit_products:
            _ensure_products_loaded(explicit_products)

        tools = await call_next(context)

        name_to_product = self._ensure_map()
        name_to_module = self._name_to_module or {}
        if any(getattr(t, "name", None) not in name_to_module for t in tools):
            self._last_registry_size = -1
            name_to_product = self._ensure_map()
            name_to_module = self._name_to_module or {}

        expose_offline = should_expose_offline_tools()
        active_profile = get_active_profile()

        def _is_hidden_for_session(tool: Any) -> bool:
            if expose_offline:
                return False
            name = getattr(tool, "name", "") or ""
            mod = name_to_module.get(name, "")
            if not is_default_hidden(name, mod):
                return False
            # Exempt sound_tools / intent_tools when the session explicitly selected them
            if mod == _SOUND_MODULE and "sound" in explicit_products:
                return False
            if mod == _WORKFLOW_MODULE and "workflow" in explicit_products:
                return False
            return True

        # Core profile (with unset or {"core"} workspace) or explicit {"core"} workspace
        # restricts top-level list_tools to CORE_RESIDENT_TOOLS, isolating any
        # dynamically loaded product modules from other sessions.
        if (active_profile == "core" and not explicit_products) or (
            visible is not None and not explicit_products
        ):
            result = []
            for t in tools:
                name = getattr(t, "name", "") or ""
                if name in CORE_RESIDENT_TOOLS:
                    result.append(t)
                elif (
                    expose_offline
                    and name_to_module.get(name, "") in DEFAULT_HIDDEN_MODULES
                    and name_to_product.get(name, COMMON_PRODUCT) == COMMON_PRODUCT
                ):
                    result.append(t)
            return result

        tools = [t for t in tools if not _is_hidden_for_session(t)]

        if not visible:
            return tools
        allowed = set(explicit_products)
        allowed.add(COMMON_PRODUCT)  # 通用工具恆可見
        # 未知名稱 (映射缺漏) 從寬保留，避免誤隱藏
        return [
            t for t in tools
            if name_to_product.get(getattr(t, "name", None), COMMON_PRODUCT) in allowed
        ]
