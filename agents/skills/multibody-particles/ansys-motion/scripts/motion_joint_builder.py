#!/usr/bin/env python3
"""Define and validate an ANSYS Motion joint specification with DOF metadata."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
from pathlib import Path
from typing import Any

JOINT_DOF_TABLE: dict[str, dict[str, Any]] = {
    "revolute": {"dof_allowed": 1, "constraints_added": 5, "motion": "rotation_z"},
    "translational": {"dof_allowed": 1, "constraints_added": 5, "motion": "translation_x"},
    "spherical": {"dof_allowed": 3, "constraints_added": 3, "motion": "rotation_xyz"},
    "fixed": {"dof_allowed": 0, "constraints_added": 6, "motion": "locked"},
    "cylindrical": {"dof_allowed": 2, "constraints_added": 4, "motion": "translation_z_rotation_z"},
}


def _has_module(name: str) -> bool:
    """Return True if a Python module or package can be resolved safely."""
    try:
        return importlib.util.find_spec(name) is not None
    except ModuleNotFoundError:
        return False


def detect_environment() -> dict[str, Any]:
    """Detect local ANSYS roots and Python mechanical packages."""
    awp_roots = {
        key: value
        for key, value in sorted(os.environ.items())
        if key.startswith("AWP_ROOT") and value
    }
    packages = {
        "ansys.mechanical.core": _has_module("ansys.mechanical.core"),
        "ansys.dpf.core": _has_module("ansys.dpf.core"),
    }
    return {"awp_roots": awp_roots, "packages": packages}


def build_joint_spec(
    joint_type: str,
    body_a: str,
    body_b: str,
    friction_mu: float,
) -> dict[str, Any]:
    """Validate joint parameters and return a structured specification."""
    if not body_a.strip() or not body_b.strip():
        raise ValueError("body_a and body_b must be non-empty names")
    if body_a.strip() == body_b.strip():
        raise ValueError("body_a and body_b must refer to distinct bodies")
    if friction_mu < 0.0:
        raise ValueError("friction_mu must be non-negative")

    dof_info = JOINT_DOF_TABLE[joint_type]
    return {
        "type": joint_type,
        "base_body": body_a.strip(),
        "action_body": body_b.strip(),
        "dof_allowed": dof_info["dof_allowed"],
        "constraints_added": dof_info["constraints_added"],
        "motion_axes": dof_info["motion"],
        "friction_model": "Coulomb" if friction_mu > 0.0 else "None",
        "friction_coefficient": float(friction_mu),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build and validate an ANSYS Motion joint JSON specification."
    )
    parser.add_argument(
        "--joint-type",
        choices=sorted(JOINT_DOF_TABLE.keys()),
        default="revolute",
        help="Kinematic joint type.",
    )
    parser.add_argument("--body-a", default="Ground", help="Base body name.")
    parser.add_argument("--body-b", default="Arm_Link", help="Action body name.")
    parser.add_argument(
        "--friction-mu",
        type=float,
        default=0.0,
        help="Coulomb friction coefficient (0 disables friction).",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Optional path to write the JSON output file.",
    )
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
        "joint": build_joint_spec(args.joint_type, args.body_a, args.body_b, args.friction_mu),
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
