---
name: ansys-sherlock
description: Run Ansys Sherlock electronics reliability and PCB fatigue life workflows. Use for BGA solder thermal cycling and random vibration analysis. Requires Python 3 and optional PySherlock or Sherlock 2022 R2.
---

# Ansys Sherlock 電子可靠度與 PCB 疲勞分析

本技能規範 Ansys Sherlock 電子產品可靠度物理 (PoF)、BGA 焊點熱疲勞與隨機振動壽命評估的雙軌流程。支援透過 `ansys-unified-mcp` 的 `sherlock_*` 工具執行分析與離線基準驗收。

## 核心工作流

1. **環境連線檢查**：呼叫 `sherlock_check_connection` 確認本機 Sherlock 求解器可用狀態。
2. **查詢 API 與字典**：呼叫 `api_search(product='sherlock')` 與 `ans_get_knowledge_dictionary(product='sherlock')` 確認 PySherlock 連線與版本限制。
3. **執行可靠度評估**：呼叫 `sherlock_run_thermal_fatigue_life` 計算 BGA 熱循環疲勞壽命，或呼叫 `sherlock_run_vibration_life` 計算隨機振動引腳疲勞壽命（可先設 `dry_run=True` 預檢）。
4. **腳本驗證與基準驗收**：對 PySherlock 腳本執行 `api_validate_script`，並執行 `scripts/verify_sherlock_baseline.py --dry-run` 驗證 Steinberg 疲勞壽命基準（Exit Code 0）。

## 真實 MCP 工具與介面路由

| 需求類型 | MCP 工具 / API | 說明 |
| :--- | :--- | :--- |
| 求解器連線檢查 | `sherlock_check_connection` | 檢查本機 Sherlock 求解器可用狀態與路徑 |
| BGA 熱疲勞壽命 | `sherlock_run_thermal_fatigue_life` | 計算溫度循環下焊球熱疲勞壽命（支援 `dry_run`） |
| 隨機振動壽命 | `sherlock_run_vibration_life` | 計算隨機振動下元件引腳疲勞壽命（支援 `dry_run`） |
| API 與知識檢索 | `api_search`, `ans_get_knowledge_dictionary` | 檢索 PySherlock SDK API 與版本邊界 |
| 腳本靜態檢查 | `api_validate_script` | 靜態驗證 PySherlock Python 腳本 |

## 參考文件與腳本路由

| 檔案 | 用途 |
| :--- | :--- |
| [api_and_workflows.md](references/api_and_workflows.md) | 知識字典摘錄：PySherlock 版本邊界、gRPC 連線與傳輸模式 |
| [engineering_checklist.md](references/engineering_checklist.md) | Steinberg 三帶法邊界、Engelmaier/Coffin-Manson 參數、ECAD 匯入與 gRPC 清理檢核 |
| [verify_sherlock_baseline.py](scripts/verify_sherlock_baseline.py) | 環境預檢與 Steinberg 隨機振動壽命 JSON 基準腳本（支援 `--help` / `--dry-run`） |

## 工程 Don'ts

- **勿在 Sherlock 2024 R2 及更舊版呼叫 `launch_and_connect()`**：該方法自 **2025 R2** 起提供；舊版必須先啟動 Sherlock gRPC server 再連線。
- **勿混淆 PySherlock SDK 版號與產品版號**：`ansys-sherlock-core 2.1.x` 不代表桌面版為 2.1，必須分開記錄與驗證。
- **勿漏掉 `client.close()`**：PySherlock gRPC session 必須包在 `try...finally` 中確保例外時仍關閉通道並釋放授權。
- **勿將 `mtls` 與 `insecure` 混搭**：伺服器與用戶端的傳輸模式（`insecure` / `mtls` / `uds` / `wnua`）必須成對一致。
- **勿在 PCB 邊界條件未固定時套用 Steinberg 經驗公式**：Steinberg 三帶法假設元件位於簡支板中心附近且由一階共振模態主導。
