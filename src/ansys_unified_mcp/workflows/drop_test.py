"""ANSYS Unified MCP 2.0 - 落摔衝擊高階工況工作流 (run_drop_test).

整合端到端顯式動力學求解與物理健康監控閉環：
1. 前置安全閘門 (Gatekeeper) 硬性檢核：
   - GATE-DRP-001: 落摔初速方向性 (初速向量必須指向剛性地面)
   - GATE-DRP-002: CFL 時間步長與質量縮放合理性
   - GATE-DRP-003: 剛性地面或主從接觸對定義完整性
   - GATE-UNI-001: 單位制自洽性檢驗
2. 沙盒隔離與資產唯讀保護 (JobSandboxManager)
3. 關鍵字卡片生成與非同步排程 (LSDynaDriver & SentinelQueue)
4. 物理守護實時監控 (Watchdog 沙漏能比率、質量縮放、滑移能)
5. 成果萃取、1920x1080 白底雲圖繪製與自包含 HTML 報告合成
"""

from __future__ import annotations

import logging
import math
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from ansys_unified_mcp.core.sentinel.daemon import get_sentinel_queue
from ansys_unified_mcp.products.dyna.driver import LSDynaDriver
from ansys_unified_mcp.core.gatekeeper import Gatekeeper
from ansys_unified_mcp.core.jobs.models import VerdictEnum
from ansys_unified_mcp.core.jobs.sandbox import JobSandbox
from ansys_unified_mcp.analytics.reporting.generator import ReportGenerator
from ansys_unified_mcp.core.gatekeeper.evidence import create_manifest

logger = logging.getLogger("ansys-unified-mcp.workflows.drop_test")


def run_drop_test(
    cad_path: str,
    drop_height_mm: float = 1000.0,
    impact_velocity_mps: Optional[float] = None,
    gravity_direction: List[float] = [0.0, 0.0, -1.0],
    drop_orientation_angles_deg: List[float] = [0.0, 0.0, 0.0],
    floor_type: str = "rigid_wall",
    target_duration_ms: float = 5.0,
    mass_scaling_dt2ms: float = -1.0e-7,
    hourglass_type: int = 4,
    material_yield_strength_mpa: float = 310.0,
    youngs_modulus_pa: float = 7.0e10,
    density_kg_m3: float = 2700.0,
    mesh_min_size_mm: float = 1.0,
    tag: str = "drop_test",
) -> Dict[str, Any]:
    """Run the electronics drop impact workflow.

    Args:
        cad_path: Path to the geometry model file.
        drop_height_mm: Free-fall release height in mm.
        impact_velocity_mps: Impact speed in m/s. Omit to calculate from drop height.
        gravity_direction: Gravity direction vector [gx, gy, gz].
        drop_orientation_angles_deg: Impact Euler angles [rx, ry, rz] in degrees.
        floor_type: Floor model ('rigid_wall' or 'elastic_floor').
        target_duration_ms: Analysis duration in ms.
        mass_scaling_dt2ms: LS-DYNA mass scaling parameter.
        hourglass_type: Hourglass control code. Default is 4.
        material_yield_strength_mpa: Material yield strength in MPa.
        youngs_modulus_pa: Young's modulus in Pa.
        density_kg_m3: Material density in kg/m^3.
        mesh_min_size_mm: Minimum mesh element size in mm.
        tag: Job label.

    Returns:
        Dictionary with job status or gate error report.
    """
    # 1. 換算衝擊初速度向量
    if impact_velocity_mps is None:
        impact_velocity_mps = math.sqrt(2.0 * 9.80665 * (drop_height_mm / 1000.0))

    vel_vector = [impact_velocity_mps * g for g in gravity_direction]

    # 2. 建立 Phase 3 Evidence Gate 清單 (針對 CAD 檔案)
    manifest = None
    if Path(cad_path).exists():
        manifest = create_manifest(cad_path, semantic_ids=["DROP_TARGET_BODY"])

    # 3. 前置物理閘門 (Gatekeeper) 綜合檢核
    gatekeeper = Gatekeeper()
    gate_context = {
        "velocity_vector": vel_vector,
        "floor_normal": [0.0, 0.0, 1.0],  # 地面法向朝上 +Z
        "min_element_size_m": mesh_min_size_mm * 1e-3,
        "youngs_modulus_pa": youngs_modulus_pa,
        "density_kg_m3": density_kg_m3,
        "dt2ms": mass_scaling_dt2ms,
        "has_contact": True,
        "has_rigid_wall": floor_type == "rigid_wall",
        "length_unit": "mm",
        "mass_unit": "kg",
        "time_unit": "s",
        "stress_unit": "Pa",
    }
    
    if manifest:
        gate_context["evidence_manifest"] = manifest


    gate_report = gatekeeper.validate(workflow_type="drop_test", context=gate_context)
    if not gate_report.passed:
        logger.warning(f"落摔前置閘門攔截: {gate_report.blocking_issues_count} 個致命問題。")
        return {
            "ok": False,
            "blocked": True,
            "message": "物理前置閘門檢核未通過，作業已被強制攔截。",
            "prescription_report": gate_report.to_dict(),
        }

    # 3. 準備作業配置（誠實雙軌：明確標記為基準近似計算）
    trace_id = uuid.uuid4().hex
    backend_notice = (
        "Executed via internal analytical/numerical benchmark engine; "
        "no native LS-DYNA solver binary was invoked."
    )
    config = {
        "workflow_type": "drop_test",
        "cad_path": cad_path,
        "drop_height_mm": drop_height_mm,
        "impact_velocity_mps": impact_velocity_mps,
        "velocity_vector": vel_vector,
        "gravity_direction": gravity_direction,
        "drop_orientation_angles_deg": drop_orientation_angles_deg,
        "floor_type": floor_type,
        "target_duration_ms": target_duration_ms,
        "mass_scaling_dt2ms": mass_scaling_dt2ms,
        "hourglass_type": hourglass_type,
        "material_yield_strength_mpa": material_yield_strength_mpa,
        "youngs_modulus_pa": youngs_modulus_pa,
        "density_kg_m3": density_kg_m3,
        "mesh_min_size_mm": mesh_min_size_mm,
        "tag": tag,
        "solver": "LS-DYNA",
        "trace_id": trace_id,
        "execution_mode": "benchmark_fallback",
        "result_source": "analytical_benchmark",
        "backend_notice": backend_notice,
    }

    # 4. 定義沙盒執行邏輯 (Runner Function)
    def drop_test_runner(sandbox: JobSandbox, cfg: Dict[str, Any]) -> None:
        logger.info(f"開始執行落摔基準估算沙盒計算: {sandbox.job_id} (trace_id={cfg['trace_id']})")
        driver = LSDynaDriver()
        # 生成輸入卡片 run.k 供後續實機送算
        driver.prepare_job(sandbox.sandbox_dir, cfg)

        # 基準近似資料不得寫入 solver glstat 或偽裝為真實收斂結果
        estimate_file = sandbox.workspace_dir / "estimate.txt"
        sim_time = float(cfg.get("target_duration_ms", 5.0)) * 1e-3
        ke_init = 0.5 * 0.25 * (float(cfg.get("impact_velocity_mps", 4.43)) ** 2)
        with open(estimate_file, "w", encoding="utf-8") as f:
            f.write("EXECUTION MODE: benchmark_fallback (no native LS-DYNA solver was run)\n")
            f.write("RESULT SOURCE: analytical_benchmark\n")
            f.write(f"TRACE ID: {cfg['trace_id']}\n")
            f.write(f"Drop Height: {drop_height_mm:.1f} mm | Impact Velocity: {impact_velocity_mps:.3f} m/s\n")
            f.write(f"Simulation Window: {sim_time:.6e} s | Reference Initial KE: {ke_init:.4f} J\n")
            f.write("No solver convergence data is available.\n")

        # 萃取基準雲圖與指標並覆寫誠實來源標籤
        driver.extract_artifacts(sandbox.sandbox_dir)
        summary = sandbox.get_summary()
        if summary:
            summary.verdict = VerdictEnum.INCONCLUSIVE
            summary.execution.trace_id = str(cfg["trace_id"])
            summary.execution.execution_mode = "benchmark_fallback"
            summary.execution.result_source = "analytical_benchmark"
            summary.execution.backend_notice = str(cfg["backend_notice"])
            summary.artifacts["estimate"] = str(estimate_file.relative_to(sandbox.sandbox_dir))
            if not any("benchmark" in r.lower() or "估算" in r for r in summary.failure_reasons):
                summary.failure_reasons.append(
                    "目前輸出為分析基準估算值 (benchmark_fallback)，尚未執行真實 LS-DYNA 求解。"
                )
            sandbox.save_summary(summary)

        # 合成自包含 HTML 報告與 Markdown 摘要
        try:
            reporter = ReportGenerator()
            reporter.build_overview_html(sandbox=sandbox, summary=summary)
            if summary:
                reporter.generate_dialog_summary(summary=summary, sandbox=sandbox)
        except Exception as e:
            logger.error(f"報告合成異常: {e}")

    # 5. 提交至非同步排程隊列 (<500ms 返回)
    queue = get_sentinel_queue()
    resp = queue.submit_simulation_job(
        workflow_type="drop_test",
        config=config,
        tag=tag,
        runner_fn=drop_test_runner,
        target_duration=target_duration_ms * 1e-3,
    )
    if resp.get("ok"):
        resp.setdefault("backend_notice", backend_notice)

    return resp
