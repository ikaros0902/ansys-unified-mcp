# -*- coding: utf-8 -*-
"""Zero-token delivery manifest validation (FP-Story-04).

A delivery manifest is a JSON object describing a Stage-3 package:
    {"target": "CLI_BATCH", "entry": "run.ps1", "files": ["a.ps1"], ...}
Validation rejects external CDN URLs, unresolved template placeholders and
path traversal so that packages stay offline and self-contained.
"""

from __future__ import annotations

from enum import Enum
import json
from pathlib import Path
import re
from typing import Any


class DeliveryTarget(str, Enum):
    """Supported zero-token delivery targets."""

    CLI_BATCH = "CLI_BATCH"
    POWERSHELL_GUI = "POWERSHELL_GUI"
    EMBEDDED_HTML = "EMBEDDED_HTML"
    FASTAPI_SERVICE = "FASTAPI_SERVICE"


_URL_RE = re.compile(r"(?:https?:)?//[A-Za-z0-9][^\s\"'<>]*", re.IGNORECASE)
_PLACEHOLDER_RE = re.compile(r"\{\{\s*[^{}]*\}\}|<<[A-Za-z0-9_ ]+>>|\$\{[A-Za-z0-9_]+\}")
_PATH_KEYS = ("entry", "files", "output_dir", "path", "paths")


def _walk_strings(node: Any, key: str = ""):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _walk_strings(v, str(k))
    elif isinstance(node, list):
        for item in node:
            yield from _walk_strings(item, key)
    elif isinstance(node, str):
        yield key, node


def _is_traversal(value: str) -> bool:
    norm = value.replace("\\", "/")
    if norm.startswith("/") or re.match(r"^[A-Za-z]:", norm):
        return True
    return ".." in norm.split("/")


def validate_zero_token_manifest(manifest_path: str | Path) -> tuple[bool, list[str]]:
    """Validate a manifest file. Returns (ok, list_of_error_messages)."""
    errors: list[str] = []
    path = Path(manifest_path)
    if not path.is_file():
        return False, [f"MANIFEST_NOT_FOUND: {path}"]
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        return False, [f"MANIFEST_NOT_JSON: {exc}"]
    if not isinstance(data, dict):
        return False, ["MANIFEST_NOT_JSON: root must be an object"]

    target = data.get("target")
    if target not in {t.value for t in DeliveryTarget}:
        errors.append(f"INVALID_TARGET: {target!r}")

    for key, value in _walk_strings(data):
        if _URL_RE.search(value):
            errors.append(f"EXTERNAL_URL: {key}={value!r}")
        if _PLACEHOLDER_RE.search(value):
            errors.append(f"UNRESOLVED_PLACEHOLDER: {key}={value!r}")
        if key in _PATH_KEYS and _is_traversal(value):
            errors.append(f"PATH_TRAVERSAL: {key}={value!r}")
    return (not errors), errors
