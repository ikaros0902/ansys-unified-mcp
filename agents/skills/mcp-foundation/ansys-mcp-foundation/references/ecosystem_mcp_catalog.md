# ANSYS 生態系 MCP 與外部 AI 技能參考索引

本文件彙整跨領域外部／社群 MCP 伺服器、AI 技能參考與協作工作流要點。下列外部專案屬**社群或第三方參考**，不代表已整合進本儲存庫之官方內建工具。

---

## 一、生態系 MCP / AI 技能對照表

| 名稱 | 類型 | 核心技術 | 對應領域 / 本庫現況 | 關鍵應用場景 |
| :--- | :--- | :--- | :--- | :--- |
| `ansys-mcp-server` | MCP 伺服器（社群／前身參考） | Python、MCP、`PyFluent`、`PyMechanical`、`PyGeometry`、gRPC | 涵蓋 Fluent / Mechanical / Geometry（已整合為本專案 `ansys-unified-mcp`） | 無頭背景仿真、TUI 命令控制、自動化前處理與應力回饋 |
| `ANSYS-Workbench-mcp` | MCP 伺服器（社群／前身參考） | Python、IronPython Journal、File Queue IPC、MAPDL / CFX | 對應 `systems-coupling/ansys-workbench` | Workbench 專案建立與更新、流固耦合資料傳遞、批次參數化 |
| `mechanical-mcp` | 外部社群 MCP (`github.com/codersag/mechanical-mcp`) | Python、PyMechanical gRPC、MCP | 對應 `structural-mechanics/ansys-mechanical` | 讀取幾何特徵、設定材料與邊界、無 GUI 提取應力/變形/疲勞結果 |
| `hfss-api-skill` | 外部 AI Skill 參考 | Python、`PyAEDT`、Windows COM API、AEDT / HFSS | 對應 `electromagnetics/ansys-hfss` | 3D 天線與微波建模、S 參數與遠場輻射提取、參數化優化 |
| `ai-zemax-optical-design` | 外部 AI Skill 參考 | Python、`ZOS-API` (.NET / COM)、Zemax OpticStudio | 對應 `optical-engineering/ansys-zemax-opticstudio` | 透鏡自動建模、曲率/厚度/玻璃分階段優化、像差與 MTF 報告 |
| `lsdyna-agent-test` | 外部 AI Skill 參考 | Python、`subprocess`、LS-DYNA K 檔、Workbench Bridge | 對應 `structural-mechanics/ansys-lsdyna` | 無頭 K 檔執行監控、碰撞吸能結構與板材成形動態模擬 |
| **`stk-mcp`** | 外部社群 MCP (`github.com/alti3/stk-mcp`) | Python、AGI STK Object Model API、MCP | **本庫目前無對應專用 Skill**（航太數位任務工程） | 衛星軌道建模、地面站設定、通訊覆蓋與可視時窗分析 |

> [!NOTE]
> **關於 STK (Systems Tool Kit)**：本儲存庫目前未收錄獨立的 `ansys-stk` Skill，僅於此索引記錄 `stk-mcp` 作為外部參考入口，避免建立空泛佔位技能。

---

## 二、相關工作流與開發規範摘要（去識別化）

以下整理自開發協作參考文件，保留通用工程與品質要求：

1. **角色分工與外循環協作**：
   - 探索調查（輕量模型）→ 架構規劃（產出 Spec/Plan，不直接寫程式）→ 實作與測試 → 獨立審查驗收（Maker-Checker 分離）。
2. **防空轉熔斷器**：
   - 同一錯誤連續自愈達 3 次仍失敗時，停止盲試，重新檢視假設並補充客觀證據後再行動。
3. **編碼與定位紀律**：
   - Python 使用 4 格縮排；ANSYS 內嵌腳本（ACT / APDL / SCDM）僅允許全英文 ASCII。
   - 規格描述優先以概念與模組職責定位，避免過度依賴容易漂移的硬編碼行號。
   - Bug 修復遵循「先復現 → 再修復 → 客觀驗證」流程。
4. **範圍控制與沉澱**：
   - 任務拆分為低耦合、可獨立驗證的子單元；重複出現 3 次以上的標準流程應沉澱為專屬 Skill。
   - 結案摘要至少包含：任務目標、各子任務結果、驗證結論、遺留風險與後續建議。
