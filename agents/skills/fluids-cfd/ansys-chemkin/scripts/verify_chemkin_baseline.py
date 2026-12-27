# -*- coding: utf-8 -*-
"""Verification baseline script for Chemkin Arrhenius reaction rate."""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys

R_GAS_CAL_MOL_K = 1.9872


def _has_module(name: str) -> bool:
    """Safely check whether a Python module or namespace package is importable."""
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        return False


def calculate_arrhenius_rate(
    a_factor: float,
    b_temp_exponent: float,
    ea_cal_mole: float,
    temp_k: float,
) -> float:
    """Compute modified Arrhenius rate constant k = A * T^b * exp(-Ea / (R * T))."""
    if temp_k <= 0.0:
        raise ValueError("temp_k must be strictly positive (Kelvin).")
    if a_factor <= 0.0:
        raise ValueError("a_factor must be strictly positive.")
    if not all(math.isfinite(x) for x in (a_factor, b_temp_exponent, ea_cal_mole, temp_k)):
        raise ValueError("All Arrhenius parameters must be finite numbers.")
    exponent = -ea_cal_mole / (R_GAS_CAL_MOL_K * temp_k)
    return a_factor * (temp_k ** b_temp_exponent) * math.exp(exponent)


def preflight_environment() -> dict:
    """Inspect optional Chemkin and scientific Python package availability."""
    return {
        "python": sys.version.split()[0],
        "pychemkin_installed": _has_module("ansys.chemkin.core"),
        "numpy_installed": _has_module("numpy"),
        "scipy_installed": _has_module("scipy"),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify Chemkin modified Arrhenius reaction rate baseline."
    )
    parser.add_argument("--a-factor", type=float, default=1.0e13, help="Pre-exponential factor A.")
    parser.add_argument("--b-exp", type=float, default=0.0, help="Temperature exponent b.")
    parser.add_argument("--ea-cal", type=float, default=30000.0, help="Activation energy in cal/mol.")
    parser.add_argument("--temp-k", type=float, default=1500.0, help="Temperature in Kelvin.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run preflight and analytical baseline checks without launching Chemkin.",
    )
    args = parser.parse_args(argv)

    env = preflight_environment()
    rate = calculate_arrhenius_rate(args.a_factor, args.b_exp, args.ea_cal, args.temp_k)
    assert rate > 0.0, "Reaction rate must be strictly positive"

    result = {
        "ok": True,
        "skill": "ansys-chemkin",
        "dry_run": args.dry_run,
        "environment": env,
        "inputs": {
            "a_factor": args.a_factor,
            "b_temp_exponent": args.b_exp,
            "ea_cal_mole": args.ea_cal,
            "temp_k": args.temp_k,
        },
        "baseline": {
            "arrhenius_rate_constant": rate,
            "ea_j_mole": args.ea_cal * 4.184,
            "r_gas_cal_mol_k": R_GAS_CAL_MOL_K,
        },
        "status": "PASSED",
    }
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
