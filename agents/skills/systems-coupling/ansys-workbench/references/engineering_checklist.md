# Ansys Workbench 專案自動化與設計點檢核清單

## 1. 兩種控制模式選型

| 模式 | MCP 工具前綴 / 代表工具 | 適用場景 |
| :--- | :--- | :--- |
| PyWorkbench（gRPC） | `workbench_launch_server`, `workbench_connect_server`, `workbench_run_script_live` | 現代跨機/容器自動化、檔案上傳與封存下載 |
| File-IPC 橋接（舊版） | `check_workbench_connection`, `start_workbench_bridge`, `execute_workbench_script` | 本機 GUI 協作與既有 `.wbpj` 腳本重播 |

同一自動化工作階段應選定單一模式，結束時呼叫 `workbench_disconnect_server` 或 `stop_workbench_bridge` 釋放資源。

## 2. Design Points 與參數安全規則

- **明確單位表達式**：呼叫 `SetParameterExpression` 時優先帶單位字串（例如 `"100 [mm]"`、`"500 [N]"`），避免跨專案單位制切換導致數值偏移。
- **唯讀屬性**：Parameter 的 `Value` 為唯讀求值結果；修改參數一律寫入 `Expression`。
- **狀態欄位核對**：
  - `IsUpToDate`：確認整個設計點結果是否已更新。
  - `Retained` 與 `HasValidRetainedData`：確認是否保留完整場量檔案供後續比對（Base DP 預設保留）。
- **CSV 解析健壯性**：匯出表格前確認欄位名稱與數值欄無空白／缺失值，可使用 `scripts/verify_workbench_baseline.py --dry-run` 進行基準驗證。

## 3. Journal 與 `SendCommand` 限制

- 原生工作區（Project Schematic、Engineering Data、Design Exploration）操作會記錄於 Workbench Journal。
- 資料整合應用（Data-integrated apps）僅保證由 Schematic 發起的操作會進入 Journal，應用內部操作需改用專屬 API（如 `execute_mechanical_script_live`）。
- 內嵌於 Workbench / Mechanical / SpaceClaim 的 Python 腳本註解一律使用全英文 ASCII。
