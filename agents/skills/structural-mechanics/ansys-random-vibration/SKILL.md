---
name: ansys-random-vibration
description: Run random vibration PSD and Miles equation assessments in Mechanical. Use for modal inputs and RMS checks. Requires Mechanical or offline Python.
---

# 隨機振動 PSD 分析與 Miles 方程評估

指導工程師與 Agent 執行隨機振動（PSD）分析、模態前提核對與 Miles 方程 1-sigma Grms 快速評估。採雙軌架構，支援 Mechanical 自動化與離線解析解基準驗證。

## 真實 MCP 工具對應表

| 任務類別 | 真實 `ansys-unified-mcp` 工具 | 說明 |
| :--- | :--- | :--- |
| 建立隨機振動系統 | `create_workbench_analysis_system_live` / `execute_workbench_script` | 透過 Workbench 橋接建立 Random Vibration 系統 |
| 模態前處理與求解 | `mechanical_setup_and_solve_modal` | 執行模態求解（隨機振動的必要上游） |
| 模態頻率讀取 | `mechanical_get_modal_frequencies` | 取得自然頻率 `fn` 供 Miles 方程檢核 |
| 全模態變形檢視 | `mechanical_add_total_deformation_all_modes` | 確認主導振型與有效質量參與率 |
| 進階 PSD 腳本設定 | `mechanical_run_script` | **無獨立 PSD 專用工具**，以 Mechanical ACT 腳本施加 PSD 激勵 |
| PCB 振動壽命評估 | `sherlock_run_vibration_life` | 針對電子板卡執行振動疲勞壽命分析 |

## 核心工作流

1. **模態前提確認**：先完成 Modal 分析，確認前 N 階有效質量參與率足夠（通常 >= 80–90%）。
2. **阻尼比確認**：明確設定模態阻尼比 `zeta` 或品質因子 `Q = 1 / (2 * zeta)`，勿沿用未查證預設值。
3. **PSD 激勵設定**：透過 `mechanical_run_script` 設定基礎加速度 PSD 頻譜（單位 `g^2/Hz`）與激勵方向。
4. **Miles 方程快篩**：執行 `scripts/verify_random_vibration_baseline.py --dry-run` 驗證單自由度 `Grms` 量級。
5. **1-sigma / 3-sigma 判讀**：依 Steinberg 三帶法檢查應力與疲勞損傷累積。

## 參考文檔與腳本路由

| 檔案 | 用途 |
| :--- | :--- |
| [api_and_workflows.md](references/api_and_workflows.md) | Mechanical ACT 物件模型、接觸與邊界條件指南 |
| [engineering_checklist.md](references/engineering_checklist.md) | PSD 單位換算、Miles 方程適用界線與模態參與率檢核 |
| [verify_random_vibration_baseline.py](scripts/verify_random_vibration_baseline.py) | Miles 方程 1-sigma Grms 基準與環境預檢腳本 |

## 物理與工程 Don'ts

- **勿跳過模態有效質量檢查**：漏掉高頻主導振型會嚴重低估 Grms 與應力。
- **勿混淆 PSD 單位**：`g^2/Hz` 與 `(m/s^2)^2/Hz` 相差 `9.80665^2`（約 96.2 倍）。
- **勿將 Miles 方程直接套用多模態強耦合結構**：Miles 僅適用單自由度或振型分離良好之系統。
- **勿對 `mechanical_run_script` 寫入非 ASCII 註解**：內嵌 IronPython / ACT 註解一律全英文 ASCII。
- **勿混淆 1-sigma 與 3-sigma 應力**：疲勞評估須明確標註統計置信區間（68.3% / 95.4% / 99.7%）。
