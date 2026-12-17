# Story 05：Offline uv/Wheelhouse & Dependency Alignment

- **優先級**：`P2`
- **對應需求**：`FR-10` / `NFR-04`
- **建議模型分層**：實作 `flash` / `inherit`；環境相容性審查 `pro`（`loop_reviewer`）

---

## 1. Scope (納入範圍)

打通內網氣隙/離線環境之 `uv` 與 Wheelhouse 可複製安裝流程，並對齊專案各處 Python 版本與依賴聲明口徑：

1. **離線 Wheelhouse 打包與安裝機制**：
   - 新增 `scripts/maintenance/build_wheelhouse.ps1`（或跨平台 Python 輔助腳本）：基於 `uv.lock`（`uv export --frozen --no-hashes` 或 `uv pip download`）將基礎與指定 extra（`standard` / `dev` / `all`）套件下載至指定 `wheelhouse/` 目錄並產出 manifest（記錄檔名、版本、SHA-256）。
   - 更新 `scripts/maintenance/setup.ps1`：新增 `-OfflineWheelhouse <Path>` 與 `-UseUv` 參數；當指定離線目錄時，強制以 `--no-index --find-links <Path>` 安裝（支援 `uv pip install --offline` 與 `pip install --no-index --find-links` 雙軌），完全不對 PyPI 發起網路請求。
   - 更新 `.gitignore` 確保大型 `wheelhouse/` 二進位目錄不誤入 Git 版控。
2. **Python 版本與依賴矩陣口徑對齊**：
   - 對齊 `pyproject.toml`（目前 `requires-python = ">=3.10"`、`[tool.ruff] target-version = "py312"`）、`docs/testing/TEST_INFRA.md:31`（目前仍寫「要求 Python 3.12 或更新版本」）、`docs/deployment/DEPLOYMENT_SOP.md` 與 `scripts/maintenance/preflight_env_check.py`。
   - 明確區分「自研核心運行最低門檻（`>=3.10`）」與「官方 `pyansys 2027.1.0b3 [mcp]` 試點環境（`>=3.12`，獨立 venv）」，消除文件矛盾。
   - 補齊遺漏之 runtime 依賴聲明：檢查 `src/ansys_unified_mcp/core/permission_gate.py:21` 使用 `import yaml`（`PyYAML`），確認 `pyproject.toml` `[project.dependencies]` 已顯式納入 `pyyaml`（避免最小化 `minimal` 安裝時 `ModuleNotFoundError`）。

---

## 2. Out of Scope (明確排除)

- **不提交** `.whl` 二進位壓縮檔至 Git 儲存庫。
- **不升級** `uv.lock` 中已鎖定之 `ansys-*-core` 主版本（僅補齊遺漏之直接依賴聲明與離線安裝通路，避免同時更動 SDK 基準）。
- **不修改** `src/ansys_unified_mcp/products/` 業務邏輯（屬 Story 02–04/06）。

---

## 3. BDD 驗收條件 (Given-When-Then)

### 情境 1：無遺漏之核心直接依賴聲明
- **Given**: 於乾淨虛擬環境僅執行 `pip install --no-deps` 或最小化依賴 `[project.dependencies]`（對應 `setup.ps1 -InstallProfile minimal`）。
- **When**: 匯入 `ansys_unified_mcp.core.permission_gate` 與 `ansys_unified_mcp.__main__`。
- **Then**: 不得出現 `ModuleNotFoundError: No module named 'yaml'` 或其他未聲明之第三方套件錯誤。

### 情境 2：離線 Wheelhouse 安裝不依賴外部網路
- **Given**: 預先透過 `build_wheelhouse` 建置包含 `minimal` + `dev` 套件之本機 `wheelhouse/` 目錄。
- **When**: 在斷網狀態（或 `setup.ps1 -OfflineWheelhouse <dir> -InstallProfile minimal` / `uv pip install --offline --no-index --find-links <dir>`）下執行安裝到全新暫存 venv。
- **Then**: 安裝 Exit Code 為 `0`，且可成功執行 `python -c "import ansys_unified_mcp; print(ansys_unified_mcp.__version__)"`。

### 情境 3：版本口徑文件與設定檔一致
- **Given**: 已修正 `pyproject.toml`、`docs/testing/TEST_INFRA.md` 與 `scripts/maintenance/preflight_env_check.py`。
- **When**: 執行 `preflight_env_check.py` 與讀取文件版本章節。
- **Then**: `TEST_INFRA.md` 與 `pyproject.toml` 均一致標明核心要求 `>=3.10`（及官方試點獨立 `>=3.12` 說明），無互相衝突之版本聲明。

---

## 4. 客觀驗證指令 (Verification Commands)

於 `d:\Ikaros\ANSYS-unified-MCP` 執行：

```powershell
# 1. 驗證 pyproject.toml 與 uv.lock 一致性
uv lock --check

# 2. 驗證聲明依賴與 AST 實際 import 之第三方套件無遺漏（檢查 pyyaml 等核心依賴）
.venv\Scripts\python.exe -c "import tomllib, pathlib; d=tomllib.loads(pathlib.Path('pyproject.toml').read_text(encoding='utf-8')); deps=[x.split('>')[0].split('<')[0].split('=')[0].lower() for x in d['project']['dependencies']]; assert any('yaml' in x for x in deps), f'Missing pyyaml in {deps}'; print('Core deps OK:', deps)"

# 3. 驗證離線 setup.ps1 語法與參數解析無誤（Dry-run / Help 檢查）
powershell -NoProfile -Command "Get-Help .\scripts\maintenance\setup.ps1 -Full | Out-Null; if ($?) { exit 0 } else { exit 1 }"

# 4. 執行環境前置檢查與核心匯入測試
.venv\Scripts\python.exe scripts\maintenance\preflight_env_check.py
.venv\Scripts\pytest.exe tests\unit\test_multi_version_and_readiness.py
```
