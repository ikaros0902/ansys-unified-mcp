---
name: ansys-speos
description: Run Ansys Speos optical illumination and photometric analysis workflows. Use for PySpeos RPC setup, inverse-square illuminance checks, and luminous flux calculations. Requires Python 3 and optional Speos 2025 R1.
---

# Ansys Speos 光學照明與光度學模擬

本技能規範 Ansys Speos 光線追跡照明模擬、光度學計算與 PySpeos RPC 服務管理。支援透過 `ansys-unified-mcp` 的 `optics_*` 工具執行光通量、發光強度與照度評估。

## 核心工作流

1. **環境連線檢查**：呼叫 `optics_check_connection` 確認本機 Speos / 光學求解器可用狀態。
2. **查詢 API 與字典**：呼叫 `api_search(product='speos')` 與 `ans_get_knowledge_dictionary(product='speos')` 核對 PySpeos launcher 與傳輸模式。
3. **執行光度學基準計算**：呼叫 `optics_evaluate_speos_photometry` 計算光通量、立體角、發光強度與目標平面照度（可先設 `dry_run=True`）。
4. **腳本驗證與基準驗收**：對 PySpeos 腳本執行 `api_validate_script`，並執行 `scripts/verify_speos_baseline.py --dry-run` 驗證平方反比照度基準（Exit Code 0）。

## 真實 MCP 工具與介面路由

| 需求類型 | MCP 工具 / API | 說明 |
| :--- | :--- | :--- |
| 光學求解器檢查 | `optics_check_connection` | 檢查本機 Speos / Zemax / Lumerical 求解器可用狀態 |
| 光度學評估 | `optics_evaluate_speos_photometry` | 計算光通量、發光強度與目標平面照度（支援 `dry_run`） |
| API 與知識檢索 | `api_search`, `ans_get_knowledge_dictionary` | 檢索 PySpeos SDK 0.9.x 連線、Docker 與傳輸安全說明 |
| 腳本靜態檢查 | `api_validate_script` | 靜態驗證 PySpeos 自動化腳本 |

## 參考文件與腳本路由

| 檔案 | 用途 |
| :--- | :--- |
| [api_and_workflows.md](references/api_and_workflows.md) | 知識字典摘錄：PySpeos backend、Docker 與四種傳輸模式 |
| [engineering_checklist.md](references/engineering_checklist.md) | 距離反比律適用條件、蒙地卡羅光線收斂、傳輸配對與 Launcher 安全檢核 |
| [verify_speos_baseline.py](scripts/verify_speos_baseline.py) | 環境預檢與平方反比照度 JSON 基準腳本（支援 `--help` / `--dry-run`） |

## 工程 Don'ts

- **勿在客戶端與伺服器端混用 transport mode**：`--transport_tls`、`--transport_uds`、`--transport_wnua`、`--transport_insecure` 必須兩端一致，且 WNUA 僅限 Windows `localhost`。
- **勿將未驗證的使用者路徑傳給 `launch_local_speos_rpc_server()`**：該函式會依參數與 `AWP_ROOT` 啟動執行檔，存在任意程式執行風險。
- **勿在近場直接套用點光源平方反比定律**：當觀測距離小於光源最大尺寸 5 倍時，平方反比近似會失真，必須改用光線追跡模擬。
- **勿將 Linux Docker 範例的 `--transport_insecure` 直接暴露於公網**：外部部署須改用 Mutual TLS 並配置憑證與 CA 路徑。
- **勿忽略法規標準版次確認**：GB/SAE/ECE 照明標準僅作為索引參考，驗收前必須核對專案指定之正式標準版次。
