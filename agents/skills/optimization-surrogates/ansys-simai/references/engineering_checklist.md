# Ansys SimAI 工程實戰檢核清單

## 1. PySimAI SDK 連線與設定

- **安裝需求**：`ansys-simai-core`（Python 3.9+）。
- **認證模式**：優先使用 TOML config file profile 或環境變數傳入 OIDC / access token，避免將憑證寫入版控。
- **命名空間區隔**：`ansys.simai.core` 傳統代理模型工作流與 GeomAI 非參數最佳化頁面分屬不同 API 路徑，建立腳本前先核對目標端點。

## 2. 訓練資料契約與外推風險

| 檢核項目 | 標準動作 | 風險說明 |
| :--- | :--- | :--- |
| 幾何一致度 | 確認所有訓練案例使用相同座標原點與尺度單位 | 尺寸縮放或座標系旋轉會破壞空間特徵學習 |
| 物理場完整性 | 確認邊界條件範圍涵蓋未來設計空間 | 邊界外預測屬外推，誤差無法由訓練損失保證 |
| 欄位命名與單位 | 明確記錄 `ModelInput` / `ModelOutput` 物理單位 | 混合 Pa / kPa 或 m / mm 會導致數量級錯誤 |
| 訓練狀態確認 | `simai.models.build()` 屬 experimental API | 需輪詢平台狀態並保存 model ID |

## 3. 推論信心與驗收門檻

- **雙軌信心指標**：同時檢視分類型 `confidence_score` 與浮點數 `raw_confidence_score`；低信心案例必須退回 Fluent/MAPDL 高保真求解複核。
- **誤差驗收準則**：全域指標（如阻力係數 $C_d$）相對誤差應 $< 5\%$；局部峰值（如壓力尖峰、最高溫度）應另設驗收點。
- **MCP 狀態**：本專案未註冊 `simai_*` MCP 工具，所有雲端操作統一走 PySimAI Python SDK，離線數值檢查執行 `scripts/verify_simai_baseline.py --dry-run`。
