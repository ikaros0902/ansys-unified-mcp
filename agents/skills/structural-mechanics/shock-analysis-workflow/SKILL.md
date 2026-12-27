---
name: shock-analysis-workflow
description: "Orchestrate an 8-step LS-DYNA 35G shock analysis pipeline in Mechanical. Use for materials, contacts, meshing, joints, sections, loads, solving, and energy checks."
---

# 衝擊分析自動化工作流編排手冊 (LS-DYNA)

本工作流將 ANSYS Mechanical（LS-DYNA 顯式動力學）35G 半正弦衝擊分析全自動化，串接 8 個模組化 Session 步驟、對應驗證腳本與失效報告範本。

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

| 步驟 | 核心任務 | 專精流程文件 | 驗證腳本 |
| :--- | :--- | :--- | :--- |
| **01** | 規則化材料映射 (`PCB` / `CHASSIS` / `SCREW`) | [`step_01_material.md`](references/workflows/step_01_material.md) | [`test_session_01.py`](scripts/test_session_01.py) |
| **02** | 自動單表面接觸與 Tied 接觸 | [`step_02_contact.md`](references/workflows/step_02_contact.md) | [`test_session_02.py`](scripts/test_session_02.py) |
| **03** | 網格尺寸控制與顯式時間步長 (`dt >= 2e-8 s`) | [`step_03_mesh.md`](references/workflows/step_03_mesh.md) | [`test_session_03.py`](scripts/test_session_03.py) |
| **04** | Remote Point 與 Remote Mass MPC 建置 | [`step_04_connection.md`](references/workflows/step_04_connection.md) | [`test_session_04.py`](scripts/test_session_04.py) |
| **05** | 薄殼厚度與實體單元公式 (`ELFORM`) 指派 | [`step_05_section.md`](references/workflows/step_05_section.md) | [`test_session_05.py`](scripts/test_session_05.py) |
| **06** | 35G / 11ms 半正弦衝擊脈衝與阻尼配置 | [`step_06_load.md`](references/workflows/step_06_load.md) | [`test_session_06.py`](scripts/test_session_06.py) |
| **07** | 求解執行與能量平衡門禁 (`0.9 ~ 1.1`) | [`step_07_solve.md`](references/workflows/step_07_solve.md) | [`test_session_07.py`](scripts/test_session_07.py) |
| **08** | 能量診斷、von-Mises 應力提取與報告產出 | [`step_08_energy.md`](references/workflows/step_08_energy.md) | [`test_session_08.py`](scripts/test_session_08.py) |

## 相關資產與收斂指引

- **失效報告範本**：[`assets/failure_report_template.md`](assets/failure_report_template.md)
- **落摔/衝擊設定腳本**：已統一收斂至 `ansys-lsdyna/scripts/`（`lsdyna_drop_test_setup.py`、`lsdyna_shock_analysis_setup.py`），本目錄不保留轉發空殼檔。
