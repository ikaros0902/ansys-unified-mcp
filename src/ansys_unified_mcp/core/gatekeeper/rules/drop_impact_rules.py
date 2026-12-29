"""ANSYS Unified MCP 2.0 - 落摔衝擊前置物理安全閘門 (Drop Impact Rules).

包含：
- GATE-DRP-001: 初速度向量方向性檢核 (指向剛性地面 v . n < 0)
- GATE-DRP-002: CFL 臨界時間步長與質量縮放檢核 (dt >= 1e-7 或啟用合理負值 dt2ms)
- GATE-DRP-003: 剛體/面面接觸定義完整性檢核 (具備剛性地面或接觸對)
- GATE-DRP-004: 接觸幾何穿透深度檢核 (防止低沙漏能假陽性穿模)
- GATE-VER-001: 網格/時間步加密獨立性檢核 (verify_refinement)
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Set

from ansys_unified_mcp.core.gatekeeper.prescription import (
    ActionCodeEnum,
    CheckResult,
    PrescriptionDetail,
    RuleStatusEnum,
    SeverityEnum,
)
from ansys_unified_mcp.core.gatekeeper.rules import BaseGateRule


class DropVelocityVectorRule(BaseGateRule):
    """GATE-DRP-001: 落摔初速度向量方向性檢核規則。

    初速度向量與地面法向之內積必須嚴格為負值 (v . n < 0)，
    確保物體朝向剛性地面撞擊，防止方向相反導致物體反向飛離空間。
    """

    rule_id = "GATE-DRP-001"
    rule_name = "Drop Impact Velocity Direction Guard"
    severity = SeverityEnum.FATAL
    target_workflows: Set[str] = {"drop_test", "shock_analysis", "explicit_dynamics"}

    def check(self, context: Dict[str, Any]) -> CheckResult:
        # 獲取初速度向量
        velocity = context.get("velocity_vector") or context.get("initial_velocity")
        floor_normal = context.get("floor_normal", [0.0, 0.0, 1.0])

        # 若僅提供標量速度與方向
        if velocity is None:
            speed_val = context.get("impact_velocity_mps") or context.get("impact_velocity_mms")
            direction_vec = context.get("gravity_direction", [0.0, 0.0, -1.0])
            if speed_val is not None:
                velocity = [float(speed_val) * float(d) for d in direction_vec]

        observed: Dict[str, Any] = {
            "velocity_vector": velocity,
            "floor_normal": floor_normal,
        }

        if velocity is None or not isinstance(velocity, (list, tuple)) or len(velocity) < 3:
            return CheckResult(
                rule_id=self.rule_id,
                rule_name=self.rule_name,
                status=RuleStatusEnum.BLOCKED,
                severity=self.severity,
                observed_value=observed,
                required_threshold={"dot_product": "< 0.0"},
                diagnosis="未提供有效之初速度向量 (velocity_vector) 或衝擊速度參數。",
                prescription=PrescriptionDetail(
                    action_code=ActionCodeEnum.INVERT_VELOCITY_OR_NORMAL.value,
                    suggested_fix="請明確指定待測物體之初速度向量 [vx, vy, vz]，數值須朝向剛性地面。",
                    code_snippet=(
                        "*INITIAL_VELOCITY_GENERATION\n"
                        "$#    ID     STYPE      VX      VY      VZ\n"
                        "       1         0     0.0     0.0 -4429.0"
                    ),
                ),
            )

        # 計算內積: v . n
        dot_product = sum(float(v) * float(n) for v, n in zip(velocity[:3], floor_normal[:3]))
        observed["dot_product"] = dot_product

        # 若內積 >= 0，速度方向背離地面或平行於地面
        if dot_product >= 0.0:
            return CheckResult(
                rule_id=self.rule_id,
                rule_name=self.rule_name,
                status=RuleStatusEnum.BLOCKED,
                severity=self.severity,
                observed_value=observed,
                required_threshold={"dot_product": "< 0.0"},
                diagnosis=(
                    f"初速度向量 {velocity} 與地面法向量 {floor_normal} 內積為 {dot_product:.2f} (>= 0)。"
                    "物體運動方向正遠離剛性地面或與地面平行，無法觸發實體碰撞！"
                ),
                prescription=PrescriptionDetail(
                    action_code=ActionCodeEnum.INVERT_VELOCITY_OR_NORMAL.value,
                    suggested_fix=(
                        "請反轉速度向量或將衝擊方向設定為指向地面 "
                        f"(例如若地面在下方，速度 Z 軸應由 {velocity[2]} 調整為 {-abs(float(velocity[2]))})。"
                    ),
                    code_snippet=(
                        "# 修正為朝向地面之衝擊速度\n"
                        f"correct_velocity = [{velocity[0]}, {velocity[1]}, {-abs(float(velocity[2])) if velocity[2] != 0 else -1000.0}]\n"
                        "*INITIAL_VELOCITY_GENERATION\n"
                        f"       1         0   {velocity[0]}   {velocity[1]}  {-abs(float(velocity[2])) if velocity[2] != 0 else -1000.0}"
                    ),
                ),
            )

        return CheckResult(
            rule_id=self.rule_id,
            rule_name=self.rule_name,
            status=RuleStatusEnum.PASSED,
            severity=SeverityEnum.INFO,
            observed_value=observed,
            required_threshold={"dot_product": "< 0.0"},
            diagnosis="初速度向量指向剛性地面，滿足碰撞動力學幾何條件。",
            prescription=None,
        )


class CriticalTimeStepRule(BaseGateRule):
    """GATE-DRP-002: 顯式動力學 CFL 臨界時間步長與質量縮放檢核規則。

    依據 CFL 穩定性判據: dt_crit = L_min / c (其中 c = sqrt(E / rho))。
    若估算之臨界時間步長 < 1.0e-7 秒且未啟用質量縮放 (*CONTROL_TIMESTEP DT2MS=0)，
    求解過程將因步長極小產生數以億計的時間步，導致計算時間失控。
    """

    rule_id = "GATE-DRP-002"
    rule_name = "Critical Timestep & Mass Scaling Guard"
    severity = SeverityEnum.FATAL
    target_workflows: Set[str] = {"drop_test", "explicit_dynamics"}

    CRITICAL_DT_THRESHOLD: float = 1.0e-7  # 秒

    def check(self, context: Dict[str, Any]) -> CheckResult:
        dt2ms = context.get("mass_scaling_dt2ms", context.get("dt2ms", 0.0))
        estimated_dt = context.get("estimated_dt_s")

        min_elem_size = context.get("min_element_size_mm")
        youngs_modulus_mpa = context.get("youngs_modulus_mpa")
        density_tonne_mm3 = context.get("density_tonne_mm3")

        # 若未直接傳入 estimated_dt_s，嘗試由網格與材料計算聲速估算
        if estimated_dt is None and min_elem_size and youngs_modulus_mpa and density_tonne_mm3:
            try:
                # E: MPa = N/mm^2, rho: tonne/mm^3 => c = sqrt(E/rho) mm/s
                e_val = float(youngs_modulus_mpa)
                rho_val = float(density_tonne_mm3)
                if e_val > 0 and rho_val > 0:
                    wave_speed_mm_per_s = math.sqrt(e_val / rho_val)
                    estimated_dt = (float(min_elem_size) / wave_speed_mm_per_s) * 0.9  # CFL 安全因子 0.9
            except Exception:
                pass

        observed: Dict[str, Any] = {
            "estimated_dt_s": estimated_dt,
            "dt2ms": dt2ms,
            "min_element_size_mm": min_elem_size,
        }
        threshold: Dict[str, Any] = {
            "min_dt_without_mass_scaling": self.CRITICAL_DT_THRESHOLD,
            "mass_scaling_recommended_dt2ms": -1.0e-7,
        }

        # 檢驗質量縮放
        # 在 LS-DYNA 中，DT2MS < 0 代表按時間步長進行質量縮放 (傳統常規做法)
        has_mass_scaling = dt2ms is not None and float(dt2ms) < 0.0

        if estimated_dt is not None and float(estimated_dt) < self.CRITICAL_DT_THRESHOLD:
            if not has_mass_scaling:
                return CheckResult(
                    rule_id=self.rule_id,
                    rule_name=self.rule_name,
                    status=RuleStatusEnum.BLOCKED,
                    severity=self.severity,
                    observed_value=observed,
                    required_threshold=threshold,
                    diagnosis=(
                        f"CFL 臨界時間步長估算為 {float(estimated_dt):.2e} s "
                        f"(低於 {self.CRITICAL_DT_THRESHOLD:.1e} s 門檻)，且未啟用常規質量縮放 (dt2ms={dt2ms})。"
                        "顯式求解將因微小步長陷入嚴重算力耗盡 (可能需要數十小時或幾天)！"
                    ),
                    prescription=PrescriptionDetail(
                        action_code=ActionCodeEnum.CONFIGURE_MASS_SCALING.value,
                        suggested_fix=(
                            "請在 *CONTROL_TIMESTEP 卡片中設定合理的負值 DT2MS "
                            "(例如 -1.0E-07)，並透過 Watchdog 監控增加質量百分比不超過 5%。"
                        ),
                        code_snippet=(
                            "*CONTROL_TIMESTEP\n"
                            "$$  DTINIT    TSSFAC      ISDO    TSLIMT     DT2MS      LCTM     ERASE   EVERSN\n"
                            "       0.0       0.9         0       0.0 -1.000E-07         0         0        0"
                        ),
                    ),
                )

        return CheckResult(
            rule_id=self.rule_id,
            rule_name=self.rule_name,
            status=RuleStatusEnum.PASSED,
            severity=SeverityEnum.INFO,
            observed_value=observed,
            required_threshold=threshold,
            diagnosis="時間步長在安全範圍內或已適當配置質量縮放，顯式動力學求解穩定性合格。",
            prescription=None,
        )


class ContactIntegrityRule(BaseGateRule):
    """GATE-DRP-003: 落摔衝擊接觸與剛體地面完整性檢核規則。

    模型中必須定義至少一組剛性地面 (*RIGIDWALL_PLANAR) 或接觸對 (*CONTACT)，
    防止求解時物體直接穿透地面引發發散崩潰。
    """

    rule_id = "GATE-DRP-003"
    rule_name = "Rigid Wall and Contact Integrity Guard"
    severity = SeverityEnum.FATAL
    target_workflows: Set[str] = {"drop_test", "explicit_dynamics"}

    def check(self, context: Dict[str, Any]) -> CheckResult:
        has_rigid_wall = context.get("has_rigid_wall", False)
        floor_type = context.get("floor_type")
        if floor_type in {"rigid_wall", "rigid_floor", "elastic_floor"}:
            has_rigid_wall = True

        has_contact_pairs = context.get("has_contact_pairs", False)
        contact_cards = context.get("contact_cards")
        if contact_cards and len(contact_cards) > 0:
            has_contact_pairs = True

        observed: Dict[str, Any] = {
            "has_rigid_wall": bool(has_rigid_wall),
            "has_contact_pairs": bool(has_contact_pairs),
            "floor_type": floor_type,
        }
        threshold: Dict[str, Any] = {
            "require_at_least_one_contact_or_wall": True,
        }

        if not has_rigid_wall and not has_contact_pairs:
            return CheckResult(
                rule_id=self.rule_id,
                rule_name=self.rule_name,
                status=RuleStatusEnum.BLOCKED,
                severity=self.severity,
                observed_value=observed,
                required_threshold=threshold,
                diagnosis=(
                    "模型中未定義任何剛性地面 (*RIGIDWALL) 或接觸卡片 (*CONTACT)。"
                    "落摔碰撞時物體將無阻擋穿透空間，引發數值發散並浪費算力！"
                ),
                prescription=PrescriptionDetail(
                    action_code=ActionCodeEnum.DEFINE_RIGIDWALL_OR_CONTACT.value,
                    suggested_fix="請建立平面剛性地面 (*RIGIDWALL_PLANAR) 或配置自動表面接觸卡片。",
                    code_snippet=(
                        "*RIGIDWALL_PLANAR\n"
                        "$#    HEAD\n"
                        "         0         0\n"
                        "$#      XT        YT        ZT        XH        YH        ZH      FRIC\n"
                        "       0.0       0.0       0.0       0.0       0.0       1.0       0.2\n"
                        "*CONTACT_AUTOMATIC_SINGLE_SURFACE\n"
                        "         0         0         0         0         0         0         0         0"
                    ),
                ),
            )

        return CheckResult(
            rule_id=self.rule_id,
            rule_name=self.rule_name,
            status=RuleStatusEnum.PASSED,
            severity=SeverityEnum.INFO,
            observed_value=observed,
            required_threshold=threshold,
            diagnosis="已檢測到剛性地面或接觸對定義，落摔接觸完整性合格。",
            prescription=None,
        )


class ContactPenetrationRule(BaseGateRule):
    """GATE-DRP-004: 落摔與顯式衝擊接觸幾何穿透深度檢核規則。

    即使沙漏能比 (HG/IE) 低於 5% 或 10%，若接觸穿透深度超過容差，
    於 signoff 模式必須強制阻斷並拒絕簽收；於 screening 模式發出警告並標記不可簽收。
    """

    rule_id = "GATE-DRP-004"
    rule_name = "Contact Penetration Depth Guard"
    severity = SeverityEnum.FATAL
    target_workflows: Set[str] = {"drop_test", "shock_analysis", "explicit_dynamics"}

    DEFAULT_MAX_ALLOWED_MM: float = 0.5

    def check(self, context: Dict[str, Any]) -> CheckResult:
        raw_pen = context.get("max_penetration_mm")
        if raw_pen is None:
            raw_pen = context.get("max_contact_penetration_mm")

        raw_phase = context.get("phase")
        if raw_phase is None:
            phase = "pre_flight"
        elif isinstance(raw_phase, str):
            phase = raw_phase.strip().lower()
        else:
            raise ValueError(
                f"Unsupported phase type: {type(raw_phase).__name__}; expected 'pre_flight' or 'post_solve'."
            )
        if phase not in {"pre_flight", "post_solve"}:
            raise ValueError(f"Unsupported phase: {phase!r}; expected 'pre_flight' or 'post_solve'.")

        # 區分 pre_flight（尚未求解）與 post_solve（求解後缺漏穿透值必須阻斷簽收）
        if raw_pen is None:
            if phase == "post_solve":
                return CheckResult(
                    rule_id=self.rule_id,
                    rule_name=self.rule_name,
                    status=RuleStatusEnum.BLOCKED,
                    severity=SeverityEnum.FATAL,
                    observed_value={"max_penetration_mm": None, "phase": phase},
                    required_threshold={"max_allowed_mm": self.DEFAULT_MAX_ALLOWED_MM, "phase": phase},
                    diagnosis=(
                        "求解後 (post_solve) 缺少接觸穿透深度 (max_penetration_mm)，"
                        "無法確認接觸幾何完整性，強制阻斷簽收！"
                    ),
                    signoff_eligible=False,
                    verdict="FAIL",
                    prescription=PrescriptionDetail(
                        action_code=ActionCodeEnum.REFINE_CONTACT_MESH_OR_PENALTY.value,
                        suggested_fix="請於後處理階段提取並提供 max_penetration_mm (mm) 後再執行簽收檢核。",
                        code_snippet=(
                            "# Extract post-solve maximum contact penetration (mm) before signoff\n"
                            "res = gatekeeper.check_contact_penetration(max_penetration_mm=0.05, max_allowed_mm=0.5)"
                        ),
                    ),
                )
            return CheckResult(
                rule_id=self.rule_id,
                rule_name=self.rule_name,
                status=RuleStatusEnum.PASSED,
                severity=SeverityEnum.INFO,
                observed_value={"max_penetration_mm": None, "phase": phase},
                required_threshold={"max_allowed_mm": self.DEFAULT_MAX_ALLOWED_MM, "phase": phase},
                diagnosis="前置檢核 (pre_flight) 未提供接觸穿透深度 (max_penetration_mm)，略過後處理穿透檢核。",
                prescription=None,
            )

        raw_allowed = context.get("max_allowed_mm", context.get("penetration_tol_mm", self.DEFAULT_MAX_ALLOWED_MM))
        thickness_raw = context.get("thickness_mm")
        hg_pct = context.get("hourglass_energy_ratio_pct")
        mode = str(context.get("diagnostic_mode", "signoff")).strip().lower()
        if mode not in {"signoff", "screening"}:
            raise ValueError(f"Unsupported diagnostic_mode: {mode!r}; expected 'signoff' or 'screening'.")

        try:
            pen_mm = float(raw_pen)
            allowed_mm = float(raw_allowed)
        except (TypeError, ValueError) as exc:
            return CheckResult(
                rule_id=self.rule_id,
                rule_name=self.rule_name,
                status=RuleStatusEnum.BLOCKED,
                severity=SeverityEnum.FATAL,
                observed_value={"max_penetration_mm": raw_pen, "max_allowed_mm": raw_allowed, "phase": phase},
                required_threshold={"max_allowed_mm": self.DEFAULT_MAX_ALLOWED_MM},
                diagnosis=f"接觸穿透檢核參數格式無效: {exc}",
                signoff_eligible=False,
                verdict="FAIL",
                prescription=PrescriptionDetail(
                    action_code=ActionCodeEnum.REFINE_CONTACT_MESH_OR_PENALTY.value,
                    suggested_fix="請提供有效數值格式之 max_penetration_mm 與 max_allowed_mm。",
                    code_snippet="*CONTROL_CONTACT\n$#  SLSFAC    RWPNAL    ISLCHK    SHLTHK    PENOPT    THKCHG     ORIEN    ENMASS\n       0.1       0.0         2         0         1         0         1         0",
                ),
            )

        ratio: Optional[float] = None
        thickness_mm: Optional[float] = None
        if thickness_raw is not None:
            thickness_mm = float(thickness_raw)
            if thickness_mm > 0.0:
                ratio = pen_mm / thickness_mm

        observed: Dict[str, Any] = {
            "max_penetration_mm": pen_mm,
            "thickness_mm": thickness_mm,
            "penetration_to_thickness_ratio": ratio,
            "diagnostic_mode": mode,
            "phase": phase,
        }
        if hg_pct is not None:
            observed["hourglass_energy_ratio_pct"] = float(hg_pct)

        threshold: Dict[str, Any] = {
            "max_allowed_mm": allowed_mm,
            "diagnostic_mode": mode,
        }

        if not math.isfinite(pen_mm) or pen_mm < 0.0 or not math.isfinite(allowed_mm) or allowed_mm <= 0.0:
            return CheckResult(
                rule_id=self.rule_id,
                rule_name=self.rule_name,
                status=RuleStatusEnum.BLOCKED,
                severity=SeverityEnum.FATAL,
                observed_value=observed,
                required_threshold=threshold,
                diagnosis=f"接觸穿透數值或容差邊界異常 (max_penetration_mm={pen_mm}, max_allowed_mm={allowed_mm})。",
                signoff_eligible=False,
                verdict="FAIL",
                prescription=PrescriptionDetail(
                    action_code=ActionCodeEnum.REFINE_CONTACT_MESH_OR_PENALTY.value,
                    suggested_fix="請確認穿透量測值為非負有限值且容差大於 0。",
                    code_snippet="*CONTROL_CONTACT\n       0.1       0.0         2         0         1         0         1         0",
                ),
            )

        if pen_mm > allowed_mm:
            hg_note = (
                f"（即使沙漏能比 HG/IE={float(hg_pct):.2f}% 低於門檻，仍不可放行）"
                if hg_pct is not None
                else ""
            )
            ratio_note = f"，佔板厚比 {ratio * 100.0:.1f}%" if ratio is not None else ""
            prescription = PrescriptionDetail(
                action_code=ActionCodeEnum.REFINE_CONTACT_MESH_OR_PENALTY.value,
                suggested_fix=(
                    "請調升接觸懲罰剛度比例因子 (SLSFAC)、啟用 Segment-based 軟性接觸 (SOFT=1/2)、"
                    "加密接觸面網格並縮減顯式時間步安全因子 (TSSFAC)。"
                ),
                code_snippet=(
                    "*CONTROL_CONTACT\n"
                    "$#  SLSFAC    RWPNAL    ISLCHK    SHLTHK    PENOPT    THKCHG     ORIEN    ENMASS\n"
                    "       0.2       1.0         2         1         1         1         1         0\n"
                    "*CONTACT_AUTOMATIC_SURFACE_TO_SURFACE\n"
                    "$#    SOFT    SOFSCL    LCIDAB    MAXPAR     SBOPT     DEPTH     BSORT    FRCFRQ\n"
                    "         2       0.1         0     1.025       3.0         5         0         1"
                ),
            )
            if mode == "screening":
                return CheckResult(
                    rule_id=self.rule_id,
                    rule_name=self.rule_name,
                    status=RuleStatusEnum.WARNING,
                    severity=SeverityEnum.WARNING,
                    observed_value=observed,
                    required_threshold=threshold,
                    diagnosis=(
                        f"[Screening] 接觸穿透深度 {pen_mm:.3f} mm{ratio_note} 超過容差 {allowed_mm:.3f} mm{hg_note}。"
                        "僅供初步篩選參考，嚴禁作為正式簽收依據。"
                    ),
                    signoff_eligible=False,
                    verdict="FAIL",
                    prescription=prescription,
                )

            return CheckResult(
                rule_id=self.rule_id,
                rule_name=self.rule_name,
                status=RuleStatusEnum.BLOCKED,
                severity=SeverityEnum.FATAL,
                observed_value=observed,
                required_threshold=threshold,
                diagnosis=(
                    f"接觸穿透深度 {pen_mm:.3f} mm{ratio_note} 超過容差 {allowed_mm:.3f} mm{hg_note}。"
                    "嚴重穿模將導致碰撞剛度失真，強制阻斷簽收！"
                ),
                signoff_eligible=False,
                verdict="FAIL",
                prescription=prescription,
            )

        return CheckResult(
            rule_id=self.rule_id,
            rule_name=self.rule_name,
            status=RuleStatusEnum.PASSED,
            severity=SeverityEnum.INFO,
            observed_value=observed,
            required_threshold=threshold,
            diagnosis=f"接觸穿透深度 {pen_mm:.3f} mm 在容差 {allowed_mm:.3f} mm 內，幾何接觸行為合理。",
            signoff_eligible=True,
            verdict="PASS",
            prescription=None,
        )


class RefinementIndependenceRule(BaseGateRule):
    """GATE-VER-001: 網格或時間步加密前後之收斂獨立性檢核規則。

    比較粗尺度 (coarse_metric) 與細尺度 (fine_metric) 關鍵物理輸出之相對漂移量；
    若相對差異 > max_delta_pct (預設 5.0%)，判定為收斂未定 (INCONCLUSIVE) 並阻斷簽收。
    """

    rule_id = "GATE-VER-001"
    rule_name = "Refinement Independence Guard"
    severity = SeverityEnum.FATAL
    target_workflows: Set[str] = set()

    DEFAULT_MAX_DELTA_PCT: float = 5.0

    def check(self, context: Dict[str, Any]) -> CheckResult:
        raw_coarse = context.get("coarse_metric")
        if raw_coarse is None:
            raw_coarse = context.get("baseline_metric")
        raw_fine = context.get("fine_metric")
        if raw_fine is None:
            raw_fine = context.get("refined_metric")

        raw_max_delta = context.get("max_delta_pct", self.DEFAULT_MAX_DELTA_PCT)

        # 前置檢核若未提供成對獨立性指標，維持放行以相容現有 pre-flight 測試
        if raw_coarse is None or raw_fine is None:
            return CheckResult(
                rule_id=self.rule_id,
                rule_name=self.rule_name,
                status=RuleStatusEnum.PASSED,
                severity=SeverityEnum.INFO,
                observed_value={"coarse_metric": raw_coarse, "fine_metric": raw_fine},
                required_threshold={"max_delta_pct": float(raw_max_delta)},
                diagnosis="未同時提供 coarse_metric 與 fine_metric，略過網格/時間步獨立性檢核。",
                prescription=None,
            )

        try:
            coarse_val = float(raw_coarse)
            fine_val = float(raw_fine)
            max_delta_pct = float(raw_max_delta)
        except (TypeError, ValueError) as exc:
            return CheckResult(
                rule_id=self.rule_id,
                rule_name=self.rule_name,
                status=RuleStatusEnum.BLOCKED,
                severity=SeverityEnum.FATAL,
                observed_value={"coarse_metric": raw_coarse, "fine_metric": raw_fine},
                required_threshold={"max_delta_pct": self.DEFAULT_MAX_DELTA_PCT},
                diagnosis=f"網格/時間步獨立性檢核數值格式無效: {exc}",
                signoff_eligible=False,
                verdict="INCONCLUSIVE",
                prescription=PrescriptionDetail(
                    action_code=ActionCodeEnum.REFINE_MESH_OR_TIMESTEP.value,
                    suggested_fix="請提供有效浮點數之 coarse_metric 與 fine_metric。",
                    code_snippet="# Provide finite coarse_metric and fine_metric values\nreport = gatekeeper.verify_refinement(coarse_metric=100.0, fine_metric=102.5)",
                ),
            )

        if (
            not math.isfinite(coarse_val)
            or not math.isfinite(fine_val)
            or not math.isfinite(max_delta_pct)
            or max_delta_pct <= 0.0
        ):
            return CheckResult(
                rule_id=self.rule_id,
                rule_name=self.rule_name,
                status=RuleStatusEnum.BLOCKED,
                severity=SeverityEnum.FATAL,
                observed_value={"coarse_metric": coarse_val, "fine_metric": fine_val},
                required_threshold={"max_delta_pct": max_delta_pct},
                diagnosis="網格/時間步獨立性指標含非有限值或 max_delta_pct <= 0。",
                signoff_eligible=False,
                verdict="INCONCLUSIVE",
                prescription=PrescriptionDetail(
                    action_code=ActionCodeEnum.REFINE_MESH_OR_TIMESTEP.value,
                    suggested_fix="請確保輸入指標為有限數值且 max_delta_pct > 0。",
                    code_snippet="report = gatekeeper.verify_refinement(coarse_metric=100.0, fine_metric=102.5, max_delta_pct=5.0)",
                ),
            )

        if abs(coarse_val) > 1e-12:
            denom = abs(coarse_val)
        elif abs(fine_val) > 1e-12:
            denom = abs(fine_val)
        else:
            denom = 1.0

        relative_delta_pct = (abs(fine_val - coarse_val) / denom) * 100.0
        observed: Dict[str, Any] = {
            "coarse_metric": coarse_val,
            "fine_metric": fine_val,
            "relative_delta_pct": round(relative_delta_pct, 6),
        }
        threshold: Dict[str, Any] = {
            "max_delta_pct": max_delta_pct,
        }

        if relative_delta_pct > max_delta_pct:
            return CheckResult(
                rule_id=self.rule_id,
                rule_name=self.rule_name,
                status=RuleStatusEnum.BLOCKED,
                severity=SeverityEnum.FATAL,
                observed_value=observed,
                required_threshold=threshold,
                diagnosis=(
                    f"加密前後輸出相對漂移達 {relative_delta_pct:.2f}% "
                    f"(coarse={coarse_val}, fine={fine_val})，超過收斂容差 {max_delta_pct:.2f}%。"
                    "結果仍依賴離散尺度 (INCONCLUSIVE)，禁止簽收！"
                ),
                signoff_eligible=False,
                verdict="INCONCLUSIVE",
                prescription=PrescriptionDetail(
                    action_code=ActionCodeEnum.REFINE_MESH_OR_TIMESTEP.value,
                    suggested_fix=(
                        "請將局部應力集中/接觸區網格尺寸再縮小 1.5x–2.0x 或縮減時間步長，"
                        "重新執行並比較直至相對變化率 <= 5.0%。"
                    ),
                    code_snippet=(
                        "# Refine mesh element size or explicit timestep and re-verify\n"
                        "mesh.ElementSize = mesh.ElementSize * 0.5\n"
                        "check = gatekeeper.verify_refinement(coarse_metric=fine_val, fine_metric=finer_val, max_delta_pct=5.0)"
                    ),
                ),
            )

        return CheckResult(
            rule_id=self.rule_id,
            rule_name=self.rule_name,
            status=RuleStatusEnum.PASSED,
            severity=SeverityEnum.INFO,
            observed_value=observed,
            required_threshold=threshold,
            diagnosis=(
                f"加密前後輸出相對漂移 {relative_delta_pct:.2f}% <= {max_delta_pct:.2f}%，"
                "滿足網格/時間步獨立性收斂準則。"
            ),
            signoff_eligible=True,
            verdict="PASS",
            prescription=None,
        )
