#!/usr/bin/env python3
"""Configure and validate an ANSYS Rocky DEM particle injection specification."""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
from pathlib import Path
from typing import Any


def _has_module(name: str) -> bool:
    """Return True if a Python module or package can be resolved safely."""
    try:
        return importlib.util.find_spec(name) is not None
    except ModuleNotFoundError:
        return False


def detect_environment() -> dict[str, Any]:
    """Detect local ANSYS roots and Rocky/Fluent Python packages."""
    awp_roots = {
        key: value
        for key, value in sorted(os.environ.items())
        if key.startswith("AWP_ROOT") and value
    }
    packages = {
        "ansys.rocky.core": _has_module("ansys.rocky.core"),
        "ansys.fluent.core": _has_module("ansys.fluent.core"),
    }
    return {"awp_roots": awp_roots, "packages": packages}


def compute_injection_metrics(
    shape: str,
    radius_mm: float,
    density_kg_m3: float,
    mass_flow_rate_kg_s: float,
    youngs_modulus_gpa: float,
    poisson_ratio: float,
) -> dict[str, Any]:
    """Compute particle mass, number flow rate, and Rayleigh time step estimate."""
    if radius_mm <= 0 or density_kg_m3 <= 0 or mass_flow_rate_kg_s <= 0:
        raise ValueError("radius_mm, density_kg_m3, and mass_flow_rate_kg_s must be positive")
    if youngs_modulus_gpa <= 0 or not (-0.5 < poisson_ratio < 0.5):
        raise ValueError("youngs_modulus_gpa must be positive and poisson_ratio in (-0.5, 0.5)")

    r_m = radius_mm * 1e-3
    # Equivalent volume factor for non-spherical shapes relative to a sphere
    shape_factor = {"sphere": 1.0, "polyhedron": 0.78, "fiber": 0.25}[shape]
    volume_m3 = (4.0 / 3.0) * math.pi * (r_m ** 3) * shape_factor
    mass_kg = volume_m3 * density_kg_m3
    particles_per_s = mass_flow_rate_kg_s / mass_kg

    shear_modulus_pa = (youngs_modulus_gpa * 1e9) / (2.0 * (1.0 + poisson_ratio))
    rayleigh_dt_s = (math.pi * r_m * math.sqrt(density_kg_m3 / shear_modulus_pa)) / (
        0.1631 * poisson_ratio + 0.8766
    )

    return {
        "particle_shape": shape,
        "equivalent_radius_mm": radius_mm,
        "density_kg_m3": density_kg_m3,
        "mass_flow_rate_kg_s": mass_flow_rate_kg_s,
        "single_particle_volume_m3": volume_m3,
        "single_particle_mass_kg": mass_kg,
        "estimated_particles_per_s": round(particles_per_s, 2),
        "rayleigh_time_step_s": rayleigh_dt_s,
        "recommended_max_dt_s": 0.2 * rayleigh_dt_s,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compute and validate an ANSYS Rocky DEM particle injection setup."
    )
    parser.add_argument(
        "--shape",
        choices=["polyhedron", "sphere", "fiber"],
        default="polyhedron",
        help="Particle geometry class.",
    )
    parser.add_argument("--radius-mm", type=float, default=5.0, help="Equivalent radius in mm.")
    parser.add_argument("--density", type=float, default=2500.0, help="Particle density in kg/m^3.")
    parser.add_argument("--mass-flow-rate", type=float, default=10.0, help="Mass flow rate in kg/s.")
    parser.add_argument("--youngs-gpa", type=float, default=0.1, help="Effective Young's modulus in GPa.")
    parser.add_argument("--poisson", type=float, default=0.25, help="Poisson's ratio.")
    parser.add_argument("--output", default=None, help="Optional JSON output file path.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate inputs and report environment status without writing files.",
    )
    args = parser.parse_args()

    payload: dict[str, Any] = {
        "ok": True,
        "dry_run": args.dry_run,
        "environment": detect_environment(),
        "injection": compute_injection_metrics(
            shape=args.shape,
            radius_mm=args.radius_mm,
            density_kg_m3=args.density,
            mass_flow_rate_kg_s=args.mass_flow_rate,
            youngs_modulus_gpa=args.youngs_gpa,
            poisson_ratio=args.poisson,
        ),
    }

    if args.output and not args.dry_run:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        payload["output_file"] = str(out_path)

    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
