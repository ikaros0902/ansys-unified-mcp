#!/usr/bin/env python3
"""Generate and validate an ACP composite ply stackup specification."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
from pathlib import Path
from typing import Any


def _has_module(name: str) -> bool:
    """Return True if a Python module or package can be resolved safely."""
    try:
        return importlib.util.find_spec(name) is not None
    except ModuleNotFoundError:
        return False


def detect_environment() -> dict[str, Any]:
    """Detect local ANSYS roots and Python composite/material packages."""
    awp_roots = {
        key: value
        for key, value in sorted(os.environ.items())
        if key.startswith("AWP_ROOT") and value
    }
    packages = {
        "ansys.acp.core": _has_module("ansys.acp.core"),
        "ansys.grantami.recordlists": _has_module("ansys.grantami.recordlists"),
        "ansys.grantami.bomanalytics": _has_module("ansys.grantami.bomanalytics"),
    }
    return {"awp_roots": awp_roots, "packages": packages}


def build_stackup(
    angles: list[float],
    thickness_mm: float,
    material: str,
) -> dict[str, Any]:
    """Build a ply stackup table and check symmetry and balance."""
    if thickness_mm <= 0:
        raise ValueError("thickness_mm must be positive")
    if not angles:
        raise ValueError("angles must not be empty")

    plies = [
        {
            "ply_id": f"P_{idx + 1}",
            "angle_deg": float(angle),
            "thickness_mm": float(thickness_mm),
            "material": material,
        }
        for idx, angle in enumerate(angles)
    ]

    normalized = [round(a % 180.0, 6) for a in angles]
    is_symmetric = normalized == list(reversed(normalized))

    off_axis_counts: dict[float, int] = {}
    for angle in angles:
        mod = round(((angle + 90.0) % 180.0) - 90.0, 6)
        if mod not in (0.0, 90.0, -90.0):
            off_axis_counts[mod] = off_axis_counts.get(mod, 0) + 1
    is_balanced = all(
        off_axis_counts.get(theta, 0) == off_axis_counts.get(-theta, 0)
        for theta in off_axis_counts
    )

    total_thickness_mm = round(len(plies) * thickness_mm, 6)
    return {
        "total_plies": len(plies),
        "total_thickness_mm": total_thickness_mm,
        "is_symmetric": is_symmetric,
        "is_balanced": is_balanced,
        "stackup": plies,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate an ACP composite ply stackup JSON specification with symmetry checks."
    )
    parser.add_argument(
        "--angles",
        nargs="+",
        type=float,
        default=[0.0, 45.0, -45.0, 90.0, 90.0, -45.0, 45.0, 0.0],
        help="Ply fiber angles in degrees.",
    )
    parser.add_argument(
        "--thickness-mm",
        type=float,
        default=0.125,
        help="Single ply thickness in millimeters.",
    )
    parser.add_argument(
        "--material",
        default="Carbon_Epoxy_UD",
        help="Material identifier from Granta MI or Engineering Data.",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Optional path to write the JSON output file.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate inputs and report environment status without writing files.",
    )
    args = parser.parse_args()

    payload: dict[str, Any] = {
        "ok": True,
        "dry_run": args.dry_run,
        "environment": detect_environment(),
        "laminate": build_stackup(args.angles, args.thickness_mm, args.material),
    }

    if args.output and not args.dry_run:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        payload["output_file"] = str(out_path)

    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
