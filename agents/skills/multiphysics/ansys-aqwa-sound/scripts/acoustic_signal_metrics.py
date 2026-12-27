#!/usr/bin/env python3
"""Compute basic acoustic signal metrics (RMS, SPL dB, peak, crest factor) from WAV files."""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import struct
import wave
from pathlib import Path
from typing import Any

REF_PRESSURE_PA = 20e-6


def _has_module(name: str) -> bool:
    """Return True if a Python module or package can be resolved safely."""
    try:
        return importlib.util.find_spec(name) is not None
    except ModuleNotFoundError:
        return False


def detect_environment() -> dict[str, Any]:
    """Detect local ANSYS roots and Python acoustic/hydrodynamic packages."""
    awp_roots = {
        key: value
        for key, value in sorted(os.environ.items())
        if key.startswith("AWP_ROOT") and value
    }
    packages = {
        "ansys.sound.core": _has_module("ansys.sound.core"),
        "numpy": _has_module("numpy"),
        "scipy": _has_module("scipy"),
    }
    return {"awp_roots": awp_roots, "packages": packages}


def analyze_wav(wav_path: Path, calibration_pa_per_fs: float) -> dict[str, Any]:
    """Read a PCM WAV file using stdlib wave/struct and compute time-domain metrics."""
    if not wav_path.is_file():
        raise FileNotFoundError(f"WAV file not found: {wav_path}")

    with wave.open(str(wav_path), "rb") as wf:
        channels = wf.getnchannels()
        sample_width = wf.getsampwidth()
        sample_rate = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)

    if sample_width == 2:
        fmt = f"<{n_frames * channels}h"
        full_scale = 32768.0
    elif sample_width == 1:
        fmt = f"<{n_frames * channels}B"
        full_scale = 128.0
    else:
        raise ValueError(f"Unsupported PCM sample width: {sample_width} bytes")

    samples = struct.unpack(fmt, raw)
    # Use channel 0 for mono metric summary when multi-channel
    ch0 = samples[0::channels]
    offset = 128.0 if sample_width == 1 else 0.0
    pressures = [((s - offset) / full_scale) * calibration_pa_per_fs for s in ch0]

    n = len(pressures)
    if n == 0:
        raise ValueError("WAV file contains zero frames")

    rms_pa = math.sqrt(sum(p * p for p in pressures) / n)
    peak_pa = max(abs(p) for p in pressures)
    spl_db = 20.0 * math.log10(max(rms_pa, 1e-12) / REF_PRESSURE_PA)
    crest_factor_db = 20.0 * math.log10(peak_pa / max(rms_pa, 1e-12)) if rms_pa > 0 else 0.0

    return {
        "file": str(wav_path),
        "sample_rate_hz": sample_rate,
        "channels": channels,
        "duration_s": round(n_frames / sample_rate, 6),
        "rms_pa": rms_pa,
        "peak_pa": peak_pa,
        "unweighted_spl_db": round(spl_db, 2),
        "crest_factor_db": round(crest_factor_db, 2),
        "calibration_pa_per_fs": calibration_pa_per_fs,
        "note": "Use ansys.sound.core for ISO 532-1 loudness (sone) and sharpness (acum).",
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compute time-domain acoustic metrics from a PCM WAV file."
    )
    parser.add_argument("--wav-file", default=None, help="Path to input PCM WAV file.")
    parser.add_argument(
        "--calibration-pa-per-fs",
        type=float,
        default=1.0,
        help="Microphone calibration factor in Pa per full-scale unit.",
    )
    parser.add_argument("--output", default=None, help="Optional JSON output file path.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate configuration and report environment status without reading WAV audio.",
    )
    args = parser.parse_args()

    payload: dict[str, Any] = {
        "ok": True,
        "dry_run": args.dry_run,
        "environment": detect_environment(),
    }

    if args.dry_run or not args.wav_file:
        payload["metrics"] = {
            "status": "SKIPPED_DRY_RUN" if args.dry_run else "NO_WAV_PROVIDED",
            "reference_pressure_pa": REF_PRESSURE_PA,
            "calibration_pa_per_fs": args.calibration_pa_per_fs,
        }
    else:
        payload["metrics"] = analyze_wav(Path(args.wav_file), args.calibration_pa_per_fs)

    if args.output and not args.dry_run:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        payload["output_file"] = str(out_path)

    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
