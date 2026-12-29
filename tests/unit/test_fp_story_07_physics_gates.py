# -*- coding: utf-8 -*-
"""FP-Story-07 單元測試：接觸穿透深度門禁、網格/時間步獨立性門禁與專案快照還原 (BDD-04 / Canary-04)."""

from __future__ import annotations

from pathlib import Path
import pytest

from ansys_unified_mcp.core.gatekeeper import (
    ActionCodeEnum,
    ContactPenetrationRule,
    Gatekeeper,
    PreFlightGatekeeperError,
    RefinementIndependenceRule,
    RuleStatusEnum,
    SeverityEnum,
)
from ansys_unified_mcp.core.sessions import (
    restore_project_snapshot,
    snapshot_project_copy,
)


# ==============================================================================
# 1. GATE-DRP-004: ContactPenetrationRule & Gatekeeper.check_contact_penetration
# ==============================================================================
class TestContactPenetrationRule:
    """驗證接觸幾何穿透深度閘門 (GATE-DRP-004)。"""

    def test_preflight_omission_preserves_passed_status(self) -> None:
        """前置檢核 (預設 pre_flight) 未提供 max_penetration_mm 時，必須回傳 PASSED (INFO) 以相容 pre-flight 流程。"""
        rule = ContactPenetrationRule()
        for ctx in (
            {"velocity_vector": [0.0, 0.0, -4429.0]},
            {"velocity_vector": [0.0, 0.0, -4429.0], "phase": None},
            {"velocity_vector": [0.0, 0.0, -4429.0], "phase": "pre_flight"},
            {"velocity_vector": [0.0, 0.0, -4429.0], "phase": "Pre_Flight"},
        ):
            res = rule.check(ctx)
            assert res.rule_id == "GATE-DRP-004"
            assert res.status == RuleStatusEnum.PASSED
            assert res.severity == SeverityEnum.INFO
            assert res.observed_value["phase"] == "pre_flight"
            assert res.prescription is None

    def test_post_solve_missing_penetration_is_blocked(self) -> None:
        """求解後 (post_solve) 若仍缺少 max_penetration_mm，必須 BLOCKED 且禁止簽收，避免 silently pass。"""
        rule = ContactPenetrationRule()
        for raw_phase in ("post_solve", "  POST_SOLVE  "):
            res = rule.check({"phase": raw_phase})
            assert res.rule_id == "GATE-DRP-004"
            assert res.status == RuleStatusEnum.BLOCKED
            assert res.severity == SeverityEnum.FATAL
            assert res.signoff_eligible is False
            assert res.verdict == "FAIL"
            assert res.observed_value == {"max_penetration_mm": None, "phase": "post_solve"}
            assert res.prescription is not None
            assert res.prescription.action_code == ActionCodeEnum.REFINE_CONTACT_MESH_OR_PENALTY.value
            assert res.prescription.code_snippet.isascii()

        res_ok = rule.check({"phase": "post_solve", "max_penetration_mm": 0.05, "max_allowed_mm": 0.5})
        assert res_ok.status == RuleStatusEnum.PASSED
        assert res_ok.signoff_eligible is True
        assert res_ok.verdict == "PASS"
        assert res_ok.observed_value["phase"] == "post_solve"

        with pytest.raises(ValueError, match="phase"):
            rule.check({"phase": "unknown_phase"})

        with pytest.raises(ValueError, match="phase type"):
            rule.check({"phase": 123})

    def test_low_hourglass_but_excessive_penetration_blocked_in_signoff(self) -> None:
        """BDD-04 核心情境：即使 HG/IE=3.2% (<5%)，只要穿透 3.19 mm > 0.10 mm，signoff 模式必須 BLOCKED。"""
        rule = ContactPenetrationRule()
        res = rule.check(
            {
                "hourglass_energy_ratio_pct": 3.2,
                "max_penetration_mm": 3.19,
                "thickness_mm": 25.4,
                "max_allowed_mm": 0.10,
                "diagnostic_mode": "signoff",
            }
        )
        assert res.rule_id == "GATE-DRP-004"
        assert res.status == RuleStatusEnum.BLOCKED
        assert res.severity == SeverityEnum.FATAL
        assert res.signoff_eligible is False
        assert res.verdict == "FAIL"
        assert res.observed_value["hourglass_energy_ratio_pct"] == pytest.approx(3.2)
        assert res.observed_value["penetration_to_thickness_ratio"] == pytest.approx(3.19 / 25.4)
        assert res.prescription is not None
        assert res.prescription.action_code == ActionCodeEnum.REFINE_CONTACT_MESH_OR_PENALTY.value
        assert res.prescription.code_snippet.isascii()

    def test_excessive_penetration_in_screening_mode_warns_without_signoff(self) -> None:
        """screening 模式下超標穿透回傳 WARNING，但 signoff_eligible 仍為 False。"""
        gk = Gatekeeper()
        res = gk.check_contact_penetration(
            max_penetration_mm=3.19,
            thickness_mm=25.4,
            max_allowed_mm=0.10,
            diagnostic_mode="screening",
        )
        assert res.status == RuleStatusEnum.WARNING
        assert res.severity == SeverityEnum.WARNING
        assert res.signoff_eligible is False
        assert res.verdict == "FAIL"
        assert res.prescription is not None

        # 透過 validate 彙整時，passed 為 True (無 FATAL)，但 warnings_count >= 1 且 signoff_eligible=False
        report = gk.validate(
            workflow_type="drop_test",
            context={
                "velocity_vector": [0.0, 0.0, -4429.0],
                "floor_normal": [0.0, 0.0, 1.0],
                "has_rigid_wall": True,
                "max_penetration_mm": 3.19,
                "max_allowed_mm": 0.10,
                "diagnostic_mode": "screening",
            },
        )
        assert report.passed is True
        assert report.warnings_count >= 1
        assert report.signoff_eligible is False

    def test_penetration_within_tolerance_passes_for_signoff(self) -> None:
        """穿透深度 0.02 mm <= 0.10 mm 應放行且 signoff_eligible=True。"""
        gk = Gatekeeper()
        res = gk.check_contact_penetration(
            max_penetration_mm=0.02,
            thickness_mm=25.4,
            max_allowed_mm=0.10,
            diagnostic_mode="signoff",
        )
        assert res.status == RuleStatusEnum.PASSED
        assert res.severity == SeverityEnum.INFO
        assert res.signoff_eligible is True
        assert res.verdict == "PASS"
        assert res.prescription is None

    def test_gatekeeper_validate_raises_on_signoff_penetration_block(self) -> None:
        """Gatekeeper.validate(raise_on_blocked=True) 在穿透超標時拋出 PreFlightGatekeeperError。"""
        gk = Gatekeeper()
        with pytest.raises(PreFlightGatekeeperError) as exc_info:
            gk.validate(
                workflow_type="drop_test",
                context={
                    "velocity_vector": [0.0, 0.0, -4429.0],
                    "floor_normal": [0.0, 0.0, 1.0],
                    "has_rigid_wall": True,
                    "hourglass_energy_ratio_pct": 3.2,
                    "max_penetration_mm": 3.19,
                    "max_allowed_mm": 0.5,
                    "diagnostic_mode": "signoff",
                },
                raise_on_blocked=True,
            )
        report = exc_info.value.report
        assert report.passed is False
        assert report.signoff_eligible is False
        blocked_ids = {c.rule_id for c in report.checks if c.status == RuleStatusEnum.BLOCKED}
        assert "GATE-DRP-004" in blocked_ids

    def test_invalid_diagnostic_mode_or_negative_penetration(self) -> None:
        """無效 diagnostic_mode 應快速失敗；負值穿透應被阻斷。"""
        gk = Gatekeeper()
        with pytest.raises(ValueError, match="diagnostic_mode"):
            gk.check_contact_penetration(
                max_penetration_mm=1.0,
                thickness_mm=10.0,
                diagnostic_mode="invalid_mode",
            )

        res_neg = gk.check_contact_penetration(
            max_penetration_mm=-0.25,
            thickness_mm=10.0,
        )
        assert res_neg.status == RuleStatusEnum.BLOCKED
        assert res_neg.signoff_eligible is False


# ==============================================================================
# 2. GATE-VER-001: RefinementIndependenceRule & Gatekeeper.verify_refinement
# ==============================================================================
class TestRefinementIndependenceRule:
    """驗證網格/時間步加密獨立性閘門 (GATE-VER-001)。"""

    def test_preflight_omission_preserves_passed_status(self) -> None:
        """前置檢核未提供 coarse_metric / fine_metric 時，回傳 PASSED (INFO)。"""
        rule = RefinementIndependenceRule()
        res = rule.check({})
        assert res.rule_id == "GATE-VER-001"
        assert res.status == RuleStatusEnum.PASSED
        assert res.severity == SeverityEnum.INFO
        assert res.prescription is None

    def test_refinement_drift_12_4_pct_blocked_as_inconclusive(self) -> None:
        """BDD-04 情境：100.0 vs 112.4 (漂移 12.4% > 5.0%) 必須 BLOCKED / INCONCLUSIVE。"""
        gk = Gatekeeper()
        res = gk.verify_refinement(
            coarse_metric=100.0,
            fine_metric=112.4,
            max_delta_pct=5.0,
        )
        assert res.rule_id == "GATE-VER-001"
        assert res.status == RuleStatusEnum.BLOCKED
        assert res.severity == SeverityEnum.FATAL
        assert res.signoff_eligible is False
        assert res.verdict == "INCONCLUSIVE"
        assert res.observed_value["relative_delta_pct"] == pytest.approx(12.4)
        assert res.prescription is not None
        assert res.prescription.action_code == ActionCodeEnum.REFINE_MESH_OR_TIMESTEP.value
        assert res.prescription.code_snippet.isascii()

    def test_refinement_drift_2_5_pct_passes(self) -> None:
        """BDD-04 情境：100.0 vs 102.5 (漂移 2.5% <= 5.0%) 應通過獨立性檢核。"""
        gk = Gatekeeper()
        res = gk.verify_refinement(
            coarse_metric=100.0,
            fine_metric=102.5,
            max_delta_pct=5.0,
        )
        assert res.status == RuleStatusEnum.PASSED
        assert res.severity == SeverityEnum.INFO
        assert res.signoff_eligible is True
        assert res.verdict == "PASS"
        assert res.observed_value["relative_delta_pct"] == pytest.approx(2.5)
        assert res.prescription is None

    def test_refinement_zero_baseline_handling(self) -> None:
        """處理零基準邊界：0 vs 0 通過，0 vs 1.0 阻斷。"""
        gk = Gatekeeper()
        res_zero = gk.verify_refinement(coarse_metric=0.0, fine_metric=0.0)
        assert res_zero.status == RuleStatusEnum.PASSED
        assert res_zero.signoff_eligible is True

        res_div = gk.verify_refinement(coarse_metric=0.0, fine_metric=1.0)
        assert res_div.status == RuleStatusEnum.BLOCKED
        assert res_div.signoff_eligible is False
        assert res_div.verdict == "INCONCLUSIVE"


# ==============================================================================
# 3. Copy-on-Write Snapshot & Restore (core/sessions.py)
# ==============================================================================
class TestProjectSnapshotRestore:
    """驗證 snapshot_project_copy 與 restore_project_snapshot 之 CoW 安全性。"""

    def test_snapshot_and_restore_preserves_cow_backup(self, tmp_path: Path) -> None:
        """還原前若目標已存在，必須在快照目錄保留 pre_restore 備份複本，絕不直接覆寫。"""
        project_file = tmp_path / "work" / "drop_model.k"
        project_file.parent.mkdir(parents=True, exist_ok=True)
        project_file.write_text("*KEYWORD\n$ ORIGINAL_V1\n*END\n", encoding="utf-8")

        snap_dir = tmp_path / "snapshots"
        snap1 = snapshot_project_copy(project_file, snap_dir)
        snap2 = snapshot_project_copy(project_file, snap_dir)

        assert snap1.exists() and snap2.exists()
        assert snap1 != snap2
        assert snap1.read_text(encoding="utf-8") == "*KEYWORD\n$ ORIGINAL_V1\n*END\n"

        # 模擬目標檔案遭到修改
        project_file.write_text("*KEYWORD\n$ CORRUPTED_V2\n*END\n", encoding="utf-8")

        restored = restore_project_snapshot(snap1, project_file)
        assert restored == project_file.resolve()
        assert project_file.read_text(encoding="utf-8") == "*KEYWORD\n$ ORIGINAL_V1\n*END\n"

        # 驗證快照目錄內已自動產生被覆寫前之寫時備份複本
        backups = [p for p in snap_dir.iterdir() if ".pre_restore_" in p.name]
        assert len(backups) == 1
        assert backups[0].read_text(encoding="utf-8") == "*KEYWORD\n$ CORRUPTED_V2\n*END\n"

    def test_restore_to_new_target_path(self, tmp_path: Path) -> None:
        """還原至不存在的新目標路徑時，應自動建立目錄並寫入完整快照內容。"""
        src = tmp_path / "model.wbpj"
        src.write_text("wbpj-binary-stub", encoding="utf-8")
        snap = snapshot_project_copy(src, tmp_path / "snaps")

        new_target = tmp_path / "restored" / "nested" / "model_copy.wbpj"
        out = restore_project_snapshot(snap, new_target)
        assert out == new_target.resolve()
        assert new_target.read_text(encoding="utf-8") == "wbpj-binary-stub"

    def test_snapshot_and_restore_explicit_errors(self, tmp_path: Path) -> None:
        """缺少來源檔、缺少快照、目錄誤傳或同檔覆寫皆必須顯式拋出例外。"""
        snap_dir = tmp_path / "snaps"
        missing_src = tmp_path / "does_not_exist.k"
        with pytest.raises(FileNotFoundError):
            snapshot_project_copy(missing_src, snap_dir)

        dir_as_file = tmp_path / "a_dir"
        dir_as_file.mkdir()
        with pytest.raises(ValueError):
            snapshot_project_copy(dir_as_file, snap_dir)

        with pytest.raises(FileNotFoundError):
            restore_project_snapshot(tmp_path / "missing.snap", tmp_path / "target.k")

        valid_file = tmp_path / "valid.k"
        valid_file.write_text("ok", encoding="utf-8")
        snap = snapshot_project_copy(valid_file, snap_dir)
        with pytest.raises(ValueError, match="same file"):
            restore_project_snapshot(snap, snap)

        with pytest.raises(IsADirectoryError):
            restore_project_snapshot(snap, dir_as_file)


# ==============================================================================
# 4. Canary-04 破壞性防線
# ==============================================================================
class TestCanary04PhysicsGates:
    """Canary-04：確認物理穿透與收斂失敗情境絕不可出現假陽性放行。"""

    def test_canary04_low_hourglass_with_penetration_cannot_pass(self) -> None:
        """Canary-04: HG/IE=2.0% 但穿透 3.19 mm，斷言 PASSED 或 signoff_eligible=True 必失敗。"""
        rule = ContactPenetrationRule()
        res = rule.check(
            {
                "hourglass_energy_ratio_pct": 2.0,
                "max_penetration_mm": 3.19,
                "max_allowed_mm": 0.10,
                "diagnostic_mode": "signoff",
            }
        )
        with pytest.raises(AssertionError):
            assert res.status == RuleStatusEnum.PASSED
        with pytest.raises(AssertionError):
            assert res.signoff_eligible is True

    def test_canary04_unconverged_refinement_cannot_pass(self) -> None:
        """Canary-04: 112.4 vs 100.0 (>5%)，斷言 PASSED 或 signoff_eligible=True 必失敗。"""
        gk = Gatekeeper()
        res = gk.verify_refinement(coarse_metric=100.0, fine_metric=112.4, max_delta_pct=5.0)
        with pytest.raises(AssertionError):
            assert res.status == RuleStatusEnum.PASSED
        with pytest.raises(AssertionError):
            assert res.signoff_eligible is True
