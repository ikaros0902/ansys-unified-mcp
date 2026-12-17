# Story 06：Honest Dual-Track, Observability, STE-100 & BDD/CI

- **優先級**：`P2`
- **對應需求**：`FR-11`、`FR-12`、`FR-13`、`FR-14` / `NFR-01`、`NFR-03`
- **建議模型分層**：Docstring/掃描 `flash_lite` / `flash`；CI 與 BDD 審查 `pro`（`loop_reviewer`）

---

## 1. Scope (納入範圍)

收斂雙軌求解透明度、稽核日誌可觀測性與輪轉、核心工具 ASD-STE100 Docstring，並建立離線可執行之 BDD / CI 統一驗證管線：

1. **誠實雙軌 (`execution_mode`) 契約全覆蓋**：
   - 統一 `IcepakDriver.extract_artifacts()`（`products/icepak/driver.py`）與所有 `BaseDualTrackDriver` 子類（`aedt`、`aqwa`、`chemkin`、`granta`、`motorcad`、`optics`、`rocky`、`sherlock`、`systems`）及 `workflows/*`，確保一律附帶標準欄位：
     - `execution_mode`: `"native_solver"` | `"benchmark_fallback"` | `"synthetic_mock"`
     - `native_solver_available`: `bool`
     - `result_source`: `"commercial_solver"` | `"internal_benchmark"` | `"synthetic"` | `"unverified"`
     - `backend_notice`: 非商用求解時必附明確不可簽收警語
   - 補齊測試確保任何 `benchmark_fallback` 或 `synthetic_mock` 回傳絕不偽裝為 `"native_solver"`。
2. **可觀測性、日誌輪轉與脫敏 (`core/script_guard.py` & `core/data_sanitizer.py`)**：
   - 為 `logs/script_audit/`（`core/script_guard.py`）建立自動輪轉機制（例如依環境變數 `ANSYS_MCP_AUDIT_MAX_FILES` / `ANSYS_MCP_AUDIT_MAX_DAYS` 保留最近筆數或單檔大小上限，清理歷史 500+ 份堆積日誌之新產物）。
   - 在審計日誌寫入與作業 `summary.json` / 工具錯訊輸出前，經由 `DataSanitizer.sanitize_payload()` / `sanitize_text()` 過濾本機使用者名稱、License Server `port@host` 與金鑰。
   - 新增結構化工具執行計數/延遲可觀測紀錄（寫入受控 `.runtime/` JSONL，不污染 `stdout` JSON-RPC）。
3. **核心工具 Docstring ASD-STE100 合規**：
   - 對 `core` Profile 常駐工具及高頻入口（`tools/connection_tools.py`、`tools/sentinel_tools.py`、`tools/session_manager_tools.py`、`tools/meta_router_tools.py`、`products/icepak/tools.py`）依 ASD-STE100 規範改寫/補齊英文單句描述（主動語態、每句 $\le 20$ 字、無分號、明確前置條件與結果）。
   - 新增自動化測試驗證核心工具 docstring 符合長度、無分號與非空規範。
4. **BDD 測試與 CI 自動化門禁**：
   - 將 `docs/testing/BUSINESS_RULES.md`（P01–P03, D01–D02, M01–M03, C01）與 BMAD 核心驗收條款彙整為可一鍵執行的離線 CI 腳本 `scripts/verification/run_ci_gate.py`（整合 `ruff check`、`check_file_policy.py`、STE-100 / Envelope 契約測試、`pytest -m "not integration"`）與對應 `.github/workflows/ci.yml`（可離線重現）。

---

## 2. Out of Scope (明確排除)

- **不強制開啟** `.github/workflows/ci.yml` 對外推送或執行需真實 ANSYS 授權的 `-m integration` 測試。
- **不改寫** `pyproject.toml` 中既有的歷史技術債豁免（`F401`/`F841`/`F403` 若需清理應另開專責 PR，以免干擾本 Story 驗收焦點）。
- **不更動** `docs/api_inventory/` 受授權限制之本機快照資料。

---

## 3. BDD 驗收條件 (Given-When-Then)

### 情境 1：雙軌與合成執行誠實標記（Rule M03）
- **Given**: 本機無 Icepak、AEDT、Optics、Sherlock 或 Rocky 商用二進位檔。
- **When**: 分別呼叫 `icepak_solve(..., allow_synthetic=True)` 與 `aedt_solve_hfss(...)` / `optics_solve_lumerical_waveguide(...)`。
- **Then**: `icepak_solve` 產物與回傳必含 `execution_mode="synthetic_mock"` 與明確警示；`BaseDualTrackDriver` 工具必含 `execution_mode="benchmark_fallback"`、`native_solver_available=False` 與 `backend_notice`，嚴禁宣稱為商用求解結果。

### 情境 2：稽核日誌自動脫敏與輪轉
- **Given**: 一段待寫入審計日誌的錯誤或腳本輸出包含 `C:\Users\Alice\proj` 與 `1055@192.0.2.10`，且 `logs/script_audit/` 檔案數已達上限 `max_files=5`。
- **When**: 觸發 `check_script()` 寫入審計日誌。
- **Then**: 新日誌內容不得含有明文 `Alice` 或 `192.0.2.10`（已透過 `DataSanitizer` 遮罩），且目錄總檔案數不超過上限 `5`。

### 情境 3：ASD-STE100 核心工具 Docstring 與一鍵 CI 門禁
- **Given**: 核心工具 docstring 與 `scripts/verification/run_ci_gate.py` 已就緒。
- **When**: 於離線環境執行 `.venv\Scripts\python.exe scripts\verification\run_ci_gate.py`。
- **Then**: 腳本依序完成 `ruff check`、`check_file_policy.py`、STE-100 docstring 檢查、Envelope 契約檢查與 `pytest -m "not integration"`，全數通過並回傳 Exit Code `0`。

---

## 4. 客觀驗證指令 (Verification Commands)

於 `d:\Ikaros\ANSYS-unified-MCP` 執行：

```powershell
# 1. 執行雙軌透明度、脫敏與 STE-100 測試
.venv\Scripts\pytest.exe tests\unit\test_dual_track_transparency.py tests\unit\test_data_sanitizer.py tests\unit\test_multi_version_and_readiness.py tests\unit\test_envelope_contract.py

# 2. 執行統一離線 CI 門禁（Ruff + File Policy + Pytest）
.venv\Scripts\python.exe scripts\verification\run_ci_gate.py

# 3. 驗證全套非整合測試綠燈
.venv\Scripts\pytest.exe -m "not integration"
.venv\Scripts\ruff.exe check src tests scripts
```
