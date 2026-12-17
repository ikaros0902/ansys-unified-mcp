# Story 02：Icepak Contract, ACT UTF-8 & Runtime Guard Wiring

- **優先級**：`P0`
- **對應需求**：`FR-02`、`FR-03`、`FR-04` / `NFR-02`
- **建議模型分層**：實作 `inherit` / `flash`；安全閘門與 ACT 審查 `pro`（`loop_reviewer`）

---

## 1. Scope (納入範圍)

修復 Icepak 工具與驅動層的參數/簽名斷裂、強制 ACT/IronPython 純 ASCII 編碼護欄，並將執行期安全閘門統一接線至所有產品執行入口：

1. **Icepak 契約對齊 (`products/icepak/tools.py` & `products/icepak/driver.py`)**：
   - 統一參數鍵名：將 `tools.py:53-57` 傳給 `driver.prepare_job()` 的字典鍵修正為 `ambient_temperature_c` 與 `convection_coeff_w_m2k`（與 `driver.py:84-86` 一致），並透過 Pydantic/TypedDict Schema 約束。
   - 修正 `tools.py:59` 呼叫：`driver.build_command(script_path)`（而非錯誤的 `driver.build_command(job_path, script_path)`）。
   - 為 `icepak_solve` 新增顯式 `allow_synthetic: bool = False` 參數並捕獲 `SolverDriverError`，失敗時以 `shared.error_envelope` 回傳可讀錯誤，禁止未處理例外崩潰。
2. **ACT / IronPython UTF-8 與純 ASCII 門禁**：
   - 檢查並補齊 `src/ansys_unified_mcp/products/mechanical/plugins/mechanical_socket_listener.py`、`material_assignment_engine.py`、`rm_joint_creator.py`、`products/geometry/spaceclaim_scripts/*.ironpy`、`products/workbench/scripts/*.wbjn` 及 `scripts/deploy/act_plugins/*.py` 之純 ASCII 規範；`StreamWriter` 寫檔顯式指定 `System.Text.UTF8Encoding(False)`（無 BOM UTF-8）或純 ASCII。
   - 在發送腳本給 Mechanical / SpaceClaim / Workbench 執行前，於執行前閘門增加非 ASCII 字元檢核（`ord(ch) > 127` 時阻斷或回傳明確錯誤）。
3. **Runtime Guard 統一接線 (`core/security_middleware.py` 新建與全域串接)**：
   - 建立統一 `core/security_middleware.py`，串接：
     1. `check_script(..., block_gui_popups=...)`（`core/script_guard.py`）
     2. `PermissionGate`（`core/permission_gate.py`）
     3. `InteractiveDesktopGuard.ensure_safe_execution()` / 環境注入（`core/jobs/interactive_desktop_guard.py`）
   - 將此中介接線至 `mechanical/facade.py`、`workbench/facade.py`、`geometry/facade.py`、`fluent/facade.py`、`mapdl/facade.py`、`dyna/facade.py`、`icepak/tools.py` 等所有腳本與執行檔入口。

---

## 2. Out of Scope (明確排除)

- **不進行** >1,000 行大檔案（`geometry/call_dispatch.py`、`workbench/tools.py`、`geometry/simplify_heatsink.py`）的 MVC 結構拆分（屬 Story 03）。
- **不實作** `IcepakDriver._build_real_script()` 的真實商業 Icepak CFD 求解邏輯（保持明確 `SolverDriverError` 未實作提示）。
- **不改寫** `SentinelQueue` 磁碟持久化與 `TokenBucketScheduler`（屬 Story 04）。

---

## 3. BDD 驗收條件 (Given-When-Then)

### 情境 1：Icepak 工具參數與驅動契約完全一致
- **Given**: 本機未安裝真實 Icepak 執行檔。
- **When**: 以 `ambient_temp_c=35.0`、`h_coeff=25.0`、`dry_run=True`、`allow_synthetic=True` 呼叫 `icepak_solve()`。
- **Then**: 生成之 `icepak_batch.py` 必須精確反映 `Ambient: 35.0 C` 與 `h: 25.0 W/m^2-K`（不得落回預設 `25.0` / `20.0`），`command` 陣列首項為 Python 直譯器、第二項為 `script_path`，且回傳 `ok=True`。
- **When**: 同環境下以 `allow_synthetic=False` 呼叫 `icepak_solve()`。
- **Then**: 回傳合法扁平信封 `{"ok": False, "error": ...}`，不應拋出未捕獲 `SolverDriverError`。

### 情境 2：IronPython / ACT 腳本攔截非 ASCII 字元
- **Given**: 一段傳入 Mechanical 或 SpaceClaim `run_script` 的腳本含有中文註解或全形字元（`ord(ch) > 127`）。
- **When**: 執行 `check_script()` 或經由統一 `SecurityMiddleware` 提交。
- **Then**: 嚴格模式下必須標記不安全並回傳明確 ASCII 規範錯誤訊息，阻止送入 IronPython 宿主。

### 情境 3：Session 0 阻斷與 `InteractiveDesktopGuard` 接線生效
- **Given**: 執行環境模擬 Windows Session 0（或 `InteractiveDesktopGuard` 回報非互動式會話），嘗試執行 `GUI_DEPENDENT_BINARIES`（如 `ansysedt.exe` / `runwb2.exe` / `ansyswbu.exe`）且未提供無頭靜默旗標。
- **When**: 經由產品驅動或工具呼叫啟動程序。
- **Then**: `InteractiveDesktopGuard` 必須攔截並拋出/轉換為具修復指引的錯誤信封，或在允許無頭執行時自動注入 `MANDATORY_ENV_VARS`。

---

## 4. 客觀驗證指令 (Verification Commands)

於 `d:\Ikaros\ANSYS-unified-MCP` 執行：

```powershell
# 1. 檢查所有 ACT / IronPython / WBJN 腳本純 ASCII 合規
.venv\Scripts\python.exe scripts\maintenance\check_file_policy.py --check ascii src\ansys_unified_mcp\products\mechanical\plugins src\ansys_unified_mcp\products\geometry\spaceclaim_scripts src\ansys_unified_mcp\products\workbench\scripts scripts\deploy\act_plugins

# 2. 執行 Icepak、ScriptGuard、PermissionGate、DesktopGuard 與 Envelope 測試
.venv\Scripts\pytest.exe tests\adversarial\test_icepak_empirical_challenge.py tests\unit\test_script_guard.py tests\unit\test_permission_gate.py tests\unit\test_interactive_desktop_guard.py tests\unit\test_envelope_contract.py

# 3. 驗證 Ruff 靜態檢查零錯誤
.venv\Scripts\ruff.exe check src\ansys_unified_mcp\products\icepak src\ansys_unified_mcp\core\script_guard.py src\ansys_unified_mcp\core\permission_gate.py src\ansys_unified_mcp\core\security_middleware.py
```
