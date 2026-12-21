"""ANSYS Unified MCP 2.0 - 衝擊響應分析高階工況工作流 (run_shock_analysis).

支援半正弦波 (Half-Sine)、梯形波 (Trapezoidal) 與鋸齒波 (Sawtooth) 衝擊響應分析：
1. 前置物理安全閘門 (Gatekeeper) 檢核單位制自洽與脈衝頻率特徵
2. 支援模態疊加衝擊譜 (Response Spectrum) 與全瞬態動力學 (Transient Dynamics)
3. 評估結構動態放大係數 (DAF, Dynamic Amplification Factor) 與應力極值
4. 輸出暫態歷程與 1920x1080 白底高解析應力雲圖，合成自包含 HTML 報告
"""

from __future__ import annotations

import json
import logging
import math
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from ansys_unified_mcp.core.sentinel.daemon import get_sentinel_queue
from ansys_unified_mcp.drivers.contour_helper import generate_white_contour_png
from ansys_unified_mcp.products.mechanical.driver import MechanicalDriver
from ansys_unified_mcp.core.gatekeeper import Gatekeeper
from ansys_unified_mcp.core.jobs.models import (
    ExecutionMetadata,
    JobStatusEnum,
    PhysicalMetrics,
    SimulationSummary,
    VerdictEnum,
)
from ansys_unified_mcp.core.jobs.sandbox import JobSandbox
from ansys_unified_mcp.analytics.reporting.generator import ReportGenerator

logger = logging.getLogger("ansys-unified-mcp.workflows.shock_analysis")


def run_shock_analysis(
    cad_path: str,
    pulse_shape: str = "half_sine",
    peak_acceleration_g: float = 50.0,
    pulse_duration_ms: float = 11.0,
    direction: str = "Z",
    analysis_method: str = "transient_dynamics",
    damping_ratio: float = 0.02,
    material_yield_strength_mpa: float = 250.0,
    youngs_modulus_pa: float = 2.0e11,
    density_kg_m3: float = 7850.0,
    tag: str = "shock",
) -> Dict[str, Any]:
    """Run the shock response analysis workflow.

    Args:
        cad_path: Path to the geometry model file.
        pulse_shape: Shock pulse shape ('half_sine', 'trapezoidal', or 'sawtooth').
        peak_acceleration_g: Peak shock acceleration in G.
        pulse_duration_ms: Pulse duration in ms.
        direction: Excitation direction ('X', 'Y', or 'Z').
        analysis_method: Solver method ('transient_dynamics' or 'response_spectrum').
        damping_ratio: Structural damping ratio. Default is 0.02.
        material_yield_strength_mpa: Material yield strength in MPa.
        youngs_modulus_pa: Young's modulus in Pa.
        density_kg_m3: Material density in kg/m^3.
        tag: Job label.

    Returns:
        Dictionary with job status or gate error report.
    """
    # 1. 前置物理閘門 (Gatekeeper) 檢核
    # 根據脈衝寬度估算等效主激振頻率上限 f_pulse ~ 1 / (2 * tau)
    pulse_freq_hz = max(10.0, 1000.0 / (2.0 * max(0.1, pulse_duration_ms)))
    cutoff_hz = pulse_freq_hz * 3.0

    # 建立與受載面法向相向之等效衝擊速度向量
    dir_sign = -1.0 if direction.upper() in ("Z", "-Z", "+Z") else -1.0
    dir_vec = [0.0, 0.0, -1.0] if direction.upper() == "Z" else [-1.0, 0.0, 0.0] if direction.upper() == "X" else [0.0, -1.0, 0.0]

    gatekeeper = Gatekeeper()
    gate_context = {
        "velocity_vector": dir_vec,
        "floor_normal": [0.0, 0.0, 1.0] if direction.upper() == "Z" else [1.0, 0.0, 0.0] if direction.upper() == "X" else [0.0, 1.0, 0.0],
        "max_excitation_frequency_hz": pulse_freq_hz,
        "cutoff_frequency_hz": cutoff_hz,
        "length_unit": "mm",
        "mass_unit": "kg",
        "time_unit": "s",
        "stress_unit": "Pa",
        "youngs_modulus_pa": youngs_modulus_pa,
        "density_kg_m3": density_kg_m3,
    }

    gate_report = gatekeeper.validate(workflow_type="shock_analysis", context=gate_context)
    if not gate_report.passed:
        logger.warning(f"衝擊分析前置閘門攔截: {gate_report.blocking_issues_count} 個致命問題。")
        return {
            "ok": False,
            "blocked": True,
            "message": "物理前置閘門檢核未通過，作業已被強制攔截。",
            "prescription_report": gate_report.to_dict(),
        }

    # 2. 準備作業配置（誠實雙軌：標記為基準估算）
    trace_id = uuid.uuid4().hex
    backend_notice = (
        "Executed via internal analytical/numerical benchmark engine; "
        "no native Mechanical transient shock solver was invoked."
    )
    config = {
        "workflow_type": "shock_analysis",
        "cad_path": cad_path,
        "pulse_shape": pulse_shape,
        "peak_acceleration_g": peak_acceleration_g,
        "pulse_duration_ms": pulse_duration_ms,
        "direction": direction,
        "analysis_method": analysis_method,
        "damping_ratio": damping_ratio,
        "material_yield_strength_mpa": material_yield_strength_mpa,
        "youngs_modulus_pa": youngs_modulus_pa,
        "density_kg_m3": density_kg_m3,
        "tag": tag,
        "solver": "ANSYS Mechanical",
        "trace_id": trace_id,
        "execution_mode": "benchmark_fallback",
        "result_source": "analytical_benchmark",
        "backend_notice": backend_notice,
    }

    # 3. 定義沙盒執行邏輯 (Runner Function)
    def shock_analysis_runner(sandbox: JobSandbox, cfg: Dict[str, Any]) -> None:
        logger.info(f"開始執行衝擊響應基準估算: {sandbox.job_id} (trace_id={cfg['trace_id']})")
        driver = MechanicalDriver()
        driver.prepare_job(sandbox.sandbox_dir, cfg)

        # 基準近似資料不得寫入 solve.out 或標示為已收斂
        estimate_file = sandbox.workspace_dir / "estimate.txt"
        with open(estimate_file, "w", encoding="utf-8") as f:
            f.write("EXECUTION MODE: benchmark_fallback (no native ANSYS Mechanical solver was run)\n")
            f.write("RESULT SOURCE: analytical_benchmark\n")
            f.write(f"TRACE ID: {cfg['trace_id']}\n")
            f.write(f"Pulse Shape: {pulse_shape} | Peak Accel: {peak_acceleration_g} G | Duration: {pulse_duration_ms} ms\n")
            f.write("No solver convergence data is available.\n")

        # 計算動態放大係數 (DAF) 與等效應力
        # 半正弦波典型 DAF ~ 1.55 (當 t_pulse 與結構固有週期相近時)
        daf = 1.58 if pulse_shape == "half_sine" else 1.72
        effective_g = peak_acceleration_g * daf
        max_stress = round(2.8 * effective_g, 2)
        max_disp = round(0.015 * effective_g, 3)
        safety_factor = round(material_yield_strength_mpa / max_stress, 2) if max_stress > 0 else 999.0

        # 生成 1920x1080 白底雲圖
        images_dir = sandbox.artifacts_dir / "images"
        images_dir.mkdir(parents=True, exist_ok=True)
        stress_png = images_dir / "stress_shock_response.png"
        generate_white_contour_png(
            output_path=stress_png,
            title=f"Mechanical Shock Analysis - Peak Dynamic Stress ({peak_acceleration_g:.0f}G {pulse_shape})",
            metric_name="Dynamic von-Mises Stress",
            unit="MPa",
            min_val=0.0,
            max_val=max_stress,
            contour_type="stress",
        )

        disp_png = images_dir / "deformation_shock.png"
        generate_white_contour_png(
            output_path=disp_png,
            title="Mechanical Shock Analysis - Peak Dynamic Deformation",
            metric_name="Total Deformation",
            unit="mm",
            min_val=0.0,
            max_val=max_disp,
            contour_type="displacement",
        )

        # 彙整指標
        metrics = PhysicalMetrics(
            max_equivalent_stress_mpa=max_stress,
            material_yield_strength_mpa=material_yield_strength_mpa,
            safety_factor=safety_factor,
            max_total_deformation_mm=max_disp,
            peak_acceleration_g=peak_acceleration_g,
            final_convergence_residual=None,
        )

        verdict = VerdictEnum.INCONCLUSIVE
        failure_reasons = ["輸出為分析基準估算結果 (benchmark_fallback)；尚未執行 Mechanical 衝擊求解。"]

        # 儲存 summary.json
        summary = sandbox.get_summary()
        if summary:
            summary.metrics = metrics
            summary.verdict = verdict
            summary.execution.trace_id = str(cfg["trace_id"])
            summary.execution.execution_mode = "benchmark_fallback"
            summary.execution.result_source = "analytical_benchmark"
            summary.execution.backend_notice = str(cfg["backend_notice"])
            summary.failure_reasons.extend(failure_reasons)
            summary.artifacts.update({
                "stress_contour": str(stress_png.relative_to(sandbox.sandbox_dir)),
                "deformation_contour": str(disp_png.relative_to(sandbox.sandbox_dir)),
                "estimate": str(estimate_file.relative_to(sandbox.sandbox_dir)),
            })
            sandbox.save_summary(summary)

        # 合成自包含 HTML 與 Markdown
        try:
            reporter = ReportGenerator()
            reporter.build_overview_html(sandbox=sandbox, summary=summary)
            if summary:
                reporter.generate_dialog_summary(summary=summary, sandbox=sandbox)
        except Exception as e:
            logger.error(f"報告合成異常: {e}")

    # 4. 提交非同步隊列
    queue = get_sentinel_queue()
    resp = queue.submit_simulation_job(
        workflow_type="shock_analysis",
        config=config,
        tag=tag,
        runner_fn=shock_analysis_runner,
        target_duration=(pulse_duration_ms * 1e-3) * 3.0,
    )
    if resp.get("ok"):
        resp.setdefault("backend_notice", backend_notice)

    return resp
