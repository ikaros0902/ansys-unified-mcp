---
name: ansys-chemkin
description: Simulate Ansys Chemkin-Pro 0D and 1D reactor kinetics and combustion workflows. Use for Arrhenius rates, ignition delay, and mechanism reduction checks. Requires Python 3 and optional Chemkin-Pro 2025 R2.
---

# Ansys Chemkin-Pro 化學反應動力學與燃燒分析

本技能規範 Ansys Chemkin-Pro 零維／一維反應器、化學機制前處理與縮減的雙軌工作流。支援透過 `ansys-unified-mcp` 的 `chemkin_*` 工具進行離線基準與等溫批次反應槽求解，並提供環境預檢腳本。

## 核心工作流

1. **環境連線檢查**：呼叫 `chemkin_check_connection` 確認本機 Chemkin-Pro 求解器可用狀態。
2. **查詢 API 與字典**：呼叫 `api_search(product='reaction_chemkin')`、`ans_get_knowledge_dictionary(product='reaction_chemkin')` 與 `ans_search_official_examples(product='reaction_chemkin')`。
3. **執行 0D 反應器求解**：使用 `chemkin_solve_0d_reactor` 進行 Arrhenius 速率常數、半衰期與等溫反應槽計算（可先設 `dry_run=True` 預檢輸入）。
4. **機制檢查與基準驗收**：完成 `.cks` / `.ckprj` 前處理與 Mechanism Inspector 檢查後，執行 `scripts/verify_chemkin_baseline.py --dry-run` 驗證解析基準（Exit Code 0）。

## 真實 MCP 工具與介面路由

| 需求類型 | MCP 工具 / API | 說明 |
| :--- | :--- | :--- |
| 求解器連線檢查 | `chemkin_check_connection` | 檢查本機 Chemkin-Pro 執行檔與先決條件 |
| 0D 等溫反應槽求解 | `chemkin_solve_0d_reactor` | 計算 Arrhenius 速率常數、半衰期與濃度衰減（支援 `dry_run`） |
| API 與知識檢索 | `api_search`, `ans_get_knowledge_dictionary` | 檢索 `reaction_chemkin` 知識字典與輸入手冊摘要 |
| 官方範例與腳本檢查 | `ans_search_official_examples`, `api_validate_script` | 取得官方範例索引並靜態檢查自動化腳本 |

## 參考文件與腳本路由

| 檔案 | 用途 |
| :--- | :--- |
| [api_and_workflows.md](references/api_and_workflows.md) | 知識字典摘錄：Chemistry Set、副檔名、Merge/Compare 與 DRG 縮減 |
| [official_examples.md](references/official_examples.md) | 官方範例索引與來源追蹤 |
| [engineering_checklist.md](references/engineering_checklist.md) | 單位制一致性、第三體反應語法、PSR/Premixed 必要資料與縮減誤差檢核 |
| [verify_chemkin_baseline.py](scripts/verify_chemkin_baseline.py) | 環境預檢與 Arrhenius 反應速率常數 JSON 基準腳本（支援 `--help` / `--dry-run`） |

## 工程 Don'ts

- **勿混用 cgs/cal 與 SI 單位制**：Chemkin 氣相反應檔預設活化能 `Ea` 為 `cal/mol`、`R = 1.9872 cal/(mol·K)`。MCP 工具 `chemkin_solve_0d_reactor` 則接收 `J/mol`（`R = 8.314 J/(mol·K)`），換算係數為 `1 cal = 4.184 J`。
- **勿替換 `+M` 與 `(+M)` 第三體符號**：兩者對應不同壓力相依（Lindemann/Troe fall-off）表示法，必須同步補齊輔助係數。
- **勿以「讀完整個檔案」判定前處理通過**：Pre-processor 遇錯會寫入 linking file error flag，須檢查診斷輸出並確認 `CKINIT` 成功。
- **勿忽略缺少 canonical SMILES 的物種配對問題**：合併機制時只要任一物種缺 SMILES，將改用字面名稱配對，`OH` 與 `HO` 會被視為不同物種。
- **勿將 DRG 縮減誤差等同實驗驗證誤差**：縮減 normalized max error `< 1` 僅代表相對完整機制符合容差，不保證覆蓋超出目標條件的工況。
