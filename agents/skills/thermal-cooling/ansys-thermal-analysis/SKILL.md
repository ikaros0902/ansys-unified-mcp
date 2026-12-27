---
name: ansys-thermal-analysis
description: Run steady-state and transient thermal conduction, convection, and radiation workflows. Use for thermal stress mapping and CHT. Requires Mechanical or offline Python.
---

# Ansys 穩態與暫態熱分析工程指南

指導工程師與 Agent 執行穩態／暫態固體熱傳導、對流、輻射、熱應力溫度場映射與跨產品共軛熱傳（CHT）路由。

## 真實 MCP 工具對應表

本倉庫目前**無獨立 `thermal_*` 專用 MCP 工具**，依分析宿主路由至下列真實工具：

| 任務類別 | 真實 `ansys-unified-mcp` 工具 | 說明 |
| :--- | :--- | :--- |
| 穩態/暫態固體熱分析 | `mechanical_run_script`, `execute_workbench_script` | 透過 Mechanical 或 Workbench 建立熱系統與求解 |
| 共軛熱傳（CHT）耦合 | `systems_solve_coupling_cht` | System Coupling 流固熱交換求解 |
| 流體側熱傳求解 | `fluent_set_solver`, `fluent_set_boundary`, `fluent_iterate` | Fluent 啟用能量方程與熱邊界 |
| 電子封裝熱流 | `icepak_check_connection`, `icepak_solve` | 機箱風冷與晶片結溫分析 |
| 熱疲勞壽命評估 | `sherlock_run_thermal_fatigue_life` | PCB 溫度循環疲勞壽命分析 |
| 離線熱傳導驗證 | `scripts/verify_thermal_baseline.py` | 1D 傅立葉導熱公式基準檢核 |

## 核心工作流

1. **宿主與分析類型判定**：區分穩態（只需 `k`）與暫態（需 `k`、`rho`、`cp` 與初始溫度場）。
2. **邊界條件設定**：指派溫度、熱通量、對流係數（`h` 與 `T_inf`）或輻射發射率（`emissivity`）。
3. **熱應力映射檢查**：確認 `Thermal Strain Effects = Yes`、Secant CTE 與 stress-free 參考溫度來源。
4. **CHT 介面確認**：選定 `q-T` 或 `T-hTref` 方法，檢查 wall region 變數方向（`HFLW`/`TEMP`/`HCOE`/`TBULK`）。
5. **能量守恆與基準驗收**：核對總輸入與輸出熱量，並執行 `scripts/verify_thermal_baseline.py --dry-run`。

## 參考文檔與腳本路由

| 檔案 | 用途 |
| :--- | :--- |
| [api_and_workflows.md](references/api_and_workflows.md) | 跨產品熱分析路由、映射規則與 System Coupling CHT 定義 |
| [engineering_checklist.md](references/engineering_checklist.md) | 傅立葉/對流/輻射邊界檢核、暫態時間步與熱應力映射注意事項 |
| [verify_thermal_baseline.py](scripts/verify_thermal_baseline.py) | 1D 傅立葉熱通量基準與環境預檢腳本 |

## 物理與工程 Don'ts

- **勿在暫態分析省略密度與比熱**：缺 `rho` 或 `cp` 無法正確建立熱容矩陣。
- **勿混淆 `T_ref` 意義**：CHT 對流參考溫度與材料 stress-free 參考溫度是不同物理量。
- **勿將 `Conservative` 映射套用至溫度**：溫度屬場分佈量，應採用 `Profile Preserving`。
- **勿混淆 Heat Flow（W）與 Heat Flux（W/m^2）**：`HFLW` 代表總熱率，非面積熱通量。
- **勿對 `To Binary File` 同一物件重複 `Source Time`**：需拆分為不同 imported load 物件。
