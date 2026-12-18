from __future__ import annotations
import json
import os
from typing import Any, Callable, Sequence, TypedDict
from fastmcp import FastMCP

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

# Internal alias lookup dictionaries:
# ALIAS_REGISTRY: maps legacy alias name -> canonical name
ALIAS_REGISTRY: dict[str, str] = {}

# per-session 工具可見性 (方案 D)：session 透過此 state key 宣告其可見 product 集合。
# 未設定時 list_tools 回全集 (向後相容)。
_VISIBILITY_STATE_KEY = "ansys_visible_products"

# CANONICAL_TO_ALIASES: maps canonical name -> list of alias names
CANONICAL_TO_ALIASES: dict[str, list[str]] = {}

# TOOL_REGISTRY: maps any name (canonical or alias) -> original callable function
TOOL_REGISTRY: dict[str, Callable[..., Any]] = {}

# Metadata records of all registered aliases for on-demand synchronization
_RECORDED_ALIASES: list[dict[str, Any]] = []


def should_expose_aliases() -> bool:
    """判斷當前執行環境是否應向 FastMCP 暴露 deprecated alias 工具。"""
    # 優先支援顯式剪枝開關 ANSYS_MCP_PRUNE_ALIASES=1
    if os.environ.get("ANSYS_MCP_PRUNE_ALIASES", "").strip() == "1":
        return False
    env_expose = os.environ.get("ANSYS_MCP_EXPOSE_ALIASES")
    if env_expose is not None:
        return env_expose.strip() == "1"
    return EXPOSE_ALIASES


def get_canonical_name(name: str) -> str:
    """將任意工具名稱（別名或規範名稱）解析為規範名稱。"""
    return ALIAS_REGISTRY.get(name, name)


def get_tool_function(name: str) -> Callable[..., Any] | None:
    """根據工具名稱獲取底層實作函數。"""
    canonical = get_canonical_name(name)
    return TOOL_REGISTRY.get(canonical) or TOOL_REGISTRY.get(name)


def get_aliases(canonical_name: str) -> list[str]:
    """獲取指定規範工具的所有已註冊別名清單。"""
    return list(CANONICAL_TO_ALIASES.get(canonical_name, []))


# 攔截 mcp.tool 裝飾器，確保直接使用 @mcp.tool 註冊的所有規範工具亦完整寫入 TOOL_REGISTRY
_orig_mcp_tool = mcp.tool


def _registering_mcp_tool(*args: Any, **kwargs: Any) -> Any:
    if len(args) == 1 and callable(args[0]) and not kwargs:
        fn = args[0]
        TOOL_REGISTRY[fn.__name__] = fn
        return _orig_mcp_tool(fn)

    explicit_name = kwargs.get("name") or (
        args[0] if args and isinstance(args[0], str) else None
    )
    inner_decorator = _orig_mcp_tool(*args, **kwargs)

    def _decorator(fn: Callable[..., Any]) -> Any:
        tool_name = explicit_name or getattr(fn, "__name__", "")
        if tool_name:
            TOOL_REGISTRY[tool_name] = fn
        return inner_decorator(fn)

    return _decorator


mcp.tool = _registering_mcp_tool


def aliased_tool(
    name_or_mcp: str | FastMCP | None = None,
    alias_or_name: str | Sequence[str] | None = None,
    description_or_aliases: str | Sequence[str] | None = None,
    description: str | None = None,
    alias: str | Sequence[str] | None = None,
    name: str | None = None,
    **kwargs: Any,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """
    雙軌工具註冊裝飾器：
    - 支援 aliased_tool(name=..., alias=..., description=...)
    - 支援 aliased_tool(mcp, canonical_name, aliases, description=...)
    - 支援 aliased_tool("canonical_name", "alias_name")
    
    核心規則：
    1. 永遠向 FastMCP 註冊 canonical_name。
    2. 僅在 should_expose_aliases() 為 True 時，向 FastMCP 註冊帶有 [DEPRECATED ALIAS for ...] 的別名工具。
    3. 維護內部別名查表 (ALIAS_REGISTRY)，確保任何內部或運行時調用能透明解析至 canonical 實作。
    """
    if isinstance(name_or_mcp, FastMCP):
        target_mcp = name_or_mcp
        canon_name = name or (alias_or_name if isinstance(alias_or_name, str) else None)
        raw_aliases = alias or description_or_aliases or kwargs.pop("aliases", None)
        desc = description or kwargs.pop("desc", None)
    else:
        target_mcp = kwargs.pop("mcp", None) or mcp
        canon_name = name or (name_or_mcp if isinstance(name_or_mcp, str) else None)
        raw_aliases = alias or alias_or_name or kwargs.pop("aliases", None)
        desc = description or (description_or_aliases if isinstance(description_or_aliases, str) else None)

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        canonical_name = canon_name or fn.__name__
        effective_desc = desc or fn.__doc__ or ""

        # 1. 永遠註冊規範主要名稱至 FastMCP
        target_mcp.tool(name=canonical_name, description=effective_desc, **kwargs)(fn)
        TOOL_REGISTRY[canonical_name] = fn

        # 2. 處理別名清單並維護內部字典
        aliases = [raw_aliases] if isinstance(raw_aliases, str) else (raw_aliases or [])
        for a in aliases:
            if a and a != canonical_name:
                ALIAS_REGISTRY[a] = canonical_name
                alias_list = CANONICAL_TO_ALIASES.setdefault(canonical_name, [])
                if a not in alias_list:
                    alias_list.append(a)
                TOOL_REGISTRY[a] = fn

                alias_desc = f"[DEPRECATED ALIAS for {canonical_name}] {effective_desc}".strip()
                record = {
                    "mcp": target_mcp,
                    "canonical": canonical_name,
                    "alias": a,
                    "desc": alias_desc,
                    "kwargs": kwargs,
                    "fn": fn,
                    "registered": False,
                }
                _RECORDED_ALIASES.append(record)

                # 僅在 EXPOSE_ALIASES 為 True 時註冊至 FastMCP
                if should_expose_aliases():
                    target_mcp.tool(name=a, description=alias_desc, **kwargs)(fn)
                    record["registered"] = True

        return fn

    return decorator


# 攔截 FastMCP 的 list_tools, call_tool, get_tool 以達到透明去別名與執行時相容
_orig_list_tools = mcp.list_tools
_orig_call_tool = mcp.call_tool
_orig_get_tool = mcp.get_tool


async def _wrapped_list_tools(*args: Any, **kwargs: Any) -> list[Any]:
    if should_expose_aliases():
        for rec in _RECORDED_ALIASES:
            if not rec["registered"]:
                rec["mcp"].tool(name=rec["alias"], description=rec["desc"], **rec["kwargs"])(rec["fn"])
                rec["registered"] = True
        return await _orig_list_tools(*args, **kwargs)
    else:
        tools = await _orig_list_tools(*args, **kwargs)
        return [
            t for t in tools
            if not (
                t.name in ALIAS_REGISTRY or
                (t.description and t.description.startswith("[DEPRECATED ALIAS for"))
            )
        ]


async def _wrapped_call_tool(name: str, arguments: dict[str, Any] | None = None, **kwargs: Any) -> Any:
    # 支援內部或運行時透過別名調用：若 FastMCP 當前未暴露該別名，自動解析為 canonical 原語
    tools = await _orig_list_tools()
    tool_names = {t.name for t in tools}
    target_name = name
    if target_name not in tool_names and target_name in ALIAS_REGISTRY:
        target_name = ALIAS_REGISTRY[target_name]
    return await _orig_call_tool(target_name, arguments, **kwargs)


async def _wrapped_get_tool(name: str, *args: Any, **kwargs: Any) -> Any:
    if should_expose_aliases():
        for rec in _RECORDED_ALIASES:
            if not rec["registered"]:
                rec["mcp"].tool(name=rec["alias"], description=rec["desc"], **rec["kwargs"])(rec["fn"])
                rec["registered"] = True
        return await _orig_get_tool(name, *args, **kwargs)
    t = await _orig_get_tool(name, *args, **kwargs)
    if t is None and name in ALIAS_REGISTRY:
        return await _orig_get_tool(ALIAS_REGISTRY[name], *args, **kwargs)
    return t


mcp.list_tools = _wrapped_list_tools
mcp.call_tool = _wrapped_call_tool
mcp.get_tool = _wrapped_get_tool

# 方案 D：掛載 per-session 工具可見性 middleware (協議層 on_list_tools)。
# 依各 session 透過 ans_session_set_workspace 宣告的 product 偏好收斂其工具可見集，
# session 間互不干擾；未宣告者維持全集 (向後相容)。
try:
    from ansys_unified_mcp.tools.visibility import WorkspaceVisibilityMiddleware
    mcp.add_middleware(WorkspaceVisibilityMiddleware(mcp, _VISIBILITY_STATE_KEY))
except Exception:
    # 防禦性：可見性為加值功能，掛載失敗不應阻斷 server 啟動
    pass
