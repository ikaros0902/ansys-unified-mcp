# Story 03：MVC Split of >1000-line Modules & Import Side-Effects

- **優先級**：`P1`
- **對應需求**：`FR-05`、`FR-06` / `NFR-01`、`NFR-03`、`NFR-04`
- **建議模型分層**：實作 `inherit`；架構邊界設計與審查 `pro`（`loop_reviewer`）

---

## 1. Scope (納入範圍)

將超過 1,000 行之單體模組依 MVC 分層拆分為單一職責檔案（目標單檔 $\le 600$ 行），消除 `products/` 對 `bridges/` 的直接跨層依賴與模組匯入副作用：

1. **拆分 `products/geometry/call_dispatch.py`（1,573 行）**：
   - 拆分為：
     - `products/geometry/schemas.py`（`GEOMETRY_TOOLS` InputSchema 定義）
     - `products/geometry/dispatch_primitives.py`（基礎建體、草圖、布林與查詢分派）
     - `products/geometry/dispatch_simplification.py`（RAM / Heatsink / Defeature / BGA / Midsurface 分派）
   - `products/geometry/call_dispatch.py` 僅保留對外入口與相容轉接（< 300 行），移除檔案內 `logging.basicConfig()`（L25）。
2. **拆分 `products/workbench/tools.py`（1,229 行）**：
   - 拆分為：
     - `products/workbench/tools_live.py`（PyWorkbench live gRPC/session 工具）
     - `products/workbench/tools_batch.py`（RunWB2 批次作業工具）
     - `products/workbench/tools_legacy_bridge.py`（file-IPC 橋接工具，透過 `bridges/transport.py` 公開介面而非直接匯入 `bridges/workbench_filequeue.py` 十餘個私有 `_` 符號）
   - `products/workbench/tools.py` 作為統一匯出聚合層。
3. **拆分 `products/geometry/simplify_heatsink.py`（1,211 行）**：
   - 拆分為：
     - `products/geometry/heatsink_features.py`（平面/垂直壁/Y 軸圓柱與鎖孔特徵萃取）
     - `products/geometry/heatsink_builder.py`（底板/鰭片等效矩形建構、等效密度計算與結果格式化）
   - `products/geometry/simplify_heatsink.py` 保留公開入口與 `__all__` 完整向後相容。
4. **消除匯入副作用 (Import Side-Effects) 與跨層耦合**：
   - `bridges/connection_manager.py:290`：移除頂層立即實例化副作用，改採延遲代理 `get_connection_manager()`（保留相容代理物件，避免匯入時即觸發 `config` 初始化或磁碟讀取）。
   - `products/fluent/call_dispatch.py:28` 與 `products/geometry/call_dispatch.py:25`：移除模組頂層 `logging.basicConfig()`，統一僅在 `__main__.py` 入口設定日誌。
   - 收斂 `products/*/facade.py` 對 `bridges.connection_manager` 的直接匯入，改透過 `core/sessions.py` 或 `core/connection_service.py` 抽象介面取得連線探測能力。

---

## 2. Out of Scope (明確排除)

- **不變更** 任何對外 `@mcp.tool()` 工具名稱與 `GEOMETRY_TOOLS` 工具名稱（維持 100% `TOOL_REGISTRY` 相容）。
- **不改動** `SentinelQueue` 持久化或 `TokenBucketScheduler`（屬 Story 04）。
- **不修改** `pyproject.toml` 依賴矩陣（屬 Story 05）。

---

## 3. BDD 驗收條件 (Given-When-Then)

### 情境 1：單體模組拆分後行數達標且無行為退化
- **Given**: `geometry/call_dispatch.py`、`workbench/tools.py`、`geometry/simplify_heatsink.py` 完成 MVC 拆分。
- **When**: 統計 `src/ansys_unified_mcp/products/` 下所有 `.py` 檔案行數，並執行工具註冊與信封契約測試。
- **Then**: 三個目標檔案皆降至 $\le 600$ 行，且全 `src/ansys_unified_mcp/products/` 無新增 $> 800$ 行之新檔；`TOOL_REGISTRY` 與 `GEOMETRY_TOOLS` 工具數量與名稱 100% 不變。

### 情境 2：匯入模組不產生副作用
- **Given**: 全新 Python 子行程，未呼叫 `main()` 與 `logging.basicConfig()`。
- **When**: 執行 `import ansys_unified_mcp.products.geometry.call_dispatch` 與 `import ansys_unified_mcp.bridges.connection_manager`。
- **Then**: `logging.getLogger().handlers` 不得被暗中附加新 handler（無 `basicConfig` 副作用），且未觸發 TCP port 掃描或磁碟檔案寫入。

### 情境 3：多執行緒併發與相容匯入路徑正常
- **Given**: 既有測試使用 `from ansys_unified_mcp.products.geometry.simplify_heatsink import _geom_simplify_heatsink` 或 `from ansys_unified_mcp.bridges.connection_manager import connection_manager`。
- **When**: 執行 `test_m1_import_permutation_stress.py`、`test_envelope_contract.py` 與 `test_batch_geometry.py`。
- **Then**: 所有舊有匯入與呼叫路徑全數通過，Exit Code 為 `0`。

---

## 4. 客觀驗證指令 (Verification Commands)

於 `d:\Ikaros\ANSYS-unified-MCP` 執行：

```powershell
# 1. 檢查所有 products/ .py 行數上限
.venv\Scripts\python.exe -c "import pathlib, sys; over=[f'{p}:{len(p.read_text(encoding=\"utf-8\").splitlines())}' for p in pathlib.Path('src/ansys_unified_mcp/products').rglob('*.py') if len(p.read_text(encoding='utf-8').splitlines())>600 and 'plugins' not in str(p)]; print(over); sys.exit(1 if over else 0)"

# 2. 檢查 module top-level logging.basicConfig() 殘留（僅允許 __main__.py 與 workers/base_worker.py）
.venv\Scripts\python.exe -c "import pathlib, sys; bad=[str(p) for p in pathlib.Path('src/ansys_unified_mcp/products').rglob('*.py') if 'logging.basicConfig(' in p.read_text(encoding='utf-8', errors='ignore')]; print(bad); sys.exit(1 if bad else 0)"

# 3. 驗證無匯入副作用
.venv\Scripts\python.exe -c "import logging, sys; import ansys_unified_mcp.products.geometry.call_dispatch; assert len(logging.getLogger().handlers) == 0, logging.getLogger().handlers"

# 4. 執行測試與 Ruff
.venv\Scripts\pytest.exe tests\unit\test_envelope_contract.py tests\unit\test_connection_manager.py tests\adversarial\test_m1_import_permutation_stress.py tests\integration\test_batch_geometry.py -m "not integration"
.venv\Scripts\ruff.exe check src\ansys_unified_mcp\products\geometry src\ansys_unified_mcp\products\workbench src\ansys_unified_mcp\bridges
```
