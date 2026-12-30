"""Read-only static validator for LS-DYNA keyword (.k) files.

Checks required and recommended keywords, scans non-comment lines for NaN/inf
tokens, and verifies that *PART SECID and MID references exist in parsed
*SECTION_* and *MAT_* definitions.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REQUIRED_KEYWORDS = (
    "*KEYWORD",
    "*END",
    "*PART",
    "*SECTION_",
    "*MAT_",
    "*CONTROL_TERMINATION",
    "*DATABASE_BINARY_D3PLOT",
)

RECOMMENDED_KEYWORDS = (
    "*CONTROL_ENERGY",
)

_NAN_INF_RE = re.compile(
    r"(?<![A-Za-z0-9_])[-+]?(?:nan|inf)(?![A-Za-z0-9_])",
    re.IGNORECASE,
)

_STATUS_RANK = {"PASS": 0, "WARN": 1, "FAIL": 2}


def _worst_status(*statuses: str) -> str:
    return max(statuses, key=lambda s: _STATUS_RANK.get(s, 2))


def _tokenize_card(line: str) -> list[str]:
    if "," in line:
        return [tok.strip() for tok in line.split(",") if tok.strip()]
    return line.split()


def _try_int(token: str) -> int | None:
    try:
        return int(token)
    except ValueError:
        return None


def _parse_first_int(line: str) -> int | None:
    tokens = _tokenize_card(line)
    if not tokens:
        return None
    return _try_int(tokens[0])


def _parse_id_from_block(kw: str, data_lines: list[str]) -> int | None:
    """Extract the ID from a *SECTION_* or *MAT_* block, skipping title line on *_TITLE."""
    if not data_lines:
        return None
    kw_head = kw.split()[0]
    idx = 1 if kw_head.endswith("_TITLE") else 0
    if idx >= len(data_lines):
        return None
    return _parse_first_int(data_lines[idx])


def _parse_part_refs(data_lines: list[str]) -> tuple[int | None, int | None, int | None]:
    """Extract (pid, secid, mid) from the numeric card line of a *PART block."""
    if not data_lines:
        return (None, None, None)

    for candidate in data_lines[:2]:
        tokens = _tokenize_card(candidate)
        if len(tokens) >= 3:
            pid = _try_int(tokens[0])
            secid = _try_int(tokens[1])
            mid = _try_int(tokens[2])
            if pid is not None and secid is not None and mid is not None:
                return (pid, secid, mid)
    return (None, None, None)


def validate_kfile_text(text: str) -> dict[str, Any]:
    """Validate LS-DYNA keyword file text without modifying any files."""
    status = "PASS"
    findings: list[str] = []
    warnings: list[str] = []
    nan_inf_lines: list[dict[str, Any]] = []

    present_keywords: list[str] = []
    blocks: list[tuple[str, list[str]]] = []
    current_kw: str | None = None
    current_data: list[str] = []

    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("$"):
            continue

        if _NAN_INF_RE.search(stripped):
            nan_inf_lines.append({"line": line_no, "text": stripped})

        if stripped.startswith("*"):
            if current_kw is not None:
                blocks.append((current_kw, current_data))
            current_kw = stripped.upper()
            present_keywords.append(current_kw)
            current_data = []
        elif current_kw is not None:
            current_data.append(stripped)

    if current_kw is not None:
        blocks.append((current_kw, current_data))

    missing_required: list[str] = []
    for req_kw in REQUIRED_KEYWORDS:
        if not any(kw.startswith(req_kw) for kw in present_keywords):
            missing_required.append(req_kw)

    if missing_required:
        status = _worst_status(status, "FAIL")
        findings.append(
            "Missing required keyword(s): {0}.".format(", ".join(missing_required))
        )

    for rec_kw in RECOMMENDED_KEYWORDS:
        if not any(kw.startswith(rec_kw) for kw in present_keywords):
            msg = "Missing recommended keyword: {0}.".format(rec_kw)
            warnings.append(msg)
            status = _worst_status(status, "WARN")

    if nan_inf_lines:
        status = _worst_status(status, "FAIL")
        line_nums = ", ".join(str(item["line"]) for item in nan_inf_lines[:10])
        findings.append(
            "Detected NaN/inf token(s) on non-comment line(s): {0}.".format(line_nums)
        )

    section_ids: set[int] = set()
    mat_ids: set[int] = set()
    parts: list[tuple[int | None, int | None, int | None]] = []

    for kw, data_lines in blocks:
        if kw == "*PART" or kw.startswith("*PART "):
            parts.append(_parse_part_refs(data_lines))
        elif kw.startswith("*SECTION_"):
            sec_id = _parse_id_from_block(kw, data_lines)
            if sec_id is not None:
                section_ids.add(sec_id)
        elif kw.startswith("*MAT_") and not kw.startswith("*MAT_ADD_"):
            mat_id = _parse_id_from_block(kw, data_lines)
            if mat_id is not None:
                mat_ids.add(mat_id)

    for pid, secid, mid in parts:
        if secid is not None and secid not in section_ids:
            status = _worst_status(status, "FAIL")
            findings.append(
                "*PART PID={0} references undefined SECID={1}.".format(pid, secid)
            )
        if mid is not None and mid not in mat_ids:
            status = _worst_status(status, "FAIL")
            findings.append(
                "*PART PID={0} references undefined MID={1}.".format(pid, mid)
            )

    return {
        "status": status,
        "missing_required": missing_required,
        "warnings": warnings,
        "nan_inf_lines": nan_inf_lines,
        "part_count": len(parts),
        "section_ids": sorted(section_ids),
        "mat_ids": sorted(mat_ids),
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only static validator for LS-DYNA keyword (.k) files."
    )
    parser.add_argument(
        "--kfile",
        required=True,
        help="Path to the LS-DYNA keyword (.k) file to validate.",
    )
    args = parser.parse_args(argv)

    kfile_path = Path(args.kfile)
    text = kfile_path.read_text(encoding="utf-8", errors="replace")
    result = validate_kfile_text(text)
    print(json.dumps(result, indent=2))
    return 1 if result["status"] == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
