---
name: ansys-icepak
description: Run Ansys Icepak electronics cooling and CFD airflow workflows. Use for thermal resistance and PCB checks. Requires AEDT Icepak or offline Python.
---

# Ansys Icepak 電子散熱與熱流模擬

指導工程師與 Agent 執行 AEDT Icepak 電子散熱、風道流場與一維熱阻網路快速檢核。採雙軌架構，結合 MCP 求解器與離線結溫基準驗證。

## 真實 MCP 工具對應表

| 任務類別 | 真實 `ansys-unified-mcp` 工具 | 說明 |
| :--- | :--- | :--- |
| 連線診斷 | `icepak_check_connection` | 檢查 AEDT Icepak / PyAEDT 連線狀態 |
| 求解執行 | `icepak_solve` | 執行 Icepak 熱流分析求解 |
| 散熱片幾何簡化 | `geometry_simplify_heatsink` | 前處理簡化散熱鰭片特徵 |
| 幾何匯入 | `geometry_import_file` | 匯入 CAD/EDA 封裝與機箱模型 |
| 通用 CFD 替代 | `fluent_launch`, `fluent_set_solver`, `fluent_iterate` | 需進階流場邊界控制時改走 Fluent MCP |

進階 PCB 各向異性導熱、風扇 P-Q 曲線、Mesh Region 與輻射模型設定，請改走 PyAEDT `ansys.aedt.core.Icepak`。

## 核心工作流

1. **環境與連線確認**：呼叫 `icepak_check_connection` 或執行 `scripts/verify_icepak_baseline.py --dry-run`。
2. **設計類型分流**：明確區分 `Icepak`（CFD/CHT）、`IcepakFEA - Thermal`（純固體導熱）與 `IcepakFEA - Structural`（熱應力）。
3. **材料與邊界指派**：設定 PCB 各向異性導熱率、熱源功耗、開口（Opening）、格柵（Grille）與風扇 P-Q 曲線。
4. **求解與監視器確認**：追蹤最高結溫（Tj）監視點與能量平衡，確認殘差收斂。
5. **1D 熱阻快篩驗收**：以 `Tj = Tamb + P * (Rjc + Rcs + Rsa)` 核對模擬結果量級是否合理。

## 參考文檔與腳本路由

| 檔案 | 用途 |
| :--- | :--- |
| [api_and_workflows.md](references/api_and_workflows.md) | AEDT Icepak v261 物件模型、手冊索引與設計類型比較 |
| [engineering_checklist.md](references/engineering_checklist.md) | 網格分區、流態/輻射設定與熱阻網路檢核清單 |
| [verify_icepak_baseline.py](scripts/verify_icepak_baseline.py) | 1D 熱阻結溫基準與環境預檢腳本 |

## 物理與工程 Don'ts

- **勿混用 Icepak 與 IcepakFEA 邊界 API**：`AssignTemperature` 僅適用 IcepakFEA-Thermal，且採 Face scoping。
- **勿將 PCB 簡化為均質 FR-4 導熱塊**：忽略銅層覆蓋率會嚴重低估面內熱擴散。
- **勿在自然對流中關閉重力或浮力項**：需啟用 Boussinesq 或理想氣體密度模型。
- **勿忽略輻射換熱**：自然對流低風速工況下，高溫表面輻射佔比可達 20% 以上。
- **勿在 AEDT IronPython 腳本使用非 ASCII 註解**：註解一律全英文 ASCII。
