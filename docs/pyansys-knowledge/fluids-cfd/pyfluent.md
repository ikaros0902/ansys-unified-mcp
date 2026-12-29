# PyFluent (`ansys-fluent-core`) — 官方具 ✨ MCP 徽章

> 資料來源：https://fluent.docs.pyansys.com/version/stable/（文件版本 **0.45.0**，抓取方式：`curl.exe -sL`）

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

| 項目 | 官方規格 |
| :--- | :--- |
| **套件名稱** | `ansys-fluent-core`（PyFluent） |
| **文件版本** | `0.45.0` |
| **官方定位** | 透過 gRPC / Python API 自動化、客製化並串接 Ansys Fluent CFD 工作流（前處理網格、求解設定、監控、結果萃取）；官方專案索引具 `✨ MCP` 徽章。 |
| **支援 ANSYS Fluent 版本** | 每個 PyFluent 發行版支援當時官方支援的 Fluent 版本。**`PyFluent 0.37` 為最後支援 2024 R2 以前版本的發行版**；更新版本不支援早於 2024 R2 之 Fluent。 |
| **授權限制** | **不支援 Fluent Pro license**。需具備合法授權之 Ansys Fluent。 |
| **Python 版本** | Python **3.12 – 3.14** |
| **作業系統** | Windows、macOS、Linux |
| **安裝路徑偵測** | 透過 `AWP_ROOT<ver>` 環境變數（例：`AWP_ROOT252`）；Windows 由安裝程式自動設定，Linux 需手動 `export AWP_ROOT252=/usr/ansys_inc/v252`。 |

---

## 2. 核心依賴套件與安裝指令

### 使用者安裝
```bash
# 建議使用虛擬環境
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate

python -m pip install ansys-fluent-core
```

### 開發者安裝（含 API 自動生成）
```bash
git clone https://github.com/ansys/pyfluent.git
cd pyfluent
pip install pip -U
pip install -e .
python codegen/allapigen.py   # 需本機授權 Fluent 環境；加 -v 顯示輸出路徑
```

### 延伸配套套件
- `pyfluent-parametric`：Fluent 參數化工作流。
- `pyfluent-visualization`（`ansys-fluent-visualization`）：基於 PyVista 與 Matplotlib 的後處理與視覺化。
- `jupyterlab-lsp` + `python-lsp-server`：改善 JupyterLab 靜態型別自動補全（避免 gRPC 動態查詢逾時）。
- `ansys.units.Quantity`：單位物件支援。

---

## 3. 最小可行程式碼範例 (MWE)

改編自官方範例 [mixing_elbow_settings_api.html](https://fluent.docs.pyansys.com/version/stable/examples/00-fluent/mixing_elbow_settings_api.html)：

```python
import os
import ansys.fluent.core as pyfluent
from ansys.fluent.core import examples

# 下載範例網格
import_file_name = examples.download_file(
    "mixing_elbow.msh.h5",
    "pyfluent/mixing_elbow",
    save_path=os.getcwd(),
)

# 啟動雙精度求解器（2 核）
solver_session = pyfluent.launch_fluent(
    precision="double",
    processor_count=2,
    mode="solver",
)
print(solver_session.get_fluent_version())

# 讀入網格並檢查品質（確保無負體積）
solver_session.settings.file.read_case(file_name=import_file_name)
solver_session.settings.mesh.check()

# 啟用能量方程與設定邊界條件
solver_session.settings.setup.models.energy.enabled.set_state(True)
solver_session.settings.setup.materials.database.copy_by_name(
    type="fluid", name="water-liquid"
)
solver_session.settings.setup.cell_zone_conditions.fluid[
    "elbow-fluid"
].general.material.set_state("water-liquid")

cold_inlet = solver_session.settings.setup.boundary_conditions.velocity_inlet["cold-inlet"]
cold_inlet.momentum.velocity_magnitude.value.set_state(0.4)
cold_inlet.turbulence.turbulence_specification.set_state("Intensity and Hydraulic Diameter")
cold_inlet.turbulence.turbulent_intensity.set_state(0.05)
cold_inlet.turbulence.hydraulic_diameter.set_state("4 [in]")
cold_inlet.thermal.temperature.value.set_state(293.15)

# 初始化並求解
solver_session.settings.solution.initialization.hybrid_initialize()
solver_session.settings.solution.run_calculation.iterate(iter_count=150)

# 結束工作階段
solver_session.exit()
```

### TUI Journal 轉 Python 與錄製
```python
from ansys.fluent.core import Solver

solver_session = Solver.from_install(journal_file_names="journal.jou", topy=True)
solver_session.exit()

# 即時錄製 Python journal
solver_session.journal.start(file_name="pyfluent_journal.py")
# ...互動或腳本操作...
solver_session.journal.stop()
```

### Resilient Mode（自動 Checkpoint / Rollback / Undo-Redo / Failover）
```python
from ansys.fluent.core import Solver
from ansys.fluent.core.resilient import PoolConfig, ResilientConfig

solver = Solver.from_install(
    resilient_mode=True,
    resilient_config=ResilientConfig(pool=PoolConfig(size=2)),  # 1 active + 1 warm standby
)
solver.resilient.checkpoint("initialized")
solver.settings.setup.models.viscous.model.set_state("laminar")
solver.resilient.undo()
solver.resilient.redo()
solver.resilient.rollback("initialized")
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 呼叫鏈 | 說明 / 輸入輸出 |
| :--- | :--- |
| `pyfluent.launch_fluent(precision, processor_count, mode)` / `Solver.from_install(...)` | 啟動本機 Fluent 服務，回傳 `Solver` / `Meshing` session（支援 `resilient_mode`、`journal_file_names`、`topy`）。 |
| `ansys.fluent.core.execution.using(session)` | Context manager：於 `with` 區塊內將指定 session 設為 active，允許頂層 settings 物件省略 `settings_source`。 |
| `ansys.fluent.core.config` | 執行期組態物件，例如 `config.container_mount_target`（預設 `'/home/container/workdir'`）。 |
| `session.settings.file.read_case(file_name)` → `session.settings.mesh.check()` | 讀入 `.msh.h5`/`.cas.h5` 並檢查網格品質。 |
| `session.settings.setup.models.energy.enabled.set_state(bool)` | Settings API 標準讀寫（`.get_state()` / `.set_state()` / `.state_with_units()` / `.as_quantity()` / `.allowed_values()` / `.print_state()`）。 |
| `session.settings.solution.initialization.hybrid_initialize()` → `.run_calculation.iterate(iter_count=...)` | 初始化並執行疊代計算。 |
| `session.settings.solution.report_definitions.flux[name]` → `.compute(report_defs=[...])` | 定義與計算通量報表（如 `mass_flow_rate`）。 |
| `session.settings.results.graphics.vector[name]` → `.display()` / `.picture.save_picture(file_name)` | 無頭模式建立向量圖並輸出 PNG。 |
| `session.resilient` (`checkpoint`, `rollback`, `undo`, `redo`, `wait_for_standbys`, `on_event`, `disable`) | Resilient mode 控制介面；`EventKind` 含 `CHECKPOINT`, `ROLLBACK`, `UNDO`, `REDO`, `FAILOVER`。 |
| `session.journal.start(file_name)` → `.stop()` | 錄製 Fluent Python journal。 |
| `session.exit()` | 關閉 Fluent 服務（Resilient pool 模式下會關閉整個 pool）。 |

---

## 5. 限制、已知坑點或與 IronPython/ACT/GUI 腳本的差異

1. **授權與版本斷層**：官方明示不支援 Fluent Pro license；`PyFluent 0.37` 後不再支援早於 2024 R2 的 Fluent。
2. **UDF 不能用 Python 寫**：PyFluent 僅自動化工作流，不取代 C 語言撰寫的 UDF（可用 settings object 編譯並載入 UDF）。
3. **單位系統差異（Settings vs. TUI）**：PyFluent Settings API 預設採 **SI 單位**（或使用 `ansys.units.Quantity`）；但 **TUI 指令仍使用 Fluent 當下設定的顯示單位**（例如設為 `mm` 就必須傳 `mm`）。
4. **JupyterLab 自動補全逾時坑點**：預設動態補全會透過 gRPC 查詢 Fluent server，速度慢且常逾時；建議安裝 `jupyterlab-lsp` 與 `python-lsp-server`。
5. **Resilient Mode 適用範圍與成本**：
   - 僅適用於 PyFluent 透過 **gRPC** 啟動的 **solver** session；不適用於 attach 既有 session、meshing session 或 REST (`HttpSolver`) session。
   - `undo()`/`redo()` 僅追蹤 settings 寫入，且每次寫入多一次 server round trip；整個 settings tree 的批次寫入不可 undo。
   - Failover warm standby 會同步執行 `iterate()` 等求解指令，每台 standby 消耗與 active 等量的計算時間。
   - 容器模式下，`CheckpointConfig.directory` 必須填寫**容器內路徑**且該目錄須預先存在。
6. **已棄用 API（重點節錄）**：
   - `BaseSession.scheme_eval` (0.32) → 改用 `BaseSession.scheme`；`SchemeEval.scheme_eval` → `SchemeEval.eval`。
   - `BaseSession.health_check` (0.32) / `is_server_healthy` (0.38) → 改用 `BaseSession.is_active`。
   - `BaseSession.field_info` / `field_data` / `field_data_streaming` (0.20.dev9) → 改用 `session.fields.*`。
   - `Transaction.add_surfaces_request` / `add_scalar_fields_request` / `add_vector_fields_request` / `add_pathlines_fields_request` → 改用 `Transaction.add_requests`。
   - `configure_container_dict` 的 `timeout` (0.34.dev0) → 改用 `launch_fluent` 的 `start_timeout`。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 已追蹤連結狀態表

| 狀態 | URL | 備註 |
| :---: | :--- | :--- |
| `[已讀]` | `https://fluent.docs.pyansys.com/version/stable/` | 首頁、版本 `0.45.0` 與授權/相容性警示 |
| `[已讀]` | `https://fluent.docs.pyansys.com/version/stable/getting_started/getting_started_contents.html` | Getting started 目錄 |
| `[已讀]` | `https://fluent.docs.pyansys.com/version/stable/getting_started/installation.html` | 安裝指令、Python 3.12–3.14、`AWP_ROOT` |
| `[已讀]` | `https://fluent.docs.pyansys.com/version/stable/getting_started/faqs.html` | UDF 差異、JupyterLab LSP 設定 |
| `[已讀]` | `https://fluent.docs.pyansys.com/version/stable/user_guide/user_guide_contents.html` | User guide 目錄 |
| `[已讀]` | `https://fluent.docs.pyansys.com/version/stable/user_guide/session/session_contents.html` | Session 章節目錄 |
| `[已讀]` | `https://fluent.docs.pyansys.com/version/stable/user_guide/meshing.html` | Meshing workflows（已抓檔） |
| `[已讀]` | `https://fluent.docs.pyansys.com/version/stable/user_guide/convert_journal.html` | TUI Journal 轉 Python 與錄製 |
| `[已讀]` | `https://fluent.docs.pyansys.com/version/stable/user_guide/resilient_mode.html` | Checkpoint/Rollback/Undo/Failover |
| `[已讀]` | `https://fluent.docs.pyansys.com/version/stable/user_guide/config_variables.html` | `config` 執行期變數 |
| `[已讀]` | `https://fluent.docs.pyansys.com/version/stable/user_guide/units.html` | `Quantity` 與 SI/TUI 單位差異 |
| `[已讀]` | `https://fluent.docs.pyansys.com/version/stable/api/api_contents.html` | API reference 總覽 |
| `[已讀]` | `https://fluent.docs.pyansys.com/version/stable/api/execution/execution_contents.html` | `execution` 套件與 `using(session)` |
| `[已讀]` | `https://fluent.docs.pyansys.com/version/stable/examples/index.html` | Examples 目錄（31 項） |
| `[已讀]` | `https://fluent.docs.pyansys.com/version/stable/examples/00-fluent/mixing_elbow_settings_api.html` | 完整 MWE 範例 |
| `[已讀]` | `https://fluent.docs.pyansys.com/version/stable/deprecated_apis.html` | 棄用 API 對照表 |
| `[已讀]` | `https://fluent.docs.pyansys.com/version/stable/changelog.html` | Release notes（已抓檔） |
| `[略過-非核心]` | `https://fluent.docs.pyansys.com/version/stable/contributing/contributing_contents.html` | 貢獻指南 |
| `[略過-非核心]` | `https://fluent.docs.pyansys.com/version/stable/_sources/index.rst.txt` | RST 原始檔 |

### 尚未深入的子連結清單（`[待爬]`）
- `[待爬]` `https://fluent.docs.pyansys.com/version/stable/api/solver/_autosummary/settings/root.html`（Solver settings 完整樹狀 API 細目）
- `[待爬]` `https://fluent.docs.pyansys.com/version/stable/api/meshing/meshing_workflow.html`（Meshing workflow API 細目）
