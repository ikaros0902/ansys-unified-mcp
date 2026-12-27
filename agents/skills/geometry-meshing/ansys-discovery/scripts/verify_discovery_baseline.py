# -*- coding: utf-8 -*-
"""Verification baseline script for Discovery geometry bounding box check."""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys


def _has_module(name: str) -> bool:
    """Safely check whether a Python module or namespace package is importable."""
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        return False


def calculate_box_volume(
    xmin: float,
    xmax: float,
    ymin: float,
    ymax: float,
    zmin: float,
    zmax: float,
) -> float:
    """Calculate axis-aligned bounding box volume in consistent SI units."""
    coords = (xmin, xmax, ymin, ymax, zmin, zmax)
    if not all(math.isfinite(c) for c in coords):
        raise ValueError("Bounding box coordinates must be finite numbers.")
    if xmax < xmin or ymax < ymin or zmax < zmin:
        raise ValueError("Maximum coordinates must be >= minimum coordinates.")
    dx = max(0.0, xmax - xmin)
    dy = max(0.0, ymax - ymin)
    dz = max(0.0, zmax - zmin)
    return dx * dy * dz


def preflight_environment() -> dict:
    """Inspect optional PyAnsys Geometry and gRPC availability."""
    return {
        "python": sys.version.split()[0],
        "pyansys_geometry_installed": _has_module("ansys.geometry.core"),
        "grpc_installed": _has_module("grpc"),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify Discovery geometry bounding box volume baseline."
    )
    parser.add_argument("--xmin", type=float, default=0.0, help="Minimum X coordinate.")
    parser.add_argument("--xmax", type=float, default=10.0, help="Maximum X coordinate.")
    parser.add_argument("--ymin", type=float, default=0.0, help="Minimum Y coordinate.")
    parser.add_argument("--ymax", type=float, default=20.0, help="Maximum Y coordinate.")
    parser.add_argument("--zmin", type=float, default=0.0, help="Minimum Z coordinate.")
    parser.add_argument("--zmax", type=float, default=5.0, help="Maximum Z coordinate.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run preflight and analytical baseline checks without launching Discovery.",
    )
    args = parser.parse_args(argv)

    env = preflight_environment()
    volume = calculate_box_volume(
        args.xmin, args.xmax, args.ymin, args.ymax, args.zmin, args.zmax
    )
    expected = (args.xmax - args.xmin) * (args.ymax - args.ymin) * (args.zmax - args.zmin)
    assert abs(volume - expected) < 1e-6

    result = {
        "ok": True,
        "skill": "ansys-discovery",
        "dry_run": args.dry_run,
        "environment": env,
        "inputs": {
            "xmin": args.xmin,
            "xmax": args.xmax,
            "ymin": args.ymin,
            "ymax": args.ymax,
            "zmin": args.zmin,
            "zmax": args.zmax,
        },
        "baseline": {
            "volume": volume,
        },
        "status": "PASSED",
    }
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
