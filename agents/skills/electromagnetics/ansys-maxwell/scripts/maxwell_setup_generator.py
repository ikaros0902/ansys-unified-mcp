#!/usr/bin/env python3
"""Maxwell 2D/3D motor transient setup generator and preflight CLI tool."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from pathlib import Path
from typing import Any


def detect_environment() -> dict[str, Any]:
    """Detect installed PyAEDT package and AEDT root environment variables."""
    aedt_roots = {
        key: val
        for key, val in sorted(os.environ.items())
        if key.startswith(("ANSYSEM_ROOT", "AWP_ROOT")) and val
    }
    return {
        "pyaedt_installed": importlib.util.find_spec("ansys.aedt.core") is not None,
        "aedt_env_roots": aedt_roots,
        "solver_available": bool(aedt_roots),
    }


def build_maxwell_setup(
    motor_type: str = "pmsm",
    rpm: float = 3000.0,
    pole_pairs: int = 4,
    steps_per_cycle: int = 60,
    cycles: float = 2.0,
) -> dict[str, Any]:
    """Compute electrical frequency, transient time step, and stop time."""
    if rpm <= 0:
        raise ValueError("rpm must be positive")
    if pole_pairs < 1:
        raise ValueError("pole_pairs must be at least 1")
    if steps_per_cycle < 10:
        raise ValueError("steps_per_cycle must be at least 10")
    if cycles <= 0:
        raise ValueError("cycles must be positive")

    mech_freq_hz = rpm / 60.0
    elec_freq_hz = mech_freq_hz * pole_pairs
    elec_period_sec = 1.0 / elec_freq_hz
    time_step_sec = elec_period_sec / steps_per_cycle
    stop_time_sec = elec_period_sec * cycles
    mech_deg_per_step = (360.0 * mech_freq_hz) * time_step_sec

    return {
        "tool": "ansys-maxwell",
        "motor_type": motor_type,
        "solution_type": "Transient",
        "units": {"length": "mm", "time": "s", "speed": "rpm"},
        "operating_point": {
            "speed_rpm": rpm,
            "pole_pairs": pole_pairs,
            "mechanical_freq_hz": round(mech_freq_hz, 4),
            "electrical_freq_hz": round(elec_freq_hz, 4),
            "electrical_period_sec": round(elec_period_sec, 8),
        },
        "transient_setup": {
            "steps_per_electrical_cycle": steps_per_cycle,
            "cycles": cycles,
            "time_step_sec": time_step_sec,
            "stop_time_sec": stop_time_sec,
            "mechanical_deg_per_step": round(mech_deg_per_step, 4),
            "core_loss_start_time_sec": elec_period_sec if cycles >= 2.0 else 0.0,
        },
        "environment": detect_environment(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate Maxwell motor transient setup parameters as JSON.")
    parser.add_argument("--motor-type", choices=["bldc", "pmsm", "im"], default="pmsm")
    parser.add_argument("--rpm", type=float, default=3000.0, help="Rotor speed in RPM")
    parser.add_argument("--pole-pairs", type=int, default=4, help="Number of magnetic pole pairs")
    parser.add_argument("--steps-per-cycle", type=int, default=60, help="Time steps per electrical cycle")
    parser.add_argument("--cycles", type=float, default=2.0, help="Number of electrical cycles to simulate")
    parser.add_argument("--output", default=None, help="Optional path to write JSON output")
    parser.add_argument("--dry-run", action="store_true", help="Print JSON config without writing files")
    args = parser.parse_args(argv)

    config = build_maxwell_setup(
        motor_type=args.motor_type,
        rpm=args.rpm,
        pole_pairs=args.pole_pairs,
        steps_per_cycle=args.steps_per_cycle,
        cycles=args.cycles,
    )
    config["dry_run"] = bool(args.dry_run)
    payload = json.dumps(config, indent=2, ensure_ascii=False)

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
