"""ANSYS Unified MCP 2.0 - 統一求解器驅動抽象層 (BaseSolverDriver).

提供所有 ANSYS CAE 求解器驅動的抽象基類與生命週期合約：
- validate_prerequisites: 驗證環境變數、求解器路徑與授權可用性
- prepare_environment: 初始化求解器專屬環境變數 (ANSYS_LOCK, OMP 等)
- prepare_job: 在沙盒 workspace 內建立或轉換求解器輸入檔/腳本
- run_solver / launch: 啟動非同步求解子進程並重導向標準日誌
- get_log_file_path: 獲取求解器核心輸出日誌路徑
- parse_progress: 串流解析求解進度、時間步與收斂狀態
- terminate_process / abort: 安全終止進程樹並釋放授權
- extract_artifacts / extract_results: 後處理提取結果、產出白底 PNG 雲圖與指標
"""

from __future__ import annotations

import logging
import os
import shutil
import signal
import subprocess
import time
import uuid
from abc import ABC, abstractmethod
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

logger = logging.getLogger("ansys-unified-mcp.drivers.base")


class SolverDriverError(Exception):
    """求解器驅動基本例外。"""
    pass


class SolverNotFoundError(SolverDriverError):
    """未找到求解器可執行檔或執行環境。"""
    pass


class SolverExecutionError(SolverDriverError):
    """求解器執行失敗或非正常退出。"""
    pass


class ExecutionModeEnum(str, Enum):
    """Five-level provenance classification for solver and staging outputs."""

    NATIVE_SOLVER = "native_solver"
    REDUCED_ORDER_1D = "reduced_order_1d"
    BENCHMARK_FALLBACK = "benchmark_fallback"
    VALIDATED_STAGING = "validated_staging"
    SYNTHETIC_MOCK = "synthetic_mock"


_DEFAULT_SCOPE_DISCLAIMERS: dict[ExecutionModeEnum, str] = {
    ExecutionModeEnum.REDUCED_ORDER_1D: (
        "Executed via a 1D reduced-order model; not equivalent to 3D commercial solver output "
        "and not eligible for engineering sign-off."
    ),
    ExecutionModeEnum.BENCHMARK_FALLBACK: (
        "Executed via internal analytical/numerical benchmark engine; do not sign off as commercial solver output."
    ),
    ExecutionModeEnum.VALIDATED_STAGING: (
        "Parameters passed staging schema validation only; no solver was executed "
        "and this result is not eligible for engineering sign-off."
    ),
    ExecutionModeEnum.SYNTHETIC_MOCK: (
        "Executed in synthetic mock mode; do not sign off as commercial solver output."
    ),
}


class BaseSolverDriver(ABC):
    """所有 CAE 求解器驅動程式的統一抽象基類。"""

    DEFAULT_EXECUTABLE_NAMES: tuple[str, ...] = ()
    DEFAULT_INSTALL_SUBPATHS: tuple[str, ...] = ()
    DEFAULT_INSTALL_VERSIONS: tuple[str, ...] = ("v252", "v251", "v242", "v241", "v232")
    DEFAULT_UNAVAILABLE_MESSAGE: str = ""

    def __init__(self, solver_name: str, solver_bin: Optional[str] = None) -> None:
        self.solver_name = solver_name
        self.solver_bin = solver_bin

    def _validate_executable_prerequisites(self) -> Tuple[bool, str]:
        """共用的執行檔環境檢查：依序檢查指定路徑、PATH、AWP_ROOT* 與預設安裝路徑。"""
        if self.solver_bin:
            if Path(self.solver_bin).exists():
                return True, f"找到指定求解器二進位檔 ({self.solver_name}): {self.solver_bin}"
            return False, f"指定的求解器二進位檔不存在 ({self.solver_name}): {self.solver_bin}"

        for exe in self.DEFAULT_EXECUTABLE_NAMES:
            found = shutil.which(exe)
            if found:
                self.solver_bin = found
                return True, f"於系統 PATH 找到 {self.solver_name}: {found}"

        for awp_env in sorted((k for k in os.environ if k.startswith("AWP_ROOT")), reverse=True):
            base_dir = Path(os.environ[awp_env])
            suffix = awp_env[len("AWP_ROOT"):]
            ver = f"v{suffix}" if suffix.isdigit() else ""
            for subpath in self.DEFAULT_INSTALL_SUBPATHS:
                if "{ver}" in subpath:
                    if not ver:
                        continue
                    rel = subpath.format(ver=ver)
                else:
                    rel = subpath
                cand = base_dir / rel
                if cand.exists():
                    self.solver_bin = str(cand)
                    return True, f"依據環境變數 {awp_env} 找到 {self.solver_name}: {cand}"

        for ver in self.DEFAULT_INSTALL_VERSIONS:
            for subpath in self.DEFAULT_INSTALL_SUBPATHS:
                rel = subpath.format(ver=ver) if "{ver}" in subpath else subpath
                cand = Path(f"C:/Program Files/ANSYS Inc/{ver}/{rel}")
                if cand.exists():
                    self.solver_bin = str(cand)
                    return True, f"於預設目錄找到 {self.solver_name}: {cand}"

        msg = self.DEFAULT_UNAVAILABLE_MESSAGE or f"未偵測到 {self.solver_name} 本機安裝。"
        return False, msg

    # ----------------------------------------------------------------------
    # 1. 前置驗證與環境準備
    # ----------------------------------------------------------------------
    @abstractmethod
    def validate_prerequisites(self) -> Tuple[bool, str]:
        """驗證環境變數、求解器二進位檔與授權可用性。

        Returns:
            Tuple[bool, str]: (是否可用, 狀態說明或錯誤訊息)
        """
        pass

    def prepare_environment(
        self,
        job_dir: Path,
        config: Dict[str, Any],
    ) -> Dict[str, str]:
        """準備求解器運行所需的環境變數字典。

        Args:
            job_dir: 沙盒工作目錄
            config: 作業配置字典

        Returns:
            Dict[str, str]: 注入子進程的環境變數字典
        """
        env = dict(os.environ)
        # 預設禁用 ANSYS 檔案鎖定衝突
        env["ANSYS_LOCK"] = "OFF"
        env["ANSYS_NO_GUI"] = "1"
        return env

    # ----------------------------------------------------------------------
    # 2. 作業輸入檔案與腳本準備
    # ----------------------------------------------------------------------
    @abstractmethod
    def prepare_job(self, job_dir: Path, config: Dict[str, Any]) -> Path:
        """在沙盒 workspace 中生成輸入腳本、卡片與設定檔，返回主輸入檔案路徑。

        Args:
            job_dir: 作業沙盒目錄 (內含 inputs/, workspace/, artifacts/)
            config: 工作流配置參數

        Returns:
            Path: 主輸入檔案絕對路徑 (如 .k, .jou, .mac, .py)
        """
        pass

    # ----------------------------------------------------------------------
    # 3. 求解器進程啟動與日誌導向
    # ----------------------------------------------------------------------
    def run_solver(
        self,
        job_dir: Path,
        input_file: Path,
        env: Optional[Dict[str, str]] = None,
        extra_args: Optional[List[str]] = None,
    ) -> subprocess.Popen:
        """啟動求解器子進程，標準化將 stdout/stderr 導向 workspace 日誌。

        Args:
            job_dir: 作業沙盒目錄
            input_file: 主輸入檔案路徑
            env: 環境變數字典 (可選)
            extra_args: 附加命令列引數 (可選)

        Returns:
            subprocess.Popen: 啟動之子進程物件
        """
        workspace = job_dir / "workspace"
        workspace.mkdir(parents=True, exist_ok=True)

        cmd = self.build_command(input_file=input_file, extra_args=extra_args)
        current_env = env or self.prepare_environment(job_dir=job_dir, config={})

        stdout_path = workspace / "stdout.log"
        stderr_path = workspace / "stderr.log"

        logger.info(f"[{self.solver_name}] 啟動求解進程: {' '.join(cmd)}")
        out_f = open(stdout_path, "wb")
        err_f = open(stderr_path, "wb")

        creationflags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
        proc = subprocess.Popen(
            cmd,
            cwd=str(workspace),
            env=current_env,
            stdout=out_f,
            stderr=err_f,
            creationflags=creationflags,
        )
        return proc

    def launch(self, job_dir: Path, input_file: Path) -> subprocess.Popen:
        """別名介面：啟動求解器子進程 (對齊 spec_report.md 規範)。"""
        return self.run_solver(job_dir=job_dir, input_file=input_file)

    @abstractmethod
    def build_command(
        self,
        input_file: Path,
        extra_args: Optional[List[str]] = None,
    ) -> List[str]:
        """組裝求解器啟動命令列字串清單。"""
        pass

    # ----------------------------------------------------------------------
    # 4. 日誌路徑與進度解析
    # ----------------------------------------------------------------------
    @abstractmethod
    def get_log_file_path(self, job_dir: Path) -> Path:
        """獲取該求解器主輸出日誌路徑 (如 solve.out, glstat, fluent.log)。"""
        pass

    @abstractmethod
    def parse_progress(self, job_dir: Path) -> Dict[str, Any]:
        """解析最新進度百分比、時間步、殘差與物理指標。"""
        pass

    # ----------------------------------------------------------------------
    # 5. 進程中斷與中止管理
    # ----------------------------------------------------------------------
    def terminate_process(self, proc: subprocess.Popen, timeout: float = 5.0) -> None:
        """優雅中斷求解器進程，超時則強制殺除進程樹。"""
        if proc.poll() is not None:
            return

        logger.warning(f"[{self.solver_name}] 正在終止進程 PID={proc.pid}...")
        try:
            if os.name == "nt":
                # Windows 平台上嘗試發送 CTRL_BREAK_EVENT 或 taskkill
                proc.terminate()
                try:
                    proc.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    logger.warning(f"[{self.solver_name}] 進程未在 {timeout}s 內退出，強制終止...")
                    subprocess.run(
                        ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                        capture_output=True,
                    )
            else:
                proc.send_signal(signal.SIGTERM)
                try:
                    proc.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    proc.kill()
        except Exception as e:
            logger.error(f"[{self.solver_name}] 終止進程異常: {e}")

    def abort(self, proc: subprocess.Popen) -> None:
        """別名介面：優雅中斷進程 (對齊 spec_report.md 規範)。"""
        self.terminate_process(proc)

    # ----------------------------------------------------------------------
    # 6. 結果提取與產物匯出
    # ----------------------------------------------------------------------
    @abstractmethod
    def extract_artifacts(self, job_dir: Path) -> Dict[str, Any]:
        """後處理產出 summary.json 與白底 PNG 雲圖。

        Returns:
            Dict[str, Any]: 產出結果字典 (包含 metrics, artifact_paths 等)
        """
        pass

    def extract_results(self, job_dir: Path) -> Dict[str, Any]:
        """別名介面：後處理提取成果 (對齊 spec_report.md 規範)。"""
        return self.extract_artifacts(job_dir=job_dir)


class BaseDualTrackDriver(BaseSolverDriver):
    """Unified driver base for dual-track analytical and native batch solvers."""

    DEFAULT_EXECUTABLE_NAMES: tuple[str, ...] = ()
    DEFAULT_INSTALL_SUBPATHS: tuple[str, ...] = ()

    def validate_prerequisites(self) -> Tuple[bool, str]:
        """Validate native solver availability via PATH, AWP_ROOT*, and default install paths."""
        return self._validate_executable_prerequisites()

    def is_available(self) -> bool:
        """Check if the native solver prerequisite is available."""
        valid, _ = self.validate_prerequisites()
        return valid

    def prepare_job(self, job_dir: Path, config: Dict[str, Any]) -> Path:
        """Prepare job workspace and generate default execution script."""
        workspace = job_dir / "workspace"
        workspace.mkdir(parents=True, exist_ok=True)
        sanitized_name = self.solver_name.lower().replace(" ", "_").replace("-", "_").replace("(", "").replace(")", "")
        script_file = workspace / f"run_{sanitized_name}.py"
        if not script_file.exists():
            script_file.write_text("# Auto-generated execution script\n", encoding="utf-8")
        return script_file

    def build_command(
        self,
        input_file: Path,
        extra_args: Optional[List[str]] = None,
    ) -> List[str]:
        """Build execution command line for the solver."""
        exe = self.solver_bin or "python"
        cmd = [exe, str(input_file)]
        if extra_args:
            cmd.extend(extra_args)
        return cmd

    def get_log_file_path(self, job_dir: Path) -> Path:
        """Return solver output log file path in workspace."""
        return job_dir / "workspace" / "solver.log"

    def parse_progress(self, job_dir: Path) -> Dict[str, Any]:
        """Parse solver execution progress and return status dictionary."""
        log_file = self.get_log_file_path(job_dir)
        if not log_file.exists():
            return {
                "progress_pct": 0.0,
                "current_step": "QUEUED",
                "is_converged": False,
            }

        content = log_file.read_text(encoding="utf-8", errors="ignore").strip()
        if not content:
            return {
                "progress_pct": 0.0,
                "current_step": "RUNNING",
                "is_converged": False,
            }

        lowered = content.lower()
        failure_keywords = ("error", "exception", "failed", "fatal", "diverged", "aborted")
        if any(keyword in lowered for keyword in failure_keywords):
            return {
                "progress_pct": 100.0,
                "current_step": "FAILED",
                "is_converged": False,
            }

        completion_keywords = (
            "converged",
            "completed",
            "normal termination",
            "solution is done",
            "finish",
            "success",
        )
        if any(keyword in lowered for keyword in completion_keywords):
            return {
                "progress_pct": 100.0,
                "current_step": "COMPLETED",
                "is_converged": True,
            }

        return {
            "progress_pct": 50.0,
            "current_step": "RUNNING",
            "is_converged": False,
        }

    def extract_artifacts(self, job_dir: Path) -> Dict[str, Any]:
        """Extract artifacts and return execution metrics."""
        artifacts_dir = job_dir / "artifacts"
        artifacts_dir.mkdir(parents=True, exist_ok=True)
        return {
            "status": "success",
            "solver": self.solver_name,
            "artifacts_dir": str(artifacts_dir),
        }

    def with_backend_metadata(
        self,
        payload: Dict[str, Any],
        force_benchmark: bool = False,
        trace_id: Optional[str] = None,
        *,
        execution_mode: Optional[Union[ExecutionModeEnum, str]] = None,
        scope_disclaimer: str = "",
        valid_envelope: Optional[Dict[str, Any]] = None,
        gates_passed: bool = False,
    ) -> Dict[str, Any]:
        """Attach standardized five-level provenance and traceability metadata.

        When ``execution_mode`` is explicitly supplied for any non-native mode,
        a non-empty ``scope_disclaimer`` is required and ``ValueError`` is raised
        if omitted. Legacy callers that omit ``execution_mode`` retain backward
        compatibility while still receiving all provenance flags.
        """
        from ansys_unified_mcp.core.jobs.models import (
            collect_sdk_versions,
            resolve_ansys_version,
        )

        valid, msg = self.validate_prerequisites()
        out = dict(payload)

        if execution_mode is not None:
            if isinstance(execution_mode, ExecutionModeEnum):
                mode = execution_mode
            else:
                try:
                    mode = ExecutionModeEnum(str(execution_mode).strip())
                except ValueError as exc:
                    allowed = ", ".join(m.value for m in ExecutionModeEnum)
                    raise ValueError(
                        f"Invalid execution_mode '{execution_mode}'. Allowed values: {allowed}."
                    ) from exc

            clean_disclaimer = (scope_disclaimer or "").strip()
            if mode != ExecutionModeEnum.NATIVE_SOLVER and not clean_disclaimer:
                raise ValueError(
                    f"scope_disclaimer is required when execution_mode is '{mode.value}'."
                )
        else:
            payload_mode = str(out.get("execution_mode", "")).strip()
            payload_source = str(out.get("result_source", "")).strip().lower()
            solver_label = str(out.get("solver", "")).lower()
            is_benchmark_payload = (
                payload_mode == ExecutionModeEnum.BENCHMARK_FALLBACK.value
                or out.get("is_benchmark") is True
                or payload_source in {
                    "analytical_benchmark",
                    "estimated_analytical",
                    "internal_benchmark",
                    "benchmark",
                    "estimated",
                }
                or (
                    "engine)" in solver_label
                    and any(
                        marker in solver_label
                        for marker in (
                            "analytical",
                            "benchmark",
                            "pof",
                            "mechanics",
                            "strip theory",
                            "batch reactor",
                            "digital twin",
                            "compliance",
                            "property",
                            "paraxial",
                        )
                    )
                )
            )

            if (
                out.get("is_synthetic") is True
                or payload_mode == ExecutionModeEnum.SYNTHETIC_MOCK.value
                or payload_source == "synthetic"
            ):
                mode = ExecutionModeEnum.SYNTHETIC_MOCK
            elif payload_mode == ExecutionModeEnum.REDUCED_ORDER_1D.value:
                mode = ExecutionModeEnum.REDUCED_ORDER_1D
            elif payload_mode == ExecutionModeEnum.VALIDATED_STAGING.value:
                mode = ExecutionModeEnum.VALIDATED_STAGING
            elif valid and not force_benchmark and not is_benchmark_payload:
                mode = ExecutionModeEnum.NATIVE_SOLVER
            else:
                mode = ExecutionModeEnum.BENCHMARK_FALLBACK

            clean_disclaimer = (scope_disclaimer or "").strip()
            if mode != ExecutionModeEnum.NATIVE_SOLVER and not clean_disclaimer:
                clean_disclaimer = str(out.get("scope_disclaimer", "")).strip() or _DEFAULT_SCOPE_DISCLAIMERS[mode]

        is_native = mode == ExecutionModeEnum.NATIVE_SOLVER

        # Never allow non-native modes to pose as commercial or signoff-eligible results.
        out["execution_mode"] = mode.value
        out["is_commercial_solver_result"] = is_native
        out["signoff_eligible"] = bool(is_native and gates_passed)
        out["scope_disclaimer"] = clean_disclaimer
        if valid_envelope is not None:
            out["valid_envelope"] = dict(valid_envelope)
        elif not isinstance(out.get("valid_envelope"), dict):
            out["valid_envelope"] = {
                "execution_mode": mode.value,
                "native_solver_available": valid,
            }

        out.setdefault("native_solver_available", valid)
        out.setdefault("solver_bin", self.solver_bin)
        out.setdefault("backend_status", msg)
        out.setdefault("trace_id", trace_id or uuid.uuid4().hex)
        out.setdefault("ansys_version", resolve_ansys_version(self.solver_bin))
        out.setdefault("sdk_versions", collect_sdk_versions())

        if mode == ExecutionModeEnum.NATIVE_SOLVER:
            out.setdefault("result_source", "commercial_solver")
        elif mode == ExecutionModeEnum.SYNTHETIC_MOCK:
            out.setdefault("result_source", "synthetic")
            out.setdefault("backend_notice", _DEFAULT_SCOPE_DISCLAIMERS[mode])
        elif mode == ExecutionModeEnum.REDUCED_ORDER_1D:
            out.setdefault("result_source", "reduced_order_1d")
            out.setdefault("backend_notice", _DEFAULT_SCOPE_DISCLAIMERS[mode])
        elif mode == ExecutionModeEnum.VALIDATED_STAGING:
            out.setdefault("result_source", "validated_staging")
            out.setdefault("backend_notice", _DEFAULT_SCOPE_DISCLAIMERS[mode])
        else:
            out.setdefault("result_source", "analytical_benchmark")
            out.setdefault("backend_notice", _DEFAULT_SCOPE_DISCLAIMERS[mode])
        return out
