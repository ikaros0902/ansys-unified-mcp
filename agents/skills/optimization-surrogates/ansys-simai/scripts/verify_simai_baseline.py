# -*- coding: utf-8 -*-
"""Verification baseline script for SimAI surrogate prediction error checks."""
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


def evaluate_surrogate_prediction(predicted: float, ground_truth: float) -> float:
    """Compute relative percentage error between surrogate prediction and truth."""
    if not (math.isfinite(predicted) and math.isfinite(ground_truth)):
        raise ValueError("predicted and ground_truth must be finite numbers.")
    if ground_truth == 0.0:
        return abs(predicted)
    return abs(predicted - ground_truth) / abs(ground_truth) * 100.0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Verify Ansys SimAI surrogate relative error baseline and SDK availability."
    )
    parser.add_argument("--predicted", type=float, default=0.312, help="Predicted value (e.g. Cd).")
    parser.add_argument("--ground-truth", type=float, default=0.318, help="Reference value.")
    parser.add_argument("--max-error-pct", type=float, default=5.0, help="Allowed error limit (%%).")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run offline environment preflight and analytical error check without cloud calls.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.max_error_pct <= 0.0 or not math.isfinite(args.max_error_pct):
        raise ValueError("max_error_pct must be a positive finite number.")

    err_pct = evaluate_surrogate_prediction(args.predicted, args.ground_truth)
    passed = err_pct < args.max_error_pct

    payload = {
        "skill": "ansys-simai",
        "mode": "dry-run" if args.dry_run else "verify",
        "env": {
            "python": sys.version.split()[0],
            "ansys_simai_core": _has_module("ansys.simai.core"),
        },
        "inputs": {
            "predicted": args.predicted,
            "ground_truth": args.ground_truth,
            "max_error_pct": args.max_error_pct,
        },
        "results": {
            "relative_error_pct": round(err_pct, 6),
        },
        "passed": passed,
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
