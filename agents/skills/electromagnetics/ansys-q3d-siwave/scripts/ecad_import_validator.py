#!/usr/bin/env python3
"""ECAD input pre-check and environment validator CLI for Q3D / SIwave."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from pathlib import Path
from typing import Any

SUPPORTED_EXTENSIONS = {".brd", ".xml", ".ipc", ".tgz", ".cvg", ".gds", ".aedb"}


def detect_environment() -> dict[str, Any]:
    """Detect installed PyAEDT/PyEDB packages and AEDT root environment variables."""
    aedt_roots = {
        key: val
        for key, val in sorted(os.environ.items())
        if key.startswith(("ANSYSEM_ROOT", "AWP_ROOT")) and val
    }
    return {
        "pyaedt_installed": importlib.util.find_spec("ansys.aedt.core") is not None,
        "pyedb_installed": importlib.util.find_spec("pyedb") is not None,
        "aedt_env_roots": aedt_roots,
        "solver_available": bool(aedt_roots),
    }


def validate_ecad_input(ecad_file: str) -> dict[str, Any]:
    """Validate an ECAD file path, extension, and size metadata."""
    path = Path(ecad_file)
    ext = path.suffix.lower()
    exists = path.exists()
    format_supported = ext in SUPPORTED_EXTENSIONS
    size_bytes = path.stat().st_size if exists and path.is_file() else 0
    return {
        "tool": "ansys-q3d-siwave",
        "file_name": path.name,
        "file_path": str(path),
        "extension": ext,
        "exists": exists,
        "is_dir_aedb": exists and path.is_dir() and ext == ".aedb",
        "size_bytes": size_bytes,
        "format_supported": format_supported,
        "supported_extensions": sorted(SUPPORTED_EXTENSIONS),
        "valid": exists and format_supported,
        "environment": detect_environment(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate ECAD stackup input for Q3D / SIwave and output JSON.")
    parser.add_argument("--ecad-file", required=True, help="Path to ECAD file or .aedb directory")
    parser.add_argument("--output", default=None, help="Optional path to write JSON report")
    parser.add_argument("--dry-run", action="store_true", help="Print JSON report without writing files")
    args = parser.parse_args(argv)

    report = validate_ecad_input(args.ecad_file)
    report["dry_run"] = bool(args.dry_run)
    payload = json.dumps(report, indent=2, ensure_ascii=False)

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
