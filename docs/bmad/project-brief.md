# Project Brief：`ansys-unified-mcp` Phase 0 BMAD 基準文件

> **基準日期**：2026-12-17  
> **目標套件**：`ansys-unified-mcp` v3.0.0（`pyproject.toml`）  
> **定位**：Phase 0 基準診斷與問題收斂文件（僅盤點與規格化，不直接修改 `src/`）

---

## 1. 問題陳述：18 項系統性維度盤點

經盤點 `src/ansys_unified_mcp/`、`scripts/`、`tests/` 與 `docs/`，現況存在以下 **18 項系統性問題維度**，涵蓋安全衛生、執行期防護、架構耦合、狀態持久、離線部署與可驗證性：

| # | 系統性維度 | 現況實測證據與落差 | 風險等級 | 對應 Story |
|---|---|---|---|---|
| 1 | **公開/內網 IP 與敏感端點殘留** | `src/ansys_unified_mcp/core/data_sanitizer.py:773` 自測含 `192.168.1.50`；`tests/` 含 `192.168.1.100`、`10.200.1.50`；`docs/api_inventory/` 快照含 `192.168.1.30` / `192.168.1.101` / `192.168.101.1`，須建立掃描與去識別基線（改用 RFC 5737 文件測試網段或佔位符）。 | P0 | Story 01 |
| 2 | **機器專屬絕對路徑硬編碼** | `plugins/material_assignment_engine.py:32` 與 `rm_joint_creator.py:16` 硬編碼 UNC 路徑 `\\Twtrkei017\e\...`；`docs/examples/pcb_warpage/AUTOMATION_LOG.md` 殘留 `C:\Users\Ming\...` 與 `D:\Ikaros\...`；`tests/adversarial/test_mechanical_canaries.py:43` 寫死 `C:\Users\Ming\...`。 | P0 | Story 01 |
| 3 | **Icepak 工具與驅動契約斷裂** | `products/icepak/tools.py` 傳入 `ambient_temp_c` 與 `h_coeff`，但 `IcepakDriver.prepare_job()` 讀取 `ambient_temperature_c` 與 `convection_coeff_w_m2k`；且 `tools.py:59` 呼叫 `driver.build_command(job_path, script_path)` 與 `build_command(input_file, extra_args)` 簽名不符。 | P0 | Story 02 |
| 4 | **ACT / IronPython 編碼與註解合規** | `mechanical/plugins/mechanical_socket_listener.py` 缺編碼標頭；部分 `products/geometry/` 與 `mechanical/` 模組混用 UTF-8 與 IronPython 執行字串，需確保所有送入宿主之 ACT / SCDM / WBJN 腳本為純 ASCII 且顯式指定編碼。 | P0 | Story 02 |
| 5 | **執行期安全閘門未全域接線** | `check_script()`（`core/script_guard.py`）與 `PermissionGate`（`core/permission_gate.py`）僅在 `mechanical/facade.py` 與 `workbench/facade.py` 出現；其餘 16 個產品模組與 `icepak_solve` 未強制接線。 | P0 | Story 02 |
| 6 | **Desktop Session 0 防護未接線** | `InteractiveDesktopGuard`（`core/jobs/interactive_desktop_guard.py`）已實作且導出於 `core/jobs/__init__.py`，但全 `src/ansys_unified_mcp/products/` 均未實際呼叫。 | P0 | Story 02 |
| 7 | **超過 1,000 行之單體模組** | `products/geometry/call_dispatch.py`（1,573 行）、`products/workbench/tools.py`（1,229 行）、`products/geometry/simplify_heatsink.py`（1,211 行）混合 MCP 路由、幾何演算法與狀態控制，缺乏 MVC 邊界。 | P1 | Story 03 |
| 8 | **模組匯入副作用 (Import Side-Effects)** | `bridges/connection_manager.py:290` 在 module top-level 直接實例化 `ConnectionManager()`；`__main__.py:98` 在匯入階段觸發初始化；`geometry/call_dispatch.py:25` 與 `fluent/call_dispatch.py:28` 在 module top-level 呼叫 `logging.basicConfig()`。 | P1 | Story 03 |
| 9 | **非同步作業佇列僅存於記憶體** | `SentinelQueue`（`core/sentinel/queue.py:76`）將活動作業存於 `self._jobs: Dict[str, ActiveJobRecord]`；MCP Server 重啟後即遺失追蹤狀態，無法從磁碟 `summary.json` 自動重建或清理孤兒進程。 | P1 | Story 04 |
| 10 | **Token Bucket 授權排程器未接線** | `TokenBucketScheduler`（`core/jobs/token_bucket_scheduler.py`）具備人類保留緩衝與 300 秒冷卻追蹤，但未接入 `SentinelQueue` 與求解工具之提交前檢查。 | P1 | Story 04 |
| 11 | **檔案路徑穿越防護 (Path Guard) 分散** | `JobManager._validate_identifier()` 與 `PermissionGate.validate_path()` 各自為政；`icepak_solve(job_dir=...)` 等工具直接接收裸字串路徑 `Path(job_dir).resolve()` 並建立目錄，缺少統一 `PathGuard`。 | P1 | Story 04 |
| 12 | **跨層依賴反向耦合** | `products/*/facade.py`（6 處）與 `products/workbench/tools.py` 直接依賴 `bridges/`，違反「工具層 → 控制器層 → 核心服務層 → 橋接/驅動層」單向依賴。 | P1 | Story 03 |
| 13 | **離線 `uv` / Wheelhouse 部署缺口** | 專案已有 `uv.lock`，但 `scripts/maintenance/setup.ps1` 仍依賴線上 `pip install -e`，缺乏離線 wheelhouse 打包/安裝腳本與內網無網環境驗證流程。 | P2 | Story 05 |
| 14 | **依賴與 Python 版本矩陣對齊** | `pyproject.toml` 宣告 `requires-python >= 3.10`、`ruff.target-version = "py312"`、`docs/testing/TEST_INFRA.md` 仍寫要求 Python 3.12+，而本機 `.venv` 與官方 `pyansys 2027.1.0b3`（3.12+）存在版本口径不一致。 | P2 | Story 05 |
| 15 | **雙軌誠實標記覆蓋不均** | `BaseDualTrackDriver.with_backend_metadata()` 已定義 `execution_mode = "benchmark_fallback"`，並用於 `aedt/aqwa/chemkin/granta/motorcad/optics/rocky/sherlock/systems/sound`，但 `IcepakDriver` 仍沿用自定義 `is_synthetic` / `result_source` 欄位，契約尚未完全統一。 | P2 | Story 06 |
| 16 | **可觀測性與稽核日誌輪轉缺失** | `logs/script_audit/` 缺乏自動輪轉與大小上限；`DataSanitizer` 未全面接入所有工具輸出與審計日誌寫入前管線；缺少結構化執行追蹤指標。 | P2 | Story 06 |
| 17 | **ASD-STE100 Docstring 與 ISO 文件落差** | `shared.INSTRUCTIONS` 已通過 ASD-STE100 檢查，但多數 `@mcp.tool()` docstring 仍混用長句與非受控詞彙，降低不同階級 LLM 對工具參數與失敗語意的判讀精準度。 | P2 | Story 06 |
| 18 | **BDD 與自動化 CI 門禁未閉環** | `.github/` 工作流目錄不存在；`tests/` 雖有 `BUSINESS_RULES.md` 與單元/金絲雀測試，但 `ruff` 仍忽略大量存量債務（`F401`/`F841`/`F403`），且缺少統一 BDD Given-When-Then 門禁腳本。 | P2 | Story 06 |

---

## 2. Stage 3 現況 vs `ansys/pyansys` 生態落差分析

依據 `docs/planning/FOLDER_TREE_REORGANIZATION_PLAN.md`（Stage 3）與 `docs/planning/ANSYS_MCP_EVOLUTION_PLAN.md` 盤點：

1. **上游官方 MCP 套件對照落差**：
   - 官方 `ansys/pyansys` 主線預覽版（`2027.1.0b3`，Python 3.12+）之 `[mcp]` extra 已包含 6 套官方產品 MCP（`ansys-mechanical-mcp`、`ansys-fluent-mcp`、`ansys-mapdl-mcp`、`ansys-aedt-mcp`、`ansys-cfx-mcp`、`ansys-lumerical-mcp`）與共用框架 `ansys-common-mcp`（0.3.6）。
   - 本專案 `pyproject.toml` 雖在 `[project.optional-dependencies].official-mcp` 列出上述 6 套套件，但尚未完成與官方 `ansys-common-mcp` 之 Session 歸屬、工具可見性及 A/B 等價性驗證。
2. **PyAnsys Source Intelligence（Stage 3）圖譜覆蓋落差**：
   - 本機 `.venv` 安裝 49 個 `ansys-*`/`pyaedt` 套件，25 個產品 SDK 套件名中僅 15 個已安裝，且缺乏上游 `ansys/pyansys` 原始碼 checkout，跨 repo 符號呼叫圖（call graph）與 re-export 解析尚未打通。
3. **進階前處理與求解能力落差**：
   - **PyPrimeMesh (`ansys-meshing-prime`)**：雖列於 `pyproject.toml` `[meshing]` extra，但 `src/ansys_unified_mcp/products/` 尚未建置專屬網格控制與表面包覆 (Surface Wrapper) 工具模組。
   - **原生分析引擎對接**：`IcepakDriver._build_real_script()` 目前直接拋出 `SolverDriverError`（未實作）；`Optics`、`AEDT`、`Sherlock`、`Systems` 等部分入口以數值基準替代真實引擎，與官方 PyAnsys 原生執行能力存在明確落差。
4. **工具命名與設定檔同步落差**：
   - `products/mechanical/tools.py` 多數工具仍缺乏 `mechanical_` 前綴，與 `fluent_*`、`geometry_*` 及官方 PyAnsys MCP 工具命名規範不一致。

---

## 3. 目標 (Goals)

1. **零敏感外洩與可攜性**：清除程式碼、測試與文件中的機器專屬路徑、UNC 路徑與非標準內/外網 IP，建立自動化策略檢查。
2. **執行期契約與防護到位**：修復 `Icepak` 參數與命令契約，強制接線 `script_guard`、`PermissionGate`、`InteractiveDesktopGuard` 與 ASCII/UTF-8 編碼檢查。
3. **清晰 MVC 分層與無副作用匯入**：將超過 1,000 行的單體模組拆分為 Controller / Service / View(Tools) 邊界，消除模組匯入即初始化與全域 `logging.basicConfig()` 副作用。
4. **可恢復作業與授權治理**：使 `SentinelQueue` 具備磁碟持久化與重啟復原能力，接線 `TokenBucketScheduler` 與統一 `PathGuard`。
5. **可複製離線交付**：提供 `uv` 鎖定與離線 wheelhouse 建立/安裝方案，對齊 Python 版本與 optional-dependencies。
6. **誠實可觀測與 CI 門禁**：統一雙軌 `execution_mode` 契約、日誌脫敏與輪轉、核心工具 ASD-STE100 docstring，以及可執行之 BDD/CI 檢查管線。

---

## 4. 非目標 (Non-Goals)

1. **本階段不修改 `src/` 程式碼**：Phase 0 僅產出 BMAD 基準文件與可獨立實作之分片 Stories。
2. **不一次重命名所有既有 MCP 工具**：維持既有工具名稱向下相容，命名收斂遵循漸進過渡與別名策略。
3. **不強制在無授權環境實跑商業 ANSYS 求解器**：所有開發期與 CI 門禁須可在無 ANSYS 授權環境以 Mock/Stub/Canary 驗證，實機物理驗證另列整合測試標記 (`-m integration`)。
4. **不將受版權限制之 ANSYS 衍生資料（REA/API JSON/手冊正文）納入公開推送範圍**：遵循 `docs/maintenance/PUBLICATION_REVIEW.md` 之保密邊界。
