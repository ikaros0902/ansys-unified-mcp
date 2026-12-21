from __future__ import annotations
from collections.abc import Iterator, Mapping, MutableMapping
from dataclasses import dataclass, field
import functools
import inspect
import json
import os
from types import MappingProxyType
from typing import Any, Callable, Sequence, TypedDict
from fastmcp import FastMCP
from fastmcp.server.middleware import Middleware

from ansys_unified_mcp.core.data_sanitizer import sanitize_envelope_payload

INSTRUCTIONS = """You control the ANSYS Unified MCP server.
Follow these rules for all operations:

1. Health Check Rule:
Call check_ansys_installation or ans_session_diagnose before you run simulation commands.
Make sure the solver executable is available.

2. Multiple Version and Instance Rule:
Scan active instances before you connect.
If multiple ANSYS versions or instances exist, show the list to the user.
Ask the user to select the target version or instance.
Do not guess the target version.
Use ans_set_active_version to change the active version when requested.

3. Script Language Rule:
Write all internal comments in ASCII English for scripts sent to Mechanical, SpaceClaim, or Workbench.
Do not use non-ASCII characters in solver scripts.

4. Dual-Track Indicator Rule:
This server uses dual-track execution for unsupported or unlicensed solvers.
When execution_mode is benchmark_fallback, state clearly that results come from the internal benchmark engine.
Do not present benchmark approximations as official solver results.

5. Scope Convergence Rule:
Call ans_session_set_workspace to limit the visible tools for your task.
"""

mcp = FastMCP("ansys-unified-mcp", instructions=INSTRUCTIONS)

# 純字串輸出的失敗標記。
# 前段沿用 sim_tools 原有的啟發式（❌ / 錯誤 / fail / error），後段補上
# Mechanical ACT 與 HTTP 層的例外標記。偏向從寬攔截：漏報失敗（工具實際
# 失敗卻回 ok=True）比誤報失敗嚴重得多，後者僅需人工複看，前者會讓錯誤
# 在自動化流程中被無聲放行。
_ERROR_MARKERS: tuple[str, ...] = (
    "❌",
    "錯誤",
    "fail",
    "error",
    "exception:",
    "traceback",
    "system.exception",
    "script error:",
    "502 bad gateway",
    "500 internal server error",
)


def looks_like_error(text: str) -> bool:
    """判斷純文字輸出是否帶有失敗標記（供 as_envelope 判定字串輸出的成敗）。"""
    if not text or not isinstance(text, str):
        return False
    lowered = text.lower()
    return any(marker in lowered for marker in _ERROR_MARKERS)


class StructuredEnvelope(TypedDict, total=False):
    """Canonical structured envelope contract for MCP tool responses.

    - ``ok``: Overall success indicator (``partial_failure=True`` keeps ``ok=True``).
    - ``verified``: Whether post-conditions / physical measurements were verified.
    - ``partial_failure``: True when ``ok=True`` with non-fatal ``failed_items``/``warnings``.
    """

    ok: bool
    verified: bool
    partial_failure: bool
    error: str
    failed_items: list[Any]
    warnings: list[str]


def structured_envelope(
    ok: bool = True,
    *,
    verified: bool | None = None,
    partial_failure: bool = False,
    failed_items: Sequence[Any] | None = None,
    warnings: Sequence[str] | None = None,
    **extra: Any,
) -> dict[str, Any]:
    """Build a structured dict envelope conforming to the ok/verified/partial_failure contract."""
    is_partial = bool(partial_failure)
    effective_ok = True if is_partial else bool(ok)
    effective_verified = effective_ok if verified is None else bool(verified)
    env: dict[str, Any] = {
        "ok": effective_ok,
        "verified": effective_verified,
        "partial_failure": is_partial,
        **extra,
    }
    if is_partial or failed_items is not None:
        env["failed_items"] = list(failed_items or [])
    if is_partial or warnings is not None:
        env["warnings"] = list(warnings or [])
    return sanitize_envelope_payload(env)


def as_envelope(data: Any = None) -> dict:
    """
    將工具回傳值正規化為扁平信封 dict（ARCHITECTURE.md 第 3 節慣例）：

    - 成功：``{"ok": True, ...其他欄位}``（結構化工具附帶 ``verified`` / ``partial_failure``）
    - 失敗：``{"ok": False, "error": "可讀的錯誤訊息"}``

    工具層一律回傳 dict 而非 JSON 字串：FastMCP 會自行序列化，回字串等於
    雙重序列化，且會迫使呼叫端先 ``json.loads`` 才能判斷成敗，使
    ``result["ok"]`` 這類客觀驗收斷言無法成立。

    本函式容忍既有各種回傳形態，使遷移可逐檔進行：

    - dict：補齊缺少的 ``ok``（預設 True；若 ``partial_failure=True`` 則維持 True）後原樣回傳
    - str：優先嘗試解析為 JSON 物件；失敗則依 :func:`looks_like_error` 判定成敗後，
      包裝為 ``{"ok": <判定結果>, "output": <原字串>}``（Wave C 前保留給未遷移字串工具）
    - None：視為無輸出的成功，回傳 ``{"ok": True}``
    - 其他型別：包裝為 ``{"ok": True, "result": <值>}``
    """
    if data is None:
        return {"ok": True}

    if isinstance(data, dict):
        out = dict(data)
        is_partial = bool(out.get("partial_failure", False))
        if "ok" not in out:
            # 僅含 error 欄位者視為失敗；partial_failure=True 且無致命 error 視為部分成功
            out = {"ok": True if (is_partial and not out.get("error")) else not bool(out.get("error")), **out}
        else:
            out["ok"] = True if is_partial else bool(out["ok"])
        if "verified" in out:
            out["verified"] = bool(out["verified"])
        if "partial_failure" in out:
            out["partial_failure"] = is_partial
        if is_partial:
            out.setdefault("failed_items", [])
            out.setdefault("warnings", [])
        return sanitize_envelope_payload(out)

    if isinstance(data, str):
        text = data.strip()
        if text.startswith("{"):
            try:
                parsed = json.loads(text)
            except (ValueError, TypeError):
                parsed = None
            if isinstance(parsed, dict):
                return as_envelope(parsed)
        # 純文字輸出（如求解器 stdout）須偵測失敗標記，否則工具失敗會被回報為成功
        return sanitize_envelope_payload({"ok": not looks_like_error(text), "output": data})

    return sanitize_envelope_payload({"ok": True, "result": data})


def error_envelope(
    message: str,
    suggested_actions: Sequence[str] | None = None,
    *,
    verified: bool = False,
    partial_failure: bool = False,
    **extra: Any,
) -> dict:
    """建立失敗信封：``{"ok": False, "verified": False, "partial_failure": False, "error": message, ...extra}``

    遵循 mcp-builder 規範：若提供 suggested_actions，將包含可操作的下一步建議。
    """
    env: dict[str, Any] = {
        "ok": False,
        "verified": bool(verified),
        "partial_failure": bool(partial_failure),
        "error": message,
        **extra,
    }
    if suggested_actions:
        env["suggested_actions"] = list(suggested_actions)
    return sanitize_envelope_payload(env)

# Environment flag: When "1", FastMCP will register deprecated alias tools.
# By default ("0"), only canonical tools are registered for a clean, lean tool surface.
EXPOSE_ALIASES: bool = os.environ.get("ANSYS_MCP_EXPOSE_ALIASES", "0").strip() == "1"

# per-session 工具可見性 (方案 D)：session 透過此 state key 宣告其可見 product 集合。
# 未設定時 list_tools 回全集 (向後相容)。
_VISIBILITY_STATE_KEY = "ansys_visible_products"


def should_expose_aliases() -> bool:
    """判斷當前執行環境是否應向 FastMCP 暴露 deprecated alias 工具。"""
    # 優先支援顯式剪枝開關 ANSYS_MCP_PRUNE_ALIASES=1
    if os.environ.get("ANSYS_MCP_PRUNE_ALIASES", "").strip() == "1":
        return False
    env_expose = os.environ.get("ANSYS_MCP_EXPOSE_ALIASES")
    if env_expose is not None:
        return env_expose.strip() == "1"
    return EXPOSE_ALIASES


@dataclass
class _AliasRecord:
    """保存單一舊版別名與其對應 FastMCP 實例的中繼資料。"""

    mcp: FastMCP
    canonical: str
    alias: str
    desc: str
    kwargs: dict[str, Any]
    fn: Callable[..., Any]
    materialized: bool = False


def _wrap_tool_envelope(fn: Callable[..., Any]) -> Callable[..., Any]:
    """將工具函式的回傳值與例外統一正規化為標準信封 dict。"""
    if inspect.iscoroutinefunction(fn):
        @functools.wraps(fn)
        async def async_wrapper(*args: Any, **kwargs: Any) -> dict[str, Any]:
            try:
                res = await fn(*args, **kwargs)
                return as_envelope(res)
            except Exception as exc:
                return as_envelope({"ok": False, "error": str(exc)})

        return async_wrapper

    @functools.wraps(fn)
    def sync_wrapper(*args: Any, **kwargs: Any) -> dict[str, Any]:
        try:
            res = fn(*args, **kwargs)
            return as_envelope(res)
        except Exception as exc:
            return as_envelope({"ok": False, "error": str(exc)})

    return sync_wrapper


class ToolCatalog:
    """集中管理所有 MCP 工具、舊版別名對照與 FastMCP 延遲具體化。"""

    def __init__(
        self,
        base_mcp: FastMCP,
        current_mcp_getter: Callable[[], FastMCP | None],
    ) -> None:
        self._base_mcp = base_mcp
        self._current_mcp_getter = current_mcp_getter
        self._tools: dict[str, Callable[..., Any]] = {}
        self._aliases: dict[str, str] = {}
        self._canonical_to_aliases: dict[str, list[str]] = {}
        self._alias_records: list[_AliasRecord] = []

    def ensure_middleware(self, target_mcp: FastMCP) -> None:
        """確保目標 FastMCP 實例僅掛載一次 AliasRoutingMiddleware。"""
        existing = getattr(target_mcp, "middleware", ())
        if not any(isinstance(mw, AliasRoutingMiddleware) for mw in existing):
            target_mcp.add_middleware(AliasRoutingMiddleware(self, target_mcp))

    def register(
        self,
        target_mcp: FastMCP,
        fn: Callable[..., Any],
        *,
        canonical_name: str,
        aliases: Sequence[str] = (),
        description: str = "",
        wrap_envelope: bool = False,
        tool_kwargs: dict[str, Any] | None = None,
    ) -> Callable[..., Any]:
        """註冊規範工具與選用別名至 ToolCatalog 與目標 FastMCP 實例。"""
        registered_fn = _wrap_tool_envelope(fn) if wrap_envelope else fn
        kwargs_copy = dict(tool_kwargs or {})

        self.ensure_middleware(target_mcp)
        target_mcp.tool(name=canonical_name, description=description, **kwargs_copy)(registered_fn)
        self._tools[canonical_name] = registered_fn

        expose_now = should_expose_aliases()
        for alias_name in aliases:
            if not alias_name or alias_name == canonical_name:
                continue
            self._aliases[alias_name] = canonical_name
            alias_list = self._canonical_to_aliases.setdefault(canonical_name, [])
            if alias_name not in alias_list:
                alias_list.append(alias_name)
            self._tools[alias_name] = registered_fn

            alias_desc = f"[DEPRECATED ALIAS for {canonical_name}] {description}".strip()
            record = _AliasRecord(
                mcp=target_mcp,
                canonical=canonical_name,
                alias=alias_name,
                desc=alias_desc,
                kwargs=dict(kwargs_copy),
                fn=registered_fn,
                materialized=False,
            )
            self._alias_records.append(record)

            if expose_now:
                target_mcp.tool(name=alias_name, description=alias_desc, **record.kwargs)(registered_fn)
                record.materialized = True

        return registered_fn

    def materialize_aliases(self, target_mcp: FastMCP) -> None:
        """在開啟相容模式時，將該 FastMCP 實例尚未註冊的別名補齊至工具表。"""
        for rec in self._alias_records:
            if rec.mcp is target_mcp and not rec.materialized:
                rec.mcp.tool(name=rec.alias, description=rec.desc, **rec.kwargs)(rec.fn)
                rec.materialized = True

    def is_alias(self, name: str) -> bool:
        """判斷名稱是否為已登錄的舊版別名。"""
        return name in self._aliases

    def resolve_canonical(self, name: str) -> str:
        """將別名或規範名稱解析為規範名稱。"""
        return self._aliases.get(name, name)

    def get_aliases(self, canonical_name: str) -> list[str]:
        """回傳指定規範工具的別名清單複本。"""
        return list(self._canonical_to_aliases.get(canonical_name, []))

    def snapshot_tools(self) -> dict[str, Callable[..., Any]]:
        """彙整 ToolCatalog 與未經 register_tool 的 @mcp.tool 註冊函式快照。"""
        merged: dict[str, Callable[..., Any]] = {}
        servers: list[FastMCP] = [self._base_mcp]
        current_server = self._current_mcp_getter()
        if current_server is not None and current_server is not self._base_mcp:
            servers.append(current_server)
        for server in servers:
            provider = getattr(server, "_local_provider", None)
            components = getattr(provider, "_components", None)
            if isinstance(components, dict):
                for key, comp in components.items():
                    if isinstance(key, str) and key.startswith("tool:"):
                        t_name = getattr(comp, "name", None)
                        fn = getattr(comp, "fn", None)
                        if t_name and callable(fn):
                            merged[t_name] = fn
        merged.update(self._tools)
        return merged


class _CanonicalAliasesProxy(Mapping[str, list[str]]):
    """對 canonical -> aliases 映射提供唯讀代理視圖，防止外部就地修改內部清單。"""

    def __init__(self, data: dict[str, list[str]]) -> None:
        self._data = data

    def __getitem__(self, key: str) -> list[str]:
        return list(self._data[key])

    def __iter__(self) -> Iterator[str]:
        return iter(self._data)

    def __len__(self) -> int:
        return len(self._data)

    def __contains__(self, key: object) -> bool:
        return key in self._data

    def __repr__(self) -> str:
        return f"CanonicalAliasesProxy({len(self._data)} canonical tools)"


class _ToolRegistryProxy(MutableMapping[str, Callable[..., Any]]):
    """向後相容的 TOOL_REGISTRY 代理視圖，同步呈現 ToolCatalog 與 @mcp.tool 工具。"""

    def __init__(self, catalog: ToolCatalog) -> None:
        self._catalog = catalog

    def __getitem__(self, key: str) -> Callable[..., Any]:
        return self._catalog.snapshot_tools()[key]

    def __setitem__(self, key: str, value: Callable[..., Any]) -> None:
        self._catalog._tools[key] = value

    def __delitem__(self, key: str) -> None:
        if key not in self._catalog._tools:
            raise KeyError(key)
        del self._catalog._tools[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._catalog.snapshot_tools())

    def __len__(self) -> int:
        return len(self._catalog.snapshot_tools())

    def __contains__(self, key: object) -> bool:
        return key in self._catalog.snapshot_tools()

    def copy(self) -> dict[str, Callable[..., Any]]:
        return self._catalog.snapshot_tools()

    def __repr__(self) -> str:
        return f"ToolRegistryProxy({len(self)} tools)"


class AliasRoutingMiddleware(Middleware):
    """協議層別名處理中介軟體：依開關過濾清單，並透明路由別名呼叫至規範工具。"""

    def __init__(self, catalog: ToolCatalog, target_mcp: FastMCP) -> None:
        super().__init__()
        self._catalog = catalog
        self._mcp = target_mcp

    async def on_list_tools(self, context: Any, call_next: Any) -> Sequence[Any]:
        """當暴露開關開啟時動態補齊別名；關閉時於回傳清單剔除所有舊版別名。"""
        if should_expose_aliases():
            self._catalog.materialize_aliases(self._mcp)
            return await call_next(context)

        tools = await call_next(context)
        return [
            t for t in tools
            if not (
                self._catalog.is_alias(getattr(t, "name", ""))
                or (
                    getattr(t, "description", None)
                    and str(t.description).startswith("[DEPRECATED ALIAS for")
                )
            )
        ]

    async def on_call_tool(self, context: Any, call_next: Any) -> Any:
        """將舊版別名的工具呼叫透明重導向至規範工具名稱。"""
        name = getattr(getattr(context, "message", None), "name", None)
        if name:
            canonical = self._catalog.resolve_canonical(name)
            if canonical != name:
                new_msg = context.message.model_copy(update={"name": canonical})
                context = context.copy(message=new_msg)
        return await call_next(context)


tool_catalog = ToolCatalog(mcp, lambda: globals().get("mcp"))

# 向後相容的唯讀 / 代理查詢視圖
ALIAS_REGISTRY: Mapping[str, str] = MappingProxyType(tool_catalog._aliases)
CANONICAL_TO_ALIASES: Mapping[str, list[str]] = _CanonicalAliasesProxy(
    tool_catalog._canonical_to_aliases
)
TOOL_REGISTRY: MutableMapping[str, Callable[..., Any]] = _ToolRegistryProxy(tool_catalog)


def get_canonical_name(name: str) -> str:
    """將任意工具名稱（別名或規範名稱）解析為規範名稱。"""
    return tool_catalog.resolve_canonical(name)


def get_tool_function(name: str) -> Callable[..., Any] | None:
    """根據工具名稱獲取底層實作函數。"""
    canonical = get_canonical_name(name)
    return TOOL_REGISTRY.get(canonical) or TOOL_REGISTRY.get(name)


def get_aliases(canonical_name: str) -> list[str]:
    """獲取指定規範工具的所有已註冊別名清單。"""
    return tool_catalog.get_aliases(canonical_name)


def register_tool(
    name_or_mcp: str | FastMCP | Callable[..., Any] | None = None,
    alias_or_name: str | Sequence[str] | None = None,
    description_or_aliases: str | Sequence[str] | None = None,
    description: str | None = None,
    alias: str | Sequence[str] | None = None,
    name: str | None = None,
    *,
    wrap_envelope: bool = False,
    **kwargs: Any,
) -> Any:
    """統一的 MCP 工具註冊裝飾器（整合規範工具、別名映射與信封包裝）。

    支援：
    - ``@register_tool`` 或 ``@register_tool(name=..., wrap_envelope=True)``
    - ``@register_tool(name=..., alias=..., description=...)``
    - ``@register_tool(mcp, canonical_name, aliases, description=...)``
    - ``@register_tool("canonical_name", "alias_name")``
    """
    if (
        callable(name_or_mcp)
        and not isinstance(name_or_mcp, FastMCP)
        and alias_or_name is None
        and description_or_aliases is None
        and description is None
        and alias is None
        and name is None
        and not kwargs
    ):
        fn = name_or_mcp
        return register_tool(wrap_envelope=wrap_envelope)(fn)

    explicit_mcp = kwargs.pop("mcp", None)
    explicit_aliases = kwargs.pop("aliases", None)
    explicit_desc = kwargs.pop("desc", None)

    if isinstance(name_or_mcp, FastMCP):
        target_mcp: FastMCP = name_or_mcp
        canon_name = name or (alias_or_name if isinstance(alias_or_name, str) else None)
        raw_aliases = alias or explicit_aliases or description_or_aliases
        desc = description or explicit_desc
    else:
        target_mcp = explicit_mcp or mcp
        canon_name = name or (name_or_mcp if isinstance(name_or_mcp, str) else None)
        raw_aliases = alias or explicit_aliases or alias_or_name
        desc = description or explicit_desc or (
            description_or_aliases if isinstance(description_or_aliases, str) else None
        )

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        canonical_name = canon_name or fn.__name__
        effective_desc = desc if desc is not None else (inspect.getdoc(fn) or "")
        aliases = [raw_aliases] if isinstance(raw_aliases, str) else list(raw_aliases or [])
        return tool_catalog.register(
            target_mcp,
            fn,
            canonical_name=canonical_name,
            aliases=aliases,
            description=effective_desc,
            wrap_envelope=wrap_envelope,
            tool_kwargs=kwargs,
        )

    return decorator


# 向後相容別名：既有工具與測試仍可匯入 @aliased_tool
aliased_tool = register_tool

# 掛載協議層別名路由中介軟體（須先於 WorkspaceVisibilityMiddleware，確保別名展開與過濾順序正確）
mcp.add_middleware(AliasRoutingMiddleware(tool_catalog, mcp))

# 方案 D：掛載 per-session 工具可見性 middleware (協議層 on_list_tools)。
# 依各 session 透過 ans_session_set_workspace 宣告的 product 偏好收斂其工具可見集，
# session 間互不干擾；未宣告者維持全集 (向後相容)。
try:
    from ansys_unified_mcp.tools.visibility import WorkspaceVisibilityMiddleware
    mcp.add_middleware(WorkspaceVisibilityMiddleware(mcp, _VISIBILITY_STATE_KEY))
except Exception:
    # 防禦性：可見性為加值功能，掛載失敗不應阻斷 server 啟動
    pass
