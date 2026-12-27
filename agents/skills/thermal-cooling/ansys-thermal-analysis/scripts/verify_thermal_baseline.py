# -*- coding: utf-8 -*-
"""Verification baseline script for 1D Fourier thermal conduction."""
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


def calculate_conduction_heat_flux(
    k: float,
    t_hot: float,
    t_cold: float,
    length: float,
) -> float:
    """Fourier law: q = k * (T_hot - T_cold) / L."""
    for name, val in (("k", k), ("t_hot", t_hot), ("t_cold", t_cold), ("length", length)):
        if not math.isfinite(val):
            raise ValueError(f"{name} must be finite.")
    if k <= 0.0:
        raise ValueError("Thermal conductivity k must be positive.")
    if length <= 0.0:
        raise ValueError("Length must be positive.")
    return k * (t_hot - t_cold) / length


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Verify 1D Fourier conduction baseline and thermal PyAnsys availability."
    )
    parser.add_argument("--k", type=float, default=200.0, help="Thermal conductivity (W/m-K).")
    parser.add_argument("--t-hot", type=float, default=100.0, help="Hot face temperature (C or K).")
    parser.add_argument("--t-cold", type=float, default=20.0, help="Cold face temperature (C or K).")
    parser.add_argument("--length", type=float, default=0.1, help="Conduction thickness (m).")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run offline environment preflight and Fourier law check without solvers.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    flux = calculate_conduction_heat_flux(args.k, args.t_hot, args.t_cold, args.length)
    is_default = (
        args.k == 200.0
        and args.t_hot == 100.0
        and args.t_cold == 20.0
        and args.length == 0.1
    )
    passed = math.isfinite(flux) and (abs(flux - 160000.0) < 1e-4 if is_default else True)

    payload = {
        "skill": "ansys-thermal-analysis",
        "mode": "dry-run" if args.dry_run else "verify",
        "env": {
            "python": sys.version.split()[0],
            "ansys_mechanical_core": _has_module("ansys.mechanical.core"),
            "ansys_systemcoupling_core": _has_module("ansys.systemcoupling.core"),
            "ansys_fluent_core": _has_module("ansys.fluent.core"),
        },
        "inputs": {
            "k_w_mk": args.k,
            "t_hot": args.t_hot,
            "t_cold": args.t_cold,
            "length_m": args.length,
        },
        "results": {
            "heat_flux_w_m2": round(flux, 6),
        },
        "passed": passed,
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
