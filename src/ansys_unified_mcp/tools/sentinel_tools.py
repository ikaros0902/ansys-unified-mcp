"""ANSYS Unified MCP 2.0 - Sentinel 系統級非同步排程與守護工具 (Sentinel MCP Tools).

定義並註冊 4 個核心 MCP 系統工具：
- submit_simulation_job: 立即提交作業建立沙盒並非同步送算 (<500ms 返回)
- get_simulation_status: 輪詢作業狀態、進度百分比、時間步、殘差與物理守護健康度
- tail_simulation_log: 串流提取最新日誌尾端行數
- abort_simulation_job: 優雅終止求解進程並記錄原因
"""

from __future__ import annotations

import logging
from typing import Any, Dict

from ansys_unified_mcp.core.sentinel.daemon import get_sentinel_queue

logger = logging.getLogger("ansys-unified-mcp.tools.sentinel")

from ansys_unified_mcp.shared import mcp
from ansys_unified_mcp.schemas import SubmitSimulationJobInput, validate_flat_pydantic


@mcp.tool()
@validate_flat_pydantic(SubmitSimulationJobInput)
def submit_simulation_job(workflow_type: str, config: dict) -> dict:
    """Create a job sandbox and queue the simulation job.

    Return a job ID within 500 ms to prevent client timeout.

    Args:
        workflow_type: Workflow name (for example, 'drop_test' or 'shock_analysis').
        config: Dictionary with geometry, material, load, and boundary settings.

    Returns:
        Envelope with ok, job_id, sandbox_dir, and status 'QUEUED'.
    """
    logger.info(f"收到 submit_simulation_job 請求: workflow_type={workflow_type}")
    queue = get_sentinel_queue()
    tag = config.get("tag", "default")
    return queue.submit_simulation_job(
        workflow_type=workflow_type,
        config=config,
        tag=tag,
    )


@mcp.tool()
def get_simulation_status(job_id: str) -> dict:
    """Read status, progress, time step, residual, and watchdog health for one job.

    Args:
        job_id: Unique job identifier.

    Returns:
        Envelope with ok, job_id, status, progress_pct, and health data.
    """
    queue = get_sentinel_queue()
    return queue.get_simulation_status(job_id=job_id)


@mcp.tool()
def tail_simulation_log(job_id: str, lines: int = 100, log_type: str = "solve_out") -> dict:
    """Read the last lines from a solver log file for one job.

    Args:
        job_id: Unique job identifier.
        lines: Tail line count. Default is 100.
        log_type: Log type ('solve_out', 'glstat', 'matter', 'fluent', 'stdout', or 'stderr').

    Returns:
        Envelope with ok, job_id, log_type, lines, and total_lines.
    """
    queue = get_sentinel_queue()
    return queue.tail_simulation_log(job_id=job_id, lines=lines, log_type=log_type)


@mcp.tool()
def abort_simulation_job(job_id: str, reason: str = "user_requested") -> dict:
    """Stop a running solver process, release its license, and mark status 'ABORTED'.

    Args:
        job_id: Unique job identifier.
        reason: Stop reason. Default is 'user_requested'.

    Returns:
        Envelope with ok, job_id, status 'ABORTED', and reason.
    """
    logger.info(f"收到 abort_simulation_job 請求: job_id={job_id}, reason={reason}")
    queue = get_sentinel_queue()
    return queue.abort_simulation_job(job_id=job_id, reason=reason)
