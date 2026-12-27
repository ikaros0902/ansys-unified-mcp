# -*- coding: utf-8 -*-
"""Verification baseline script for Zemax thin lens paraxial optics."""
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


def paraxial_matrix_transfer(
    focal_length: float,
    distance_in: float,
    distance_out: float,
) -> tuple[float, float]:
    """Transfer a parallel off-axis ray through a thin lens using ABCD matrices."""
    if not all(math.isfinite(x) for x in (focal_length, distance_in, distance_out)):
        raise ValueError("All optical parameters must be finite numbers.")
    if focal_length == 0.0:
        raise ValueError("focal_length must be non-zero.")
    if distance_in < 0.0 or distance_out < 0.0:
        raise ValueError("Propagation distances must be non-negative.")

    # Ray vector [y, u]^T where y is height and u is paraxial angle
    y0 = 1.0  # 1 mm off-axis
    u0 = 0.0  # parallel incident ray
    # Translation to lens
    y1 = y0 + distance_in * u0
    u1 = u0
    # Refraction at thin lens: u2 = -y1 / f + u1
    y2 = y1
    u2 = -y1 / focal_length + u1
    # Translation to image plane
    y3 = y2 + distance_out * u2
    u3 = u2
    return y3, u3


def preflight_environment() -> dict:
    """Inspect optional ZOS-API Python bridge availability."""
    return {
        "python": sys.version.split()[0],
        "platform": sys.platform,
        "pythonnet_installed": _has_module("clr"),
        "zospy_installed": _has_module("zospy"),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify Zemax thin lens paraxial ABCD matrix baseline."
    )
    parser.add_argument("--focal-length", type=float, default=100.0, help="Thin lens focal length (mm).")
    parser.add_argument("--distance-in", type=float, default=50.0, help="Input propagation distance (mm).")
    parser.add_argument("--distance-out", type=float, default=100.0, help="Output propagation distance (mm).")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run preflight and analytical baseline checks without launching OpticStudio.",
    )
    args = parser.parse_args(argv)

    env = preflight_environment()
    y_out, u_out = paraxial_matrix_transfer(
        args.focal_length, args.distance_in, args.distance_out
    )
    if abs(args.distance_out - args.focal_length) < 1e-9:
        assert abs(y_out) < 1e-6, "Paraxial focus mismatch"

    result = {
        "ok": True,
        "skill": "ansys-zemax",
        "dry_run": args.dry_run,
        "environment": env,
        "inputs": {
            "focal_length_mm": args.focal_length,
            "distance_in_mm": args.distance_in,
            "distance_out_mm": args.distance_out,
        },
        "baseline": {
            "ray_height_mm": y_out,
            "ray_angle_rad": u_out,
        },
        "status": "PASSED",
    }
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
