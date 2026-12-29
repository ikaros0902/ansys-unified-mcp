---
name: ansys-discovery
description: Automate Ansys Discovery geometry preparation and interactive modeling workflows. Use for PyAnsys Geometry sessions, bounding box checks, and C# Add-In guides. Requires Python 3 and SpaceClaim or Discovery 2025 R2.
---

# Ansys Discovery 即時幾何與物理探索工作流

本技能規範 Ansys Discovery 幾何前處理、物件模型與 .NET Add-In 開發流程。本專案無專用 `discovery_*` MCP 工具，幾何建模與批次作業共用 `geometry_*` 與 `spaceclaim_run_script` 工具。

## 核心工作流

1. **啟動或連線幾何引擎**：呼叫 `geometry_launch` 啟動或連線 SpaceClaim / Discovery，再以 `geometry_status` 確認連線健康。
2. **查詢 API 與範例**：呼叫 `api_search(product='discovery')`、`ans_get_knowledge_dictionary(product='discovery')` 與 `ans_search_official_examples(product='discovery')`。
3. **執行幾何前處理**：透過 `geometry_import_file`、`geometry_midsurface`、`geometry_defeature_features`、`geometry_imprint_contacts`、`geometry_create_enclosure` 或 `geometry_execute_batch` 執行前處理。
4. **量測與基準驗收**：呼叫 `geometry_get_bounding_box` 與 `geometry_screenshot` 檢視結果，並執行 `scripts/verify_discovery_baseline.py --dry-run` 驗證邊界框體積基準（Exit Code 0）。

## 真實 MCP 工具與介面路由

| 需求類型 | MCP 工具 / API | 說明 |
| :--- | :--- | :--- |
| 會話生命週期 | `geometry_launch`, `geometry_status`, `geometry_close` | 啟動、查詢與關閉 SpaceClaim / Discovery gRPC 會話 |
| 幾何建模與匯出入 | `geometry_import_file`, `geometry_export`, `geometry_create_design`, `geometry_create_block`, `geometry_create_cylinder`, `geometry_create_sphere`, `geometry_sketch_and_extrude` | 建立基礎幾何、流場外域或匯入/匯出 STEP 等格式 |
| 前處理與特徵簡化 | `geometry_create_enclosure`, `geometry_midsurface`, `geometry_defeature_features`, `geometry_imprint_contacts`, `geometry_create_hole_groups`, `geometry_suppress_and_hide` | 抽中面、除特徵、接觸壓印與群組化 |
| 查詢與批次執行 | `geometry_list_bodies`, `geometry_get_bounding_box`, `geometry_list_named_selections`, `geometry_screenshot`, `geometry_execute_batch` | 檢視拓撲、邊界框、截圖與批次作業 |
| 腳本自動化 | `geometry_run_script`, `spaceclaim_run_script` | 執行 SpaceClaim / Discovery Python 腳本 |
| Live Physics / Add-In | `Discovery.Api.V22` / `SpaceClaim.Api.V22` (.NET) | 本專案無專用 `discovery_*` MCP 工具，外掛開發須走 C# Add-In |

## 參考文件與腳本路由

| 檔案 | 用途 |
| :--- | :--- |
| [api_and_workflows.md](references/api_and_workflows.md) | 知識字典摘錄：Add-In 生命週期、9 大互動模式與 Document/Part 階層 |
| [official_examples.md](references/official_examples.md) | 官方範例索引與來源追蹤 |
| [engineering_checklist.md](references/engineering_checklist.md) | SI 單位與精度判等、Master/Occurrence 座標轉換與 Add-In Manifest 檢核 |
| [discovery_api_ref_part1.md](references/discovery_api_ref_part1.md) | 社群 API 參考 (1/3)：總覽、核心命名空間、幾何建立、選取與布林/邊操作 |
| [discovery_api_ref_part2.md](references/discovery_api_ref_part2.md) | 社群 API 參考 (2/3)：Live Physics 模擬設定、結果匯出與最佳實踐 |
| [discovery_api_ref_part3.md](references/discovery_api_ref_part3.md) | 社群 API 參考 (3/3)：常見模式、排錯、進階主題、版本遷移與材料附錄 |
| [verify_discovery_baseline.py](scripts/verify_discovery_baseline.py) | 環境預檢與邊界框體積 JSON 基準驗證腳本（支援 `--help` / `--dry-run`） |

## 工程 Don'ts

- **勿引用不存在的 `Discovery.Api.V261`**：受控 API 命名空間仍沿用 `SpaceClaim.Api.V22` / `Discovery.Api.V22`，須以本機安裝參考為準。
- **勿在 Manifest XML 盲目複製 `host="NewAppDomain"`**：v261 規格書註明 Discovery 僅支援 `SameAppDomain`，跨版使用前務必驗證。
- **勿混用 Assembly-Space 與 Master-Space 座標**：處理 `Component` 裝配實體時，必須透過 `TransformToMaster` 轉換座標空間。
- **勿假設內部幾何為 mm**：Discovery 與 SpaceClaim 內部核心強制使用 SI 制（m, kg, s），匯出與邊界框比對前須確認單位。
- **勿將 `Modeler Object` 當成 `DocObject`**：純拓撲 `Body`/`Face` 僅存在記憶體中，不具 Moniker 與 UpdateState，也不會顯示在視窗中。
