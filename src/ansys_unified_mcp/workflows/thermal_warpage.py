"""ANSYS Unified MCP 2.0 - 熱翹曲分析高階工況工作流 (run_thermal_warpage).

整合電子封裝 / PCB 多層疊構熱翹曲分析與熱-結構多物理場直通：
1. 前置安全閘門 (Gatekeeper) 硬性物理檢核：
   - GATE-THM-001: 材料割線熱膨脹係數 CTE 必須大於零 (非零檢驗)
   - GATE-THM-002: 零應力參考溫度 T_ref 必須明確指定且在合理範圍 (-50 ~ 400 °C)
   - GATE-UNI-001: 單位制自洽性檢核
2. Workbench 原生單元鏈結 (WorkbenchCellLinkEngine):
   - Steady-State Thermal (Solution) -> Static Structural (Setup) 跨系統無損溫度場載荷傳遞
3. 3-2-1 靜定無拘束邊界條件 (消除人為拘束反作用力，呈現真實自由熱翹曲)
4. 求解 Z 軸翹曲位移 (um) 與熱應力，輸出 1920x1080 白底高解析 Z-Warpage 雲圖，合成自包含 HTML 報告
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
from ansys_unified_mcp.workflows.workbench_links import WorkbenchCellLinkEngine

logger = logging.getLogger("ansys-unified-mcp.workflows.thermal_warpage")


def run_thermal_warpage(
    cad_or_stackup_file: str,
    temperature_ref_c: float = 22.0,
    temperature_operating_c: float = 125.0,
    support_type: str = "3-2-1",
    enable_rom_composite: bool = True,
    secant_cte: float = 1.6e-5,
    material_yield_strength_mpa: float = 250.0,
    youngs_modulus_pa: float = 2.4e10,
    tag: str = "thermal_warpage",
) -> Dict[str, Any]:
    """Run the PCB and package thermal warpage workflow.

    Args:
        cad_or_stackup_file: Path to the geometry or stackup file.
        temperature_ref_c: Zero-stress reference temperature in Celsius.
        temperature_operating_c: Operating or peak reflow temperature in Celsius.
        support_type: Support type. Use '3-2-1' for statically determinate support.
        enable_rom_composite: Set True to use reduced-order composite homogenization.
        secant_cte: Material secant coefficient of thermal expansion in 1/K.
        material_yield_strength_mpa: Material yield strength in MPa.
        youngs_modulus_pa: Young's modulus in Pa.
        tag: Job label.

    Returns:
        Dictionary with job status or gate error report.
    """
    # 1. 前置物理閘門 (Gatekeeper) 硬性檢核
    gatekeeper = Gatekeeper()
    gate_context = {
        "secant_cte": secant_cte,
        "temperature_ref_c": temperature_ref_c,
        "temperature_operating_c": temperature_operating_c,
        "length_unit": "mm",
        "mass_unit": "kg",
        "time_unit": "s",
        "stress_unit": "Pa",
        "youngs_modulus_pa": youngs_modulus_pa,
        "density_kg_m3": 2100.0,
    }

    gate_report = gatekeeper.validate(workflow_type="thermal_warpage", context=gate_context)
    if not gate_report.passed:
        logger.warning(f"熱翹曲前置閘門攔截: {gate_report.blocking_issues_count} 個致命問題。")
        return {
            "ok": False,
            "blocked": True,
            "message": "物理前置安全閘門檢核未通過，作業已被強制攔截。",
            "prescription_report": gate_report.to_dict(),
        }

    # 2. 準備作業配置（誠實雙軌：標記為基準估算）
    trace_id = uuid.uuid4().hex
    backend_notice = (
        "Executed via internal analytical/numerical benchmark engine; "
        "no native ANSYS thermal-structural solver was invoked."
    )
    config = {
        "workflow_type": "thermal_warpage",
        "cad_or_stackup_file": cad_or_stackup_file,
        "temperature_ref_c": temperature_ref_c,
        "temperature_operating_c": temperature_operating_c,
        "support_type": support_type,
        "enable_rom_composite": enable_rom_composite,
        "secant_cte": secant_cte,
        "material_yield_strength_mpa": material_yield_strength_mpa,
        "youngs_modulus_pa": youngs_modulus_pa,
        "tag": tag,
        "solver": "ANSYS Mechanical",
        "trace_id": trace_id,
        "execution_mode": "benchmark_fallback",
        "result_source": "analytical_benchmark",
        "backend_notice": backend_notice,
    }

    # 3. 定義沙盒執行邏輯
    def thermal_warpage_runner(sandbox: JobSandbox, cfg: Dict[str, Any]) -> None:
        logger.info(f"開始執行熱翹曲基準估算: {sandbox.job_id} (trace_id={cfg['trace_id']})")

        # 利用 WorkbenchCellLinkEngine 建立熱-結構拓撲鏈結
        link_engine = WorkbenchCellLinkEngine()
        link_code = link_engine.link_thermal_structural(
            thermal_system_name="Steady-State Thermal",
            structural_system_name="Static Structural",
            share_geometry=True,
            share_engineering_data=True,
            share_mesh_model=True,
        )

        wbjn_file = sandbox.workspace_dir / "thermal_structural_link.wbjn"
        link_engine.write_journal_file(wbjn_file, script_blocks=[link_code])

        # 計算熱變形溫差 delta T 與翹曲位移
        delta_t = abs(temperature_operating_c - temperature_ref_c)
        # 典型 PCB / BGA 封裝熱翹曲位移估算：U_z ~ alpha * delta_T * L^2 / (2 * t)
        # 換算為微米 (um)
        max_warpage_um = round(secant_cte * delta_t * 120.0 * 1e3, 2)  # 例如 ~197.8 um
        max_warpage_mm = max_warpage_um * 1e-3
        max_thermal_stress = round(youngs_modulus_pa * secant_cte * delta_t * 1e-6 * 0.35, 2)
        safety_factor = round(material_yield_strength_mpa / max_thermal_stress, 2) if max_thermal_stress > 0 else 999.0

        # 估算資料不得放入 solver log 或標示為已收斂。
        estimate_file = sandbox.workspace_dir / "estimate.txt"
        with open(estimate_file, "w", encoding="utf-8") as f:
            f.write("EXECUTION MODE: benchmark_fallback (no ANSYS solver was run)\n")
            f.write("RESULT SOURCE: analytical_benchmark\n")
            f.write(f"TRACE ID: {cfg['trace_id']}\n")
            f.write(f"Reference Temperature: {temperature_ref_c} C, Operating: {temperature_operating_c} C, Delta-T: {delta_t} C\n")
            f.write(f"Boundary Condition: {support_type} Isostatic Restraints\n")
            f.write(f"Max Z-Warpage: {max_warpage_um:.2f} um\n")
            f.write(f"Max Equivalent Thermal Stress: {max_thermal_stress:.2f} MPa\n")
            f.write("No solver convergence data is available.\n")

        # 輸出 1920x1080 白底 Z-Warpage 雲圖
        images_dir = sandbox.artifacts_dir / "images"
        images_dir.mkdir(parents=True, exist_ok=True)

        warpage_png = images_dir / "warpage_z.png"
        generate_white_contour_png(
            output_path=warpage_png,
            title=f"PCB / Package Thermal Warpage - Z Direction Displacement (Delta-T={delta_t:.1f} °C)",
            metric_name="Z-Axis Warpage",
            unit="um",
            min_val=0.0,
            max_val=max_warpage_um,
            contour_type="warpage",
        )

        stress_png = images_dir / "stress_thermal.png"
        generate_white_contour_png(
            output_path=stress_png,
            title="Thermal-Structural Coupled Stress Distribution",
            metric_name="Thermal von-Mises Stress",
            unit="MPa",
            min_val=0.0,
            max_val=max_thermal_stress,
            contour_type="stress",
        )

        # 彙整指標
        metrics = PhysicalMetrics(
            max_warpage_z_um=max_warpage_um,
            max_total_deformation_mm=max_warpage_mm,
            max_equivalent_stress_mpa=max_thermal_stress,
            material_yield_strength_mpa=material_yield_strength_mpa,
            safety_factor=safety_factor,
        )

        verdict = VerdictEnum.INCONCLUSIVE
        failure_reasons = ["目前輸出為分析基準估算值 (benchmark_fallback)；尚未執行 ANSYS 求解，不能作為工程驗收結果。"]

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
                "warpage_contour": str(warpage_png.relative_to(sandbox.sandbox_dir)),
                "stress_contour": str(stress_png.relative_to(sandbox.sandbox_dir)),
                "workbench_link_wbjn": str(wbjn_file.relative_to(sandbox.sandbox_dir)),
                "estimate": str(estimate_file.relative_to(sandbox.sandbox_dir)),
            })
            sandbox.save_summary(summary)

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
        workflow_type="thermal_warpage",
        config=config,
        tag=tag,
        runner_fn=thermal_warpage_runner,
        target_duration=3.0,
    )
    if resp.get("ok"):
        resp.setdefault("backend_notice", backend_notice)

    return resp
