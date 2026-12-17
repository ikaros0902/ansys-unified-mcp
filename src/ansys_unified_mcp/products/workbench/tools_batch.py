"""Workbench 直接批次執行、求解器調度與非同步工作管理 MCP 工具。"""
from __future__ import annotations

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
from ansys_unified_mcp.shared import aliased_tool, as_envelope as _envelope, mcp


@mcp.tool()
def run_workbench_journal(
    journal_path: str,
    workdir: str = "",
    batch: bool = True,
    timeout_seconds: int = 600,
) -> dict:
    """Run an Ansys Workbench journal through RunWB2 as a direct batch job."""
    runwb2 = resolve_tools_attr("RUNWB2", _transport.get_runwb2)
    if not runwb2.exists():
        return _envelope({"ok": False, "error": f"RunWB2 not found: {runwb2}"})

    journal = _transport.as_path(journal_path)
    if not journal.exists():
        return _envelope({"ok": False, "error": f"Journal not found: {journal}"})

    cwd = _transport.as_path(workdir) if workdir else journal.parent
    cwd.mkdir(parents=True, exist_ok=True)

    try:
        result = run_guarded_process(
            resolve_workbench_command(journal, batch=batch),
            cwd,
            timeout_seconds,
        )
        return _envelope({"ok": result["returncode"] == 0, "journal": str(journal), **result})
    except (SecurityGatePermissionError, SessionZeroExecutionError) as exc:
        return security_middleware.format_security_error(exc)
    except subprocess.TimeoutExpired:
        return _envelope({"ok": False, "error": f"Timed out after {timeout_seconds}s", "journal": str(journal)})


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

    This one-shot tool does not require the bridge to be running.
    """
    runwb2 = resolve_tools_attr("RUNWB2", _transport.get_runwb2)
    if not runwb2.exists():
        return _envelope({"ok": False, "error": f"RunWB2 not found: {runwb2}"})

    try:
        candidates = _transport.analysis_candidates(analysis_type, template_name, solver)
    except ValueError as exc:
        return _envelope({"ok": False, "error": str(exc)})

    if geometry_file:
        geom = _transport.as_path(geometry_file)
        if not geom.exists():
            return _envelope({"ok": False, "error": f"Geometry file not found: {geom}"})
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
        return security_middleware.format_security_error(exc)
    except subprocess.TimeoutExpired:
        return _envelope({"ok": False, "error": f"Timed out after {timeout_seconds}s", "journal": str(journal_file)})

    marker_seen = _transport.wait_for_log_marker(log_file, marker, min(timeout_seconds, 120))
    log_text = log_file.read_text(encoding="utf-8", errors="replace") if log_file.exists() else ""
    ok = project_file.exists() and marker_seen and "ERROR" not in log_text
    return _envelope(
        {
            "ok": ok,
            "analysis_type": key,
            "project_file": str(project_file),
            "journal_file": str(journal_file),
            "log_file": str(log_file),
            "marker_seen": marker_seen,
            "process": process_result,
            "log_tail": log_text[-8000:],
        }
    )


@mcp.tool()
def create_steady_state_thermal_system(
    project_dir: str,
    project_name: str = "steady_state_thermal",
    geometry_file: str = "",
    refresh_model: bool = False,
    timeout_seconds: int = 600,
) -> dict:
    """Create a Workbench Steady-State Thermal system using a direct batch journal.

    This one-shot tool does not require the bridge to be running.
    """
    runwb2 = resolve_tools_attr("RUNWB2", _transport.get_runwb2)
    if not runwb2.exists():
        return _envelope({"ok": False, "error": f"RunWB2 not found: {runwb2}"})

    out_dir = _transport.as_path(project_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    project_file = out_dir / f"{project_name}.wbpj"
    journal_file = out_dir / f"{project_name}_create_steady_thermal.wbjn"
    log_file = out_dir / f"{project_name}_create_steady_thermal.log"

    geom_line = ""
    if geometry_file:
        geom = _transport.as_path(geometry_file)
        if not geom.exists():
            return _envelope({"ok": False, "error": f"Geometry file not found: {geom}"})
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
        return security_middleware.format_security_error(exc)
    except subprocess.TimeoutExpired:
        return _envelope({"ok": False, "error": f"Timed out after {timeout_seconds}s", "journal": str(journal_file)})

    marker_seen = _transport.wait_for_log_marker(log_file, marker, min(timeout_seconds, 120))
    log_text = log_file.read_text(encoding="utf-8", errors="replace") if log_file.exists() else ""
    ok = project_file.exists() and marker_seen and "ERROR" not in log_text
    return _envelope(
        {
            "ok": ok,
            "project_file": str(project_file),
            "journal_file": str(journal_file),
            "log_file": str(log_file),
            "marker_seen": marker_seen,
            "process": process_result,
            "log_tail": log_text[-8000:],
        }
    )


@mcp.tool()
def run_mapdl_input(
    input_file: str,
    workdir: str = "",
    job_name: str = "ansys_mcp_job",
    timeout_seconds: int = 600,
) -> dict:
    """Run a Mechanical APDL input file with MAPDL."""
    mapdl = resolve_tools_attr("MAPDL", _transport.get_mapdl)
    if not mapdl.exists():
        return _envelope({"ok": False, "error": f"MAPDL not found: {mapdl}"})

    inp = _transport.as_path(input_file)
    if not inp.exists():
        return _envelope({"ok": False, "error": f"Input file not found: {inp}"})

    cwd = _transport.as_path(workdir) if workdir else inp.parent
    cwd.mkdir(parents=True, exist_ok=True)
    out_file = cwd / f"{job_name}.out"
    args = [str(mapdl), "-b", "-i", str(inp), "-o", str(out_file), "-j", job_name]

    try:
        result = run_guarded_process(args, cwd, timeout_seconds)
    except (SecurityGatePermissionError, SessionZeroExecutionError) as exc:
        return security_middleware.format_security_error(exc)
    except subprocess.TimeoutExpired:
        return _envelope({"ok": False, "error": f"Timed out after {timeout_seconds}s", "input_file": str(inp)})

    out_tail = out_file.read_text(encoding="utf-8", errors="replace")[-12000:] if out_file.exists() else ""
    return _envelope(
        {
            "ok": result["returncode"] == 0,
            "input_file": str(inp),
            "out_file": str(out_file),
            "process": result,
            "out_tail": out_tail,
        }
    )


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

    dimension is 2d or 3d. precision is single or double.
    extra_args is appended to the Fluent command line for advanced cases.
    """
    fluent = resolve_tools_attr("FLUENT", _transport.get_fluent)
    if not fluent.exists():
        return _envelope({"ok": False, "error": f"Fluent not found: {fluent}"})

    journal = _transport.as_path(journal_path)
    if not journal.exists():
        return _envelope({"ok": False, "error": f"Journal not found: {journal}"})

    cwd = _transport.as_path(workdir) if workdir else journal.parent
    cwd.mkdir(parents=True, exist_ok=True)

    dim = dimension.strip().lower()
    if dim not in {"2d", "3d"}:
        return _envelope({"ok": False, "error": "dimension must be 2d or 3d"})
    prec = precision.strip().lower()
    if prec in {"double", "dp"}:
        fluent_mode = dim + "dp"
    elif prec in {"single", "sp"}:
        fluent_mode = dim
    else:
        return _envelope({"ok": False, "error": "precision must be single or double"})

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
        return _envelope({"ok": False, "error": f"Timed out after {timeout_seconds}s", "journal": str(journal)})

    return _envelope(
        {
            "ok": result["returncode"] == 0,
            "journal": str(journal),
            "workdir": str(cwd),
            "command": args,
            "process": result,
        }
    )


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
    """Run an Ansys CFX solver input file directly with cfx5solve.exe."""
    cfx_solve = resolve_tools_attr("CFX_SOLVE", _transport.get_cfx_solve)
    if not cfx_solve.exists():
        return _envelope({"ok": False, "error": f"CFX solver not found: {cfx_solve}"})

    definition = _transport.as_path(definition_file)
    if not definition.exists():
        return _envelope({"ok": False, "error": f"Definition file not found: {definition}"})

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

    return _envelope(
        {
            "ok": result["returncode"] == 0,
            "definition_file": str(definition),
            "workdir": str(cwd),
            "command": args,
            "process": result,
        }
    )


@mcp.tool()
def create_and_run_thermal_bar_demo(
    project_dir: str = "",
    timeout_seconds: int = 600,
) -> dict:
    """Create and solve a small steady thermal bar demo through direct Workbench batch."""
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
        return security_middleware.format_security_error(exc)
    except subprocess.TimeoutExpired:
        return _envelope({"ok": False, "error": f"Timed out after {timeout_seconds}s", "journal": str(wbjn)})

    marker_seen = _transport.wait_for_log_marker(log_file, marker, min(timeout_seconds, 180))
    log_text = log_file.read_text(encoding="utf-8", errors="replace") if log_file.exists() else ""
    temps = parse_thermal_bar_temperatures(result_txt)
    ok = result_txt.exists() and marker_seen and "ERROR" not in log_text
    return _envelope(
        {
            "ok": ok,
            "project_file": str(wbpj),
            "input_file": str(inp),
            "journal_file": str(wbjn),
            "log_file": str(log_file),
            "result_file": str(result_txt),
            "node_count": len(temps),
            "min_temperature": min(temps) if temps else None,
            "max_temperature": max(temps) if temps else None,
            "process": process_result,
            "log_tail": log_text[-8000:],
        }
    )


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
    """Launch a Workbench journal asynchronously."""
    return launch_workbench_journal(journal_path=journal_path, cwd=cwd, batch=batch, extra_args=extra_args)


@aliased_tool(name="mechanical_run_batch_script", alias="mechanical_run_script_tool")
def mechanical_run_script_tool(
    script_path: str,
    revision: int = 261,
    graphical: bool = False,
    project_file: str | None = None,
    script_args: str | None = None,
) -> dict:
    """Launch ansys-mechanical.exe for a Mechanical Python script (headless batch)."""
    return launch_mechanical_script(
        script_path=script_path,
        revision=revision,
        graphical=graphical,
        project_file=project_file,
        script_args=script_args,
    )


@aliased_tool(name="workbench_get_job_status", alias="workbench_job_status_tool")
def workbench_job_status_tool(job_id: str) -> dict:
    """Return status for a Workbench or Mechanical job launched by this MCP."""
    return get_workbench_job_status(job_id)


@aliased_tool(name="workbench_get_job_log", alias="workbench_job_log_tool")
def workbench_job_log_tool(job_id: str, stream: str = "stdout", tail_chars: int = 12000) -> dict:
    """Read stdout or stderr for a Workbench or Mechanical job."""
    return read_workbench_job_log(job_id=job_id, stream=stream, tail_chars=tail_chars)


@aliased_tool(name="workbench_list_jobs", alias="workbench_list_jobs_tool")
def workbench_list_jobs_tool(limit: int = 20) -> dict:
    """List recent Workbench or Mechanical jobs."""
    return list_workbench_jobs(limit=limit)
