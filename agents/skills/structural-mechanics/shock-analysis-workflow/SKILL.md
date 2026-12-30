---
name: shock-analysis-workflow
description: "Orchestrate an 8-step LS-DYNA shock analysis pipeline in Mechanical (Square-Wave 7-tier weight lookup and Half-Sine pulses). Use for G0-G7 pre-export QA, materials, contacts, meshing, joints, floating-body checks, sections, L10/L10.5 fixture switching, loads, .k static validation, solving, and energy checks."
---

# 衝擊分析自動化工作流編排手冊 (LS-DYNA)

本工作流將 ANSYS Mechanical（LS-DYNA 顯式動力學）方波（Square-Wave 7 段重量查表）與半正弦（Half-Sine，如 35G / 11ms）衝擊分析全自動化，串接 8 個模組化 Session 步驟、G0–G7 匯出前 QA 門禁、跨技能參考手冊與失效報告範本。

## 執行時序

```mermaid
flowchart LR
    S1["01 材料指派"] --> S2["02 接觸建立"]
    S2 --> S3["03 網格調優"]
    S3 --> S4["04 遠端點/質量"]
    S4 --> S5["05 截面指派"]
    S5 --> S6["06 約束與載荷"]
    S6 --> S7["07 求解監控"]
    S7 --> S8["08 能量與報告"]
```

## 模組與腳本路由表

| 步驟 | 對應門禁 | 核心任務 | 專精流程文件 | 驗證 / 稽核腳本與跨技能手冊 |
| :--- | :---: | :--- | :--- | :--- |
| **01** | **G0–G1** | 單位鎖定與規則化材料映射（v2 無 BOM 規則） | [`step_01_material.md`](references/workflows/step_01_material.md) | [`test_session_01.py`](scripts/test_session_01.py) · [`material_assignment_and_bolt_preload.md`](../ansys-mechanical/references/material_assignment_and_bolt_preload.md) |
| **02** | **G2** | 自動單表面接觸、Tied 接觸與淨重計算 | [`step_02_contact.md`](references/workflows/step_02_contact.md) | [`test_session_02.py`](scripts/test_session_02.py) |
| **03** | **G4** | 網格決策矩陣、品質與 CFL 時間步長 (`dt >= 2e-8 s`) | [`step_03_mesh.md`](references/workflows/step_03_mesh.md) | [`test_session_03.py`](scripts/test_session_03.py) · [`chassis_mesh_decision_matrix.md`](../../geometry-meshing/ansys-mesh/references/chassis_mesh_decision_matrix.md) · [`lsdyna_mesh_audit_and_cfl_report.py`](../../geometry-meshing/ansys-mesh/scripts/lsdyna_mesh_audit_and_cfl_report.py) |
| **04** | **G3** | Remote Point、Joint 與防飛件（Floating-Body）檢查 | [`step_04_connection.md`](references/workflows/step_04_connection.md) | [`test_session_04.py`](scripts/test_session_04.py) |
| **05** | **G5** | 薄殼厚度與實體單元公式 (`ELFORM` 16/13/10/-2) | [`step_05_section.md`](references/workflows/step_05_section.md) | [`test_session_05.py`](scripts/test_session_05.py) |
| **06** | **G6** | 方波 7 段查表 / 半正弦載荷、L10/L10.5 治具切換與阻尼 | [`step_06_load.md`](references/workflows/step_06_load.md) | [`test_session_06.py`](scripts/test_session_06.py) · [`model_pre_export_audit.py`](scripts/model_pre_export_audit.py) |
| **07** | **G7** | `.k` 靜態驗證、求解執行與能量平衡門禁 (`0.9 ~ 1.1`) | [`step_07_solve.md`](references/workflows/step_07_solve.md) | [`test_session_07.py`](scripts/test_session_07.py) · [`kfile_static_validator.py`](scripts/kfile_static_validator.py) |
| **08** | **Post** | 能量診斷、von-Mises 應力提取與報告產出 | [`step_08_energy.md`](references/workflows/step_08_energy.md) | [`test_session_08.py`](scripts/test_session_08.py) |

## 相關資產與收斂指引

- **失效報告範本**：[`assets/failure_report_template.md`](assets/failure_report_template.md)
- **LS-DYNA 衝擊匯出前通用檢查規則**：[`references/lsdyna_pre_export_checklist_rules.md`](references/lsdyna_pre_export_checklist_rules.md)（G0–G7 交付物與停頓互動契約、單位鎖定、換算公式、雙載荷互斥、ELFORM 預設、**G5→G6 互動確認清單與回覆範本**及 Skill 安全護欄）
- **G5 → G6 執行前互動門禁**：進入步驟 06（G6 載荷與 `.k` 匯出）前，必須依 [`lsdyna_pre_export_checklist_rules.md`](references/lsdyna_pre_export_checklist_rules.md) 向使用者確認規範（Spec）、測試層級（L10 / L10.5 / L11）、6 向軸向對應、`Endtime`、輸出路徑與覆寫防護、`Shell NIP`、運算／輸出設定及求解器物理參數（Mass Scaling、Damping、Hourglass、`*CONTROL_ENERGY`、自接觸），並提供可複製回覆範本。
- **落摔/衝擊設定腳本**：已統一收斂至 `ansys-lsdyna/scripts/`（`lsdyna_drop_test_setup.py`、`lsdyna_shock_analysis_setup.py`），本目錄不保留轉發空殼檔。
