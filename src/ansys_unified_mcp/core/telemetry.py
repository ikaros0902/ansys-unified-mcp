# -*- coding: utf-8 -*-
"""Lightweight JSONL token telemetry recorder for runtime MCP tool calls.

Records compact payload size and routing tier metrics into
``.runtime/telemetry/token_metrics.jsonl`` with sanitization and safe failure
handling. Never writes to stdout.

All comments and docstrings in this module strictly use ASCII English.
"""

from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger("ansys-unified-mcp.telemetry")

DEFAULT_TELEMETRY_PATH = Path(".runtime") / "telemetry" / "token_metrics.jsonl"

_SENSITIVE_KEY_RE = re.compile(
    r"(api[_-]?key|token|secret|password|passwd|authorization|credential)",
    re.IGNORECASE,
)


def _resolve_telemetry_path() -> Path:
    """Resolve the JSONL telemetry output path from env or default runtime dir."""
    env_path = os.environ.get("ANSYS_MCP_TELEMETRY_PATH", "").strip()
    if env_path:
        return Path(env_path)
    return DEFAULT_TELEMETRY_PATH


def _sanitize_value(value: str) -> str:
    """Sanitize a telemetry string using DataSanitizer when available."""
    cleaned = str(value or "")
    try:
        from ansys_unified_mcp.core.data_sanitizer import sanitize_text

        cleaned = sanitize_text(cleaned)
    except Exception:
        pass

    if _SENSITIVE_KEY_RE.search(cleaned):
        cleaned = re.sub(
            r"(?i)(api[_-]?key|token|secret|password|passwd|authorization|credential)\s*[:=]\s*\S+",
            r"\1=[REDACTED]",
            cleaned,
        )
    return cleaned


def record_tool_token_metric(tool_name: str, payload_chars: int, tier: str) -> None:
    """Append a single JSONL token telemetry record without raising on IO errors.

    Args:
        tool_name: Name of the tool or router operation executed.
        payload_chars: Character length of the serialized response payload.
        tier: Execution tier identifier (for example 'tier_1').
    """
    try:
        safe_chars = max(0, int(payload_chars))
        estimated_tokens = safe_chars // 4
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "tool_name": _sanitize_value(tool_name),
            "payload_chars": safe_chars,
            "estimated_tokens": estimated_tokens,
            "tier": _sanitize_value(tier),
        }

        target_path = _resolve_telemetry_path()
        target_path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(record, ensure_ascii=True) + "\n"
        with target_path.open("a", encoding="utf-8") as fh:
            fh.write(line)
    except Exception as exc:
        logger.warning("Failed to record tool token metric for '%s': %s", tool_name, exc)
