---
name: ansys-zemax
description: Design Ansys Zemax OpticStudio lenses and automate ZOS-API workflows. Use for paraxial ABCD ray tracing, focal length checks, and standalone scripts. Requires Python 3 on Windows and optional OpticStudio 2025 R2.
---

# Ansys Zemax OpticStudio 鏡頭設計與 ZOS-API

本技能規範 Ansys Zemax OpticStudio 循序／非循序光學設計、近軸 ABCD 矩陣追跡與 ZOS-API 自動化。支援透過 `ansys-unified-mcp` 的 `optics_*` 工具計算有效焦距與近軸光線高度。

## 核心工作流

1. **環境連線檢查**：呼叫 `optics_check_connection` 確認本機 Zemax / 光學求解器可用狀態。
2. **查詢 API 與字典**：呼叫 `api_search(product='zemax')` 與 `ans_get_knowledge_dictionary(product='zemax')` 核對 ZOS-API 模式與組件版本。
3. **執行近軸 ABCD 追跡**：呼叫 `optics_trace_zemax_lens` 輸入曲率半徑、厚度與折射率陣列，取得有效焦距與邊緣光線參數（可先設 `dry_run=True`）。
4. **腳本驗證與基準驗收**：對 ZOS-API 腳本執行 `api_validate_script`，並執行 `scripts/verify_zemax_baseline.py --dry-run` 驗證薄透鏡聚焦基準（Exit Code 0）。

## 真實 MCP 工具與介面路由

| 需求類型 | MCP 工具 / API | 說明 |
| :--- | :--- | :--- |
| 光學求解器檢查 | `optics_check_connection` | 檢查本機 Zemax / Speos / Lumerical 求解器可用狀態 |
| 近軸 ABCD 光線追跡 | `optics_trace_zemax_lens` | 計算多面系統有效焦距與像面光線參數（支援 `dry_run`） |
| API 與知識檢索 | `api_search`, `ans_get_knowledge_dictionary` | 檢索 ZOS-API 連線、LDE/MFE/NSC 物件階層與版本邊界 |
| 腳本靜態檢查 | `api_validate_script` | 靜態驗證 ZOS-API Python 腳本 |

## 參考文件與腳本路由

| 檔案 | 用途 |
| :--- | :--- |
| [api_and_workflows.md](references/api_and_workflows.md) | 知識字典摘錄：ZOS-API 四大模式、NetHelper 管線與專有名詞 |
| [engineering_checklist.md](references/engineering_checklist.md) | 薄透鏡／近軸限制、ZOS-API DLL 版本防錯、授權釋放與公差檢核表 |
| [verify_zemax_baseline.py](scripts/verify_zemax_baseline.py) | 環境預檢與近軸薄透鏡 ABCD 矩陣 JSON 基準腳本（支援 `--help` / `--dry-run`） |

## 工程 Don'ts

- **勿硬編碼跨版本 `ZOSAPI.dll` 路徑**：組件版號與本機 OpticStudio build 失配會引發 `COMException` 或 `TypeLoadException`，務必透過 `ZOSAPI_NetHelper.dll` 動態解析。
- **勿在 Standalone 模式結束後遺漏釋放物件**：未執行 `del zos` 或 `FinishStandaloneApplication()` 會造成 `OpticStudio.exe` 殘留並佔用授權。
- **勿將近軸 ABCD 結果用於大孔徑或大視場系統**：ABCD 矩陣僅在小角度（`sin θ ≈ θ`）近軸條件成立，不含球差、彗差與像散。
- **勿將 `focal_length = 0` 傳入薄透鏡公式**：焦距為零會導致除以零奇異點，須先驗證光焦度有限。
- **勿只依賴 PDF 純文字 sidecar 核對公差圖表**：Ray Fan Plots 與干涉圖樣須回到原始 PDF 視覺核對。
