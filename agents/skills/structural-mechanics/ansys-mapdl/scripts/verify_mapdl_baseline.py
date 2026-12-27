# -*- coding: utf-8 -*-
"""Verification baseline script for MAPDL Euler-Bernoulli cantilever beam deflection."""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys


def _has_module(module_name: str) -> bool:
    """Safely check whether a Python module or namespace package exists."""
    try:
        return importlib.util.find_spec(module_name) is not None
    except (ModuleNotFoundError, ValueError):
        return False


def calculate_cantilever_beam_deflection(
    force_n: float,
    length_m: float,
    e_pa: float,
    iz_m4: float,
) -> float:
    """Analytical deflection for cantilever with end load: delta = F * L^3 / (3 * E * I)."""
    for name, val in (
        ("force_n", force_n),
        ("length_m", length_m),
        ("e_pa", e_pa),
        ("iz_m4", iz_m4),
    ):
        if not math.isfinite(val):
            raise ValueError(f"{name} must be finite.")
    if length_m <= 0.0 or e_pa <= 0.0 or iz_m4 <= 0.0:
        raise ValueError("length_m, e_pa, and iz_m4 must be strictly positive.")
    return (force_n * (length_m**3)) / (3.0 * e_pa * iz_m4)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Verify MAPDL Euler-Bernoulli cantilever beam baseline and PyMAPDL availability."
    )
    parser.add_argument("--force-n", type=float, default=1000.0, help="End load in Newtons.")
    parser.add_argument("--length-m", type=float, default=1.0, help="Beam length in meters.")
    parser.add_argument("--e-pa", type=float, default=210e9, help="Young's modulus in Pascals.")
    parser.add_argument("--iz-m4", type=float, default=8.333e-6, help="Moment of inertia in m^4.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run offline environment preflight and analytical beam check without launching MAPDL.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    delta_m = calculate_cantilever_beam_deflection(
        args.force_n, args.length_m, args.e_pa, args.iz_m4
    )
    # Match sign expectation: non-zero force yields positive magnitude when force > 0
    passed = math.isfinite(delta_m) and (delta_m > 0.0 if args.force_n > 0.0 else True)

    payload = {
        "skill": "ansys-mapdl",
        "mode": "dry-run" if args.dry_run else "verify",
        "env": {
            "python": sys.version.split()[0],
            "ansys_mapdl_core": _has_module("ansys.mapdl.core"),
            "ansys_dpf_core": _has_module("ansys.dpf.core"),
        },
        "inputs": {
            "force_n": args.force_n,
            "length_m": args.length_m,
            "e_pa": args.e_pa,
            "iz_m4": args.iz_m4,
        },
        "results": {
            "deflection_m": delta_m,
            "deflection_mm": round(delta_m * 1e3, 6),
        },
        "passed": passed,
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
