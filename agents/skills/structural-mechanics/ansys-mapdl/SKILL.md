---
name: ansys-mapdl
description: Run Ansys MAPDL and PyMAPDL finite element workflows. Use for APDL decks, solver automation, and beam checks. Requires MAPDL or offline Python.
---

# Ansys MAPDL / PyMAPDL 結構分析

指導工程師與 Agent 執行 Ansys MAPDL 與 PyMAPDL 有限元素腳本化分析。採雙軌架構，結合 MCP 求解工具與離線歐拉-伯努利梁解析解基準驗證。

## 真實 MCP 工具對應表

| 任務類別 | 真實 `ansys-unified-mcp` 工具 | 說明 |
| :--- | :--- | :--- |
| 連線診斷 | `mapdl_check_connection` | 檢查本機/遠端 MAPDL 與 PyMAPDL 狀態 |
| 批次輸入檔求解 | `mapdl_solve_input` | 執行 `.dat` / `.inp` APDL 求解輸入檔 |
| 執行 APDL 指令 | `mapdl_run_apdl` | 於作用中階段送出單段或多段 APDL 命令 |
| 結果檔摘要 | `dpf_get_model_summary` | 以 DPF 讀取 `.rst` 網格與結果集摘要 |
| 結構結果萃取 | `dpf_extract_structural_results` | 萃取位移、應力等場量統計值 |
| 結果截圖 | `dpf_screenshot` | 產出 `.rst` 雲圖快照 |

若需進階陣列操作（APDL Math）或 gRPC 串流，請改走 `ansys.mapdl.core`（PyMAPDL）。

## 核心工作流

1. **環境預檢**：呼叫 `mapdl_check_connection` 或執行 `scripts/verify_mapdl_baseline.py --dry-run`。
2. **單位制鎖定**：MAPDL 無內建單位系統，於 `/PREP7` 前明確註記 SI 或 mm-t-s 一致單位。
3. **前處理建模**：依序執行 `/PREP7`、定義單元（`ET`）、材料（`MP`）、幾何網格（`AMESH`/`VMESH`）。
4. **求解控制**：切換 `/SOLU`，施加位移與力邊界（`D`/`F`/`SF`），非線性問題啟用 `CNVTOL` 與自動時間步。
5. **後處理與驗收**：透過 `/POST1` 或 `dpf_extract_structural_results` 提取結果，並以解析解核對量級。

## 參考文檔與腳本路由

| 檔案 | 用途 |
| :--- | :--- |
| [api_and_workflows.md](references/api_and_workflows.md) | PyMAPDL 架構、gRPC 連線與 SDK 0.74.1 限制 |
| [official_examples.md](references/official_examples.md) | 官方 PyMAPDL 範例入口 |
| [engineering_checklist.md](references/engineering_checklist.md) | APDL 單位制、收斂控制與常見錯誤排查清單 |
| [verify_mapdl_baseline.py](scripts/verify_mapdl_baseline.py) | 懸臂梁撓度解析基準與環境預檢腳本 |

## 物理與工程 Don'ts

- **勿混用單位系統**：`E=210e9`（Pa）與 `L=1000`（mm）混用會造成 10^6 倍誤差。
- **勿忽略剛體位移**：缺少足夠約束會觸發 `Zero Pivot` 或剛度矩陣奇異。
- **勿在 `run_apdl` 腳本使用非 ASCII 註解**：APDL 註解 `! ...` 一律採全英文 ASCII。
- **勿以單一細長比套用歐拉梁假設**：`L/h < 10` 時需考慮剪切變形（Timoshenko 梁或實體單元）。
- **勿略過網格收斂確認**：關鍵應力集中處至少比較兩組網格密度差異。
