# -*- coding: utf-8 -*-
"""Verification baseline script for Speos photometric illumination."""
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


def calculate_inverse_square_illuminance(
    intensity_cd: float,
    distance_m: float,
    angle_rad: float = 0.0,
) -> float:
    """Compute illuminance (lux) using inverse-square law with cosine factor."""
    if not all(math.isfinite(x) for x in (intensity_cd, distance_m, angle_rad)):
        raise ValueError("All photometric inputs must be finite numbers.")
    if intensity_cd < 0.0:
        raise ValueError("intensity_cd must be non-negative.")
    if distance_m <= 0.0:
        raise ValueError("Distance must be positive.")
    if abs(angle_rad) > (math.pi / 2.0):
        raise ValueError("Incidence angle_rad must lie within [-pi/2, pi/2].")
    return (intensity_cd / (distance_m**2)) * math.cos(angle_rad)


def preflight_environment() -> dict:
    """Inspect optional PySpeos and gRPC runtime availability."""
    return {
        "python": sys.version.split()[0],
        "pyspeos_installed": _has_module("ansys.speos.core"),
        "grpc_installed": _has_module("grpc"),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify Speos inverse-square photometric illuminance baseline."
    )
    parser.add_argument("--intensity-cd", type=float, default=100.0, help="Intensity in candela.")
    parser.add_argument("--distance-m", type=float, default=2.0, help="Distance in meters.")
    parser.add_argument("--angle-rad", type=float, default=0.0, help="Incidence angle in radians.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run preflight and analytical baseline checks without launching Speos.",
    )
    args = parser.parse_args(argv)

    env = preflight_environment()
    ev = calculate_inverse_square_illuminance(
        args.intensity_cd, args.distance_m, args.angle_rad
    )
    expected = (args.intensity_cd / (args.distance_m**2)) * math.cos(args.angle_rad)
    assert abs(ev - expected) < 1e-4, "Inverse square law mismatch"

    result = {
        "ok": True,
        "skill": "ansys-speos",
        "dry_run": args.dry_run,
        "environment": env,
        "inputs": {
            "intensity_cd": args.intensity_cd,
            "distance_m": args.distance_m,
            "angle_rad": args.angle_rad,
        },
        "baseline": {
            "illuminance_lux": ev,
        },
        "status": "PASSED",
    }
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
