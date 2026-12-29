# PyResultExplorer (`ansys-result-explorer-core`)

> 來源：`https://result-explorer.docs.pyansys.com/version/stable/`

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PyResultExplorer（套件名稱 `ansys-result-explorer-core`，模組路徑 `ansys.result_explorer.core`）
- **定位**：Ansys Result Explorer 的 Python client library，用於程式化探索與視覺化結構模擬結果（支援網格檢視、3D 等值圖、圖表、Solver Log、收斂與接觸追蹤器）。
- **適用 ANSYS 版本**：目前穩定版相容於 **Ansys Result Explorer 2026.7.0**（支援 Desktop 版或 Server 版安裝）。
- **環境變數配置（擇一設定）**：
  - Server 版：`ANSYS_RESULT_EXPLORER_SERVER`（指向含 `viz-server` 執行檔的目錄）
  - Desktop 版：`ANSYS_RESULT_EXPLORER_DESKTOP`（指向含 `result-explorer-desktop` 執行檔的目錄）
- **Python 版本相容性**：Python `3.12` 至 `3.14`（Windows、Linux、macOS）。

## 2. 核心依賴套件與安裝指令

- **安裝指令**：
  ```bash
  python -m pip install ansys-result-explorer-core
  ```
- **從 GitHub 原始碼安裝**：
  ```bash
  python -m pip install git+https://github.com/ansys/pyresultexplorer
  ```
- **可選瀏覽器 UI 引擎**：`BrowserType` 支援 `SYSTEM_DEFAULT`、`PLAYWRIGHT_CHROMIUM`、`PLAYWRIGHT_CHROMIUM_HEADLESS`（預設）。

## 3. 最小可行程式碼範例 (MWE)

以下範例萃取自官方 Getting Started 與 User Guide：

```python
from ansys.result_explorer.core import (
    BrowserType,
    Component,
    Field,
    Location,
    PlotDefinition,
    ResultFieldName,
    ResultType,
    ServerLaunchConfig,
    WebLaunchConfig,
    launch_result_explorer,
)

# 啟動新的 Result Explorer session（若已開啟則改用 Client.connect_with_token(token)）
server_config = ServerLaunchConfig(port=5100, num_threads=12)
web_config = WebLaunchConfig(browser_type=BrowserType.SYSTEM_DEFAULT)
rx = launch_result_explorer(server_config, web_config)

# 載入結果檔建立 Solution
solution = rx.create_solution(name="My Solution", file_path="/path/to/result/file.rst")

# 建立位移 3D 等值圖 View
plot_view = solution.create_plot(
    PlotDefinition(
        name="Displacement Y",
        result_type=ResultType.displacement,
        location=Location.nodal,
        fields=[Field(ResultFieldName.displacement, components=[Component.Y])],
        set_ids=[5],
        all_sets=False,
        last_set=False,
    )
)

# 建立 Workspace、分配 View 並批次更新顯示選項
workspace = rx.create_workspace(name="Grid Workspace", rows=2, cols=2)
viewport = workspace.assign_view(view=plot_view, wait=True)

with viewport.update_display_options() as opts:
    opts.show_mesh_edges = True
    opts.show_min_max_labels = True
    opts.result_options.deformation_scale = 2.0

# 儲存截圖
viewport.save_snapshot("displacement_view.png")
```

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 層級 | 關鍵類別 / 方法 | 說明與輸入/輸出 |
| :--- | :--- | :--- |
| 啟動 / 連線 | `launch_result_explorer(server_config, web_config)` / `Client.connect_with_token(token)` | 啟動新實例或以 Base64 connection token 連至既有 Desktop/Server 實例 |
| `Client` | `create_solution(...)`, `create_hps_solution(...)`, `list_solutions()`, `get_solution()`, `delete_solution()` | 管理模擬結果 Solution |
| `Client` | `create_workspace(name, rows, cols)`, `list_workspaces()`, `get_workspace()`, `delete_workspace()`, `import_workspace_from_template()` | 管理 Workspace 與範本 |
| `Client` | `save_session(path)`（`.rxs`）, `open_session()`, `stop()`, `ls()`, `hps_ls()` | Session 存取與檔案系統瀏覽（啟動時預設建立 `"Workspace 1"`） |
| `Solution` | `create_named_selection(models.NamedSelectionCreate(...))` | 依元素/節點 ID 範圍或清單建立 Named Selection |
| `Solution` | `create_plot(PlotDefinition(...))` / `create_chart(ChartDefinition(...))` / `update_*` / `delete_*` | 建立與管理 PlotView / ChartView；支援 `ResultType.user_defined` 搭配伺服器端 DPF `script` |
| `Solution` | `views`, `mesh_view`, `plot_views`, `chart_views`, `logs_view`, `convergence_trackers_view`, `contact_trackers_view`, `get_solver_out_content()` | 存取預定義視圖與 Solver Log（`ViewType.VIEW_TYPE_LOGS`） |
| `Workspace` | `assign_view(view, wait=True)`, `create_viewport(viewport, direction=ViewportDirection.VIEWPORT_DIRECTION_BOTTOM \| RIGHT)`, `delete_viewport()`, `viewport_at(row, column)`, `layout`（含 `grid_shape`, `row_span`, `column_span`） | 管理多視窗網格佈局與視圖指派（`1x1` 至 `3x3` 或自由分割） |
| `Workspace` | `set_sync(camera=True, time_freq=True, legend=True)`, `set_fullscreen_viewport(...)`, `exit_fullscreen()`, `export_as_template(path)`（`.rxwt`） | 同步鏡頭/圖例/時間步、全螢幕控制與範本匯出 |
| `Viewport` | `set_view(view, wait=True)`, `metadata`（如 `ContactTrackersViewportMetadata`：`contact_tracker_names`, `series_names`）, `update_display_options()` (context manager), `save_snapshot(path, settings=...)`, `take_snapshot()` | 顯示選項批次更新（tracker 支援 `active_contact_trackers`, `active_series`, `show_legend`, `show_table`, `split_direction="horizontal"`）與 PNG 截圖匯出 |

### 伺服器端 User-Defined Plot（DPF Filtering）介面

透過 `PlotDefinition(result_type=ResultType.user_defined, location="unused", script=..., custom_options={"Percent Threshold": 50.5})` 注入伺服器端 Python 腳本，該腳本須實作兩個函式：
1. `get_custom_options(simulation: SimulationInterface, context: UserDefinedContext) -> list[CustomOptionDefinition]`
2. `get_custom_plot_data(simulation: SimulationInterface, definition: PlotDefinition, context: UserDefinedContext) -> list[AnnotatedField]`

（官方範例 `013-user-defined-plot` 使用 `dpf.operators.math.norm` → `dpf.operators.min_max.min_max` → `dpf.operators.filter.field_high_pass` → `dpf.operators.scoping.rescope` 篩選位移超過門檻之節點。）

### 核心類別詳細簽名（依官方 `_autosummary` API 頁）

- **`Client(session_id: str, host: str = 'localhost', grpc_port: int = 50000, ca_cert_path: str | Path | None = None, insecure: bool = False, custom_headers: list[tuple[str, str]] | None = None, instance: ResultExplorerInstance | None = None)`**
  - 額外方法：`app_settings()`, `update_app_settings(settings)`, `create_result_provider(name, url)`, `authenticate_result_provider(token, ...)`, `list_result_providers()`, `delete_result_provider(rp)`, `delete_viewport(viewport)`。
  - 屬性：`app_info`, `connection_token`, `default_result_provider`, `instance`, `web_session`, `web_url`。
- **`Solution(pb_obj: Solution, client)`**
  - 常用屬性：`analysis_type`, `physics_type`, `solver_version`, `unit_system`, `distance_unit`, `n_elements`, `n_nodes`, `n_sets`, `n_results`, `time_frequencies`, `time_frequencies_unit`, `available_results`, `available_trackers`, `bodies`, `element_groups`, `named_selections`, `solver_named_selections`, `solver_text_outputs`, `live`, `ready`, `outdated`, `errors`, `warnings`, `cache_plot_data`, `mesh_options`。
- **`PlotDefinition(result_type: ResultType, location: str, name=None, fields=<factory>, average_by_entity=False, as_linear=True, on_skin=True, mesh_scoping=None, named_selection_id=None, set_ids=None, all_sets=False, last_set=True, script=None, custom_options=<factory>, include_displacement=False, shell_position=ShellPosition.top, id=None, creation_time=None, supports_monitoring=None)`**（含 `from_proto()` / `to_proto()`）
- **`ChartDefinition(name: str, supports_monitoring=None, results=<factory>, all_sets=True, set_ids=None, user_defined=False, script=None, plotly_figure=False, mesh_scoping=None, named_selection_id=None, custom_options=<factory>, chunk_size=None, id=None, creation_time=None)`**（含 `from_proto()` / `to_proto()`）
- **`Workspace` 同步屬性**：`sync_camera`, `sync_legend`, `sync_probe_entity`, `sync_probe_location`, `sync_time_freq`；額外方法 `viewport_grid()`、`import_from_template(client, path, ...)`。
- **`Viewport` 額外方法/屬性**：`hide()`, `show()`, `hidden`, `set_size(size)`, `size`, `ready`, `solution_id`, `view`, `view_id`, `display_options`, `metadata`。

### 範例高價值用法摘錄（新增 5 篇）

- **檔案系統與 Solver Log**（`001-query-filesystem.html`）：`rx.ls(path=rst_path.parent, depth=0)` 回傳 `list[models.FSItem]`（`.is_file`, `.name`, `.content`）；`solution.solver_text_outputs` 列出 `solve.out`/`file.err`/`file.gst`/`file.cnd`，搭配 `solution.get_solver_out_content(out_file)` 讀取 XML 收斂資訊。
- **Named Selection 範圍繪圖**（`010-create-plots-on-named-selections.html`）：支援 `models.IdsScoping(range=models.Range(min=23, max=28))` 或 `values=[...]`；建立後透過 `PlotDefinition(..., named_selection_id=ns.id)` 限定繪圖範圍。
- **多時間步動畫與極值**（`011-plot-display-options.html`）：設定 `plot_definition.all_sets = True`、`last_set = False` 並呼叫 `sol.update_plot(plot_definition)`；迴圈切換 `opts.result_options.set_id = tf.set_id` 搭配 `disp_viewport.metadata.active_result.min/max`（`.entity_id`, `.value`, `.position`）與 `take_snapshot()` + `imageio.get_writer("out.gif", mode="I")`。
- **相機視角控制**（`012-camera-position.html`）：`from ansys.result_explorer.core.objects import CameraPosition`；預設視角 `top()`, `bottom()`, `front()`, `back()`, `left()`, `right_view()`（注意命名為 `right_view` 而非 `right`）, `isometric()`；支援鏈式 `.with_zoom(...)`, `.with_translation(*xyz)`, `.rotate_x(deg)`, `.rotate_y(deg)`, `.rotate_z(deg)`。
- **多序列圖表**（`030-create-and-modify-charts.html`）：`ChartResult(result_type=..., location="Nodal", fields=[Field(...)], filters=[Filter.max], shell_position=ShellPosition.all)`；指派進 Viewport 後透過 `opts.series_names` / `opts.chart_names` 查詢名稱，再用 `opts.active_series = opts.series_names[1:2]` 動態篩選序列。

### API Reference 主要分類（依 `api/index.html`）

- **Instance management**：`launch_result_explorer`, `ResultExplorerInstance`, `ServerLaunchConfig`, `WebLaunchConfig`, `BrowserType`, `ResultExplorerServerProcess`, `ResultExplorerWebSession`
- **Client / Solution and views**：`Client`, `Solution`, `ResultType`, `Location`, `ResultFieldName`, `Field`, `Filter`, `ShellPosition`, `Component`, `PlotDefinition`, `ChartResult`, `ChartDefinition`, `View`, `MeshView`, `PlotView`, `ChartView`
- **Workspace and viewports**：`Workspace`, `WorkspaceLayout`, `ViewportPlacement`, `Viewport`, `CameraPosition`, 各類 `*ViewportMetadata` 與 `*DisplayOptions`（`Result`, `Mesh`, `Plot`, `Chart`, `ContactTrackers`, `ConvergenceTrackers`, `Logs`）、例外 `ResultExplorerError`

## 5. 限制、已知坑點或與 IronPython/ACT 的差異

- **安全預設設計（TLS + Token）**：預設所有 Client/Server 通訊皆經 TLS 加密與 Token / Session ID 驗證；若連線至使用自簽憑證的遠端實例，須透過 `Client(..., ca_cert_path=...)` 傳入 CA 憑證路徑。
- **實例生命週期綁定 Client**：使用 `launch_result_explorer()` 啟動的伺服器生命週期與 `Client` 綁定；銷毀 client 時 server 會自動停止。
- **Lazy 計算機制**：呼叫 `create_plot()` / `create_chart()` **不會立即觸發計算**；實際結果資料提取只會在該 View 被指派進 `Viewport` 顯示時發生。
- **顯示選項效能陷阱**：直接指派 `opts.show_mesh_edges = True` 等屬性會逐筆觸發 API call；多項設定務必包在 `with viewport.update_display_options() as opts:` context manager 中批次送出。
- **Python 版本門檻較高**：僅支援 Python `3.12–3.14`，不支援 3.10 / 3.11。
- **授權與環境依賴**：必須安裝並具備授權的 **Ansys Result Explorer 2026.7.0**（並設定 `ANSYS_RESULT_EXPLORER_SERVER` 或 `ANSYS_RESULT_EXPLORER_DESKTOP`）。
- **與 IronPython/ACT 的差異**：完全為外部 CPython 3.12+ gRPC client，與 Mechanical 內嵌 IronPython 2.7 / ACT 不相容。

## 6. 尚未深入的子連結清單（`[待爬]`）與已追蹤連結狀態表

### 已追蹤連結狀態表

| URL | 標籤 | 狀態 |
| :--- | :--- | :--- |
| `https://result-explorer.docs.pyansys.com/version/stable/` | Home (PyResultExplorer) | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/getting_started/index.html` | Getting started | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/user_guide/index.html` | User guide | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/user_guide/solutions-views.html` | Solutions and views | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/user_guide/workspace-viewports.html` | Workspaces and viewports | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/user_guide/security.html` | Security | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/api/index.html` | API reference | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/examples/index.html` | Examples | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/examples/002-workspace-and-views.html` | Example: Workspaces, solutions, and view management | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/examples/003-workspace-layout.html` | Example: Create workspace grid layouts | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/examples/013-user-defined-plot.html` | Example: User-defined plot with DPF filtering | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/examples/020-trackers-viewport-options.html` | Example: Work with contact and convergence trackers | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/examples/050-save-session-and-workspace.html` | Example: Save sessions and workspace templates | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/examples/001-query-filesystem.html` | Example: Query file system | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/examples/010-create-plots-on-named-selections.html` | Example: Plots on named selections | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/examples/011-plot-display-options.html` | Example: Plot display options & animations | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/examples/012-camera-position.html` | Example: Control camera position | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/examples/030-create-and-modify-charts.html` | Example: Create and modify charts | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/api/_autosummary/ansys.result_explorer.core.Client.html` | API: `Client` | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/api/_autosummary/ansys.result_explorer.core.Solution.html` | API: `Solution` | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/api/_autosummary/ansys.result_explorer.core.PlotDefinition.html` | API: `PlotDefinition` | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/api/_autosummary/ansys.result_explorer.core.ChartDefinition.html` | API: `ChartDefinition` | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/api/_autosummary/ansys.result_explorer.core.Workspace.html` | API: `Workspace` | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/api/_autosummary/ansys.result_explorer.core.Viewport.html` | API: `Viewport` | `[已讀]` |
| `https://result-explorer.docs.pyansys.com/version/stable/contribute.html` | Contribute | `[略過-非核心]` |
| `https://result-explorer.docs.pyansys.com/version/stable/changelog.html` | Release notes | `[略過-非核心]` |
| `https://github.com/ansys/pyresultexplorer` | GitHub | `[略過-非核心]` |

### 尚未深入的子連結清單

- （已全部清零，無剩餘 `[待爬]` 項目）
