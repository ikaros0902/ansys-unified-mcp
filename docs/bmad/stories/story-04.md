# Story 04：Persistent Async Queue, License Scheduler & Path Guard

- **優先級**：`P1`
- **對應需求**：`FR-07`、`FR-08`、`FR-09`
- **建議模型分層**：實作 `inherit`；併發/持久化/資安審查 `pro`（`loop_reviewer`）

---

## 1. Scope (納入範圍)

將非同步排程佇列從純記憶體升級為可重啟復原之持久化架構，並完成授權令牌排程與統一檔案路徑邊界防護的實戰接線：

1. **持久化 `SentinelQueue` (`core/sentinel/queue.py`)**：
   - 在作業建立與狀態轉換（`QUEUED` → `RUNNING` → `SOLVED` / `FAILED` / `ABORTED`）時，將 `pid`、命令元資料與狀態原子寫入沙盒 `artifacts/summary.json`（及/或 `resolve_runtime_dir() / "jobs" / "queue_state.db"`）。
   - 於 `SentinelQueue.__init__()` 增加 `_recover_persisted_jobs()`：掃描磁碟既有沙盒，復原 `QUEUED` / `RUNNING` 記錄；若 `pid` 已不存在（利用 `psutil.pid_exists` 與程序啟動時間/名稱核對），自動標記為 `FAILED`（附 `server_restarted_or_process_lost` 原因），避免孤兒作業永久卡在 `RUNNING`。
   - `get_simulation_status()` 與 `abort_simulation_job()` 找不到記憶體快取時，回退查詢磁碟持久化記錄並正確終止存活程序樹。
2. **接線 `TokenBucketScheduler` (`core/jobs/token_bucket_scheduler.py` → `SentinelQueue` / 求解入口)**：
   - 在 `SentinelQueue.submit_simulation_job()` 與高消耗授權工具（`workflow_run_*`、`icepak_solve`、`mechanical_solve_analysis`、`dyna_solve`）執行前，加入可配置之 `TokenBucketScheduler` 預檢（檢查 `human_reserved >= 1` 與 300 秒冷卻期）。
   - 支援測試/無授權環境之明確設定模式（如環境變數或非阻塞預檢），避免未授權時靜默搶佔人類桌面授權。
3. **統一 `PathGuard` (`core/paths.py` & `core/permission_gate.py`)**：
   - 提供單一 `validate_safe_path(path, *, allow_write=False, extra_allowed_roots=None) -> Path` 函式，整合 `PermissionGate` 白名單根目錄、符號連結 `resolve()` 解析、`..` 路徑穿越偵測與系統敏感目錄阻斷。
   - 接線至所有接收外部檔案/目錄字串參數之工具（特別是 `products/icepak/tools.py:49` `icepak_solve(job_dir=...)`、`products/mapdl/`、`products/dyna/`、`tools/sentinel_tools.py`）。

---

## 2. Out of Scope (明確排除)

- **不建置** 跨機分散式遠端 Worker（`docs/architecture/REMOTE_WORKER_AND_DEBUG_SAFETY.md` 之 Stage 4 規範維持設計文件狀態）。
- **不進行** `Sentinel` 輪詢頻率全面改成 OS 級 filesystem watcher（維持穩定可測之執行緒事件與狀態持久化）。
- **不修改** 離線部署腳本與 `pyproject.toml`（屬 Story 05）。

---

## 3. BDD 驗收條件 (Given-When-Then)

### 情境 1：MCP Server 重啟後仍可查詢與清理既有作業
- **Given**: 透過 `SentinelQueue.submit_simulation_job()` 提交一個執行中作業（寫入真實 `pid` 與 `summary.json`）。
- **When**: 銷毀舊 `SentinelQueue` 實例並新建一個全新 `SentinelQueue(job_manager=...)`（模擬進程重啟）；分別測試「目標 PID 仍存活」與「目標 PID 已終止」兩種情況。
- **Then**: 若 PID 已終止，新佇列 `get_simulation_status(job_id)` 必須準確回傳非 `RUNNING` 之失敗/中斷狀態（不回傳未知或永久卡在 `RUNNING`）；若 PID 仍存活，狀態維持可追蹤且 `abort_simulation_job()` 可成功終止該進程。

### 情境 2：人類授權緩衝不足時阻止 Agent 搶佔
- **Given**: `TokenBucketScheduler` 設定某特徵 `total_tokens=2`、`used_tokens=1`、`human_reserved=1`（剩餘可用人類緩衝為 0）。
- **When**: Agent 呼叫 `submit_simulation_job()` 請求 1 個該特徵授權 token。
- **Then**: 排程器必須攔截提交並回傳 `LicenseUnavailableError`（工具層轉為 `{"ok": False, "error": ...}`），確保 `human_reserved` 不被侵佔。

### 情境 3：統一 `PathGuard` 攔截路徑穿越與未授權寫入
- **Given**: 呼叫端傳入 `job_dir="../../Windows/System32/evil"` 或指向允許根目錄外之系統路徑。
- **When**: 呼叫 `icepak_solve(job_dir=...)` 或 `validate_safe_path(..., allow_write=True)`。
- **Then**: `PathGuard` 必須在建立任何目錄或檔案前立即拒絕並回傳安全錯誤，磁碟上不得建立目標路徑。

---

## 4. 客觀驗證指令 (Verification Commands)

於 `d:\Ikaros\ANSYS-unified-MCP` 執行：

```powershell
# 1. 執行作業管理、授權排程、哨兵佇列與金絲雀測試
.venv\Scripts\pytest.exe tests\unit\test_job_manager.py tests\unit\test_token_bucket_scheduler.py tests\unit\test_permission_gate.py tests\canary\test_canary_license_starvation.py tests\adversarial\test_sentinel_watchdog_adversarial.py

# 2. 靜態檢查確認 core/jobs 與 core/sentinel 與 icepak/tools.py 零錯誤
.venv\Scripts\ruff.exe check src\ansys_unified_mcp\core\jobs src\ansys_unified_mcp\core\sentinel src\ansys_unified_mcp\core\paths.py src\ansys_unified_mcp\core\permission_gate.py src\ansys_unified_mcp\products\icepak\tools.py
```
