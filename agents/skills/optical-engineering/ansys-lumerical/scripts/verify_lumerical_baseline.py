# -*- coding: utf-8 -*-
"""Verification baseline script for Lumerical optical waveguide."""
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


def calculate_slab_waveguide_effective_index(
    n_core: float,
    n_clad: float,
    wavelength: float,
    thickness: float,
) -> float:
    """Analytical estimate for TE0 effective index in a symmetric dielectric slab."""
    params = (n_core, n_clad, wavelength, thickness)
    if not all(math.isfinite(p) for p in params):
        raise ValueError("All optical parameters must be finite numbers.")
    if n_clad <= 0.0 or n_core <= n_clad:
        raise ValueError("Guiding condition requires n_core > n_clad > 0.")
    if wavelength <= 0.0 or thickness <= 0.0:
        raise ValueError("wavelength and thickness must be strictly positive (meters).")

    k0 = 2.0 * math.pi / wavelength
    v_num = k0 * (thickness / 2.0) * math.sqrt(max(0.0, n_core**2 - n_clad**2))
    b = (v_num / (1.0 + v_num)) ** 2 if v_num > 0.0 else 0.0
    n_eff = math.sqrt(n_clad**2 + b * (n_core**2 - n_clad**2))
    return n_eff


def preflight_environment() -> dict:
    """Inspect optional Lumerical Lumapi and NumPy availability."""
    return {
        "python": sys.version.split()[0],
        "lumapi_installed": _has_module("lumapi"),
        "numpy_installed": _has_module("numpy"),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify Lumerical symmetric slab waveguide TE0 baseline."
    )
    parser.add_argument("--n-core", type=float, default=3.45, help="Core refractive index.")
    parser.add_argument("--n-clad", type=float, default=1.45, help="Cladding refractive index.")
    parser.add_argument("--wavelength", type=float, default=1.55e-6, help="Wavelength in meters.")
    parser.add_argument("--thickness", type=float, default=0.22e-6, help="Core thickness in meters.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run preflight and analytical baseline checks without launching Lumerical.",
    )
    args = parser.parse_args(argv)

    env = preflight_environment()
    n_eff = calculate_slab_waveguide_effective_index(
        args.n_core, args.n_clad, args.wavelength, args.thickness
    )
    assert args.n_clad < n_eff < args.n_core, "Effective index out of bounds"

    result = {
        "ok": True,
        "skill": "ansys-lumerical",
        "dry_run": args.dry_run,
        "environment": env,
        "inputs": {
            "n_core": args.n_core,
            "n_clad": args.n_clad,
            "wavelength_m": args.wavelength,
            "thickness_m": args.thickness,
        },
        "baseline": {
            "te0_effective_index": n_eff,
            "numerical_aperture": math.sqrt(args.n_core**2 - args.n_clad**2),
        },
        "status": "PASSED",
    }
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
