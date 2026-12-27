#!/usr/bin/env python3
"""Motor-CAD PMSM duty cycle and operating-point preflight CLI tool."""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import sys
from pathlib import Path
from typing import Any


def detect_environment() -> dict[str, Any]:
    """Detect installed PyMotorCAD package and ANSYS root environment variables."""
    awp_roots = {
        key: val
        for key, val in sorted(os.environ.items())
        if key.startswith("AWP_ROOT") and val
    }
    return {
        "pymotorcad_installed": importlib.util.find_spec("ansys.motorcad.core") is not None,
        "awp_env_roots": awp_roots,
        "solver_available": bool(awp_roots),
    }


def evaluate_duty_cycle(
    rated_power_kw: float = 150.0,
    max_rpm: float = 16000.0,
    base_rpm: float = 4500.0,
    pole_pairs: int = 4,
    dc_bus_v: float = 400.0,
    cooling_type: str = "Water_Jacket_Housing",
) -> dict[str, Any]:
    """Compute analytical PMSM operating envelope summary for Motor-CAD setup."""
    if rated_power_kw <= 0:
        raise ValueError("rated_power_kw must be positive")
    if max_rpm <= 0 or base_rpm <= 0:
        raise ValueError("max_rpm and base_rpm must be positive")
    if base_rpm > max_rpm:
        raise ValueError("base_rpm must not exceed max_rpm")
    if pole_pairs < 1:
        raise ValueError("pole_pairs must be at least 1")

    omega_base_rad_s = base_rpm * (2.0 * math.pi / 60.0)
    omega_max_rad_s = max_rpm * (2.0 * math.pi / 60.0)
    rated_torque_nm = (rated_power_kw * 1000.0) / omega_base_rad_s
    max_speed_torque_nm = (rated_power_kw * 1000.0) / omega_max_rad_s
    max_elec_freq_hz = (max_rpm / 60.0) * pole_pairs
    svpwm_phase_v_rms = dc_bus_v / math.sqrt(6.0)

    return {
        "tool": "ansys-motorcad",
        "rated_power_kw": rated_power_kw,
        "dc_bus_v": dc_bus_v,
        "svpwm_max_phase_v_rms": round(svpwm_phase_v_rms, 2),
        "speed_envelope": {
            "base_rpm": base_rpm,
            "max_rpm": max_rpm,
            "field_weakening_ratio": round(max_rpm / base_rpm, 3),
            "rated_torque_nm": round(rated_torque_nm, 2),
            "torque_at_max_rpm_nm": round(max_speed_torque_nm, 2),
            "max_electrical_freq_hz": round(max_elec_freq_hz, 2),
        },
        "thermal_defaults": {
            "cooling_type": cooling_type,
            "winding_ref_temp_c": 100.0,
            "magnet_ref_temp_c": 80.0,
        },
        "environment": detect_environment(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate Motor-CAD PMSM duty cycle envelope as JSON.")
    parser.add_argument("--rated-power-kw", type=float, default=150.0)
    parser.add_argument("--base-rpm", type=float, default=4500.0)
    parser.add_argument("--max-rpm", type=float, default=16000.0)
    parser.add_argument("--pole-pairs", type=int, default=4)
    parser.add_argument("--dc-bus-v", type=float, default=400.0)
    parser.add_argument("--cooling-type", default="Water_Jacket_Housing")
    parser.add_argument("--output", default=None, help="Optional path to write JSON output")
    parser.add_argument("--dry-run", action="store_true", help="Print JSON output without writing files")
    args = parser.parse_args(argv)

    summary = evaluate_duty_cycle(
        rated_power_kw=args.rated_power_kw,
        max_rpm=args.max_rpm,
        base_rpm=args.base_rpm,
        pole_pairs=args.pole_pairs,
        dc_bus_v=args.dc_bus_v,
        cooling_type=args.cooling_type,
    )
    summary["dry_run"] = bool(args.dry_run)
    payload = json.dumps(summary, indent=2, ensure_ascii=False)

    if args.dry_run or not args.output:
        print(payload)
    else:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload + "\n", encoding="utf-8")
        print(payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
