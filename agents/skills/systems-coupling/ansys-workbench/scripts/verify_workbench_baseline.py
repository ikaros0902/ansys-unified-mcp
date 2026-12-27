# -*- coding: utf-8 -*-
"""Verification baseline script for Workbench design point table parser."""
from __future__ import annotations

import argparse
import csv
import importlib.util
import io
import json
import sys
from pathlib import Path


def _has_module(module_name: str) -> bool:
    """Safely check whether a Python module or namespace package exists."""
    try:
        return importlib.util.find_spec(module_name) is not None
    except (ModuleNotFoundError, ValueError):
        return False


def parse_design_point_table(csv_text: str) -> list[dict[str, str]]:
    """Parse Workbench design point CSV export into a list of row dictionaries."""
    if not csv_text or not csv_text.strip():
        raise ValueError("csv_text must not be empty.")
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    if not reader.fieldnames or "Name" not in reader.fieldnames:
        raise ValueError("Design point CSV must contain a 'Name' header column.")
    return list(reader)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Verify Workbench design point CSV parsing baseline and PyWorkbench availability."
    )
    parser.add_argument(
        "--csv-file",
        type=Path,
        default=None,
        help="Optional path to a Workbench design point CSV file.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run offline environment preflight and sample CSV parsing without Workbench.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.csv_file is not None:
        if not args.csv_file.is_file():
            raise FileNotFoundError(f"CSV file not found: {args.csv_file}")
        csv_text = args.csv_file.read_text(encoding="utf-8")
        source = str(args.csv_file)
    else:
        csv_text = (
            "Name,P1_Length,P2_Force,P3_Stress\n"
            "DP 0,100,500,24.5\n"
            "DP 1,120,600,31.2"
        )
        source = "embedded_sample"

    points = parse_design_point_table(csv_text)
    passed = len(points) > 0 and (
        source != "embedded_sample" or (len(points) == 2 and points[0]["Name"] == "DP 0")
    )

    payload = {
        "skill": "ansys-workbench",
        "mode": "dry-run" if args.dry_run else "verify",
        "env": {
            "python": sys.version.split()[0],
            "ansys_workbench_core": _has_module("ansys.workbench.core"),
        },
        "inputs": {
            "source": source,
        },
        "results": {
            "design_point_count": len(points),
            "first_dp_name": points[0].get("Name") if points else None,
            "columns": list(points[0].keys()) if points else [],
        },
        "passed": passed,
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
