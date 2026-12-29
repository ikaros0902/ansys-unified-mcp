# PyAnsys Geometry (`ansys-geometry-core`)

> 官方文件：`https://geometry.docs.pyansys.com/version/stable/`  
> 官方 MCP 擴充：`https://geometry-mcp.docs.pyansys.com/`（套件 `ansys-geometry-mcp`，具官方 `MCP` 徽章）  
> 交叉參考：`D:\ANSYS_DOC\Documentation_clean\SpaceClaim_Documentation.md`（Discovery SpaceClaim 2026 R1）

---

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PyAnsys Geometry（套件名稱：`ansys-geometry-core`）
- **定位**：Ansys Geometry Service（支援 Ansys Geometry Service Docker/Standalone、Ansys Discovery、Ansys SpaceClaim）的 Python gRPC 客戶端函式庫。
- **Python 版本需求**：官方文件 (`getting_started/installation.html`) 載明支援 **Python 3.12 以上**（offline wheelhouse 範例涵蓋 Python 3.12 至 3.15；舊版 Python 已不再支援）。
- **ANSYS 產品版本相容矩陣**（取自 `getting_started/compatibility.html`）：

| PyAnsys Geometry 版本 | Ansys 產品版本 | 說明 |
| :--- | :--- | :--- |
| `0.2.X` | `23R2` | 早期版本 |
| `0.3.X` | `23R2` (partially) | 部分支援 23R2 |
| `0.4.X` | `24R1` onward | 支援 Geometry Service (dockerized / standalone)、Discovery、SpaceClaim |
| `0.5.X` 及後續 | `24R1` onward | 導入 `@min_backend_version` 前後相容機制；呼叫不支援的 method 會拋出 `GeometryRuntimeError` 並提示最低後端版本 |

- **安全連線版本需求**（取自 `user_guide/connection.html`）：
  - `mTLS`、`UDS`、`WNUA` 僅自 **Ansys 24R2** 起提供（部分版本需特定 Service Pack）。
  - 自 **Ansys 26R1** 起，安全連線開箱即用（免額外 Service Pack）。
  - 低於 **24R2** 必須使用 `transport_mode="insecure"`。
- **官方 MCP 整合（`ansys-geometry-mcp`）**：
  - 建構於 `ansys-common-mcp` 與 `ansys-geometry-core` 之上，Python 需求為 **3.12+**（官方 `getting_started` 載明 3.12 or later，前版文件亦提 3.12–3.14），註冊 CLI 入口 `pyansys-geometry-mcp = "ansys.geometry.mcp.__main__:main"`。
  - 支援兩種傳輸：`stdio`（預設，`python -m ansys.geometry.mcp`）與 `http`（`python -m ansys.geometry.mcp --transport http`，預設監聽 `http://127.0.0.1:8080/mcp`，支援 `--http-host`、`--http-port`、`--http-path`、`--cors-origins`、`--mode`、`--log-level`）；可整合於 GitHub Copilot（`.vscode/mcp.json` / `.mcp.json`）與 Gemini CLI（`.gemini/settings.json`，使用 `httpUrl` 或 `command`/`args` 搭配 `"trust": true`）。
  - 官方提示暴露工具含 `run_python` 與 `run_iron_python`，且 **HTTP 模式不提供驗證機制**，具任意程式碼執行風險，切勿將 `--http-host` 綁定至其他主機可達介面。

---

## 2. 核心依賴套件與安裝指令

### 核心相依套件（`getting_started/installation.html`）
- `ansys-api-discovery`：Protobuf/gRPC 產生的介面碼
- `NumPy`：數值陣列操作
- `Pint`：物理單位管理（`UNITS`、`Quantity`）
- `PyVista`：互動式 3D 繪圖
- `SciPy`：幾何轉換

### 安裝指令
```bash
# 更新 pip
python -m pip install -U pip

# 標準安裝（PyPI）
python -m pip install ansys-geometry-core

# 使用 uv
uv add ansys-geometry-core

# 選用 extras：graphics (PyVista, VTK, pygltflib) 或 all (含 graphics 與 Docker 支援)
pip install "ansys-geometry-core[graphics]"
pip install "ansys-geometry-core[all]"
uv add "ansys-geometry-core[graphics]"
uv add "ansys-geometry-core[all]"

# Conda
conda install -c conda-forge ansys-geometry-core

# 離線 Wheelhouse（範例：v0.18.5 / Python 3.12）
unzip ansys_geometry_core-v0.18.5-all-wheelhouse-ubuntu-3.12.zip wheelhouse
pip install ansys-geometry-core -f wheelhouse --no-index --upgrade --ignore-installed

# 開發模式安裝
git clone https://github.com/ansys/pyansys-geometry
cd pyansys-geometry
pip install -e .

# 官方 MCP server
pip install ansys-geometry-mcp
```

### 支援後端執行模式（`getting_started/index.html`）
1. **Docker containers**（官方首選高效能模式）
2. **Local service**（本機啟動 Discovery / SpaceClaim / Geometry Service）
3. **Remote service**（透過 PIM 連線遠端）
4. **Existing service**（連線至既有本機或遠端實例，預設 `localhost:50051`）

---

## 3. 最小可行程式碼範例 (MWE)

### MWE 1：建立設計、2D 草圖、拉伸實體並匯出 SCDOCX（`user_guide/designer.html`）
```python
from pint import Quantity
from ansys.geometry.core import Modeler
from ansys.geometry.core.math import Point2D
from ansys.geometry.core.misc import UNITS
from ansys.geometry.core.sketch import Sketch

# 連線至既有 Geometry service（0.14+ 必須指定 transport_mode）
modeler = Modeler(host="localhost", port=50051, transport_mode="wnua")  # Windows 本機預設

# 建立草圖並繪製圓形（明確帶單位）
sketch = Sketch()
sketch.circle(Point2D([10, 10], UNITS.mm), Quantity(10, UNITS.mm))

# 建立 Design（頂層容器）並拉伸為實體 Body
design = modeler.create_design("MyDesign")
body = design.extrude_sketch("Cylinder", sketch, Quantity(10, UNITS.mm))

# 匯出為 .scdocx
path = design.export_to_scdocx("path/to")
modeler.close()
```

### MWE 2：匯入 STEP → 建立 Named Selections → 匯出 PMDB 給 Mechanical（`examples/04_applied/04_mechanical_named_selections.html`）
```python
from ansys.geometry.core import launch_modeler

modeler = launch_modeler()
design = modeler.open_file("twoCars.stp")

# 展開巢狀元件樹並取得所有 Body
design.tree_print()
all_bodies = design.get_all_bodies()

for i, body in enumerate(all_bodies):
    design.create_named_selection(f"Part_{i + 1}", bodies=[body])

design.create_named_selection("All_Parts", bodies=all_bodies)

# 跨平台推薦格式：PMDB 保留 Named Selections
pmdb_path = design.export_to_pmdb()
modeler.close()
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 呼叫鏈 | 輸入參數 | 回傳 / 效果 |
| :--- | :--- | :--- |
| `launch_modeler(transport_mode=..., certs_dir=..., uds_dir=..., uds_id=...)` | 連線模式（`mtls` / `uds` / `wnua` / `insecure`；`launch_modeler` 可省略並自動決定） | 啟動並回傳 `Modeler` 實例 |
| `Modeler(host=..., port=..., transport_mode=...)` | `host`, `port`, `transport_mode`（`0.14+` 必填，除非提供 `channel`） | 連線至既有服務並回傳 `Modeler` |
| `Modeler.create_design(name)` | `name: str` | 建立並回傳 `Design`（繼承自 `Component`） |
| `Modeler.open_file(path)` | 幾何檔案路徑（如 `.stp` / `.scdocx`） | 開啟並回傳 `Design` |
| `Sketch(plane).circle(center, radius)` | `Point2D`（含單位）、`Quantity` | 在草圖平面新增圓形；支援 `.plot()` |
| `Design.extrude_sketch(name, sketch, distance)` | 名稱、`Sketch`、`Quantity` | 拉伸產生並回傳 `Body` |
| `Design.tree_print()` | 無 | 印出元件／實體階層樹狀結構 |
| `Design.get_all_bodies()` | 無 | 遞迴取得所有巢狀 `Component` 內的 `Body` 清單 |
| `Design.create_named_selection(name, bodies=[...])` | 名稱、`bodies` / faces / edges / vertices | 建立 Named Selection，供 PMDB 傳遞至 Mechanical |
| `Design.export_to_scdocx(dir)` / `Design.export_to_pmdb(path, options=...)` | 目錄或路徑、`PMDBExportOptions` | 匯出 `.scdocx` 或 `.pmdb`；`PMDBExportOptions` 可篩選 `process_solid_bodies`、`process_surface_bodies`、`named_selection` 與 `target_application`（`PARTMGR` / `DESIGNMODELER` / `FLUENTMESHING` / `AIM` / `SPACECLAIM`） |
| `modeler.measurement_tools.min_distance_between_objects(obj1, obj2)` | `Body` / `Face` / `Edge`（Face/Edge 需 **25R2+**） | 回傳 `Gap` 物件（含 `.distance`） |
| `modeler.prepare_tools.extract_volume_from_faces(sealing_faces, inside_faces)` | 封口面、內表面清單 | 抽取流場內體積並回傳新建 `Body` 清單（另有 `extract_volume_from_edge_loops()`） |
| `modeler.prepare_tools.remove_rounds(round_faces)` | 圓角面清單 | 移除圓角/倒圓特徵並回傳 `bool` |
| `modeler.prepare_tools.share_topology(bodies, geometry_imprint=False)` | `Body` 清單、`geometry_imprint` | 共享拓樸（設 `True` 啟用 Parasolid 幾何壓印加速多實體/球柱模型）；另有 `enhanced_share_topology()` |
| `modeler.prepare_tools.create_box_enclosure(...)` / `create_sphere_enclosure(...)` | 目標體、各方向間隙、`EnclosureOptions(subtract_bodies=True)` | 建立外流域包圍盒／球體 |
| `modeler.prepare_tools.detect_sweepable_bodies(bodies, get_source_target_faces=False)` | `Body` 清單 | 偵測可掃掠體積並可回傳 source/target 面（另有 `detect_helixes()`） |
| `modeler.repair_tools.find_*(bodies)` / `find_and_fix_*(bodies)` | `Body` 清單（短邊含門檻） | 支援 `split_edges`、`extra_edges`、`inexact_edges`、`short_edges`、`duplicate_faces`、`missing_faces`、`small_faces`、`stitch_faces`；各 problem 物件支援 `.fix()` |
| `modeler.repair_tools.inspect_geometry(bodies)` / `repair_geometry(bodies)` | `Body` 清單 | 全盤檢視幾何缺陷（依 body 回傳 `issues`）與一鍵自動修復 |
| `modeler.create_selection_builder()` | 無 | 回傳 `SelectionBuilder`（例：`sb.faces.get_all_faces().filter_faces_by_edge_count(3,4).filter_faces_by_area(...)`，支援 `&`、`-` 集合運算及 `GeometryPlotter.plot(design, highlight=final_faces)`） |
| `Modeler.close()` | 無 | 關閉 Geometry service 連線 |

**全局執行期旗標（`user_guide/global_settings.html`，皆位於 `ansys.geometry.core` 頂層，預設皆為 `False`）**：
- `ENABLE_RUNTIME_TYPECHECKING`：啟用 `beartype` 裝飾器與 `check_*` 執行期型別檢查（開發/測試開啟，正式管線保持關閉）。
- `USE_SERVICE_COLORS`：繪圖時向後端查詢實體顏色。
- `DISABLE_ACTIVE_DESIGN_CHECK`：跳過已關閉 Design 檢查以減少批次開銷。
- `USE_TRACKER_TO_UPDATE_DESIGN`：布林運算後僅依伺服器 tracker 增量更新（需 **2026R1+**）。

**基礎幾何常數與草圖雙風格（`user_guide/primitives.html`, `user_guide/shapes.html`）**：
- 預設基準值：`LENGTH_ACCURACY=1e-8`、`ANGLE_ACCURACY=1e-6`、`DEFAULT_UNITS.LENGTH=meter`、`DEFAULT_UNITS.ANGLE=radian`。
- `Plane(origin, x_vec, y_vec)` 定義 2D 草圖基準面（預設 XY）；`Sketch` 支援 Functional-style（鏈式延續前一段終點並可用 `.get("tag")` 取得）與 Direct API（獨立指定座標建立幾何元素）。
- 應用範例（`02_naca_fluent.html`、`03_ahmed_body_fluent.html`）展示：建立外流域與 BOI 後，透過 `face.normal()` 或 `face.point(0.5, 0.5)` 座標排序自動分派 inlet/outlet/wall/symmetry Named Selections，再匯出 `.pmdb`。

**階層物件模型**（`user_guide/designer.html`）：
`Design`（繼承 `Component`） → `Component`（可巢狀） → `Body` / `CoordinateSystem` / `DatumPlane` / `DesignPoint`；`Design` 同時持有 `Material` 與 `NamedSelection`。

---

## 5. 限制、已知坑點或與 IronPython/ACT/SpaceClaim 的差異

1. **強制 `transport_mode` 參數**：自 **PyAnsys Geometry 0.14** 起，直接實例化 `Modeler()` 必須提供 `transport_mode`（`mtls` / `uds` / `wnua` / `insecure`），只有明確傳入 `channel` 時才可省略。
2. **Stale Reference（過期參考）警告**：官方 `user_guide/designer.html` 明確提醒，應透過 `design.bodies`、`design.named_selections` 等屬性即時讀取最新狀態，**避免把回傳清單存成變數後在設計更新完繼續沿用**。
3. **跨 OS 安全傳輸限制**：
   - `UDS`（Unix Domain Sockets）僅支援 **Linux** 本機服務（Linux 預設）。
   - `WNUA`（Windows Named User Authentication）僅支援 **Windows** 本機服務（Windows 預設）。
   - `mTLS` 為遠端連線預設；**Ansys 24R2 以前**不支援安全連線。
4. **單位處理差異（關鍵）**：
   - **SpaceClaim 內建 IronPython Scripting**：`SpaceClaim_Documentation.md`（§4.11.2.9）明載腳本預設長度單位為 **Meters**（例如填入 `0.02` 設為 Length 後顯示 `20mm`）。
   - **PyAnsys Geometry (CPython)**：透過 `Pint`（`UNITS.mm` / `UNITS.m` / `Quantity`）顯式攜帶單位，大幅降低單位誤用風險。
5. **與 SpaceClaim 腳本重播與 ID 的差異（交叉參考 `SpaceClaim_Documentation.md` §4.11.2.5 / §4.11.2.8）**：
   - SpaceClaim 重播腳本會從頭重建模型並重新指派所有 entity ID，官方警告**不可對個別 part 宣告下游 Mechanical 設計參數**；必須在腳本內建立 **Named Selections**，再讓 Mechanical 以 Named Selection 進行 scoping。
   - 若於 SpaceClaim 錄製外部 CAD 匯入（NX/Creo/CATIA/Inventor/DesignModeler）以產生 persistent ID map，腳本會變成 **binary 格式**，只能在 SpaceClaim 內編輯；PyAnsys Geometry 則為純文字 CPython 腳本，可直接納入 Git 版控，並透過 `PMDB`（`export_to_pmdb()`）將 Named Selections 無損傳給 Mechanical（`GeometryImportPreferences.ProcessNamedSelections = True`）。
6. **PMDB 為推薦跨平台介面**：在 Linux/Windows 之間將幾何與 Named Selections 傳給 Ansys Mechanical 時，官方範例推薦使用 `PMDB` 而非直接依賴 `.scdocx`。
7. **Global Settings 與工具坑點**：
   - `USE_SERVICE_COLORS = True` 會強制所有 `plot()` 使用 `merge=False`（無法在網格合併後保留單體顏色）並自動記錄效能警告。
   - `DISABLE_ACTIVE_DESIGN_CHECK = True` 若誤操作已關閉的 design，將直接拋出未處理的 gRPC 錯誤。
   - `RepairTools` 修復短邊等問題時，即便所有 `problem.fix()` 都回傳 `success=True`，單次修復仍可能留下部分未解決區域（官方範例 12 個修復後仍剩 8 個），自動化腳本應搭配重查與重試邏輯。
   - `MeasurementTools.min_distance_between_objects()` 對 `Face` 與 `Edge` 測量需要 **Ansys 25R2+** 後端。
   - `ansys-geometry-mcp` 的 HTTP 模式無內建身份驗證，切勿對外暴露連接埠。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 尚未深入的子連結（`[待爬]`）
- 本檔案 Phase 2 列管之 `[待爬]` 核心子連結已於本次續爬全數處理完畢（僅 `examples/05_tools/` 目錄本身 HTTP 404，已改讀其底下 4 個實際工具頁）。

### 已追蹤連結狀態表

| 層級 | URL | 狀態 | 備註 |
| :--- | :--- | :--- | :--- |
| L0 | `https://geometry.docs.pyansys.com/version/stable/` | `[已讀]` | 入口索引頁，HTTP 200 |
| L1 | `https://geometry.docs.pyansys.com/version/stable/_sources/index.rst.txt` | `[已讀]` | 結構化目錄 |
| L1 | `https://geometry.docs.pyansys.com/version/stable/getting_started/index.html` | `[已讀]` | 安裝與執行模式總覽 |
| L1 | `https://geometry.docs.pyansys.com/version/stable/user_guide/index.html` | `[已讀]` | 使用者指南入口與基礎草圖範例 |
| L1 | `https://geometry.docs.pyansys.com/version/stable/examples.html` | `[已讀]` | 範例索引（101/Sketching/Modeling/Applied/Tools） |
| L1 | `https://geometry.docs.pyansys.com/version/stable/api/index.html` | `[已讀]` | 首次 503，重試後成功（226 chars 索引） |
| L2 | `https://geometry.docs.pyansys.com/version/stable/getting_started/compatibility.html` | `[已讀]` | ANSYS 版本相容性矩陣 |
| L2 | `https://geometry.docs.pyansys.com/version/stable/getting_started/installation.html` | `[已讀]` | Python 3.12+、依賴、extras、offline wheelhouse |
| L2 | `https://geometry.docs.pyansys.com/version/stable/user_guide/connection.html` | `[已讀]` | `transport_mode` 必填與 mTLS/UDS/WNUA |
| L2 | `https://geometry.docs.pyansys.com/version/stable/user_guide/designer.html` | `[已讀]` | `Design`/`Component`/`Body` 階層與 stale 警告 |
| L2 | `https://geometry.docs.pyansys.com/version/stable/user_guide/primitives.html` | `[已讀]` | 精度/單位預設常數、`Plane` 與 `Accuracy`/`Measurements` |
| L2 | `https://geometry.docs.pyansys.com/version/stable/user_guide/shapes.html` | `[已讀]` | `Sketch` Functional-style 與 Direct API |
| L2 | `https://geometry.docs.pyansys.com/version/stable/user_guide/global_settings.html` | `[已讀]` | 4 個頂層布林旗標與 2026R1+ tracker 說明 |
| L2 | `https://geometry.docs.pyansys.com/version/stable/examples/04_applied/02_naca_fluent.html` | `[已讀]` | NACA 6412 流場包圍、法向分類 NS 與 PMDB 匯出 |
| L2 | `https://geometry.docs.pyansys.com/version/stable/examples/04_applied/03_ahmed_body_fluent.html` | `[已讀]` | Ahmed Body 20° 傾斜、BOI、`face_identifier` 與 PMDB 匯出 |
| L2 | `https://geometry.docs.pyansys.com/version/stable/examples/04_applied/04_mechanical_named_selections.html` | `[已讀]` | STEP → Named Selections → PMDB → PyMechanical |
| L2 | `https://geometry.docs.pyansys.com/version/stable/examples/04_applied/05_pmdb_export_options.html` | `[已讀]` | `PMDBExportOptions` 篩選與 `PMDBTargetApplication` |
| L2 | `https://geometry.docs.pyansys.com/version/stable/examples/05_tools/` | `[讀取失敗]` | 目錄 URL HTTP 404，已改讀下方 4 個實際子頁 |
| L2 | `https://geometry.docs.pyansys.com/version/stable/examples/05_tools/measurement_tools.html` | `[已讀]` | `min_distance_between_objects`（Face/Edge 需 25R2+） |
| L2 | `https://geometry.docs.pyansys.com/version/stable/examples/05_tools/prepare_tools.html` | `[已讀]` | 流場抽取、remove_rounds、share_topology、enclosure、sweepable |
| L2 | `https://geometry.docs.pyansys.com/version/stable/examples/05_tools/repair_tools.html` | `[已讀]` | 8 類缺陷偵測修復、`find_and_fix_*`、`inspect_geometry`/`repair_geometry` |
| L2 | `https://geometry.docs.pyansys.com/version/stable/examples/05_tools/selection_highlight.html` | `[已讀]` | `SelectionBuilder` 篩選集合運算與 `highlight` 繪圖 |
| L1 | `https://geometry-mcp.docs.pyansys.com/` | `[已讀]` | 導覽首頁，已續讀下方 `getting_started`/`user_guide` |
| L2 | `https://geometry-mcp.docs.pyansys.com/version/stable/getting_started/index.html` | `[已讀]` | Python 3.12+、stdio/HTTP、Copilot/Gemini 設定與安全警告 |
| L2 | `https://geometry-mcp.docs.pyansys.com/version/stable/user_guide/index.html` | `[已讀]` | MCP 執行環境與支援後端模式 |
| L2 | `https://geometry-mcp.docs.pyansys.com/version/stable/api/index.html` | `[已讀]` | 僅 171 chars 索引頁 |
| L2 | `https://geometry.docs.pyansys.com/version/stable/getting_started/docker/index.html` | `[略過-非核心]` | 已抓檔，聚焦核心 API 未展開 Docker 細項 |
| L2 | `https://geometry.docs.pyansys.com/version/stable/getting_started/local/index.html` | `[略過-非核心]` | 已抓檔，聚焦核心 API |
| L2 | `https://geometry.docs.pyansys.com/version/stable/getting_started/remote/index.html` | `[略過-非核心]` | 已抓檔，聚焦核心 API |
| L2 | `https://geometry.docs.pyansys.com/version/stable/getting_started/existing/index.html` | `[略過-非核心]` | 已抓檔，聚焦核心 API |
| L2 | `https://geometry.docs.pyansys.com/version/stable/getting_started/faq.html` | `[略過-非核心]` | 已抓檔 |
| L2 | `https://geometry.docs.pyansys.com/version/stable/api/ansys/geometry/core/modeler/index.html` | `[已讀]` | 僅 370 chars 導覽頁 |
| L1 | `https://geometry.docs.pyansys.com/version/stable/contributing.html` | `[略過-非核心]` | 開發貢獻指南 |
| L1 | `https://geometry.docs.pyansys.com/version/stable/assets.html` | `[略過-非核心]` | 資源下載頁 |
| L1 | `https://geometry.docs.pyansys.com/version/stable/changelog.html` | `[略過-非核心]` | 未深讀 |
