---
name: ansys-workbench
description: Manage Ansys Workbench projects, design points, and journal automation. Use for schematic updates and PyWorkbench sessions. Requires Workbench or offline Python.
---

# Ansys Workbench 專案管理與日誌自動化

指導工程師與 Agent 管理 Ansys Workbench Project Schematic、設計點（Design Points）參數表與 PyWorkbench / File-IPC 橋接自動化。

## 真實 MCP 工具對應表

| 任務類別 | 真實 `ansys-unified-mcp` 工具 | 說明 |
| :--- | :--- | :--- |
| 橋接連線與狀態 | `check_workbench_connection`, `start_workbench_bridge`, `stop_workbench_bridge` | File-IPC 舊版橋接生命週期管理 |
| 專案檔案操作 | `open_project`, `save_project`, `update_project`, `get_project_info` | 讀寫 `.wbpj` 並更新 Schematic |
| 系統建立與探測 | `create_workbench_analysis_system_live`, `probe_workbench_analysis_templates_live` | 建立分析系統與查詢可用範本 |
| 腳本執行 | `execute_workbench_script`, `execute_mechanical_script_live`, `execute_spaceclaim_script_live` | 送出 Workbench/Mechanical/SpaceClaim 腳本 |
| PyWorkbench 即時連線 | `workbench_launch_server`, `workbench_connect_server`, `workbench_disconnect_server`, `workbench_server_status` | gRPC PyWorkbench 伺服器管理 |
| PyWorkbench 檔案與執行 | `workbench_run_script_live`, `workbench_start_mechanical_server`, `workbench_upload_file`, `workbench_download_archive` | 遠端腳本執行與封存下載 |

## 核心工作流

1. **連線偵測**：先呼叫 `check_workbench_connection` 或 `workbench_server_status` 確認執行模式（File-IPC 或 PyWorkbench）。
2. **專案開啟與備份**：以 `open_project` 載入 `.wbpj`，變更參數前確認目前單位制與 Base DP 狀態。
3. **系統與參數設定**：透過 `create_workbench_analysis_system_live` 建立分析系統，以 `Parameters` 命名空間讀寫 `Expression`。
4. **設計點更新與匯出**：更新後核對 `IsUpToDate`、`Retained` 與 CSV 匯出表結構。
5. **離線驗收**：執行 `scripts/verify_workbench_baseline.py --dry-run` 驗證設計點 CSV 解析邏輯與環境狀態。

## 參考文檔與腳本路由

| 檔案 | 用途 |
| :--- | :--- |
| [api_and_workflows.md](references/api_and_workflows.md) | Workbench v261 Schematic、Parameters 與 DesignPoint 指南 |
| [official_examples.md](references/official_examples.md) | 官方 Workbench 自動化範例入口 |
| [engineering_checklist.md](references/engineering_checklist.md) | 橋接模式選型、單位表達式與 Journal 限制清單 |
| [workbench_automation_guide.md](references/workbench_automation_guide.md) | Workbench 專案自動化、系統建立、參數與日誌實務指南 |
| [verify_workbench_baseline.py](scripts/verify_workbench_baseline.py) | 設計點 CSV 解析基準與環境預檢腳本 |

## 物理與工程 Don'ts

- **勿混用 File-IPC 橋接與 PyWorkbench 伺服器**：同一工作階段應選定單一控制路徑並妥善釋放。
- **勿假設省略單位一定安全**：跨專案重播時，數量字串應明確附帶單位（如 `"100 [mm]"`）。
- **勿將 `SendCommand` 語言矩陣套用至所有產品**：Icepak / Polyflow Classic 等不支援原生 `SendCommand` journaling。
- **勿寫入非 ASCII 註解於 Workbench/Mechanical 內嵌腳本**：一律使用全英文 ASCII 註解。
- **勿忽略未保留之設計點資料**：`Retained=False` 的 DP 在重算後可能失去詳細場量檔。
