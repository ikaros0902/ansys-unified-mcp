from __future__ import annotations

import json
import os
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from ansys_unified_mcp.core.paths import (
    find_runwb2 as find_workbench_exe,
    find_mechanical_cli,
    resolve_runtime_dir,
)
from ansys_unified_mcp.core.security_middleware import (
    SecurityGatePermissionError,
    SessionZeroExecutionError,
    security_middleware,
)


ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / ".env")

JOBS_DIR: Path | None = None
WORKBENCH_JOBS_DIR: Path | None = None


def get_jobs_dir() -> Path:
    """Resolve the Workbench jobs directory dynamically at call time."""
    if WORKBENCH_JOBS_DIR is not None:
        return Path(WORKBENCH_JOBS_DIR)
    base = (
        Path(JOBS_DIR)
        if JOBS_DIR is not None
        else Path(os.environ.get("JOBS_DIR", resolve_runtime_dir() / "jobs"))
    )
    return base / "workbench"


def _safe_mkdir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    _safe_mkdir(path.parent)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _process_running(pid: int) -> bool:
    try:
        import psutil

        return psutil.pid_exists(pid) and psutil.Process(pid).is_running()
    except Exception:
        # Fallback that works on Windows without relying on psutil internals.
        try:
            result = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV"],
                text=True,
                capture_output=True,
                timeout=10,
            )
            return str(pid) in result.stdout
        except Exception:
            return False





def detect_workbench_environment() -> dict[str, Any]:
    wb = find_workbench_exe()
    mech_cli = find_mechanical_cli()
    ansys_root = os.environ.get("ANSYS_ROOT")
    return {
        "workbench_exe": str(wb) if wb else None,
        "workbench_available": wb is not None,
        "mechanical_cli": str(mech_cli) if mech_cli else None,
        "mechanical_cli_available": mech_cli is not None,
        "ansys_root": ansys_root,
        "jobs_dir": str(get_jobs_dir()),
    }


def _job_dir(job_id: str) -> Path:
    return get_jobs_dir() / job_id


def _meta_path(job_id: str) -> Path:
    return _job_dir(job_id) / "job.json"


def _normalize_path(path: str, must_exist: bool = True) -> Path:
    resolved = Path(path).expanduser().resolve()
    if must_exist and not resolved.exists():
        raise FileNotFoundError(str(resolved))
    return resolved


def _security_error_payload(exc: Exception) -> dict[str, Any]:
    """將安全閘門例外轉換為同時相容 ok/status 契約的錯誤字典。"""
    payload = security_middleware.format_security_error(exc)
    payload.setdefault("status", "error")
    return payload


def launch_workbench_journal(
    journal_path: str,
    cwd: str | None = None,
    batch: bool = True,
    extra_args: list[str] | None = None,
) -> dict[str, Any]:
    """Launch a Workbench journal asynchronously and return a job id."""
    try:
        guarded_journal = security_middleware.guard_path(
            os.path.abspath(journal_path), access_type="read"
        )
        if cwd:
            security_middleware.guard_path(os.path.abspath(cwd), access_type="write")
    except SecurityGatePermissionError as exc:
        return _security_error_payload(exc)

    if guarded_journal.is_file():
        journal_source = guarded_journal.read_text(encoding="utf-8-sig", errors="replace")
        is_safe, warnings = security_middleware.guard_script(
            journal_source,
            context="workbench_batch.launch_workbench_journal",
            block_gui_popups=bool(batch),
        )
        if not is_safe:
            return {
                "ok": False,
                "status": "error",
                "error": "Script blocked by security guard: " + "; ".join(warnings),
            }

    try:
        wb = find_workbench_exe()
        if not wb:
            return {
                "status": "error",
                "error": "RunWB2.exe not found. Set ANSYS_WB_EXE or ANSYS_ROOT in .env.",
            }

        journal = _normalize_path(str(guarded_journal))
        run_cwd = _normalize_path(cwd, must_exist=True) if cwd else journal.parent
        security_middleware.guard_path(run_cwd, access_type="write")
    except SecurityGatePermissionError as exc:
        return _security_error_payload(exc)
    except Exception as exc:
        return {"status": "error", "error": str(exc)}

    cmd = [str(wb)]
    if batch:
        cmd.append("-B")
    cmd.extend(["-R", str(journal)])
    if extra_args:
        cmd.extend(extra_args)

    try:
        prepared_cmd, prepared_env = security_middleware.guard_command(
            cmd,
            check_session=True,
            inject_headless=False,
            allow_headless_in_session_zero=bool(batch),
        )
    except (SecurityGatePermissionError, SessionZeroExecutionError) as exc:
        return _security_error_payload(exc)

    job_id = "wb_" + uuid.uuid4().hex[:12]
    job_dir = _job_dir(job_id)
    _safe_mkdir(job_dir)
    stdout_path = job_dir / "stdout.log"
    stderr_path = job_dir / "stderr.log"

    stdout = stdout_path.open("w", encoding="utf-8", errors="replace")
    stderr = stderr_path.open("w", encoding="utf-8", errors="replace")
    proc = subprocess.Popen(
        prepared_cmd,
        cwd=str(run_cwd),
        env=prepared_env,
        stdout=stdout,
        stderr=stderr,
        stdin=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    stdout.close()
    stderr.close()

    payload = {
        "job_id": job_id,
        "kind": "workbench_journal",
        "status": "running",
        "pid": proc.pid,
        "command": prepared_cmd,
        "cwd": str(run_cwd),
        "journal_path": str(journal),
        "stdout": str(stdout_path),
        "stderr": str(stderr_path),
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    _write_json(_meta_path(job_id), payload)
    return payload


def launch_mechanical_script(
    script_path: str,
    revision: int = 261,
    graphical: bool = False,
    project_file: str | None = None,
    script_args: str | None = None,
) -> dict[str, Any]:
    """Launch ansys-mechanical CLI asynchronously for a Mechanical Python script."""
    try:
        guarded_script = security_middleware.guard_path(
            os.path.abspath(script_path), access_type="read"
        )
        guarded_project = (
            security_middleware.guard_path(os.path.abspath(project_file), access_type="read")
            if project_file
            else None
        )
    except SecurityGatePermissionError as exc:
        return _security_error_payload(exc)

    if guarded_script.is_file():
        script_source = guarded_script.read_text(encoding="utf-8-sig", errors="replace")
        is_safe, warnings = security_middleware.guard_script(
            script_source,
            context="workbench_batch.launch_mechanical_script",
            block_gui_popups=not graphical,
        )
        if not is_safe:
            return {
                "ok": False,
                "status": "error",
                "error": "Script blocked by security guard: " + "; ".join(warnings),
            }

    try:
        cli = find_mechanical_cli()
        if not cli:
            return {
                "status": "error",
                "error": "ansys-mechanical.exe not found. Install ansys-mechanical-core in this MCP .venv.",
            }
        script = _normalize_path(str(guarded_script))
        security_middleware.guard_path(script.parent, access_type="write")
        resolved_project = str(_normalize_path(str(guarded_project))) if guarded_project else None
    except SecurityGatePermissionError as exc:
        return _security_error_payload(exc)
    except Exception as exc:
        return {"status": "error", "error": str(exc)}

    cmd = [str(cli), "-r", str(revision), "-i", str(script)]
    if graphical:
        cmd.append("-g")
    else:
        cmd.append("--exit")
    if project_file:
        cmd.extend(["--project-file", resolved_project])
    if script_args:
        cmd.extend(["--script-args", script_args])

    try:
        prepared_cmd, prepared_env = security_middleware.guard_command(
            cmd,
            check_session=False,
            inject_headless=False,
        )
        prepared_env = security_middleware.guard_binary_launch(
            str(cli),
            requires_gui=graphical,
            env=prepared_env,
            has_headless_flags=not graphical,
        )
    except (SecurityGatePermissionError, SessionZeroExecutionError) as exc:
        return _security_error_payload(exc)

    job_id = "mech_" + uuid.uuid4().hex[:12]
    job_dir = _job_dir(job_id)
    _safe_mkdir(job_dir)
    stdout_path = job_dir / "stdout.log"
    stderr_path = job_dir / "stderr.log"

    stdout = stdout_path.open("w", encoding="utf-8", errors="replace")
    stderr = stderr_path.open("w", encoding="utf-8", errors="replace")
    proc = subprocess.Popen(
        prepared_cmd,
        cwd=str(script.parent),
        env=prepared_env,
        stdout=stdout,
        stderr=stderr,
        stdin=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    stdout.close()
    stderr.close()

    payload = {
        "job_id": job_id,
        "kind": "mechanical_script",
        "status": "running",
        "pid": proc.pid,
        "command": prepared_cmd,
        "cwd": str(script.parent),
        "script_path": str(script),
        "stdout": str(stdout_path),
        "stderr": str(stderr_path),
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    _write_json(_meta_path(job_id), payload)
    return payload


def get_workbench_job_status(job_id: str) -> dict[str, Any]:
    meta = _meta_path(job_id)
    if not meta.exists():
        return {"status": "not_found", "job_id": job_id}
    payload = _read_json(meta)
    if payload.get("status") == "running":
        pid = int(payload.get("pid", 0))
        if pid and _process_running(pid):
            return payload
        payload["status"] = "completed_or_exited"
        payload["finished_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        _write_json(meta, payload)
    return payload


def read_workbench_job_log(job_id: str, stream: str = "stdout", tail_chars: int = 12000) -> dict[str, Any]:
    status = get_workbench_job_status(job_id)
    if status.get("status") == "not_found":
        return status
    key = "stderr" if stream.lower() == "stderr" else "stdout"
    path = Path(status.get(key, ""))
    if not path.exists():
        return {"job_id": job_id, "stream": key, "error": f"log file missing: {path}"}
    text = path.read_text(encoding="utf-8", errors="replace")
    return {
        "job_id": job_id,
        "stream": key,
        "path": str(path),
        "tail": text[-int(tail_chars):],
        "status": status.get("status"),
    }


def list_workbench_jobs(limit: int = 20) -> dict[str, Any]:
    jobs_dir = get_jobs_dir()
    if not jobs_dir.exists():
        return {"jobs": [], "count": 0}
    jobs: list[dict[str, Any]] = []
    for meta in sorted(jobs_dir.glob("*/job.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            jobs.append(get_workbench_job_status(meta.parent.name))
        except Exception as exc:
            jobs.append({"job_id": meta.parent.name, "status": "error", "error": str(exc)})
        if len(jobs) >= limit:
            break
    return {"jobs": jobs, "count": len(jobs)}
