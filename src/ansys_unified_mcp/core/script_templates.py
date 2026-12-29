# -*- coding: utf-8 -*-
"""Deterministic IronPython/ACT script template loader.

Loads externalized pure-ASCII templates from `products/<product>/scripts/`,
validates path boundaries against traversal, safely serializes parameters as
ASCII Python literals, rejects missing placeholders, and enforces pure ASCII
output compatible with IronPython 2.7 and ACT compiled mode.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

_SAFE_PRODUCT_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]*$")
_SAFE_TEMPLATE_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]*$")
_PLACEHOLDER_RE = re.compile(r"\$\{([a-zA-Z_][a-zA-Z0-9_]*)\}")
_ALLOWED_EXTENSIONS = frozenset({".ironpy", ".py", ".wbjn"})
_PRODUCTS_ROOT = Path(__file__).resolve().parent.parent / "products"


def _ensure_ascii(text: str, label: str) -> str:
    """Raise ValueError when `text` contains any non-ASCII character."""
    if any(ord(ch) > 127 for ch in text):
        raise ValueError(f"{label} contains non-ASCII characters.")
    return text


def _validate_identifier(value: str, pattern: re.Pattern[str], label: str) -> str:
    """Validate that a path segment is a safe identifier without traversal."""
    if not isinstance(value, str) or not value:
        raise ValueError(f"Invalid {label}: must be a non-empty string.")
    if ".." in value or "/" in value or "\\" in value or "\x00" in value:
        raise ValueError(f"Invalid {label}: path traversal is not allowed.")
    if not pattern.fullmatch(value):
        raise ValueError(f"Invalid {label}: {value!r}.")
    return value


def _serialize_literal(value: Any, name: str) -> str:
    """Serialize a parameter value into a safe pure-ASCII Python literal."""
    if value is None:
        return "None"
    if isinstance(value, bool):
        return "True" if value else "False"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"Parameter {name!r} must be a finite float.")
        return repr(value)
    if isinstance(value, str):
        _ensure_ascii(value, f"Parameter {name!r}")
        return json.dumps(value, ensure_ascii=True)
    if isinstance(value, (list, tuple)):
        items = [_serialize_literal(item, f"{name}[{idx}]") for idx, item in enumerate(value)]
        joined = ", ".join(items)
        return f"[{joined}]"
    if isinstance(value, Mapping):
        entries = []
        for k, v in value.items():
            if not isinstance(k, str):
                raise ValueError(f"Mapping key in parameter {name!r} must be a string.")
            _ensure_ascii(k, f"Parameter {name!r} key")
            entries.append(
                f"{json.dumps(k, ensure_ascii=True)}: {_serialize_literal(v, f'{name}.{k}')}"
            )
        return "{" + ", ".join(entries) + "}"
    raise ValueError(f"Unsupported parameter type for {name!r}: {type(value).__name__}")


def _resolve_template_path(product: str, template_name: str, products_root: Path | None = None) -> Path:
    """Resolve and strictly confine a template path under the product scripts dir."""
    safe_product = _validate_identifier(product, _SAFE_PRODUCT_RE, "product")
    safe_name = _validate_identifier(template_name, _SAFE_TEMPLATE_RE, "template_name")

    if "." in safe_name:
        ext = Path(safe_name).suffix.lower()
        if ext not in _ALLOWED_EXTENSIONS:
            raise ValueError(f"Unsupported template extension: {ext!r}.")
        filename = safe_name
    else:
        filename = f"{safe_name}.ironpy"

    root = (products_root or _PRODUCTS_ROOT).resolve()
    scripts_dir = (root / safe_product / "scripts").resolve()
    try:
        scripts_dir.relative_to(root)
    except ValueError as exc:
        raise ValueError("Resolved scripts directory escapes products root.") from exc

    template_path = (scripts_dir / filename).resolve()
    try:
        template_path.relative_to(scripts_dir)
    except ValueError as exc:
        raise ValueError("Resolved template path escapes product scripts directory.") from exc

    if not template_path.is_file():
        raise FileNotFoundError(f"Deterministic script template not found: {safe_product}/{filename}")
    return template_path


def _render_template_text(
    template_text: str,
    label: str,
    params: Mapping[str, Any] | None = None,
) -> str:
    """Validate placeholders, serialize ASCII literals, and render template text."""
    _ensure_ascii(template_text, label)
    supplied = dict(params or {})
    required_names = sorted(set(_PLACEHOLDER_RE.findall(template_text)))
    missing = [name for name in required_names if name not in supplied]
    if missing:
        raise ValueError(f"Missing required template parameter(s): {', '.join(missing)}")

    serialized = {name: _serialize_literal(supplied[name], name) for name in required_names}
    rendered = _PLACEHOLDER_RE.sub(lambda match: serialized[match.group(1)], template_text)
    return _ensure_ascii(rendered, f"Rendered script {label}")


def load_deterministic_script(
    product: str,
    template_name: str,
    params: Mapping[str, Any] | None = None,
    *,
    products_root: Path | None = None,
) -> str:
    """Load and render a pure-ASCII deterministic script template safely.

    Placeholders in template files use `${param_name}` syntax. Every required
    placeholder must be supplied in `params`. String values are validated as
    pure ASCII and escaped as double-quoted literals.
    """
    template_path = _resolve_template_path(product, template_name, products_root=products_root)
    raw_bytes = template_path.read_bytes()
    try:
        template_text = raw_bytes.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError(f"Template {template_path.name} contains non-ASCII bytes.") from exc
    return _render_template_text(template_text, template_path.name, params)


_SC_RM_GROUP_TAG_TEMPLATE = """# -*- coding: utf-8 -*-
# Deterministic SpaceClaim IronPython 2.7 RM group tag script (ASCII only).

import json


def _normalize(text, case_sensitive):
    value = "" if text is None else str(text)
    return value if case_sensitive else value.lower()


def _create_or_replace_group(group_name, items):
    if not items:
        return False
    try:
        existing = NamedSelection.GetGroups()
        for grp in existing:
            if str(grp.GetName()) == group_name:
                grp.Delete()
    except Exception:
        pass
    sel = Selection.Create(items)
    NamedSelection.Create(sel, Selection.Empty(), group_name)
    return True


def _tag_rm_groups():
    group_prefix = ${group_prefix}
    name_patterns = ${name_patterns}
    case_sensitive = bool(${case_sensitive})
    unmatched_group_name = ${unmatched_group_name}

    root = GetRootPart()
    grouped = {}
    matched = []
    unmatched = []
    unmatched_items = []

    for pat in name_patterns:
        grouped[str(pat)] = []

    bodies = list(root.GetAllBodies())
    for body in bodies:
        raw_name = str(body.GetName())
        norm_name = _normalize(raw_name, case_sensitive)
        hit = None
        for pat in name_patterns:
            pat_str = str(pat)
            if _normalize(pat_str, case_sensitive) in norm_name:
                hit = pat_str
                break
        if hit is not None:
            grouped[hit].append(body)
            matched.append({"body": raw_name, "pattern": hit, "group": group_prefix + hit})
        else:
            unmatched.append(raw_name)
            unmatched_items.append(body)

    created_groups = []
    for pat in name_patterns:
        pat_str = str(pat)
        grp_name = group_prefix + pat_str
        if _create_or_replace_group(grp_name, grouped[pat_str]):
            created_groups.append(grp_name)

    if unmatched_group_name and unmatched_items:
        if _create_or_replace_group(unmatched_group_name, unmatched_items):
            created_groups.append(unmatched_group_name)

    return {
        "ok": True,
        "verified": False,
        "partial_failure": len(unmatched) > 0,
        "created_groups": created_groups,
        "matched": matched,
        "unmatched": unmatched,
    }


print(json.dumps(_tag_rm_groups()))
"""


_MECH_MATERIAL_ASSIGN_DUAL_TEMPLATE = """# -*- coding: utf-8 -*-
# Deterministic Mechanical dual-track material assignment script (ASCII only).

import json


def _normalize(text, case_sensitive):
    value = "" if text is None else str(text)
    return value if case_sensitive else value.lower()


def _resolve_material(name, exact_index, keyword_rules, default_material, case_sensitive):
    key = _normalize(name, case_sensitive)
    if key in exact_index:
        return exact_index[key], "exact"
    for rule in keyword_rules:
        kw = _normalize(rule.get("keyword", ""), case_sensitive)
        mat = str(rule.get("material", ""))
        if kw and mat and kw in key:
            return mat, "keyword"
    if default_material:
        return str(default_material), "default"
    return None, "unmatched"


def _assign_materials_dual():
    material_map = ${material_map}
    keyword_rules = ${keyword_rules}
    default_material = ${default_material}
    case_sensitive = bool(${case_sensitive})

    exact_index = {}
    for raw_key, raw_mat in material_map.items():
        exact_index[_normalize(raw_key, case_sensitive)] = str(raw_mat)

    assigned = []
    matched_by_exact = []
    matched_by_keyword = []
    matched_by_default = []
    unmatched_bodies = []

    bodies = ExtAPI.DataModel.Project.Model.Geometry.GetChildren(
        DataModelObjectCategory.Body, True
    )
    for body in bodies:
        body_name = str(body.Name)
        mat_name, mode = _resolve_material(
            body_name, exact_index, keyword_rules, default_material, case_sensitive
        )
        if mode == "exact":
            body.Material = mat_name
            assigned.append({"body": body_name, "material": mat_name, "mode": mode})
            matched_by_exact.append(body_name)
        elif mode == "keyword":
            body.Material = mat_name
            assigned.append({"body": body_name, "material": mat_name, "mode": mode})
            matched_by_keyword.append(body_name)
        elif mode == "default":
            body.Material = mat_name
            assigned.append({"body": body_name, "material": mat_name, "mode": mode})
            matched_by_default.append(body_name)
        else:
            unmatched_bodies.append(body_name)

    readback_ok = 0
    readback_checked = len(assigned)
    for body in bodies:
        body_name = str(body.Name)
        for item in assigned:
            if item["body"] == body_name and str(body.Material) == item["material"]:
                readback_ok += 1
                break

    return {
        "ok": True,
        "verified": readback_checked > 0 and readback_ok == readback_checked,
        "partial_failure": len(unmatched_bodies) > 0 or readback_ok < readback_checked,
        "assigned": assigned,
        "matched_by_exact": matched_by_exact,
        "matched_by_keyword": matched_by_keyword,
        "matched_by_default": matched_by_default,
        "unmatched_bodies": unmatched_bodies,
    }


print(json.dumps(_assign_materials_dual()))
"""


STANDARD_TEMPLATES: dict[str, dict[str, Any]] = {
    "sc_rm_group_tag": {
        "product": "geometry",
        "description": (
            "Tag SpaceClaim geometry objects into named RM groups by name pattern rules. "
            "Return matched and unmatched object lists."
        ),
        "params": ("group_prefix", "name_patterns", "case_sensitive", "unmatched_group_name"),
        "template": _SC_RM_GROUP_TAG_TEMPLATE,
    },
    "mech_material_assign_dual": {
        "product": "mechanical",
        "description": (
            "Assign Mechanical materials with exact or keyword rules and an optional default. "
            "Isolate unmatched bodies in a separate output list."
        ),
        "params": ("material_map", "keyword_rules", "default_material", "case_sensitive"),
        "template": _MECH_MATERIAL_ASSIGN_DUAL_TEMPLATE,
    },
}


def list_standard_templates() -> dict[str, dict[str, Any]]:
    """Return metadata for built-in deterministic script templates."""
    return {
        name: {
            "product": meta["product"],
            "description": meta["description"],
            "params": meta["params"],
        }
        for name, meta in STANDARD_TEMPLATES.items()
    }


def render_standard_template(
    template_name: str,
    params: Mapping[str, Any] | None = None,
) -> str:
    """Render a built-in deterministic script template with ASCII validation."""
    meta = STANDARD_TEMPLATES.get(template_name)
    if meta is None:
        raise KeyError(f"Unknown standard script template: {template_name!r}")
    return _render_template_text(str(meta["template"]), template_name, params)
