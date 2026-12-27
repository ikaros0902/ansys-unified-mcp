# -*- coding: utf-8 -*-
"""Verification baseline script for Icepak 1D thermal resistance network."""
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


def calculate_junction_temperature(
    power_w: float,
    r_jc: float,
    r_cs: float,
    r_sa: float,
    t_ambient: float,
) -> float:
    """1D thermal resistance network: T_j = T_amb + P * (R_jc + R_cs + R_sa)."""
    for name, val in (
        ("power_w", power_w),
        ("r_jc", r_jc),
        ("r_cs", r_cs),
        ("r_sa", r_sa),
        ("t_ambient", t_ambient),
    ):
        if not math.isfinite(val):
            raise ValueError(f"{name} must be finite.")
    if power_w < 0.0:
        raise ValueError("power_w must be non-negative.")
    if r_jc < 0.0 or r_cs < 0.0 or r_sa < 0.0:
        raise ValueError("Thermal resistances (r_jc, r_cs, r_sa) must be non-negative.")
    return t_ambient + power_w * (r_jc + r_cs + r_sa)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Verify Icepak 1D thermal resistance baseline and PyAEDT availability."
    )
    parser.add_argument("--power-w", type=float, default=50.0, help="Device power in Watts.")
    parser.add_argument("--r-jc", type=float, default=0.5, help="Junction-to-case R (C/W).")
    parser.add_argument("--r-cs", type=float, default=0.2, help="Case-to-sink R (C/W).")
    parser.add_argument("--r-sa", type=float, default=0.8, help="Sink-to-ambient R (C/W).")
    parser.add_argument("--t-ambient", type=float, default=25.0, help="Ambient temperature (C).")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run offline environment preflight and 1D thermal check without AEDT Icepak.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    t_junction = calculate_junction_temperature(
        args.power_w, args.r_jc, args.r_cs, args.r_sa, args.t_ambient
    )
    total_r = args.r_jc + args.r_cs + args.r_sa
    is_default = (
        args.power_w == 50.0
        and args.r_jc == 0.5
        and args.r_cs == 0.2
        and args.r_sa == 0.8
        and args.t_ambient == 25.0
    )
    passed = math.isfinite(t_junction) and (
        abs(t_junction - 100.0) < 1e-4 if is_default else t_junction >= args.t_ambient
    )

    payload = {
        "skill": "ansys-icepak",
        "mode": "dry-run" if args.dry_run else "verify",
        "env": {
            "python": sys.version.split()[0],
            "ansys_aedt_core": _has_module("ansys.aedt.core"),
        },
        "inputs": {
            "power_w": args.power_w,
            "r_jc": args.r_jc,
            "r_cs": args.r_cs,
            "r_sa": args.r_sa,
            "t_ambient_c": args.t_ambient,
        },
        "results": {
            "total_thermal_resistance_c_w": round(total_r, 6),
            "junction_temperature_c": round(t_junction, 6),
        },
        "passed": passed,
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
