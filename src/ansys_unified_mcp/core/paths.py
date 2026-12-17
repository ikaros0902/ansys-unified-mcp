"""Unified ANSYS path resolution.

Single source of truth for locating ANSYS executables and the PyMechanical CLI,
merging what was previously duplicated across config.py and tools/connection_tools.py.

Resolution order for each executable:
1. Explicit environment variable override (e.g. ANSYS_RUNWB2).
2. Standard-layout path derived from the detected ANSYS root (config).
3. AWP_ROOT* environment roots, searched recursively as a fallback.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional, Union

from ansys_unified_mcp.config import config


class CAEPathValidationError(ValueError):
    """Raised when a CAE file or directory path violates solver path rules."""

    def __init__(self, message: str, error_code: str, diagnostics: Optional[dict[str, Any]] = None) -> None:
        super().__init__(message)
        self.error_code = error_code
        self.diagnostics = diagnostics or {}


def validate_cae_path(
    path: Union[str, Path],
    allow_non_ascii: bool = False,
    allow_spaces: bool = True,
) -> dict[str, Any]:
    """Validate a file or directory path for ANSYS CAE solver compatibility.

    Returns a structured diagnostic dictionary with ``ok``, ``error_code``,
    ``error``, and ``diagnostics`` fields instead of raising, so callers and
    MCP tools can inspect or surface exact remediation guidance.
    """
    if path is None or not isinstance(path, (str, Path)):
        return {
            "ok": False,
            "path": None if path is None else str(path),
            "resolved_path": None,
            "error_code": "EMPTY_PATH",
            "error": "CAE path must be a non-empty string or Path.",
            "diagnostics": {
                "has_non_ascii": False,
                "non_ascii_chars": [],
                "has_whitespace": False,
                "whitespace_positions": [],
                "allow_non_ascii": allow_non_ascii,
                "allow_spaces": allow_spaces,
                "suggestion": "Provide a valid file or directory path.",
            },
        }

    path_str = str(path)
    if not path_str.strip():
        return {
            "ok": False,
            "path": path_str,
            "resolved_path": None,
            "error_code": "EMPTY_PATH",
            "error": "CAE path cannot be empty or whitespace-only.",
            "diagnostics": {
                "has_non_ascii": False,
                "non_ascii_chars": [],
                "has_whitespace": bool(path_str),
                "whitespace_positions": [i for i, ch in enumerate(path_str) if ch.isspace()],
                "allow_non_ascii": allow_non_ascii,
                "allow_spaces": allow_spaces,
                "suggestion": "Provide a non-empty ASCII path.",
            },
        }

    if "\x00" in path_str:
        return {
            "ok": False,
            "path": path_str,
            "resolved_path": None,
            "error_code": "INVALID_CHARS",
            "error": "CAE path contains null byte characters.",
            "diagnostics": {
                "has_non_ascii": any(ord(ch) > 127 for ch in path_str),
                "non_ascii_chars": [],
                "has_whitespace": any(ch.isspace() for ch in path_str),
                "whitespace_positions": [],
                "allow_non_ascii": allow_non_ascii,
                "allow_spaces": allow_spaces,
                "suggestion": "Remove control/null characters from the path.",
            },
        }

    non_ascii_chars = list(dict.fromkeys(ch for ch in path_str if ord(ch) > 127))
    has_non_ascii = len(non_ascii_chars) > 0
    whitespace_positions = [i for i, ch in enumerate(path_str) if ch.isspace()]
    has_whitespace = len(whitespace_positions) > 0
    control_ws = [ch for ch in path_str if ch in ("\t", "\n", "\r", "\v", "\f")]
    has_leading_or_trailing_ws = path_str != path_str.strip()

    try:
        resolved = str(Path(path_str).expanduser().resolve(strict=False))
    except OSError:
        resolved = path_str

    if ".." in Path(path_str).parts:
        return {
            "ok": False,
            "path": path_str,
            "resolved_path": resolved,
            "error_code": "PATH_TRAVERSAL",
            "error": f"CAE path contains parent directory traversal ('..'): {path_str}",
            "diagnostics": {
                "has_non_ascii": has_non_ascii,
                "non_ascii_chars": non_ascii_chars,
                "has_whitespace": has_whitespace,
                "whitespace_positions": whitespace_positions,
                "allow_non_ascii": allow_non_ascii,
                "allow_spaces": allow_spaces,
                "suggestion": "Use an explicit absolute or clean relative path without '..' segments.",
            },
        }

    if has_non_ascii and not allow_non_ascii:
        preview = "".join(non_ascii_chars[:10])
        return {
            "ok": False,
            "path": path_str,
            "resolved_path": resolved,
            "error_code": "NON_ASCII_PATH",
            "error": (
                f"CAE path contains non-ASCII characters ({preview!r}) which can crash "
                "ANSYS solvers (MAPDL/Fluent/LS-DYNA/SpaceClaim)."
            ),
            "diagnostics": {
                "has_non_ascii": True,
                "non_ascii_chars": non_ascii_chars,
                "has_whitespace": has_whitespace,
                "whitespace_positions": whitespace_positions,
                "allow_non_ascii": allow_non_ascii,
                "allow_spaces": allow_spaces,
                "suggestion": "Move or copy files to an ASCII-only directory (e.g. C:\\ansys_work\\job1).",
            },
        }

    if control_ws or has_leading_or_trailing_ws or (has_whitespace and not allow_spaces):
        if control_ws:
            detail = "control whitespace (tab/newline)"
        elif has_leading_or_trailing_ws:
            detail = "leading or trailing whitespace"
        else:
            detail = "spaces while allow_spaces=False"
        return {
            "ok": False,
            "path": path_str,
            "resolved_path": resolved,
            "error_code": "WHITESPACE_PATH",
            "error": f"CAE path contains disallowed whitespace ({detail}): {path_str!r}",
            "diagnostics": {
                "has_non_ascii": has_non_ascii,
                "non_ascii_chars": non_ascii_chars,
                "has_whitespace": has_whitespace,
                "whitespace_positions": whitespace_positions,
                "has_leading_or_trailing_whitespace": has_leading_or_trailing_ws,
                "has_control_whitespace": bool(control_ws),
                "allow_non_ascii": allow_non_ascii,
                "allow_spaces": allow_spaces,
                "suggestion": "Use an underscore-separated path without spaces or control whitespace.",
            },
        }

    return {
        "ok": True,
        "path": path_str,
        "resolved_path": resolved,
        "error_code": None,
        "error": None,
        "diagnostics": {
            "has_non_ascii": has_non_ascii,
            "non_ascii_chars": non_ascii_chars,
            "has_whitespace": has_whitespace,
            "whitespace_positions": whitespace_positions,
            "allow_non_ascii": allow_non_ascii,
            "allow_spaces": allow_spaces,
        },
    }


def _env_path(*keys: str) -> Optional[Path]:
    """Return the first existing path among the given environment variables."""
    for key in keys:
        value = os.environ.get(key)
        if value and Path(value).exists():
            return Path(value)
    return None


def _search_awp_roots(name: str) -> Optional[Path]:
    """Search AWP_ROOT* roots recursively for an executable by name."""
    for key, value in os.environ.items():
        if not key.upper().startswith("AWP_ROOT"):
            continue
        root = Path(value)
        if not root.exists():
            continue
        try:
            matches = sorted(root.rglob(name), key=lambda p: p.stat().st_mtime, reverse=True)
        except OSError:
            continue
        if matches:
            return matches[0]
    return None


def find_runwb2() -> Optional[Path]:
    """Locate RunWB2.exe (Workbench launcher)."""
    explicit = _env_path("ANSYS_RUNWB2", "ANSYS_WB_EXE", "RUNWB2_EXE")
    if explicit:
        return explicit
    if config.available and config.workbench_exe.exists():
        return config.workbench_exe
    return _search_awp_roots("RunWB2.exe") or _search_awp_roots("runwb2.exe")


def find_mechanical_exe() -> Optional[Path]:
    """Locate AnsysWBU.exe (Mechanical editor executable)."""
    explicit = _env_path("ANSYS_MECHANICAL")
    if explicit:
        return explicit
    if config.available and config.mechanical_exe.exists():
        return config.mechanical_exe
    return _search_awp_roots("AnsysWBU.exe")


def find_fluent_exe() -> Optional[Path]:
    explicit = _env_path("ANSYS_FLUENT")
    if explicit:
        return explicit
    if config.available and config.fluent_exe.exists():
        return config.fluent_exe
    return _search_awp_roots("fluent.exe")


def find_mapdl_exe() -> Optional[Path]:
    explicit = _env_path("ANSYS_MAPDL")
    if explicit:
        return explicit
    if config.available and config.mapdl_exe.exists():
        return config.mapdl_exe
    return _search_awp_roots("ANSYS.exe")


def find_cfx_solve_exe() -> Optional[Path]:
    explicit = _env_path("ANSYS_CFX_SOLVE")
    if explicit:
        return explicit
    if config.available and config.cfx_solve_exe.exists():
        return config.cfx_solve_exe
    return _search_awp_roots("cfx5solve.exe")

def find_lsdyna_exe() -> Optional[Path]:
    """使用共用 ANSYS 路徑政策尋找 LS-DYNA 執行檔。"""
    explicit = _env_path("ANSYS_LSDYNA")
    if explicit:
        return explicit
    names = ("LSDYNA.exe", "lsdyna_dp.exe", "lsdyna_sp.exe", "lsdyna.exe")
    if config.available:
        bin_dir = config.root_path / "ansys" / "bin" / "winx64"
        for name in names:
            candidate = bin_dir / name
            if candidate.exists():
                return candidate
    for name in names:
        candidate = _search_awp_roots(name)
        if candidate:
            return candidate
    return None


def find_mechanical_cli() -> Optional[Path]:
    """Locate the ansys-mechanical CLI installed in this MCP virtual environment."""
    explicit = _env_path("ANSYS_MECHANICAL_CLI")
    if explicit:
        return explicit
    # Repo root = parents[3] of this file: core/ -> ansys_unified_mcp/ -> src/ -> repo
    repo_root = Path(__file__).resolve().parents[3]
    cli = repo_root / ".venv" / "Scripts" / "ansys-mechanical.exe"
    if cli.exists():
        return cli
    return None


def default_revision() -> int:
    """Return the ANSYS revision number (e.g. 261) from the detected version."""
    try:
        return int(config.version)
    except (TypeError, ValueError):
        return 261


def environment_summary() -> dict:
    """Structured summary of resolved ANSYS paths for diagnostics."""
    def s(p: Optional[Path]) -> Optional[str]:
        return str(p) if p else None

    runwb2 = find_runwb2()
    mech_exe = find_mechanical_exe()
    mech_cli = find_mechanical_cli()
    fluent = find_fluent_exe()
    return {
        "ansys_available": config.available,
        "ansys_root": s(config.root_path) if config.available else None,
        "version": config.version,
        "runwb2": s(runwb2),
        "runwb2_available": runwb2 is not None,
        "mechanical_exe": s(mech_exe),
        "mechanical_exe_available": mech_exe is not None,
        "mechanical_cli": s(mech_cli),
        "mechanical_cli_available": mech_cli is not None,
        "fluent_exe": s(fluent),
        "fluent_exe_available": fluent is not None,
    }


def resolve_runtime_dir() -> Path:
    """Resolve unified writable runtime directory.

    Order of precedence:
    1. Explicit environment variable: ANSYS_UNIFIED_MCP_RUNTIME or ANSYS_MCP_RUNTIME_DIR.
    2. Repo root .runtime directory if workspace is in repository root (has pyproject.toml) and writable.
    3. User application directory fallback (%LOCALAPPDATA%/ansys-unified-mcp on Windows,
       ~/.ansys_unified_mcp/runtime on other platforms).

    The resolved directory is automatically created (mkdir parents=True, exist_ok=True).
    """
    for key in ("ANSYS_UNIFIED_MCP_RUNTIME", "ANSYS_MCP_RUNTIME_DIR"):
        val = os.environ.get(key)
        if val and val.strip():
            runtime_dir = Path(val.strip()).expanduser().resolve()
            runtime_dir.mkdir(parents=True, exist_ok=True)
            return runtime_dir

    # Check if running in a repo root containing pyproject.toml and writable
    repo_root = Path(__file__).resolve().parents[3]
    if (repo_root / "pyproject.toml").is_file():
        candidate = repo_root / ".runtime"
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            probe = candidate / ".write_probe"
            probe.touch(exist_ok=True)
            probe.unlink(missing_ok=True)
            return candidate
        except (OSError, PermissionError):
            pass

    # Fallback to system user application directory
    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            fallback = Path(local_app_data) / "ansys-unified-mcp"
        else:
            fallback = Path.home() / "AppData" / "Local" / "ansys-unified-mcp"
    else:
        fallback = Path.home() / ".ansys_unified_mcp" / "runtime"

    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


def resolve_shared_registry_dir() -> Path:
    """Resolve shared cross-process registry directory for ANSYS instances.

    Ensures ACT plugins running in Mechanical/Workbench (%APPDATA%) and MCP Server
    can share the exact same instance registry regardless of startup environment.

    Order of precedence:
    1. Explicit WORKBENCH_MCP_QUEUE_ROOT / registry.
    2. %LOCALAPPDATA%/ansys-unified-mcp/queue/registry on Windows.
    3. <resolve_runtime_dir()>/queue/registry.
    """
    env_queue = os.environ.get("WORKBENCH_MCP_QUEUE_ROOT")
    if env_queue and env_queue.strip():
        reg = Path(env_queue.strip()) / "registry"
        reg.mkdir(parents=True, exist_ok=True)
        return reg

    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            shared = Path(local_app_data) / "ansys-unified-mcp" / "queue" / "registry"
            shared.mkdir(parents=True, exist_ok=True)
            return shared

    shared = resolve_runtime_dir() / "queue" / "registry"
    shared.mkdir(parents=True, exist_ok=True)
    return shared
