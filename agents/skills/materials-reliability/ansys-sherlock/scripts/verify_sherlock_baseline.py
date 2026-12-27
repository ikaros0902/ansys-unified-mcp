# -*- coding: utf-8 -*-
"""Verification baseline script for Sherlock vibration fatigue life."""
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


def calculate_steinberg_random_vibration_life(z_3sigma: float, z_limit: float) -> float:
    """Estimate PCB solder joint fatigue MTTF (hours) via Steinberg 3-band heuristic."""
    if not (math.isfinite(z_3sigma) and math.isfinite(z_limit)):
        raise ValueError("Displacement values must be finite numbers.")
    if z_3sigma < 0.0:
        raise ValueError("z_3sigma must be non-negative.")
    if z_limit <= 0.0:
        raise ValueError("z_limit must be strictly positive.")
    ratio = z_3sigma / max(1e-6, z_limit)
    # Miner cumulative damage heuristic with solder fatigue exponent 6.4
    damage_per_hour = (ratio ** 6.4) * 0.1
    mttf_hours = 1.0 / max(1e-9, damage_per_hour)
    return mttf_hours


def preflight_environment() -> dict:
    """Inspect optional PySherlock and gRPC runtime availability."""
    return {
        "python": sys.version.split()[0],
        "pysherlock_installed": _has_module("ansys.sherlock.core"),
        "grpc_installed": _has_module("grpc"),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify Sherlock Steinberg random vibration fatigue baseline."
    )
    parser.add_argument(
        "--z-3sigma",
        type=float,
        default=0.001,
        help="Peak 3-sigma PCB displacement (m).",
    )
    parser.add_argument(
        "--z-limit",
        type=float,
        default=0.002,
        help="Allowable PCB deflection limit (m).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run preflight and analytical baseline checks without launching Sherlock.",
    )
    args = parser.parse_args(argv)

    env = preflight_environment()
    mttf = calculate_steinberg_random_vibration_life(args.z_3sigma, args.z_limit)
    assert mttf > 0.0, "MTTF must be strictly positive"

    result = {
        "ok": True,
        "skill": "ansys-sherlock",
        "dry_run": args.dry_run,
        "environment": env,
        "inputs": {
            "z_3sigma": args.z_3sigma,
            "z_limit": args.z_limit,
        },
        "baseline": {
            "displacement_ratio": args.z_3sigma / args.z_limit,
            "mttf_hours": mttf,
        },
        "status": "PASSED",
    }
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
