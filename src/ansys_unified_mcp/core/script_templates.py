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

    supplied = dict(params or {})
    required_names = sorted(set(_PLACEHOLDER_RE.findall(template_text)))
    missing = [name for name in required_names if name not in supplied]
    if missing:
        raise ValueError(f"Missing required template parameter(s): {', '.join(missing)}")

    serialized = {name: _serialize_literal(supplied[name], name) for name in required_names}
    rendered = _PLACEHOLDER_RE.sub(lambda match: serialized[match.group(1)], template_text)
    return _ensure_ascii(rendered, f"Rendered script {template_path.name}")
