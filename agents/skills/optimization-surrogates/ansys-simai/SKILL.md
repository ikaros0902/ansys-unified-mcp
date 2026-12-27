---
name: ansys-simai
description: Run Ansys SimAI cloud surrogate workflows using PySimAI SDK. Use for training, inference, and error checks. Requires enterprise credentials.
---

# Ansys SimAI 物理人工智慧代理模型

指導工程師與 Agent 執行 Ansys SimAI 雲端物理代理模型工作流。採雙軌架構，結合 `ansys-simai-core`（PySimAI）線上推論與離線誤差基準驗證。

## 適用前提與 MCP 工具狀態

- **環境前提**：雲端推論需企業 OIDC / API token 與 `ansys-simai-core`（Python 3.9+）；離線基準僅需標準 Python 3。
- **MCP 工具對應**：本專案目前**無專用 `simai_*` MCP 工具**，請改走 PySimAI Python SDK（`ansys.simai.core`）或官方 REST 端點。

| 任務類別 | 真實入口 / SDK API | 說明 |
| :--- | :--- | :--- |
| 客戶端連線 | `ansys.simai.core.SimAIClient` | 讀取 TOML config profile 或 access token |
| 專案與資料集 | `simai.projects` / `simai.training_data` | 上傳幾何與模擬結果並綁定 `ModelInput` / `ModelOutput` |
| 模型訓練 | `simai.models.build()` | 雲端建模屬 experimental，需核對平台狀態 |
| 推論與信心分數 | `predictions` API | 區分分類型 `confidence_score` 與浮點 `raw_confidence_score` |
| 離線誤差驗收 | `scripts/verify_simai_baseline.py` | 驗證相對誤差小於 5% 工程上限 |

## 核心工作流

1. **環境與憑證預檢**：先執行 `scripts/verify_simai_baseline.py --dry-run` 確認 Python 與 `ansys.simai.core` 可用性。
2. **資料契約核對**：確認訓練幾何、邊界條件與 `ModelInput` / `ModelOutput` 物理單位一致。
3. **模型訓練或載入**：透過 `Project` 管理版本，勿混用傳統 PySimAI 與 GeomAI API 路徑。
4. **推論信心審查**：檢查 `confidence_score` 與 `raw_confidence_score`，對低信心幾何退回高保真 CFD/FEA 複核。
5. **誤差驗收**：計算預測值與參考真值的相對誤差，確認符合 `< 5%` 門檻。

## 參考文檔與腳本路由

| 檔案 | 用途 |
| :--- | :--- |
| [api_and_workflows.md](references/api_and_workflows.md) | PySimAI v0.4.8 API 結構、來源清冊與可信度界線 |
| [official_examples.md](references/official_examples.md) | 官方氣動阻力代理模型範例連結 |
| [engineering_checklist.md](references/engineering_checklist.md) | 資料外推風險、信心分數判讀與 PySimAI 速查表 |
| [verify_simai_baseline.py](scripts/verify_simai_baseline.py) | 離線代理模型誤差驗證與環境預檢腳本 |

## 物理與工程 Don'ts

- **勿混用 GeomAI 與 PySimAI**：兩者屬不同 API 路徑，類別與行為不可直接套用。
- **勿盲信外推預測**：幾何拓撲或雷諾數超出訓練域時，必須退回 Fluent/MAPDL 求解驗證。
- **勿寫死憑證於腳本**：改用環境變數、TOML profile 或企業 OIDC 流程。
- **勿虛構未核實 MCP 工具**：本倉庫未註冊 `simai_*` MCP 工具，自動化統一走 Python SDK。
- **勿以未驗證之單一指標替代場量檢查**：總阻力誤差低不代表局部壓力峰值或剝離區正確。
