# PRD：`ansys-unified-mcp` 系統性重構與加固產品需求文件

> **基準日期**：2026-12-17  
> **依據**：[Project Brief](./project-brief.md)  
> **優先級定義**：`P0`（安全/契約阻斷，必優先修復）、`P1`（架構解耦/核心穩定）、`P2`（可維運性/交付/自動化門禁）

---

## 1. 需求總覽與優先級映射矩陣

| 需求編號 | 名稱 | 類型 | 優先級 | 對應 Story | 關鍵驗收指標 |
|---|---|---|---|---|---|
| **FR-01 / NFR-01** | IP 與硬編碼路徑清理及掃描門禁 | 安全 / 可攜性 | **P0** | Story 01 | 掃描 `src/`、`scripts/`、`tests/`、`docs/` 零機器路徑、零 UNC 路徑、零非 RFC5737 測試外/內網 IP；`check_file_policy.py` Exit Code 0 |
| **FR-02** | Icepak 工具與驅動契約對齊 | 功能正確性 | **P0** | Story 02 | `icepak_solve` 參數鍵名與 `IcepakDriver` 100% 一致；`build_command()` 簽名正確且無 `TypeError` |
| **FR-03 / NFR-02** | ACT / IronPython 編碼與純 ASCII 強制 | 執行穩定性 | **P0** | Story 02 | 所有 ACT / SCDM / WBJN 腳本通過 `check_ascii` 檢查；檔案頭與 I/O 顯式指定編碼 |
| **FR-04** | Runtime Guard 全域接線 (`script_guard` / `PermissionGate` / `InteractiveDesktopGuard`) | 安全防護 | **P0** | Story 02 | 凡執行腳本或啟動 GUI 二進位之 `products/*` 入口，執行前必經 Guard 檢查；Session 0 攔截生效 |
| **FR-05 / NFR-03** | >1,000 行模組 MVC 拆分與分層解耦 | 可維護性 | **P1** | Story 03 | `geometry/call_dispatch.py`、`workbench/tools.py`、`geometry/simplify_heatsink.py` 拆分為單一職責模組（單檔 < 600 行目標）；`products/` 不再直接匯入 `bridges/` |
| **FR-06** | 消除模組匯入副作用 (Lazy Init) | 測試/啟動穩定性 | **P1** | Story 03 | `import ansys_unified_mcp.*` 不觸發程序掃描、檔案建立或全域 `logging.basicConfig()` |
| **FR-07** | 持久化非同步佇列 (`SentinelQueue`) | 可靠性 | **P1** | Story 04 | 作業狀態持久化至 `summary.json` / SQLite；重啟 `SentinelQueue` 後可復原活動/歷史作業並標記失聯程序 |
| **FR-08** | License Token Bucket 排程器接線 | 資源治理 | **P1** | Story 04 | 求解任務提交前執行 `TokenBucketScheduler` 預檢並保留人類緩衝；失敗回傳可讀錯誤與修復建議 |
| **FR-09** | 統一 `PathGuard` 邊界校驗 | 安全防護 | **P1** | Story 04 | 所有接收使用者路徑參數之工具（含 `icepak_solve`）均經統一 `PathGuard` 校驗，阻斷 `..` 穿越與未授權系統路徑 |
| **FR-10 / NFR-04** | 離線 `uv` / Wheelhouse 與依賴對齊 | 部署可攜性 | **P2** | Story 05 | 提供離線 wheelhouse 建置與安裝腳本；`pyproject.toml`、`uv.lock`、`TEST_INFRA.md` 版本矩陣一致 |
| **FR-11** | 誠實雙軌 (`execution_mode`) 契約統一 | 工程可信度 | **P2** | Story 06 | 包含 `IcepakDriver` 與所有 `BaseDualTrackDriver` 子類均透過標準中繼資料回報 `execution_mode`（`native_solver` vs `benchmark_fallback` vs `synthetic_mock`） |
| **FR-12 / NFR-05** | 可觀測性、日誌脫敏與自動輪轉 | 維運可觀測性 | **P2** | Story 06 | `logs/script_audit/` 具輪轉上限；稽核與工具輸出經 `DataSanitizer` 脫敏 |
| **FR-13** | 核心工具 Docstring ASD-STE100 合規 | Agent 協作精準度 | **P2** | Story 06 | 核心暴露工具 docstring 符合短句、主動語態、無分號與明確輸入輸出規範 |
| **FR-14 / NFR-06** | BDD 驗收測試與自動化 CI 門禁 | 品質保證 | **P2** | Story 06 | 建立統一離線 CI 檢查腳本 / workflow（`ruff` + `pytest` + `check_file_policy.py` + BDD 規格檢查）且 Exit Code 0 |

---

## 2. 功能性需求詳細規格 (Functional Requirements)

### P0：安全底線與執行期契約修復

1. **FR-01（IP 與硬編碼路徑清理）**
   - 清除程式碼中的本機使用者目錄（`C:\Users\<name>`、`F:\Ming_python`、`D:\Ikaros`）與內網 UNC 路徑（`\\Twtrkei017\...`），改以環境變數（如 `ANSYS_MCP_USAGE_LOG_DIR`）或 `core/paths.py` 相對路徑注入。
   - 將測試與文件示範用 IP 統一替換為 RFC 5737 保留文件網段（`192.0.2.0/24`、`198.51.100.0/24`、`203.0.113.0/24`）或 `127.0.0.1`，禁止真實內外網可路由位址進入追蹤檔案。
2. **FR-02（Icepak 契約修復）**
   - `products/icepak/tools.py` 與 `products/icepak/driver.py` 共用結構化配置契約（Pydantic schema 或 TypedDict），統一鍵名 `ambient_temperature_c` 與 `convection_coeff_w_m2k`。
   - 修正 `driver.build_command(script_path)` 參數傳遞，且 `icepak_solve` 須捕獲 `SolverDriverError` 並以 `shared.error_envelope` 回傳可行動指引（含顯式 `allow_synthetic` 語意）。
3. **FR-03（ACT / IronPython UTF-8 與純 ASCII 防護）**
   - 所有送入 Mechanical / SpaceClaim / Workbench 的內嵌腳本與 `.ironpy` / `.wbjn` / `plugins/*.py` 嚴格禁止非 ASCII 字元；CPython 端讀寫統一使用 `encoding="utf-8"`。
   - 為 `mechanical_socket_listener.py` 等插件補齊標準編碼標頭與 ASCII 檢查門禁。
4. **FR-04（Runtime Guard 全域接線）**
   - 建立統一執行前置中介函式，整合 `check_script()`（`ANSYS_MCP_SCRIPT_GUARD`）、`PermissionGate` 與 `InteractiveDesktopGuard.ensure_safe_execution()`。
   - Mechanical、Workbench、Geometry、Fluent、MAPDL、LS-DYNA、Icepak 等所有腳本/執行檔入口均必須通過此中介。

### P1：MVC 解耦、持久化佇列與資源治理

5. **FR-05（>1,000 行模組 MVC 拆分）**
   - `products/geometry/call_dispatch.py`（1,573 行）：依 Model/Schema（輸入與幾何資料型別）、Service（分派邏輯與建模操作）、View/Tool（MCP Tool 定義）拆分。
   - `products/workbench/tools.py`（1,229 行）：將舊 file-IPC 橋接包裝、batch 作業控制、PyWorkbench live 工具拆至專屬 service/sub-routers，移除對 `bridges/workbench_filequeue.py` 私有函式（`_split_extra_args` 等）的直接引用。
   - `products/geometry/simplify_heatsink.py`（1,211 行）：拆分為幾何特徵偵測（面/孔分析）、等效幾何建構與密度反推服務、工具轉接層，並維持 `__all__` 公開介面相容。
6. **FR-06（消除匯入副作用）**
   - 移除 `bridges/connection_manager.py` 模組頂層單例立即建立與 `products/*/call_dispatch.py` 的 `logging.basicConfig()` 呼叫；改採工廠函式 / `get_connection_manager()` 延遲初始化，日誌組態僅由 `__main__.py` 入口負責。
7. **FR-07（持久化 `SentinelQueue`）**
   - `SentinelQueue` 初始化時掃描 `resolve_runtime_dir() / "jobs"` 內既有作業 `summary.json` 與 PID 狀態，將服務重啟前仍在執行之作業與存活程序對齊；若程序已消失則自動轉為 `FAILED` / `ABORTED` 並釋放狀態。
8. **FR-08（`TokenBucketScheduler` 接線）**
   - 在 `SentinelQueue.submit_simulation_job()` 與產品求解工具提交前呼叫 `TokenBucketScheduler.preflight_check()`，保護人類互動授權（`human_reserved >= 1`）與冷卻期檢查。
9. **FR-09（統一 `PathGuard`）**
   - 於 `core/paths.py` 或 `core/permission_gate.py` 提供單一 `validate_safe_path(path, allow_write=...)` 入口，封裝工作區邊界檢查、符號連結解析與路徑穿越攔截。

### P2：離線交付、誠實雙軌與自動化門禁

10. **FR-10（離線 `uv` / Wheelhouse）**
    - 提供 PowerShell / Python 腳本使用 `uv export` / `uv pip download` 產出離線 wheelhouse，並支援 `setup.ps1 -OfflineWheelhouse <dir>` 無網安裝與檢查。
11. **FR-11（誠實雙軌統一契約）**
    - 統一所有 `BaseDualTrackDriver` 與 `IcepakDriver` 輸出欄位：`execution_mode`（`native_solver` | `benchmark_fallback` | `synthetic_mock`）、`native_solver_available`、`result_source`、`backend_notice`。
12. **FR-12（可觀測性與稽核輪轉）**
    - `core/script_guard.py` 與 `logs/script_audit/` 實作日誌輪轉（保留天數/檔案數上限）與 `DataSanitizer` 脫敏前處理。
13. **FR-13（STE-100 Docstring）**
    - 為 Core Profile 與 P0/P1 核心工具補齊符合 ASD-STE100 規範之英文/對照工具說明（短句、主動語態、明確前置條件與不變量）。
14. **FR-14（BDD 與 CI 門禁）**
    - 將 `BUSINESS_RULES.md` 與新需求轉為可離線執行之 BDD 測試與統一 CI 腳本（含 `ruff check`、`pytest`、`check_file_policy.py`）。

---

## 3. 非功能性需求 (Non-Functional Requirements)

- **NFR-01（向後相容性）**：拆分與重構期間，既有 `TOOL_REGISTRY` 工具名稱、`shared.as_envelope` 扁平信封契約、`tests/unit/test_envelope_contract.py` 必須 100% 維持通過。
- **NFR-02（跨平台與編碼安全）**：CPython 程式碼在 Windows CP950 終端機不可因非 ASCII 日誌崩潰；IronPython 內嵌腳本嚴格保持 7-bit ASCII。
- **NFR-03（無外部依賴可測性）**：所有 P0–P2 核心單元與 BDD 門禁測試必須在無 ANSYS 安裝、無網路連線之環境於 60 秒內完成。
- **NFR-04（模組複雜度上限）**：重構後單一 Python 模組目標行數 $\le 600$ 行，不允許新增超過 800 行之新檔案。
