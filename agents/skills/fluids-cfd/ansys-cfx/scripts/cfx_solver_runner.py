#!/usr/bin/env python3
"""ANSYS CFX solver command builder and environment preflight CLI tool."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


def detect_environment() -> dict[str, Any]:
    """Detect PyCFX package, cfx5solve binary, and ANSYS root environment variables."""
    awp_roots = {
        key: val
        for key, val in sorted(os.environ.items())
        if key.startswith("AWP_ROOT") and val
    }
    cfx_bin = shutil.which("cfx5solve")
    return {
        "pycfx_installed": importlib.util.find_spec("ansys.cfx.core") is not None,
        "cfx5solve_path": cfx_bin,
        "awp_env_roots": awp_roots,
        "solver_available": bool(cfx_bin),
    }


def build_cfx_command(
    def_file: str,
    ccl: str | None = None,
    double_precision: bool = False,
    partitions: int = 1,
    run_name: str | None = None,
) -> list[str]:
    """Build the cfx5solve command-line invocation list."""
    if partitions < 1:
        raise ValueError("partitions must be at least 1")
    cmd = ["cfx5solve", "-def", def_file]
    if ccl:
        cmd.extend(["-ccl", ccl])
    if double_precision:
        cmd.append("-double")
    if partitions > 1:
        cmd.extend(["-par-local", "-partition", str(partitions)])
    if run_name:
        cmd.extend(["-name", run_name])
    return cmd


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build or execute an ANSYS CFX solver command with JSON summary.")
    parser.add_argument("--def-file", required=True, help="Path to CFX .def file")
    parser.add_argument("--ccl", default=None, help="Optional override CCL file")
    parser.add_argument("--double-precision", action="store_true", help="Enable double precision (-double)")
    parser.add_argument("--partitions", type=int, default=1, help="Number of local parallel partitions")
    parser.add_argument("--run-name", default=None, help="Optional CFX run name (-name)")
    parser.add_argument("--output", default=None, help="Optional path to write JSON summary")
    parser.add_argument("--dry-run", action="store_true", help="Validate inputs and print JSON without running solver")
    args = parser.parse_args(argv)

    env = detect_environment()
    cmd = build_cfx_command(
        def_file=args.def_file,
        ccl=args.ccl,
        double_precision=args.double_precision,
        partitions=args.partitions,
        run_name=args.run_name,
    )
    def_exists = Path(args.def_file).exists()
    ccl_exists = Path(args.ccl).exists() if args.ccl else True

    result: dict[str, Any] = {
        "tool": "ansys-cfx",
        "command": cmd,
        "def_file": args.def_file,
        "def_exists": def_exists,
        "ccl_file": args.ccl,
        "ccl_exists": ccl_exists,
        "dry_run": bool(args.dry_run),
        "executed": False,
        "return_code": None,
        "environment": env,
    }

    if not args.dry_run and env["solver_available"] and def_exists and ccl_exists:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        result["executed"] = True
        result["return_code"] = proc.returncode
        result["stdout_tail"] = proc.stdout[-1000:]
        result["stderr_tail"] = proc.stderr[-1000:]
    elif not args.dry_run:
        result["status"] = "skipped_missing_solver_or_input"

    payload = json.dumps(result, indent=2, ensure_ascii=False)
    if args.output and not args.dry_run:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
