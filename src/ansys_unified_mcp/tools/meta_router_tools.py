# -*- coding: utf-8 -*-
"""Meta-Router Tools for dynamic domain tool discovery and execution.

Provides universal meta-tools:
- ans_list_domain_tools: Discovers available tools in any physics domain along with
  their 4-key annotations and JSON parameter schemas.
- ans_call_domain_tool: Dynamically dispatches tool calls across domains on demand,
  wrapping outputs into standardized response envelopes.

Core Value:
Bypasses the static tools/list caching limitation of mainstream MCP clients
(such as Antigravity, Claude Desktop, and Kiro CLI) on connection handshake.
Allows agents running in a lightweight core profile to invoke all 160+ tools
across any domain without client disconnects or renegotiations.

All comments and docstrings in this module strictly use ASCII English.
"""

from __future__ import annotations

import asyncio
import importlib
import inspect
import json
import logging
import time
from typing import Any, Callable, Dict, Iterable, List, Literal, Optional, Sequence, Set

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ansys_unified_mcp.core.routing_policy import classify_task_tier
from ansys_unified_mcp.core.telemetry import record_tool_token_metric
from ansys_unified_mcp.drivers.base import ExecutionModeEnum

from ansys_unified_mcp.schemas.common_envelope import (
    create_error_envelope,
    create_response_envelope,
)
from ansys_unified_mcp.schemas.tool_annotations import (
    create_tool_annotations,
    validate_flat_pydantic,
)
from ansys_unified_mcp.shared import (
    TOOL_REGISTRY,
    aliased_tool,
    get_canonical_name,
    get_tool_function,
    mcp,
)
from ansys_unified_mcp.tools.meta_router_registry import (
    DOMAIN_CATALOG as DOMAIN_CATALOG,
    DOMAIN_MODULE_MAP as DOMAIN_MODULE_MAP,
    DOMAIN_ROUTER_TOOL_MAP as DOMAIN_ROUTER_TOOL_MAP,
    DOMAIN_SYNONYMS as DOMAIN_SYNONYMS,
    VIRTUAL_DOMAIN_TOOLS as VIRTUAL_DOMAIN_TOOLS,
)

from ansys_unified_mcp.tools.visibility import internal_discovery

logger = logging.getLogger("ansys-unified-mcp.meta_router")


def normalize_domain(domain: str) -> str:
    """Normalize domain name using synonym dictionary."""
    clean = (domain or "").strip().lower()
    return DOMAIN_SYNONYMS.get(clean, clean)


def _build_telemetry(
    tool_name: str,
    payload: Any,
    routing_key: str,
    context: Optional[Dict[str, Any]] = None,
) -> dict[str, Any]:
    """Build compact telemetry metadata and persist a JSONL token metric."""
    payload_chars = len(json.dumps(payload, default=str, ensure_ascii=True))
    routing = classify_task_tier(routing_key, context=context)
    tier_value = routing["tier"].value
    record_tool_token_metric(tool_name=tool_name, payload_chars=payload_chars, tier=tier_value)
    return {
        "payload_chars": payload_chars,
        "recommended_tier": tier_value,
        "recommended_model_class": routing["recommended_model_class"],
    }


def ensure_domain_loaded(domain: str) -> None:
    """Dynamically import product modules for the specified domain on-demand."""
    canonical = normalize_domain(domain)
    if canonical in ("all", "*"):
        for modules in DOMAIN_MODULE_MAP.values():
            for mod in modules:
                try:
                    importlib.import_module(mod)
                except Exception as exc:
                    logger.debug(f"Module {mod} import notice: {exc}")
        return

    modules_to_load = DOMAIN_MODULE_MAP.get(canonical, [])
    for mod in modules_to_load:
        try:
            importlib.import_module(mod)
        except Exception as exc:
            logger.debug(f"Dynamic load for {mod} in domain '{canonical}' notice: {exc}")


class DomainToolIndex:
    """Many-to-many index mapping physics domains and tool names.

    Pre-indexes DOMAIN_ROUTER_TOOL_MAP and VIRTUAL_DOMAIN_TOOLS at startup,
    and supports incremental updates when domain modules load dynamically.
    """

    def __init__(
        self,
        router_map: Optional[Dict[str, Sequence[str]]] = None,
        virtual_map: Optional[Dict[str, Sequence[Dict[str, Any]]]] = None,
        module_map: Optional[Dict[str, Sequence[str]]] = None,
    ) -> None:
        self._domain_to_tools: Dict[str, List[str]] = {}
        self._domain_to_tool_sets: Dict[str, Set[str]] = {}
        self._tool_to_domains: Dict[str, Set[str]] = {}
        self._virtual_index: Dict[tuple[str, str], Dict[str, Any]] = {}
        self._virtual_by_name: Dict[str, List[tuple[str, Dict[str, Any]]]] = {}
        self._module_to_domains: Dict[str, Set[str]] = {}
        self._synced_dynamic: Set[str] = set()

        src_modules = DOMAIN_MODULE_MAP if module_map is None else module_map
        for raw_dom, mods in src_modules.items():
            dom = normalize_domain(raw_dom)
            for mod in mods:
                self._module_to_domains.setdefault(mod.lower(), set()).add(dom)

        src_router = DOMAIN_ROUTER_TOOL_MAP if router_map is None else router_map
        for raw_dom, tools in src_router.items():
            dom = normalize_domain(raw_dom)
            for name in tools:
                self.add_tool(name, (dom,))

        src_virtual = VIRTUAL_DOMAIN_TOOLS if virtual_map is None else virtual_map
        for raw_dom, vts in src_virtual.items():
            dom = normalize_domain(raw_dom)
            for vt in vts:
                vname = vt["name"]
                self.add_tool(vname, (dom,))
                self._virtual_index[(dom, vname)] = vt
                self._virtual_by_name.setdefault(vname, []).append((dom, vt))

    def add_tool(self, tool_name: str, domains: Iterable[str]) -> None:
        """Incrementally register a tool under one or more domains."""
        if not tool_name:
            return
        dom_set = self._tool_to_domains.setdefault(tool_name, set())
        for raw_dom in domains:
            dom = normalize_domain(raw_dom)
            if not dom or dom in ("all", "*"):
                continue
            dom_set.add(dom)
            tool_set = self._domain_to_tool_sets.setdefault(dom, set())
            if tool_name not in tool_set:
                tool_set.add(tool_name)
                self._domain_to_tools.setdefault(dom, []).append(tool_name)

    def get_domain_tools(self, domain: str) -> tuple[str, ...]:
        """Return indexed tool names for a domain in deterministic order."""
        canonical = normalize_domain(domain)
        if canonical in ("all", "*"):
            seen: Set[str] = set()
            ordered: List[str] = []
            for tools in self._domain_to_tools.values():
                for name in tools:
                    if name not in seen:
                        seen.add(name)
                        ordered.append(name)
            return tuple(ordered)
        return tuple(self._domain_to_tools.get(canonical, ()))

    def get_tool_domains(self, tool_name: str) -> frozenset[str]:
        """Return all canonical domains that contain a tool."""
        return frozenset(self._tool_to_domains.get(tool_name, ()))

    def get_virtual_tool(
        self,
        tool_name: str,
        preferred_domain: Optional[str] = None,
    ) -> Optional[tuple[str, Dict[str, Any]]]:
        """Return (domain, virtual_tool_spec) with preferred_domain priority."""
        if preferred_domain:
            pref = normalize_domain(preferred_domain)
            spec = self._virtual_index.get((pref, tool_name))
            if spec is not None:
                return pref, spec
        matches = self._virtual_by_name.get(tool_name)
        if matches:
            return matches[0]
        return None

    def resolve_domain(
        self,
        tool_name: str,
        preferred_domain: Optional[str] = None,
    ) -> Optional[str]:
        """Resolve a tool's domain, preferring preferred_domain on multi-domain hits."""
        domains = self.get_tool_domains(tool_name)
        if not domains:
            return None
        if preferred_domain:
            pref = normalize_domain(preferred_domain)
            if pref in domains:
                return pref
        return sorted(domains)[0]

    def classify_tool(self, name: str, desc: str = "", module: str = "") -> frozenset[str]:
        """Classify a dynamically discovered tool into canonical domains."""
        n = name.lower()
        d = (desc or "").lower()
        m = (module or "").lower()
        matched: Set[str] = set(self._tool_to_domains.get(name, ()))

        # Fast reverse lookup from DOMAIN_MODULE_MAP
        if m in self._module_to_domains:
            matched.update(self._module_to_domains[m])

        if any(x in m for x in ("mechanical", "dyna", "dpf", "mapdl", "sherlock")) or any(
            x in n for x in ("mechanical_", "dyna_", "dpf_", "mapdl_", "sherlock_", "structural", "modal", "stress", "deformation")
        ):
            matched.add("structural")

        if "fluent" in m or any(x in n for x in ("fluent_", "cfx", "flow")):
            matched.add("fluids")

        if "geometry" in m or any(x in n for x in ("geometry_", "spaceclaim_")):
            matched.add("geometry")

        if "workbench" in m or "workbench_" in n:
            matched.add("workbench")

        if "workbench" in m or "systems" in m or any(x in n for x in ("workflow_", "link", "coupling", "system")):
            matched.add("coupling")

        if "optislang" in m or any(x in n for x in ("optislang_", "surrogate", "mop")):
            matched.add("optimization")

        if "icepak" in m or "thermal" in n or "icepak" in n or "thermal" in d or "heat" in d or "temperature" in d or "warpage" in n:
            matched.add("thermal")

        if "granta" in m or "granta" in n or "material" in n or "material" in d or "bom" in n:
            matched.add("materials")

        if "rocky" in m or "rocky" in n or "joint" in n or "rigid" in n or "multibody" in d:
            matched.add("multibody")

        if "tools." in m and "intent" not in m and "meta_router" not in m:
            matched.add("common")

        if "intent" in m or n.startswith("workflow_"):
            matched.add("workflow")

        if "aedt" in m or any(x in n for x in ("aedt_", "hfss", "maxwell", "electromagnetic", "pyaedt")):
            matched.add("electromagnetics")

        if any(x in n for x in ("speos", "zemax", "optics", "ray")):
            matched.add("optics")

        if any(x in n for x in ("sound", "acoustic", "loudness", "zwicker", "sone", "decibel")) or "sound" in d or "acoustic" in d:
            matched.add("sound")

        if any(x in n for x in ("aqwa", "hydrodynamic", "wave_diffraction", "rao", "marine")) or "aqwa" in d or "hydrodynamic" in d:
            matched.add("aqwa")

        if any(x in n for x in ("lumerical", "waveguide", "fdtd", "mode_solver", "photonic")) or "lumerical" in d or "waveguide" in d:
            matched.add("lumerical")

        if any(x in n for x in ("chemkin", "kinetics", "arrhenius", "combustion", "reaction")) or "chemkin" in d or "reaction" in d:
            matched.add("chemkin")

        if any(x in n for x in ("motorcad", "motor_cad", "pmsm", "electric_machine", "winding")) or "motorcad" in d or "motor-cad" in d:
            matched.add("motorcad")

        return frozenset(matched)

    def sync_tool(self, name: str, desc: str = "", module: str = "") -> frozenset[str]:
        """Incrementally classify and index a single discovered tool."""
        existing = self.get_tool_domains(name)
        if existing and not module and not desc:
            return existing
        domains = self.classify_tool(name, desc=desc, module=module)
        if domains:
            self.add_tool(name, domains)
        return self.get_tool_domains(name)

    def sync_tools(
        self,
        tools: Sequence[Any],
        get_module: Optional[Callable[[str], str]] = None,
    ) -> int:
        """Incrementally sync a sequence of FastMCP tool objects into the index."""
        updated = 0
        for t in tools:
            name = getattr(t, "name", "")
            if not name or name in self._synced_dynamic:
                continue
            desc = getattr(t, "description", "") or ""
            mod = get_module(name) if get_module else ""
            before = self._tool_to_domains.get(name, set()).copy()
            self.sync_tool(name, desc=desc, module=mod)
            self._synced_dynamic.add(name)
            after = self._tool_to_domains.get(name, set())
            if after != before:
                updated += 1
        return updated

    def is_tool_in_domain(self, name: str, domain: str, desc: str = "", module: str = "") -> bool:
        """Check whether a tool belongs to a domain using O(1) index lookup."""
        canonical = normalize_domain(domain)
        if canonical in ("all", "*"):
            return True
        domains = self.get_tool_domains(name)
        if canonical in domains:
            return True
        if desc or module:
            domains = self.sync_tool(name, desc=desc, module=module)
            return canonical in domains
        return False


DOMAIN_TOOL_INDEX = DomainToolIndex()


def _is_tool_in_domain(name: str, desc: str, module: str, domain: str) -> bool:
    """Determine whether a tool matches a physics domain via DomainToolIndex."""
    return DOMAIN_TOOL_INDEX.is_tool_in_domain(name, domain, desc=desc, module=module)


# Input schemas for meta tools
class ListDomainToolsInput(BaseModel):
    """Input model for listing tools within a domain."""

    model_config = ConfigDict(extra="forbid")

    domain: str = Field(
        ...,
        description="Target physics domain (e.g. structural, fluids, electromagnetics, optics, sound, aqwa, lumerical, chemkin, motorcad, thermal, multibody, coupling, materials, geometry, optimization, workbench, common, all).",
    )
    detail_level: Literal["summary", "schema"] = Field(
        default="summary",
        description="Disclosure level: 'summary' returns compact STE-100 summaries, 'schema' returns full parameters for one tool_name.",
    )
    tool_name: Optional[str] = Field(
        default=None,
        description="Target tool name (required when detail_level is 'schema').",
    )


def _extract_annotations(annotations: Any) -> dict[str, bool]:
    """Normalize FastMCP tool annotations into the standard 4-key dictionary."""
    ann_dict = {
        "readOnlyHint": False,
        "destructiveHint": False,
        "idempotentHint": False,
        "openWorldHint": False,
    }
    if annotations:
        if hasattr(annotations, "model_dump"):
            ann_dump = annotations.model_dump()
            ann_dict = {k: bool(ann_dump.get(k, False)) for k in ann_dict}
        elif isinstance(annotations, dict):
            ann_dict = {k: bool(annotations.get(k, False)) for k in ann_dict}
    return ann_dict


def _summarize_ste100(desc: str, tool_name: str, max_len: int = 120) -> str:
    """Extract a concise one-line summary capped at max_len characters."""
    raw_lines: List[str] = []
    for line in (desc or "").splitlines():
        stripped = line.strip()
        if not stripped:
            if raw_lines:
                break
            continue
        if stripped.lower().startswith(("args:", "returns:", "parameters:", "note:", "notes:", "example:", "examples:")):
            break
        raw_lines.append(stripped)
        if stripped.endswith("."):
            break

    text = " ".join(" ".join(raw_lines).split())
    if not text:
        text = f"Execute {tool_name} operation."

    if len(text) <= max_len:
        return text

    cutoff = max_len - 3
    truncated = text[:cutoff].rstrip()
    if " " in truncated:
        truncated = truncated.rsplit(" ", 1)[0].rstrip(" ,;:")
    if not truncated:
        truncated = text[:cutoff]
    return f"{truncated}..."


class CallDomainToolInput(BaseModel):
    """Input model for dynamically invoking a domain tool."""

    model_config = ConfigDict(extra="forbid")

    domain: str = Field(
        ...,
        description="Target physics domain identifier.",
    )
    tool_name: str = Field(
        ...,
        description="Name of the tool to execute (canonical name or registered alias).",
    )
    arguments: Optional[dict[str, Any]] = Field(
        default_factory=dict,
        description="Dictionary of parameters to pass to the tool.",
    )


@aliased_tool(
    name="ans_list_domain_tools",
    annotations=create_tool_annotations(read_only=True, idempotent=True),
    description="Discover tools in a physics domain with compact summaries by default or full JSON schema for one tool_name.",
)
@validate_flat_pydantic(ListDomainToolsInput)
async def ans_list_domain_tools(
    domain: str,
    detail_level: Literal["summary", "schema"] = "summary",
    tool_name: Optional[str] = None,
) -> dict:
    """List available tools in a physics domain with two-stage progressive disclosure.

    Args:
        domain: Target physics domain name.
        detail_level: 'summary' (default) returns compact STE-100 summaries without
            JSON schemas; 'schema' returns full JSON parameters for one tool_name.
        tool_name: Target tool name (required when detail_level is 'schema').

    Returns:
        Response envelope with tool summaries or single-tool JSON parameter schema.
    """
    start_time = time.perf_counter()
    canonical_domain = normalize_domain(domain)
    clean_tool_name = (tool_name or "").strip()

    if detail_level == "schema" and not clean_tool_name:
        elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
        return create_error_envelope(
            status="error",
            error_code="INVALID_ARGUMENTS",
            message="Parameter 'tool_name' is required when detail_level is 'schema'.",
            recovery_action="Call ans_list_domain_tools with detail_level='summary' first, then specify a valid tool_name.",
            execution_time_ms=elapsed_ms,
        )

    # 1. Ensure domain product modules are imported on-demand
    ensure_domain_loaded(canonical_domain)

    # 2. Collect tools from FastMCP registry and incrementally sync DomainToolIndex
    with internal_discovery():
        raw_tools = await mcp.list_tools()

    def _module_of(t_name: str) -> str:
        fn = get_tool_function(t_name)
        return getattr(fn, "__module__", "") if fn else ""

    DOMAIN_TOOL_INDEX.sync_tools(raw_tools, get_module=_module_of)

    if detail_level == "schema":
        canonical_target = get_canonical_name(clean_tool_name)
        schema_entry: Optional[dict[str, Any]] = None

        for t in raw_tools:
            if t.name not in (clean_tool_name, canonical_target):
                continue
            if DOMAIN_TOOL_INDEX.is_tool_in_domain(t.name, canonical_domain):
                desc = t.description or ""
                parameters = getattr(t, "parameters", None) or {"type": "object", "properties": {}}
                schema_entry = {
                    "name": t.name,
                    "description": desc,
                    "summary_ste100": _summarize_ste100(desc, t.name),
                    "annotations": _extract_annotations(t.annotations),
                    "parameters": parameters,
                }
                break

        if schema_entry is None:
            virtual_tools = VIRTUAL_DOMAIN_TOOLS.get(canonical_domain, [])
            for vt in virtual_tools:
                if vt["name"] in (clean_tool_name, canonical_target):
                    vdesc = vt.get("description", "")
                    schema_entry = {
                        "name": vt["name"],
                        "description": vdesc,
                        "summary_ste100": _summarize_ste100(vdesc, vt["name"]),
                        "annotations": _extract_annotations(vt.get("annotations")),
                        "parameters": vt["parameters"],
                    }
                    break

        elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
        if schema_entry is None:
            return create_error_envelope(
                status="error",
                error_code="TOOL_NOT_FOUND",
                message=f"Tool '{clean_tool_name}' was not found in domain '{canonical_domain}'.",
                recovery_action=f"Call ans_list_domain_tools(domain='{domain}', detail_level='summary') to inspect available tools.",
                execution_time_ms=elapsed_ms,
            )

        schema_data = {
            "domain": canonical_domain,
            "catalog": DOMAIN_CATALOG.get(canonical_domain, {}),
            "detail_level": "schema",
            "tool_count": 1,
            "tools": [schema_entry],
        }
        telemetry = _build_telemetry(
            tool_name="ans_list_domain_tools",
            payload=schema_data,
            routing_key="ans_list_domain_tools",
            context={"detail_level": "schema"},
        )
        return create_response_envelope(
            data=schema_data,
            summary=f"Retrieved JSON schema for '{schema_entry['name']}' in domain '{canonical_domain}'.",
            execution_time_ms=elapsed_ms,
            telemetry=telemetry,
        )

    matched_tools: list[dict[str, Any]] = []
    seen_names: Set[str] = set()

    for t in raw_tools:
        name = t.name
        if name in seen_names:
            continue

        if DOMAIN_TOOL_INDEX.is_tool_in_domain(name, canonical_domain):
            seen_names.add(name)
            desc = t.description or ""
            matched_tools.append({
                "name": name,
                "summary_ste100": _summarize_ste100(desc, name),
                "annotations": _extract_annotations(t.annotations),
            })

    # 3. Include virtual staging tools if domain has dedicated models
    virtual_tools = VIRTUAL_DOMAIN_TOOLS.get(canonical_domain, [])
    for vt in virtual_tools:
        if vt["name"] not in seen_names:
            seen_names.add(vt["name"])
            matched_tools.append({
                "name": vt["name"],
                "summary_ste100": _summarize_ste100(vt.get("description", ""), vt["name"]),
                "annotations": _extract_annotations(vt.get("annotations")),
            })

    elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
    summary = f"Discovered {len(matched_tools)} available tools for domain '{canonical_domain}'."
    summary_data = {
        "domain": canonical_domain,
        "catalog": DOMAIN_CATALOG.get(canonical_domain, {}),
        "detail_level": "summary",
        "tool_count": len(matched_tools),
        "tools": matched_tools,
    }
    telemetry = _build_telemetry(
        tool_name="ans_list_domain_tools",
        payload=summary_data,
        routing_key="ans_list_domain_tools",
        context={"detail_level": "summary"},
    )

    return create_response_envelope(
        data=summary_data,
        summary=summary,
        execution_time_ms=elapsed_ms,
        telemetry=telemetry,
    )


@aliased_tool(
    name="ans_call_domain_tool",
    annotations=create_tool_annotations(read_only=False, destructive=False, idempotent=False, open_world=True),
    description="Dynamically invoke any tool across physics domains on demand with arguments and structured response envelope wrapping.",
)
@validate_flat_pydantic(CallDomainToolInput)
async def ans_call_domain_tool(domain: str, tool_name: str, arguments: Optional[dict[str, Any]] = None) -> dict:
    """Run a domain tool by name and arguments.

    Virtual tools check staging parameters against their input schema.
    Real tools pass arguments directly and catch TypeError as an argument mismatch.

    Args:
        domain: Target physics domain name.
        tool_name: Canonical tool name or registered alias.
        arguments: Dictionary of parameter values for the tool.

    Returns:
        Response envelope with the tool result or error details.
    """
    start_time = time.perf_counter()
    req_domain = normalize_domain(domain)
    canonical_domain = req_domain
    args = arguments if arguments is not None else {}

    # 1. Dynamically ensure domain product modules are loaded
    ensure_domain_loaded(req_domain)

    # 2. Resolve canonical tool name
    target_name = get_canonical_name(tool_name)

    # 3. Check for virtual domain schema execution via DomainToolIndex (preferred domain first)
    virtual_hit = DOMAIN_TOOL_INDEX.get_virtual_tool(target_name, preferred_domain=req_domain)
    if virtual_hit is not None:
        canonical_domain, vt = virtual_hit
        schema_model = vt.get("schema_model")
        if schema_model:
            try:
                validated = schema_model(**args)
                elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
                staging_data = {
                    "tool": target_name,
                    "domain": canonical_domain,
                    "parameters": validated.model_dump(),
                    "status": "validated_staging",
                    "execution_mode": ExecutionModeEnum.VALIDATED_STAGING.value,
                    "is_commercial_solver_result": False,
                    "signoff_eligible": False,
                    "native_solver_available": False,
                    "verified": False,
                    "scope_disclaimer": (
                        "Parameters passed staging schema validation only; no commercial solver "
                        "was executed and this result is not eligible for engineering sign-off."
                    ),
                    "valid_envelope": {
                        "schema_model": schema_model.__name__,
                        "validation_only": True,
                        "domain": canonical_domain,
                    },
                }
                telemetry = _build_telemetry(
                    tool_name=target_name,
                    payload=staging_data,
                    routing_key=target_name,
                )
                return create_response_envelope(
                    data=staging_data,
                    summary=f"Staging parameters for '{target_name}' validated successfully.",
                    execution_time_ms=elapsed_ms,
                    telemetry=telemetry,
                )
            except ValidationError as exc:
                elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
                err_lines = [
                    f"{'.'.join(str(loc_part) for loc_part in e.get('loc', []))}: {e.get('msg', '')}"
                    for e in exc.errors()
                ]
                return create_error_envelope(
                    status="error",
                    error_code="VALIDATION_ERROR",
                    message=f"Validation failed for '{target_name}': {'; '.join(err_lines)}",
                    recovery_action=f"Verify parameters match schema for {schema_model.__name__}.",
                    execution_time_ms=elapsed_ms,
                )

    # 4. Resolve registered callable function via DomainToolIndex (prefer req_domain on multi-domain hits)
    fn = get_tool_function(target_name)
    if fn is not None:
        resolved_dom = DOMAIN_TOOL_INDEX.resolve_domain(target_name, preferred_domain=req_domain)
        if resolved_dom is not None:
            canonical_domain = resolved_dom
    else:
        indexed_domains = DOMAIN_TOOL_INDEX.get_tool_domains(target_name)
        ordered_domains: List[str] = []
        if req_domain in indexed_domains:
            ordered_domains.append(req_domain)
        ordered_domains.extend(d for d in sorted(indexed_domains) if d != req_domain)
        for other_dom in ordered_domains:
            ensure_domain_loaded(other_dom)
            fn = get_tool_function(target_name)
            if fn is not None:
                canonical_domain = other_dom
                break

    if fn is None:
        elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
        return create_error_envelope(
            status="error",
            error_code="TOOL_NOT_FOUND",
            message=f"Tool '{tool_name}' (canonical: '{target_name}') was not found in domain '{domain}'.",
            recovery_action=f"Call ans_list_domain_tools('{domain}') to inspect available tools.",
            execution_time_ms=elapsed_ms,
        )

    # 5. Invoke target function (offload sync functions to worker thread to avoid blocking event loop)
    try:
        if inspect.iscoroutinefunction(fn):
            raw_result = await fn(**args)
        else:
            import anyio

            raw_result = await anyio.to_thread.run_sync(lambda: fn(**args))  # type: ignore[attr-defined]
    except TypeError as exc:
        elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
        return create_error_envelope(
            status="error",
            error_code="INVALID_ARGUMENTS",
            message=f"Argument mismatch when calling '{tool_name}': {exc}",
            recovery_action=f"Check parameter signatures via ans_list_domain_tools('{domain}').",
            execution_time_ms=elapsed_ms,
        )
    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
        return create_error_envelope(
            status="error",
            error_code="TOOL_EXECUTION_EXCEPTION",
            message=f"Exception encountered while executing '{tool_name}': {exc}",
            recovery_action=f"Review simulator connectivity and input values for '{tool_name}'.",
            execution_time_ms=elapsed_ms,
        )

    elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 2)

    # 6. Wrap result in standardized response envelope
    if isinstance(raw_result, dict):
        # Handle failure reported by the underlying tool
        if raw_result.get("ok") is False or raw_result.get("status") == "error":
            err_code = raw_result.get("error_code") or "TOOL_EXECUTION_FAILED"
            err_msg = raw_result.get("error") or raw_result.get("message") or "Tool returned failure."
            rec_action = raw_result.get("recovery_action") or (
                raw_result.get("suggested_actions", [None])[0] if raw_result.get("suggested_actions") else None
            )
            extra_meta = {
                k: v for k, v in raw_result.items()
                if k not in ("ok", "status", "error_code", "message", "error", "recovery_action", "suggested_actions")
            }
            return create_error_envelope(
                status="error",
                error_code=err_code,
                message=err_msg,
                recovery_action=rec_action,
                execution_time_ms=elapsed_ms,
                **extra_meta,
            )

        summary = raw_result.get("summary") or f"Tool '{tool_name}' executed successfully."
        file_path = raw_result.get("file_path") or raw_result.get("path")
        sha256 = raw_result.get("sha256")
        telemetry = _build_telemetry(
            tool_name=target_name,
            payload=raw_result,
            routing_key=target_name,
        )
        return create_response_envelope(
            data=raw_result,
            summary=summary,
            file_path=file_path,
            sha256=sha256,
            execution_time_ms=elapsed_ms,
            telemetry=telemetry,
        )

    telemetry = _build_telemetry(
        tool_name=target_name,
        payload=raw_result,
        routing_key=target_name,
    )
    return create_response_envelope(
        data=raw_result,
        summary=f"Tool '{tool_name}' executed successfully.",
        execution_time_ms=elapsed_ms,
        telemetry=telemetry,
    )
