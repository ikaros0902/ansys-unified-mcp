"""ANSYS Unified MCP 2.0 - 高階工程工況意圖工具 (Intent MCP Tools).

註冊 5 大系統級 CAE 工程工況工具：
1. run_drop_test: 電子產品落摔衝擊工作流 (LS-DYNA 顯式動力學、前置閘門與沙漏能守護)
2. run_shock_analysis: 衝擊響應與反應譜工作流 (半正弦/梯形波、DAF 動態放大係數)
3. run_random_vibration: 隨機振動工作流 (PSD 頻響、三向有效模態質量 >= 90% 硬性閘門)
4. run_thermal_warpage: PCB / 封裝熱翹曲工作流 (熱-結構直通鏈結、3-2-1 靜定支承、CTE/T_ref 閘門)
5. train_surrogate_model: optiSLang 參數尋優與 MOP 代理模型工作流 (LHS/Sobol 採樣、CoP 評估)
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

# 註: workflows 的實作 (_run_*) 一律改為各工具函式內部延遲 import。
# 頂層 import workflows 會透過 workflows/__init__.py 連鎖拉入 drivers.mechanical_driver，
# 導致即使在 geometry/fluent 等非 Mechanical profile 下，intent_tools 無條件載入時
# 也會把 Mechanical 相關模組一併拖進來 (transitive import 污染)，墊高 context 工具可見集。
# 延遲 import 讓 mechanical_driver 僅在實際呼叫對應工況時才載入。

logger = logging.getLogger("ansys-unified-mcp.tools.intent")

from ansys_unified_mcp.shared import mcp, aliased_tool
from ansys_unified_mcp.schemas import (
    RandomVibrationWorkflowInput,
    TrainSurrogateModelInput,
    validate_flat_pydantic,
)


@aliased_tool(name="workflow_run_drop_test", alias="run_drop_test")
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

    This tool checks initial velocity, rigid wall contact, and CFL time step gates.
    It then runs the workflow, checks hourglass energy and mass scaling, and creates a report.

    Args:
        cad_path: Path to the geometry model file.
        drop_height_mm: Free-fall release height in mm. Default is 1000.0.
        impact_velocity_mps: Impact speed in m/s. Omit to calculate from drop height.
        gravity_direction: Gravity direction vector. Default is [0, 0, -1].
        drop_orientation_angles_deg: Impact orientation Euler angles [rx, ry, rz] in degrees.
        floor_type: Floor model ('rigid_wall' or 'elastic_floor').
        target_duration_ms: Analysis duration in ms. Default is 5.0.
        mass_scaling_dt2ms: LS-DYNA mass scaling parameter. Default is -1.0e-7.
        hourglass_type: Hourglass control code. Default is 4.
        material_yield_strength_mpa: Material yield strength in MPa.
        youngs_modulus_pa: Young's modulus in Pa.
        density_kg_m3: Material density in kg/m^3.
        mesh_min_size_mm: Minimum mesh element size in mm.
        tag: Custom job label.

    Returns:
        Dictionary with ok, job_id, status, sandbox_dir, or gate error report.
    """
    logger.info(f"收到 run_drop_test 呼叫: cad_path={cad_path}, height={drop_height_mm}mm")
    # 延遲 import: 僅在實際呼叫時才載入 workflow 實作 (避免 transitive 拖入 mechanical_driver)
    from ansys_unified_mcp.workflows import run_drop_test as _run_drop_test
    return _run_drop_test(
        cad_path=cad_path,
        drop_height_mm=drop_height_mm,
        impact_velocity_mps=impact_velocity_mps,
        gravity_direction=gravity_direction,
        drop_orientation_angles_deg=drop_orientation_angles_deg,
        floor_type=floor_type,
        target_duration_ms=target_duration_ms,
        mass_scaling_dt2ms=mass_scaling_dt2ms,
        hourglass_type=hourglass_type,
        material_yield_strength_mpa=material_yield_strength_mpa,
        youngs_modulus_pa=youngs_modulus_pa,
        density_kg_m3=density_kg_m3,
        mesh_min_size_mm=mesh_min_size_mm,
        tag=tag,
    )


@aliased_tool(name="workflow_run_shock_analysis", alias="run_shock_analysis")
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

    This tool calculates dynamic amplification and response spectra for half-sine,
    trapezoidal, or sawtooth pulses.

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
        tag: Custom job label.

    Returns:
        Dictionary with ok, job_id, status, sandbox_dir, or gate error report.
    """
    logger.info(f"收到 run_shock_analysis 呼叫: cad_path={cad_path}, peak_g={peak_acceleration_g}")
    # 延遲 import: 僅在實際呼叫時才載入 workflow 實作
    from ansys_unified_mcp.workflows import run_shock_analysis as _run_shock_analysis
    return _run_shock_analysis(
        cad_path=cad_path,
        pulse_shape=pulse_shape,
        peak_acceleration_g=peak_acceleration_g,
        pulse_duration_ms=pulse_duration_ms,
        direction=direction,
        analysis_method=analysis_method,
        damping_ratio=damping_ratio,
        material_yield_strength_mpa=material_yield_strength_mpa,
        youngs_modulus_pa=youngs_modulus_pa,
        density_kg_m3=density_kg_m3,
        tag=tag,
    )


@aliased_tool(name="workflow_run_random_vibration", alias="run_random_vibration")
@validate_flat_pydantic(RandomVibrationWorkflowInput)
def run_random_vibration(
    cad_path: str,
    psd_table: List[Tuple[float, float]],
    direction: str = "Z",
    num_modes: int = 50,
    damping_ratio: float = 0.02,
    sigma_levels: List[int] = [1, 2, 3],
    material_yield_strength_mpa: float = 250.0,
    effective_mass_ratio: Optional[Dict[str, float]] = None,
    cutoff_frequency_hz: Optional[float] = None,
    youngs_modulus_pa: float = 2.0e11,
    density_kg_m3: float = 7850.0,
    tag: str = "random_vibration",
) -> Dict[str, Any]:
    """Run the random vibration PSD analysis workflow.

    Effective modal mass ratios must reach 90 percent.
    Cutoff frequency must reach 1.5 times the excitation limit.
    If checks pass, this tool runs the random vibration solve through Workbench.

    Args:
        cad_path: Path to the geometry model file.
        psd_table: PSD table as [(frequency_hz, g2_per_hz), ...].
        direction: Excitation direction ('X', 'Y', or 'Z').
        num_modes: Number of modes to extract. Default is 50.
        damping_ratio: Structural damping ratio. Default is 0.02.
        sigma_levels: Statistical response levels. Default is [1, 2, 3].
        material_yield_strength_mpa: Material yield strength in MPa.
        effective_mass_ratio: Cumulative effective modal mass ratio dictionary.
        cutoff_frequency_hz: Highest modal cutoff frequency in Hz.
        youngs_modulus_pa: Young's modulus in Pa.
        density_kg_m3: Material density in kg/m^3.
        tag: Custom job label.

    Returns:
        Dictionary with ok, job_id, status, sandbox_dir, or gate error report.
    """
    logger.info(f"收到 run_random_vibration 呼叫: cad_path={cad_path}, direction={direction}")
    # 延遲 import: 僅在實際呼叫時才載入 workflow 實作
    from ansys_unified_mcp.workflows import run_random_vibration as _run_random_vibration
    return _run_random_vibration(
        cad_path=cad_path,
        psd_table=psd_table,
        direction=direction,
        num_modes=num_modes,
        damping_ratio=damping_ratio,
        sigma_levels=sigma_levels,
        material_yield_strength_mpa=material_yield_strength_mpa,
        effective_mass_ratio=effective_mass_ratio,
        cutoff_frequency_hz=cutoff_frequency_hz,
        youngs_modulus_pa=youngs_modulus_pa,
        density_kg_m3=density_kg_m3,
        tag=tag,
    )


@aliased_tool(name="workflow_run_thermal_warpage", alias="run_thermal_warpage")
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

    This tool checks nonzero secant CTE and reference temperature T_ref.
    It links thermal and structural systems with 3-2-1 support and creates a warpage report.

    Args:
        cad_or_stackup_file: Path to the geometry or stackup file.
        temperature_ref_c: Zero-stress reference temperature in Celsius.
        temperature_operating_c: Operating or peak reflow temperature in Celsius.
        support_type: Support type. Use '3-2-1' for statically determinate support.
        enable_rom_composite: Set True to use reduced-order composite homogenization.
        secant_cte: Material secant coefficient of thermal expansion in 1/K.
        material_yield_strength_mpa: Material yield strength in MPa.
        youngs_modulus_pa: Young's modulus in Pa.
        tag: Custom job label.

    Returns:
        Dictionary with ok, job_id, status, sandbox_dir, or gate error report.
    """
    logger.info(f"收到 run_thermal_warpage 呼叫: file={cad_or_stackup_file}, T_op={temperature_operating_c}C")
    # 延遲 import: 僅在實際呼叫時才載入 workflow 實作
    from ansys_unified_mcp.workflows import run_thermal_warpage as _run_thermal_warpage
    return _run_thermal_warpage(
        cad_or_stackup_file=cad_or_stackup_file,
        temperature_ref_c=temperature_ref_c,
        temperature_operating_c=temperature_operating_c,
        support_type=support_type,
        enable_rom_composite=enable_rom_composite,
        secant_cte=secant_cte,
        material_yield_strength_mpa=material_yield_strength_mpa,
        youngs_modulus_pa=youngs_modulus_pa,
        tag=tag,
    )


@aliased_tool(name="workflow_train_surrogate_model", alias="train_surrogate_model")
@validate_flat_pydantic(TrainSurrogateModelInput)
def train_surrogate_model(
    workflow_config: Optional[Dict[str, Any]] = None,
    design_parameters: Optional[List[Dict[str, Any]]] = None,
    target_responses: Optional[List[str]] = None,
    num_samples: int = 50,
    sampling_method: str = "LHS",
    cop_target: float = 0.80,
    tag: str = "surrogate_mop",
) -> Dict[str, Any]:
    """Run the optiSLang metamodel training workflow and check the CoP score.

    This tool runs LHS or Sobol sampling and fits a metamodel.
    If CoP meets cop_target, this tool exports a ProxySolver file.
    If CoP fails cop_target, this tool returns an adaptive sampling plan.

    Args:
        workflow_config: Optional dictionary with base analysis settings.
        design_parameters: List of variable bounds such as [{'name': 't', 'min': 1.0, 'max': 3.0}].
        target_responses: List of output response names such as ['max_stress', 'max_deformation'].
        num_samples: Number of sampling points. Default is 50.
        sampling_method: Sampling algorithm ('LHS' or 'Sobol').
        cop_target: Minimum CoP threshold. Default is 0.80.
        tag: Custom job label.

    Returns:
        Envelope dictionary with ok, job_id, status, sandbox_dir, or error details.
    """
    logger.info(f"收到 train_surrogate_model 呼叫: samples={num_samples}, method={sampling_method}")
    # 延遲 import: 僅在實際呼叫時才載入 workflow 實作
    from ansys_unified_mcp.workflows import train_surrogate_model as _train_surrogate_model
    return _train_surrogate_model(
        workflow_config=workflow_config,
        design_parameters=design_parameters,
        target_responses=target_responses,
        num_samples=num_samples,
        sampling_method=sampling_method,
        cop_target=cop_target,
        tag=tag,
    )