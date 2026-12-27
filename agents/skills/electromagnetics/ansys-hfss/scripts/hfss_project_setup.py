#!/usr/bin/env python3
"""PyAEDT HFSS project configuration and preflight CLI tool."""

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


def build_hfss_config(
    project: str,
    freq_ghz: float = 2.4,
    max_passes: int = 15,
    delta_s: float = 0.02,
    sweep_start_ghz: float | None = None,
    sweep_stop_ghz: float | None = None,
    sweep_step_ghz: float = 0.05,
    boundary: str = "Radiation",
) -> dict[str, Any]:
    """Validate inputs and construct a structured HFSS setup dictionary."""
    if freq_ghz <= 0:
        raise ValueError("freq_ghz must be positive")
    if max_passes < 1:
        raise ValueError("max_passes must be at least 1")
    if not (0.0 < delta_s < 1.0):
        raise ValueError("delta_s must be between 0 and 1")

    start_ghz = sweep_start_ghz if sweep_start_ghz is not None else round(freq_ghz * 0.5, 4)
    stop_ghz = sweep_stop_ghz if sweep_stop_ghz is not None else round(freq_ghz * 1.5, 4)
    if start_ghz >= stop_ghz:
        raise ValueError("sweep_start_ghz must be less than sweep_stop_ghz")

    c0_mm_ghz = 299.792458
    lambda0_mm = c0_mm_ghz / freq_ghz
    return {
        "tool": "ansys-hfss",
        "project": project,
        "solution_type": "Modal",
        "units": {"length": "mm", "frequency": "GHz"},
        "adaptive_setup": {
            "frequency_ghz": freq_ghz,
            "max_passes": max_passes,
            "min_converged_passes": 2,
            "max_delta_s": delta_s,
            "percent_refinement": 30,
        },
        "frequency_sweep": {
            "type": "Interpolating",
            "start_ghz": start_ghz,
            "stop_ghz": stop_ghz,
            "step_ghz": sweep_step_ghz,
        },
        "boundary": {
            "type": boundary,
            "lambda0_mm": round(lambda0_mm, 3),
            "min_airbox_padding_mm": round(lambda0_mm / 4.0, 3),
        },
        "environment": detect_environment(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate and export HFSS setup configuration as JSON.")
    parser.add_argument("--project", required=True, help="AEDT project name or path")
    parser.add_argument("--freq-ghz", type=float, default=2.4, help="Solution frequency in GHz")
    parser.add_argument("--max-passes", type=int, default=15, help="Maximum adaptive passes")
    parser.add_argument("--delta-s", type=float, default=0.02, help="Maximum Delta S convergence target")
    parser.add_argument("--sweep-start-ghz", type=float, default=None, help="Sweep start frequency in GHz")
    parser.add_argument("--sweep-stop-ghz", type=float, default=None, help="Sweep stop frequency in GHz")
    parser.add_argument("--sweep-step-ghz", type=float, default=0.05, help="Sweep step size in GHz")
    parser.add_argument("--boundary", choices=["Radiation", "PML", "FEBI"], default="Radiation")
    parser.add_argument("--output", default=None, help="Optional path to write JSON output")
    parser.add_argument("--dry-run", action="store_true", help="Print JSON config without writing files")
    args = parser.parse_args(argv)

    config = build_hfss_config(
        project=args.project,
        freq_ghz=args.freq_ghz,
        max_passes=args.max_passes,
        delta_s=args.delta_s,
        sweep_start_ghz=args.sweep_start_ghz,
        sweep_stop_ghz=args.sweep_stop_ghz,
        sweep_step_ghz=args.sweep_step_ghz,
        boundary=args.boundary,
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
