# -*- coding: utf-8 -*-
"""ANSYS Icepak MCP 工具層：向 FastMCP 暴露電子散熱分析工具。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional
import subprocess

from ansys_unified_mcp.core.security_middleware import (
    SecurityGatePermissionError,
    SessionZeroExecutionError,
    security_middleware,
)
from ansys_unified_mcp.drivers.base import SolverDriverError
from ansys_unified_mcp.shared import (
    as_envelope as _envelope,
    error_envelope,
    mcp,
)
from ansys_unified_mcp.products.icepak.driver import IcepakDriver, IcepakJobConfig


@mcp.tool(
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
def icepak_check_connection() -> dict:
    """檢查本機 ANSYS Icepak 求解器與執行環境可用性。"""
    driver = IcepakDriver()
    valid, message = driver.validate_prerequisites()
    return _envelope({
        "available": valid,
        "solver_bin": driver.solver_bin,
        "message": message,
    })


@mcp.tool(
    annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False}
)
def icepak_solve(
    job_dir: str,
    power_w: float = 45.0,
    ambient_temp_c: float = 25.0,
    h_coeff: float = 15.0,
    dry_run: bool = False,
    allow_synthetic: bool = False,
    timeout: float = 300.0,
) -> dict:
    """調度 ANSYS Icepak 執行晶片/板級電子散熱模擬。

    Args:
        job_dir: 工作目錄路徑。
        power_w: 晶片總發熱功率 (Watts)。
        ambient_temp_c: 環境參考溫度 (攝氏度)。
        h_coeff: 表面自然對流換熱係數 (W/(m^2*K))。
        dry_run: 若為 True 則僅生成計算腳本與指令，不實際啟動求解器。
        allow_synthetic: 若本機無 Icepak 執行檔，是否允許生成合成 (synthetic) 測試資料流。
        timeout: 求解超時秒數。
    """
    try:
        job_path = security_middleware.guard_path(Path(job_dir).resolve(), access_type="write")
        job_path.mkdir(parents=True, exist_ok=True)
        driver = IcepakDriver()

        job_cfg = IcepakJobConfig(
            chip_power_w=power_w,
            ambient_temperature_c=ambient_temp_c,
            convection_coeff_w_m2k=h_coeff,
            allow_synthetic=allow_synthetic,
        )
        config = job_cfg.model_dump()
        script_path = driver.prepare_job(job_path, job_cfg)
        cmd = driver.build_command(script_path)
        prepared_cmd, prepared_env = security_middleware.guard_command(
            cmd,
            check_session=not dry_run,
            inject_headless=False,
        )
    except (SecurityGatePermissionError, SessionZeroExecutionError) as exc:
        return security_middleware.format_security_error(exc)
    except SolverDriverError as exc:
        return error_envelope(
            str(exc),
            suggested_actions=[
                "確認本機已安裝 ANSYS Icepak，或僅於離線測試時顯式傳入 allow_synthetic=True。"
            ],
        )
    except Exception as exc:
        return error_envelope(f"Icepak 求解準備失敗: {exc}")

    if dry_run:
        return _envelope({
            "ok": True,
            "dry_run": True,
            "command": prepared_cmd,
            "script_path": str(script_path),
            "config": config,
        })

    valid, msg = driver.validate_prerequisites()
    if not valid and not allow_synthetic:
        return error_envelope(
            f"Icepak 求解器未就緒: {msg}",
            command=prepared_cmd,
            suggested_actions=["安裝 ANSYS Icepak 或傳入 dry_run=True / allow_synthetic=True。"],
        )

    log_path = driver.get_log_file_path(job_path)
    try:
        with open(log_path, "w", encoding="utf-8") as log_f:
            proc = subprocess.run(
                prepared_cmd,
                cwd=str(job_path),
                env=prepared_env,
                stdout=log_f,
                stderr=subprocess.STDOUT,
                timeout=timeout,
            )
    except subprocess.TimeoutExpired:
        return error_envelope(f"Icepak 求解超時 ({timeout} 秒)", log_path=str(log_path))
    except OSError as exc:
        return error_envelope(f"啟動 Icepak 求解程序失敗: {exc}", command=prepared_cmd)

    artifacts = driver.extract_artifacts(job_path)
    return _envelope({
        "ok": proc.returncode == 0,
        "return_code": proc.returncode,
        "log_path": str(log_path),
        "artifacts": artifacts,
    })
