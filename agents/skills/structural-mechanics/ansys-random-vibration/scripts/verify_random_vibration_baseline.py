# -*- coding: utf-8 -*-
"""Verification baseline script for Miles equation random vibration."""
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


def calculate_miles_equation_grms(fn: float, psd_g2_hz: float, q_factor: float) -> float:
    """Miles single-DOF equation: G_rms = sqrt(pi/2 * fn * Q * PSD)."""
    for name, val in (("fn", fn), ("psd_g2_hz", psd_g2_hz), ("q_factor", q_factor)):
        if not math.isfinite(val):
            raise ValueError(f"{name} must be finite.")
    if fn <= 0.0 or psd_g2_hz < 0.0 or q_factor <= 0.0:
        raise ValueError("fn and q_factor must be positive, and psd_g2_hz must be non-negative.")
    return math.sqrt((math.pi / 2.0) * fn * q_factor * psd_g2_hz)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Verify Miles equation 1-sigma Grms baseline and PyMechanical availability."
    )
    parser.add_argument("--fn", type=float, default=100.0, help="Natural frequency in Hz.")
    parser.add_argument("--psd", type=float, default=0.04, help="Input PSD in g^2/Hz.")
    parser.add_argument("--q-factor", type=float, default=10.0, help="Quality factor Q = 1/(2*zeta).")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run offline environment preflight and Miles equation check without Mechanical.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    g_rms = calculate_miles_equation_grms(args.fn, args.psd, args.q_factor)
    zeta = 1.0 / (2.0 * args.q_factor)
    # Default reference (100 Hz, 0.04 g^2/Hz, Q=10) yields ~7.9267 G
    passed = math.isfinite(g_rms) and g_rms >= 0.0
    if args.fn == 100.0 and args.psd == 0.04 and args.q_factor == 10.0:
        passed = 7.0 < g_rms < 9.0

    payload = {
        "skill": "ansys-random-vibration",
        "mode": "dry-run" if args.dry_run else "verify",
        "env": {
            "python": sys.version.split()[0],
            "ansys_mechanical_core": _has_module("ansys.mechanical.core"),
            "ansys_sherlock_core": _has_module("ansys.sherlock.core"),
        },
        "inputs": {
            "fn_hz": args.fn,
            "psd_g2_hz": args.psd,
            "q_factor": args.q_factor,
            "damping_ratio_zeta": round(zeta, 6),
        },
        "results": {
            "grms_1sigma": round(g_rms, 6),
            "grms_3sigma": round(3.0 * g_rms, 6),
        },
        "passed": passed,
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
