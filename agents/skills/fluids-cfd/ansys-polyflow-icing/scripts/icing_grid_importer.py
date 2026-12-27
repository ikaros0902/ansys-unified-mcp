#!/usr/bin/env python3
"""Polyflow / FENSAP-ICE grid and constitutive property setup CLI tool."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from pathlib import Path
from typing import Any


def detect_environment() -> dict[str, Any]:
    """Detect installed ANSYS root environment variables and PyFluent/PyCFX helpers."""
    awp_roots = {
        key: val
        for key, val in sorted(os.environ.items())
        if key.startswith("AWP_ROOT") and val
    }
    return {
        "pyfluent_installed": importlib.util.find_spec("ansys.fluent.core") is not None,
        "pycfx_installed": importlib.util.find_spec("ansys.cfx.core") is not None,
        "awp_env_roots": awp_roots,
        "solver_available": bool(awp_roots),
    }


def build_setup_payload(
    mesh: str,
    mode: str = "polyflow",
    material_model: str = "carreau",
    lwc_g_m3: float = 0.5,
    mvd_um: float = 20.0,
    static_temp_c: float = -10.0,
) -> dict[str, Any]:
    """Construct validated configuration for Polyflow or FENSAP-ICE runs."""
    mesh_path = Path(mesh)
    payload: dict[str, Any] = {
        "tool": "ansys-polyflow-icing",
        "mode": mode,
        "mesh_path": str(mesh_path),
        "mesh_exists": mesh_path.exists(),
        "environment": detect_environment(),
    }
    if mode == "polyflow":
        payload["polyflow"] = {
            "material_model": material_model,
            "use_evolution_for_high_wi": material_model == "ptt",
            "remeshing_recommended": True,
        }
    else:
        ice_regime = "rime" if static_temp_c <= -15.0 else "glaze_or_mixed"
        payload["fensap_ice"] = {
            "lwc_g_m3": lwc_g_m3,
            "mvd_um": mvd_um,
            "static_temp_c": static_temp_c,
            "predicted_ice_regime": ice_regime,
            "target_boundary_layer_y_plus": 1.0,
        }
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate Polyflow or FENSAP-ICE inputs and export JSON setup.")
    parser.add_argument("--mesh", required=True, help="Input mesh file path")
    parser.add_argument("--mode", choices=["polyflow", "icing"], default="polyflow", help="Workflow mode")
    parser.add_argument("--material-model", choices=["power_law", "carreau", "ptt"], default="carreau")
    parser.add_argument("--lwc-g-m3", type=float, default=0.5, help="Liquid water content in g/m^3 (icing mode)")
    parser.add_argument("--mvd-um", type=float, default=20.0, help="Median volume diameter in um (icing mode)")
    parser.add_argument("--static-temp-c", type=float, default=-10.0, help="Static air temperature in degC (icing mode)")
    parser.add_argument("--output", default=None, help="Optional path to write JSON configuration")
    parser.add_argument("--dry-run", action="store_true", help="Print JSON configuration without writing files")
    args = parser.parse_args(argv)

    config = build_setup_payload(
        mesh=args.mesh,
        mode=args.mode,
        material_model=args.material_model,
        lwc_g_m3=args.lwc_g_m3,
        mvd_um=args.mvd_um,
        static_temp_c=args.static_temp_c,
    )
    config["dry_run"] = bool(args.dry_run)
    payload = json.dumps(config, indent=2, ensure_ascii=False)

    if args.output and not args.dry_run:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
