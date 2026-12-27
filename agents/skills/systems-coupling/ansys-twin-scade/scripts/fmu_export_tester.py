#!/usr/bin/env python3
"""Inspect and validate an FMI/FMU archive package using Python stdlib."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any


def _has_module(name: str) -> bool:
    """Return True if a Python module or package can be resolved safely."""
    try:
        return importlib.util.find_spec(name) is not None
    except ModuleNotFoundError:
        return False


def detect_environment() -> dict[str, Any]:
    """Detect local ANSYS roots and Twin/SCADE Python packages."""
    awp_roots = {
        key: value
        for key, value in sorted(os.environ.items())
        if key.startswith("AWP_ROOT") and value
    }
    packages = {
        "pytwin": _has_module("pytwin"),
        "fmpy": _has_module("fmpy"),
        "ansys.scadeone.core": _has_module("ansys.scadeone.core"),
    }
    return {"awp_roots": awp_roots, "packages": packages}


def inspect_fmu(fmu_path: Path) -> dict[str, Any]:
    """Open an FMU zip archive and inspect modelDescription.xml metadata."""
    if not fmu_path.is_file():
        raise FileNotFoundError(f"FMU file not found: {fmu_path}")

    with zipfile.ZipFile(fmu_path, "r") as zf:
        names = zf.namelist()
        if "modelDescription.xml" not in names:
            return {
                "fmu": str(fmu_path),
                "status": "FAILED",
                "error": "Missing modelDescription.xml in FMU root",
                "entry_count": len(names),
            }

        xml_bytes = zf.read("modelDescription.xml")
        root = ET.fromstring(xml_bytes)
        has_me = root.find("ModelExchange") is not None
        has_cs = root.find("CoSimulation") is not None
        binaries = [n for n in names if n.startswith("binaries/")]

        return {
            "fmu": str(fmu_path),
            "fmi_version": root.attrib.get("fmiVersion", "unknown"),
            "model_name": root.attrib.get("modelName", "unknown"),
            "model_exchange": has_me,
            "co_simulation": has_cs,
            "binary_entries": binaries,
            "entry_count": len(names),
            "status": "PASSED" if (has_me or has_cs) else "FAILED",
        }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate an FMI/FMU archive structure and modelDescription.xml metadata."
    )
    parser.add_argument("--fmu-file", default=None, help="Path to the .fmu archive file.")
    parser.add_argument("--output", default=None, help="Optional JSON output file path.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report environment status and validate arguments without reading an FMU archive.",
    )
    args = parser.parse_args()

    payload: dict[str, Any] = {
        "ok": True,
        "dry_run": args.dry_run,
        "environment": detect_environment(),
    }

    if args.dry_run or not args.fmu_file:
        payload["validation"] = {
            "fmu": args.fmu_file,
            "status": "SKIPPED_DRY_RUN" if args.dry_run else "NO_FMU_PROVIDED",
        }
    else:
        validation = inspect_fmu(Path(args.fmu_file))
        payload["validation"] = validation
        payload["ok"] = validation["status"] == "PASSED"

    if args.output and not args.dry_run:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        payload["output_file"] = str(out_path)

    print(json.dumps(payload, indent=2))
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
