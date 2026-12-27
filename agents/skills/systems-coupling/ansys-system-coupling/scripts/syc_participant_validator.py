#!/usr/bin/env python3
"""Validate an ANSYS System Coupling participant and interface configuration."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
from pathlib import Path
from typing import Any

MAPPING_RECOMMENDATIONS: dict[str, dict[str, str]] = {
    "fsi": {
        "fluid_to_solid": "Force (Conservative)",
        "solid_to_fluid": "IncrementalDisplacement (Profile-Preserving)",
    },
    "cht": {
        "fluid_to_solid": "HeatRate (Conservative) or HTC+Tref",
        "solid_to_fluid": "Temperature (Profile-Preserving)",
    },
}


def _has_module(name: str) -> bool:
    """Return True if a Python module or package can be resolved safely."""
    try:
        return importlib.util.find_spec(name) is not None
    except ModuleNotFoundError:
        return False


def detect_environment() -> dict[str, Any]:
    """Detect local ANSYS roots and System Coupling Python packages."""
    awp_roots = {
        key: value
        for key, value in sorted(os.environ.items())
        if key.startswith("AWP_ROOT") and value
    }
    packages = {
        "ansys.systemcoupling.core": _has_module("ansys.systemcoupling.core"),
        "ansys.fluent.core": _has_module("ansys.fluent.core"),
        "ansys.mapdl.core": _has_module("ansys.mapdl.core"),
    }
    return {"awp_roots": awp_roots, "packages": packages}


def validate_interface(
    fluid_case: str,
    struct_case: str,
    physics_mode: str,
    dry_run: bool,
) -> dict[str, Any]:
    """Validate participant names, optional file existence, and mapping rules."""
    issues: list[str] = []
    if not fluid_case.strip():
        issues.append("fluid_case must be non-empty")
    if not struct_case.strip():
        issues.append("struct_case must be non-empty")

    fluid_exists = Path(fluid_case).is_file() if fluid_case else False
    struct_exists = Path(struct_case).is_file() if struct_case else False
    if not dry_run:
        if not fluid_exists:
            issues.append(f"fluid_case file not found: {fluid_case}")
        if not struct_exists:
            issues.append(f"struct_case file not found: {struct_case}")

    return {
        "physics_mode": physics_mode,
        "fluid_participant": fluid_case,
        "fluid_file_exists": fluid_exists,
        "structural_participant": struct_case,
        "structural_file_exists": struct_exists,
        "recommended_mapping": MAPPING_RECOMMENDATIONS[physics_mode],
        "issues": issues,
        "status": "VALID_INTERFACE" if not issues else "NEEDS_ATTENTION",
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate an ANSYS System Coupling interface definition."
    )
    parser.add_argument("--fluid-case", default="fluid.cas.h5", help="Fluid participant case path.")
    parser.add_argument("--struct-case", default="struct.dat", help="Structural/thermal participant path.")
    parser.add_argument(
        "--mode",
        choices=["fsi", "cht"],
        default="fsi",
        help="Coupling physics mode.",
    )
    parser.add_argument("--output", default=None, help="Optional JSON output file path.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate configuration and report environment status without requiring case files on disk.",
    )
    args = parser.parse_args()

    validation = validate_interface(args.fluid_case, args.struct_case, args.mode, args.dry_run)
    payload: dict[str, Any] = {
        "ok": validation["status"] == "VALID_INTERFACE",
        "dry_run": args.dry_run,
        "environment": detect_environment(),
        "validation": validation,
    }

    if args.output and not args.dry_run:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        payload["output_file"] = str(out_path)

    print(json.dumps(payload, indent=2))
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
