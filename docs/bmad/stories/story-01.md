# Story 01：Public IP & Hardcoded Path Cleanup

- **優先級**：`P0`
- **對應需求**：`FR-01` / `NFR-01`
- **建議模型分層**：實作 `flash` / `inherit`；獨立審查 `pro`（`loop_reviewer`）

---

## 1. Scope (納入範圍)

清理程式碼、測試、ACT 插件與追蹤文件中的機器專屬路徑、內網 UNC 路徑與非 RFC 5737 測試 IP，並擴充 `scripts/maintenance/check_file_policy.py` 納入 IP / UNC 掃描規則：

1. **UNC 與使用者路徑移除**：
   - `src/ansys_unified_mcp/products/mechanical/plugins/material_assignment_engine.py:32` 與 `rm_joint_creator.py:16`：移除寫死之 `\\Twtrkei017\e\Structure_shared_folder\03. Team member\Ikaros\Test_ACT_usage_rate`，改由環境變數（例如 `ANSYS_MCP_ACT_USAGE_LOG_DIR`）讀取，未設定時安全略過遠端寫入或落至本地臨時目錄。
   - `docs/examples/pcb_warpage/AUTOMATION_LOG.md:98,113,123`：將 `C:\Users\Ming\...` 與 `D:\Ikaros\ANSYS-unified-MCP\...` 替換為 `%USERPROFILE%`、`%LOCALAPPDATA%` 與 `<REPO_ROOT>`。
   - `tests/adversarial/test_mechanical_canaries.py:43`：移除硬編碼 `C:\Users\Ming\.gemini\...`，改為從環境變數或相對 fixture 取得路徑，找不到時明確 `pytest.skip()` 或使用 repo 內對應測試腳本。
   - `agents/skills/geometry-meshing/ansys-spaceclaim/scripts/classify_and_group_engine.ironpy:3`：移除註解中 `D:\Ikaros\ACT_Test\...` 專屬絕對路徑來源標註。
2. **測試與自測 IP 規範化**：
   - `src/ansys_unified_mcp/core/data_sanitizer.py:773`（`__main__` 測試範例 `"27000@192.168.1.50"`）、`tests/unit/test_connection_manager.py:94-95`（`192.168.1.100`）、`tests/unit/test_data_sanitizer.py:232,235`（`10.200.1.50`）改用 RFC 5737 保留文件網段（`192.0.2.x`、`198.51.100.x`、`203.0.113.x`）。
3. **政策檢查器增強**：
   - 更新 `scripts/maintenance/check_file_policy.py` 新增 `unc-path` 與 `ip-leak`（允許 `127.0.0.1`、`0.0.0.0` 及 RFC 5737 `192.0.2.0/24`、`198.51.100.0/24`、`203.0.113.0/24`，標記真實私有/公網 IP 與 UNC `\\server\share`）。
   - 於 `tests/unit/test_check_file_policy.py` 補齊對應測試。

---

## 2. Out of Scope (明確排除)

- **不修改** `docs/api_inventory/*.json`（屬獨立本機快照產物，受 `docs/maintenance/PUBLICATION_REVIEW.md` 管控，禁止推送公開庫）。
- **不改寫** Git 歷史紀錄或刪除 `docs/reviews/` 歷史稽核報告中的證據引用。
- **不動及** `src/ansys_unified_mcp/core/data_sanitizer.py` 核心遮罩正則邏輯（僅更新 `__main__` 範例字串，除非測試失敗）。

---

## 3. BDD 驗收條件 (Given-When-Then)

### 情境 1：ACT 插件不再依賴特定內網 UNC 路徑
- **Given**: 目標主機無法存取 `\\Twtrkei017\...` 且未設定 `ANSYS_MCP_USAGE_LOG_DIR`。
- **When**: 執行 `material_assignment_engine.py` 與 `rm_joint_creator.py` 的 `log_usage()` 函式。
- **Then**: 函式不得包含 `\\Twtrkei017` 字串；未設定外部路徑時應安全降級或靜默跳過，不得產生未捕獲例外。

### 情境 2：全庫路徑與 IP 政策掃描零違規
- **Given**: 已清理所有 `src/`、`scripts/`、`tests/`（不含刻意測試遮罩行為的 `test_data_sanitizer` 合成樣本白名單）與 `docs/examples/` 中的本機絕對路徑與非 RFC 5737 IP。
- **When**: 對目標目錄執行 `scripts/maintenance/check_file_policy.py --check abs-path`、`--check unc-path` 與 `--check ip-leak`。
- **Then**: 所有指令皆回傳 Exit Code `0`，且輸出 0 項違規。

### 情境 3：金絲雀與單元測試在任意機器可執行
- **Given**: 測試環境不存在 `C:\Users\Ming` 或 `D:\Ikaros` 目錄。
- **When**: 執行 `pytest tests/unit/test_check_file_policy.py tests/unit/test_data_sanitizer.py tests/unit/test_connection_manager.py tests/adversarial/test_mechanical_canaries.py`。
- **Then**: 測試不得因寫死的本機使用者路徑失敗，且 Exit Code 為 `0`。

---

## 4. 客觀驗證指令 (Verification Commands)

於 `d:\Ikaros\ANSYS-unified-MCP` 執行：

```powershell
# 1. 檢查檔案政策工具新舊檢查通過
.venv\Scripts\python.exe scripts\maintenance\check_file_policy.py --check abs-path src\ansys_unified_mcp scripts
.venv\Scripts\python.exe scripts\maintenance\check_file_policy.py --check unc-path src\ansys_unified_mcp scripts
.venv\Scripts\python.exe scripts\maintenance\check_file_policy.py --check ip-leak src\ansys_unified_mcp scripts

# 2. 靜態掃描確認無殘留 UNC 與個人目錄路徑
.venv\Scripts\python.exe -c "import pathlib, re, sys; hits=[]; [hits.append(f'{p}') for p in pathlib.Path('src').rglob('*.py') if re.search(r'Twtrkei017|Ming_python|C:\\\\Users\\\\Ming', p.read_text(encoding='utf-8', errors='ignore'))]; print(hits); sys.exit(1 if hits else 0)"

# 3. 執行相關測試
.venv\Scripts\pytest.exe tests\unit\test_check_file_policy.py tests\unit\test_data_sanitizer.py tests\unit\test_connection_manager.py tests\adversarial\test_mechanical_canaries.py
.venv\Scripts\ruff.exe check src\ansys_unified_mcp\core\data_sanitizer.py scripts\maintenance\check_file_policy.py tests\unit\test_check_file_policy.py
```
