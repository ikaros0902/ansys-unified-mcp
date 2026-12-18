"""Workbench 直接批次執行、求解器調度與非同步工作管理 MCP 工具。"""
from __future__ import annotations

import re
import subprocess

from ansys_unified_mcp.bridges import transport as _transport
from ansys_unified_mcp.bridges.workbench_batch import (
    detect_workbench_environment,
    get_workbench_job_status,
    launch_mechanical_script,
    launch_workbench_journal,
    list_workbench_jobs,
    read_workbench_job_log,
)
from ansys_unified_mcp.core.security_middleware import (
    SecurityGatePermissionError,
    SessionZeroExecutionError,
    security_middleware,
)
from ansys_unified_mcp.products.workbench.journal_templates import (
    build_create_analysis_system_journal,
    build_steady_thermal_journal,
    build_thermal_bar_apdl,
    build_thermal_bar_journal,
    parse_thermal_bar_temperatures,
    resolve_tools_attr,
    resolve_workbench_command,
    run_guarded_process,
)
from ansys_unified_mcp.shared import aliased_tool, as_envelope as _envelope, mcp, structured_envelope

_LOG_ERROR_RE = re.compile(
    r"^\s*(?:"
    r"(?:error|fatal(?:\s+error)?|critical|severe)\b\s*(?:[:\-]|$)"
    r"|traceback\s*\(most\s+recent\s+call\s+last\):"
    r"|[A-Za-z_][\w.]*(?:Error|Exception)\s*:"
    r")",
    re.IGNORECASE | re.MULTILINE,
)


def _has_log_error(text: str) -> bool:
    """以行首錨定正則偵測日誌或 stderr 中的錯誤/例外，避免 '0 errors' 誤報。"""
    return bool(text and _LOG_ERROR_RE.search(text))


@mcp.tool()
def run_workbench_journal(
    journal_path: str,
    workdir: str = "",
    batch: bool = True,
    timeout_seconds: int = 600,
) -> dict:
    """Run an Ansys Workbench journal through RunWB2 as a direct batch job.

    Args:
        journal_path: Path to the .wbjn journal file.
        workdir: Working directory path (defaults to journal parent directory).
        batch: If True, run Workbench in batch mode without GUI.
        timeout_seconds: Process timeout in seconds (default 600).
    """
    runwb2 = resolve_tools_attr("RUNWB2", _transport.get_runwb2)
    if not runwb2.exists():
        return structured_envelope(False, verified=False, error=f"RunWB2 not found: {runwb2}")

    journal = _transport.as_path(journal_path)
    if not journal.exists():
        return structured_envelope(False, verified=False, error=f"Journal not found: {journal}")

    cwd = _transport.as_path(workdir) if workdir else journal.parent
    cwd.mkdir(parents=True, exist_ok=True)

    try:
        result = run_guarded_process(
            resolve_workbench_command(journal, batch=batch),
            cwd,
            timeout_seconds,
        )
        rc = result.get("returncode")
        stderr = str(result.get("stderr") or "")
        stdout = str(result.get("stdout") or "")
        ok = (rc == 0) and not _has_log_error(stderr) and not _has_log_error(stdout)
        extra = {"journal": str(journal), **result}
        if not ok:
            extra["error"] = f"Workbench journal failed (returncode={rc})"
        return structured_envelope(ok, verified=ok, **extra)
    except (SecurityGatePermissionError, SessionZeroExecutionError) as exc:
        return _envelope(security_middleware.format_security_error(exc))
    except subprocess.TimeoutExpired:
        return structured_envelope(False, verified=False, error=f"Timed out after {timeout_seconds}s", journal=str(journal))


@mcp.tool()
def create_workbench_analysis_system(
    analysis_type: str,
    project_dir: str,
    project_name: str = "",
    geometry_file: str = "",
    refresh_model: bool = False,
    template_name: str = "",
    solver: str = "",
    timeout_seconds: int = 600,
) -> dict:
    """Create a Workbench analysis system through a direct batch journal.

    Args:
        analysis_type: Analysis type key (for example, static_structural or modal).
        project_dir: Directory where project and journal files are created.
        project_name: Project base name (auto-generated if empty).
        geometry_file: Optional CAD geometry file path to attach.
        refresh_model: If True, refresh the Mechanical model cell.
        template_name: Optional Workbench template name override.
        solver: Optional solver name override.
        timeout_seconds: Process timeout in seconds (default 600).
    """
    runwb2 = resolve_tools_attr("RUNWB2", _transport.get_runwb2)
    if not runwb2.exists():
        return structured_envelope(False, verified=False, error=f"RunWB2 not found: {runwb2}")

    try:
        candidates = _transport.analysis_candidates(analysis_type, template_name, solver)
    except ValueError as exc:
        return structured_envelope(False, verified=False, error=str(exc))

    if geometry_file:
        geom = _transport.as_path(geometry_file)
        if not geom.exists():
            return structured_envelope(False, verified=False, error=f"Geometry file not found: {geom}")
        geometry_file = str(geom)

    key = _transport.analysis_key(analysis_type)
    final_project_name = project_name or _transport.default_project_name(key)
    out_dir = _transport.as_path(project_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    project_file = out_dir / f"{final_project_name}.wbpj"
    journal_file = out_dir / f"{final_project_name}_create_{key}.wbjn"
    log_file = out_dir / f"{final_project_name}_create_{key}.log"
    marker = "ANSYS_WORKBENCH_MCP_DONE"

    journal = build_create_analysis_system_journal(
        analysis_key=key,
        candidates=candidates,
        geometry_file=geometry_file,
        refresh_model=refresh_model,
        project_file=project_file,
        log_file=log_file,
        marker=marker,
    )
    journal_file.write_text(journal, encoding="utf-8")

    try:
        process_result = run_guarded_process(
            resolve_workbench_command(journal_file, batch=True),
            out_dir,
            timeout_seconds,
        )
    except (SecurityGatePermissionError, SessionZeroExecutionError) as exc:
        return _envelope(security_middleware.format_security_error(exc))
    except subprocess.TimeoutExpired:
        return structured_envelope(False, verified=False, error=f"Timed out after {timeout_seconds}s", journal=str(journal_file))

    log_text = log_file.read_text(encoding="utf-8", errors="replace") if log_file.exists() else ""
    marker_seen = marker in log_text
    rc = process_result.get("returncode")
    stderr_text = str(process_result.get("stderr") or "")
    log_has_err = _has_log_error(log_text) or _has_log_error(stderr_text)
    ok = (rc == 0) and project_file.exists() and marker_seen and not log_has_err
    extra: dict = {
        "analysis_type": key,
        "project_file": str(project_file),
        "journal_file": str(journal_file),
        "log_file": str(log_file),
        "marker_seen": marker_seen,
        "process": process_result,
        "log_tail": log_text[-8000:],
    }
    if not ok:
        extra["error"] = (
            f"Workbench analysis system creation failed "
            f"(returncode={rc}, project_exists={project_file.exists()}, marker_seen={marker_seen}, log_error={log_has_err})"
        )
    return structured_envelope(ok, verified=ok, **extra)


@mcp.tool()
def create_steady_state_thermal_system(
    project_dir: str,
    project_name: str = "steady_state_thermal",
    geometry_file: str = "",
    refresh_model: bool = False,
    timeout_seconds: int = 600,
) -> dict:
    """Create a Workbench Steady-State Thermal system through a direct batch journal.

    Args:
        project_dir: Directory where project and journal files are created.
        project_name: Project base name (default 'steady_state_thermal').
        geometry_file: Optional CAD geometry file path to attach.
        refresh_model: If True, refresh the Mechanical model cell.
        timeout_seconds: Process timeout in seconds (default 600).
    """
    runwb2 = resolve_tools_attr("RUNWB2", _transport.get_runwb2)
    if not runwb2.exists():
        return structured_envelope(False, verified=False, error=f"RunWB2 not found: {runwb2}")

    out_dir = _transport.as_path(project_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    project_file = out_dir / f"{project_name}.wbpj"
    journal_file = out_dir / f"{project_name}_create_steady_thermal.wbjn"
    log_file = out_dir / f"{project_name}_create_steady_thermal.log"

    geom_line = ""
    if geometry_file:
        geom = _transport.as_path(geometry_file)
        if not geom.exists():
            return structured_envelope(False, verified=False, error=f"Geometry file not found: {geom}")
        geom_line = (
            "    geometry = system.GetContainer(ComponentName='Geometry')\n"
            f"    geometry.SetFile(FilePath={str(geom)!r})\n"
        )

    marker = "ANSYS_WORKBENCH_MCP_DONE"
    journal = build_steady_thermal_journal(
        geom_line=geom_line,
        refresh_model=refresh_model,
        project_file=project_file,
        log_file=log_file,
        marker=marker,
    )
    journal_file.write_text(journal, encoding="utf-8")

    try:
        process_result = run_guarded_process(
            resolve_workbench_command(journal_file, batch=True),
            out_dir,
            timeout_seconds,
        )
    except (SecurityGatePermissionError, SessionZeroExecutionError) as exc:
        return _envelope(security_middleware.format_security_error(exc))
    except subprocess.TimeoutExpired:
        return structured_envelope(False, verified=False, error=f"Timed out after {timeout_seconds}s", journal=str(journal_file))

    log_text = log_file.read_text(encoding="utf-8", errors="replace") if log_file.exists() else ""
    marker_seen = marker in log_text
    rc = process_result.get("returncode")
    stderr_text = str(process_result.get("stderr") or "")
    log_has_err = _has_log_error(log_text) or _has_log_error(stderr_text)
    ok = (rc == 0) and project_file.exists() and marker_seen and not log_has_err
    extra = {
        "project_file": str(project_file),
        "journal_file": str(journal_file),
        "log_file": str(log_file),
        "marker_seen": marker_seen,
        "process": process_result,
        "log_tail": log_text[-8000:],
    }
    if not ok:
        extra["error"] = (
            f"Steady-state thermal system creation failed "
            f"(returncode={rc}, project_exists={project_file.exists()}, marker_seen={marker_seen}, log_error={log_has_err})"
        )
    return structured_envelope(ok, verified=ok, **extra)


@mcp.tool()
def run_mapdl_input(
    input_file: str,
    workdir: str = "",
    job_name: str = "ansys_mcp_job",
    timeout_seconds: int = 600,
) -> dict:
    """Run a Mechanical APDL input file with MAPDL.

    Args:
        input_file: Path to the APDL input file.
        workdir: Working directory path (defaults to input file parent directory).
        job_name: MAPDL job name prefix (default 'ansys_mcp_job').
        timeout_seconds: Process timeout in seconds (default 600).
    """
    mapdl = resolve_tools_attr("MAPDL", _transport.get_mapdl)
    if not mapdl.exists():
        return structured_envelope(False, verified=False, error=f"MAPDL not found: {mapdl}")

    inp = _transport.as_path(input_file)
    if not inp.exists():
        return structured_envelope(False, verified=False, error=f"Input file not found: {inp}")

    cwd = _transport.as_path(workdir) if workdir else inp.parent
    cwd.mkdir(parents=True, exist_ok=True)
    out_file = cwd / f"{job_name}.out"
    args = [str(mapdl), "-b", "-i", str(inp), "-o", str(out_file), "-j", job_name]

    try:
        result = run_guarded_process(args, cwd, timeout_seconds)
    except (SecurityGatePermissionError, SessionZeroExecutionError) as exc:
        return security_middleware.format_security_error(exc)
    except subprocess.TimeoutExpired:
        return structured_envelope(False, verified=False, error=f"Timed out after {timeout_seconds}s", input_file=str(inp))

    out_tail = out_file.read_text(encoding="utf-8", errors="replace")[-12000:] if out_file.exists() else ""
    rc = result.get("returncode")
    stderr_text = str(result.get("stderr") or "")
    ok = (rc == 0) and not _has_log_error(out_tail) and not _has_log_error(stderr_text)
    extra = {
        "input_file": str(inp),
        "out_file": str(out_file),
        "process": result,
        "out_tail": out_tail,
    }
    if not ok:
        extra["error"] = f"MAPDL run failed (returncode={rc})"
    return structured_envelope(ok, verified=ok, **extra)


@mcp.tool()
def run_fluent_journal(
    journal_path: str,
    workdir: str = "",
    dimension: str = "3d",
    precision: str = "double",
    processors: int = 1,
    gui: bool = False,
    extra_args: str = "",
    timeout_seconds: int = 3600,
) -> dict:
    """Run an Ansys Fluent journal directly with fluent.exe.

    Args:
        journal_path: Path to the Fluent journal file.
        workdir: Working directory path (defaults to journal parent directory).
        dimension: Solver dimension ('2d' or '3d').
        precision: Solver precision ('single' or 'double').
        processors: Number of parallel CPU cores (default 1).
        gui: If True, show the Fluent GUI window.
        extra_args: Additional command-line flags appended to fluent.exe.
        timeout_seconds: Process timeout in seconds (default 3600).
    """
    fluent = resolve_tools_attr("FLUENT", _transport.get_fluent)
    if not fluent.exists():
        return structured_envelope(False, verified=False, error=f"Fluent not found: {fluent}")

    journal = _transport.as_path(journal_path)
    if not journal.exists():
        return structured_envelope(False, verified=False, error=f"Journal not found: {journal}")

    cwd = _transport.as_path(workdir) if workdir else journal.parent
    cwd.mkdir(parents=True, exist_ok=True)

    dim = dimension.strip().lower()
    if dim not in {"2d", "3d"}:
        return structured_envelope(False, verified=False, error="dimension must be 2d or 3d")
    prec = precision.strip().lower()
    if prec in {"double", "dp"}:
        fluent_mode = dim + "dp"
    elif prec in {"single", "sp"}:
        fluent_mode = dim
    else:
        return structured_envelope(False, verified=False, error="precision must be single or double")

    args = [str(fluent), fluent_mode]
    if int(processors) > 1:
        args.append(f"-t{int(processors)}")
    if not gui:
        args.append("-g")
    args.extend(["-i", str(journal)])
    args.extend(_transport.split_extra_args(extra_args))

    try:
        result = run_guarded_process(args, cwd, timeout_seconds)
    except (SecurityGatePermissionError, SessionZeroExecutionError) as exc:
        return security_middleware.format_security_error(exc)
    except subprocess.TimeoutExpired:
        return structured_envelope(False, verified=False, error=f"Timed out after {timeout_seconds}s", journal=str(journal))

    rc = result.get("returncode")
    stderr_text = str(result.get("stderr") or "")
    stdout_text = str(result.get("stdout") or "")
    ok = (rc == 0) and not _has_log_error(stderr_text) and not _has_log_error(stdout_text)
    extra = {
        "journal": str(journal),
        "workdir": str(cwd),
        "command": args,
        "process": result,
    }
    if not ok:
        extra["error"] = f"Fluent journal run failed (returncode={rc})"
    return structured_envelope(ok, verified=ok, **extra)


@mcp.tool()
def run_cfx_solver(
    definition_file: str,
    workdir: str = "",
    run_name: str = "",
    processors: int = 1,
    double_precision: bool = False,
    extra_args: str = "",
    timeout_seconds: int = 3600,
) -> dict:
    """Run an Ansys CFX solver input file directly with cfx5solve.exe.

    Args:
        definition_file: Path to the CFX .def input file.
        workdir: Working directory path (defaults to definition file directory).
        run_name: Optional CFX run name.
        processors: Number of local parallel partitions (default 1).
        double_precision: If True, run CFX in double precision.
        extra_args: Additional command-line flags appended to cfx5solve.exe.
        timeout_seconds: Process timeout in seconds (default 3600).
    """
    cfx_solve = resolve_tools_attr("CFX_SOLVE", _transport.get_cfx_solve)
    if not cfx_solve.exists():
        return structured_envelope(False, verified=False, error=f"CFX solver not found: {cfx_solve}")

    definition = _transport.as_path(definition_file)
    if not definition.exists():
        return structured_envelope(False, verified=False, error=f"Definition file not found: {definition}")

    cwd = _transport.as_path(workdir) if workdir else definition.parent
    cwd.mkdir(parents=True, exist_ok=True)

    args = [str(cfx_solve), "-batch", "-def", str(definition), "-chdir", str(cwd)]
    if run_name:
        args.extend(["-name", run_name])
    if double_precision:
        args.append("-double")
    if int(processors) > 1:
        args.extend(["-par-local", "-partition", str(int(processors))])
    args.extend(_transport.split_extra_args(extra_args))

    try:
        result = run_guarded_process(args, cwd, timeout_seconds)
    except (SecurityGatePermissionError, SessionZeroExecutionError) as exc:
        return security_middleware.format_security_error(exc)
    except subprocess.TimeoutExpired:
        return _envelope({"ok": False, "error": f"Timed out after {timeout_seconds}s", "definition_file": str(definition)})

    rc = result.get("returncode")
    stderr_text = str(result.get("stderr") or "")
    stdout_text = str(result.get("stdout") or "")
    ok = (rc == 0) and not _has_log_error(stderr_text) and not _has_log_error(stdout_text)
    extra = {
        "definition_file": str(definition),
        "workdir": str(cwd),
        "command": args,
        "process": result,
    }
    if not ok:
        extra["error"] = f"CFX solver run failed (returncode={rc})"
    return structured_envelope(ok, verified=ok, **extra)


@mcp.tool()
def create_and_run_thermal_bar_demo(
    project_dir: str = "",
    timeout_seconds: int = 600,
) -> dict:
    """Create and solve a steady thermal bar demo through Workbench batch.

    Args:
        project_dir: Target output directory (defaults to runs/thermal_bar_demo).
        timeout_seconds: Process timeout in seconds (default 600).
    """
    runs_dir = resolve_tools_attr("RUNS_DIR", lambda: _transport.RUNS_DIR)
    resolved_dir = project_dir.strip() if project_dir and project_dir.strip() else str(runs_dir / "thermal_bar_demo")
    try:
        out_dir = security_middleware.guard_path(_transport.as_path(resolved_dir), access_type="write")
    except SecurityGatePermissionError as exc:
        return security_middleware.format_security_error(exc)
    out_dir.mkdir(parents=True, exist_ok=True)
    inp = out_dir / "thermal_bar.dat"
    result_txt = out_dir / "thermal_nodal_temperatures.txt"
    wbjn = out_dir / "run_thermal_bar.wbjn"
    wbpj = out_dir / "thermal_bar_demo.wbpj"
    log_file = out_dir / "workbench_run.log"
    marker = "ANSYS_WORKBENCH_MCP_DONE"

    inp.write_text(build_thermal_bar_apdl(result_txt), encoding="utf-8")
    wbjn.write_text(build_thermal_bar_journal(inp, wbpj, log_file, marker), encoding="utf-8")

    try:
        process_result = run_guarded_process(
            resolve_workbench_command(wbjn, batch=True),
            out_dir,
            timeout_seconds,
        )
    except (SecurityGatePermissionError, SessionZeroExecutionError) as exc:
        return _envelope(security_middleware.format_security_error(exc))
    except subprocess.TimeoutExpired:
        return structured_envelope(False, verified=False, error=f"Timed out after {timeout_seconds}s", journal=str(wbjn))

    log_text = log_file.read_text(encoding="utf-8", errors="replace") if log_file.exists() else ""
    marker_seen = marker in log_text
    rc = process_result.get("returncode")
    stderr_text = str(process_result.get("stderr") or "")
    log_has_err = _has_log_error(log_text) or _has_log_error(stderr_text)
    temps = parse_thermal_bar_temperatures(result_txt)
    ok = (rc == 0) and result_txt.exists() and marker_seen and not log_has_err
    extra = {
        "project_file": str(wbpj),
        "input_file": str(inp),
        "journal_file": str(wbjn),
        "log_file": str(log_file),
        "result_file": str(result_txt),
        "marker_seen": marker_seen,
        "node_count": len(temps),
        "min_temperature": min(temps) if temps else None,
        "max_temperature": max(temps) if temps else None,
        "process": process_result,
        "log_tail": log_text[-8000:],
    }
    if not ok:
        extra["error"] = (
            f"Thermal bar demo failed "
            f"(returncode={rc}, result_exists={result_txt.exists()}, marker_seen={marker_seen}, log_error={log_has_err})"
        )
    return structured_envelope(ok, verified=ok, **extra)


@aliased_tool(name="workbench_detect_environment", alias="workbench_detect_tool")
def workbench_detect_tool() -> dict:
    """Detect RunWB2.exe, PyMechanical CLI, ANSYS_ROOT, and job directories."""
    return detect_workbench_environment()


@aliased_tool(name="workbench_run_journal", alias="workbench_run_journal_tool")
def workbench_run_journal_tool(
    journal_path: str,
    cwd: str | None = None,
    batch: bool = True,
    extra_args: list[str] | None = None,
) -> dict:
    """Start a Workbench journal asynchronously.

    Args:
        journal_path: Path to the .wbjn journal file.
        cwd: Working directory path.
        batch: If True, run Workbench in batch mode without GUI.
        extra_args: Additional command-line arguments for RunWB2.exe.
    """
    return launch_workbench_journal(journal_path=journal_path, cwd=cwd, batch=batch, extra_args=extra_args)


@aliased_tool(name="mechanical_run_batch_script", alias="mechanical_run_script_tool")
def mechanical_run_script_tool(
    script_path: str,
    revision: int = 261,
    graphical: bool = False,
    project_file: str | None = None,
    script_args: str | None = None,
) -> dict:
    """Start ansys-mechanical.exe in headless batch mode for a Python script.

    Args:
        script_path: Path to the Mechanical Python script.
        revision: Ansys release revision number (default 261).
        graphical: If True, start Mechanical with GUI enabled.
        project_file: Optional .mechdb or .mechdat project file path.
        script_args: Optional argument string passed to the script.
    """
    return launch_mechanical_script(
        script_path=script_path,
        revision=revision,
        graphical=graphical,
        project_file=project_file,
        script_args=script_args,
    )


@aliased_tool(name="workbench_get_job_status", alias="workbench_job_status_tool")
def workbench_job_status_tool(job_id: str) -> dict:
    """Get status for a Workbench or Mechanical batch job.

    Args:
        job_id: Batch job identifier.
    """
    return get_workbench_job_status(job_id)


@aliased_tool(name="workbench_get_job_log", alias="workbench_job_log_tool")
def workbench_job_log_tool(job_id: str, stream: str = "stdout", tail_chars: int = 12000) -> dict:
    """Read stdout or stderr for a Workbench or Mechanical batch job.

    Args:
        job_id: Batch job identifier.
        stream: Log stream name ('stdout' or 'stderr').
        tail_chars: Maximum trailing characters to read (default 12000).
    """
    return read_workbench_job_log(job_id=job_id, stream=stream, tail_chars=tail_chars)


@aliased_tool(name="workbench_list_jobs", alias="workbench_list_jobs_tool")
def workbench_list_jobs_tool(limit: int = 20) -> dict:
    """List recent Workbench or Mechanical batch jobs.

    Args:
        limit: Maximum number of jobs to list (default 20).
    """
    return list_workbench_jobs(limit=limit)
