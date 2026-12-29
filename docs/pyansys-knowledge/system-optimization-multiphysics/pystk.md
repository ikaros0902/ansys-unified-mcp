# PySTK (`ansys-stk-core` / `PySTK`)

> **官方文件**：<https://stk.docs.pyansys.com/version/stable/>（文件版本 `0.4.0` — **Alpha**）

---

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

| 項目 | 官方明載內容 |
| --- | --- |
| 專案名稱 | PySTK（Ansys Systems Tool Kit® 次世代 Python API） |
| 官方文件版本 | `0.4.0`（官方明載為 **alpha release**） |
| Python 版本相容性 | Python `3.11` 或更高版本（遠端 gRPC API 另需 `grpcio` 與 `protobuf`） |
| 作業系統與環境支援 | Windows 本地（STK Desktop 或 STK Engine）、Linux 本地（STK Engine）、Windows Docker container、Linux Docker container |

**官方版本相容性對照表（`getting-started/prerequisites.html`）**：

| Ansys Release | STK Release | PySTK Release |
| --- | --- | --- |
| `2025r1` | `12.10` | `0.1.2` |
| `2025r1.2` | `12.10.1` | `0.1.3` |
| `2025r2` | `13.0.0` | `0.2.0` |
| `2025r2.2` | `13.0.1` | `0.2.1` |
| `2026r1` | `13.1` | `0.3.1` |
| `2027r1` | `13.2` | `0.4.0` |

---

## 2. 核心依賴套件與安裝指令

- **本機前置條件**：
  - Python `3.11+`
  - 已授權安裝之 Ansys STK Desktop（僅 Windows）或 STK Engine（Windows / Linux）
  - 若使用遠端 gRPC API：
    ```bash
    pip install grpcio protobuf
    ```
- **套件安裝指令（Windows / Linux 本地相同）**：
  - **PyPI 安裝**：
    ```bash
    python -m pip install "ansys-stk==0.4.0"
    ```
  - **Wheel 安裝**（`ansys_stk-0.4.0-py3-none-any.whl`，1.99 MB，SHA-256 `0a142d155bf2b2da2ad5f9bbbdd4bf5208f65c006e8382917d283fbf2bf70149`）：
    ```bash
    python -m pip install ansys_stk-0.4.0-py3-none-any.whl
    ```
  - **Source 安裝**（`ansys_stk-0.4.0.tar.gz`，1.89 MB，SHA-256 `8b3dc9c8edf4ef54f158ce2b22db82805814774567aaa4da0d8a95b2322e56ac`）：
    ```bash
    python -m pip install ansys_stk-0.4.0.tar.gz
    ```
  - **Extra 選用群組（支援 PyPI 或離線 wheelhouse `--find-links wheelhouse`）**：
    - `ansys-stk[all]`：`[core,extensions,grpc,jupyter,migration]`
    - `ansys-stk[core]`：核心套件
    - `ansys-stk[extensions]`：`matplotlib==3.11.2`, `pandas>=2.3.1`
    - `ansys-stk[grpc]`：`grpcio>=1.73.1`, `protobuf>=6.31.1`
    - `ansys-stk[jupyter]`：`jupyter-rfb>=1.0.2`, `numpy>=2.3.2`, `pillow>=11.3.0`, `sidecar>=0.7.0`, `simplejpeg>=1.8.2`
    - `ansys-stk[migration]`：`libcst>=1.8.2`
  - **離線 Wheelhouse 安裝（Windows / Ubuntu，Python 3.11–3.14 皆有對應壓縮包，見 `artifacts.html`）**：
    ```bash
    unzip <wheelhouse.zip> -d wheelhouse
    python -m pip install --find-links wheelhouse ansys-stk[all]
    ```
  - **驗證安裝**：
    ```python
    from ansys.stk.core.stkengine import STKEngine
    stk = STKEngine.start_application(no_graphics=True)
    print(f"STK version is {stk.version}")  # STK version is 13.2.0
    ```
- **Docker Container 安裝重點**：
  - **Linux Container**：需 `Docker Compose >= 2.36.2`（支援 Bake 與 `additional_contexts`）；從 `support.agi.com/downloads` 下載 STK Engine Linux artifacts 置於 `stk-engine/distributions/`，`docker compose build stk-python3.<minor>`，設定 `ANSYSLMD_LICENSE_FILE="<PORT>@<LICENSE_SERVER_IP>"`，容器內安裝 `python -m pip install -e /home/stk/pystk[tests,doc,visualization]`。
  - **Windows Container**：同樣置入 Windows STK Engine artifacts（若需 Code500 ephemeris 匯出，需複製 `AgAsCode500.dll`），建置順序：`docker compose build stk --build-arg agreeToLicense=yes` → `stk-pybase` → `stk-python3.<minor>`。

---

## 3. 最小可行程式碼範例 (MWE)

萃取自官方範例 `examples/facility-to-satellite-access.html`：啟動 STK Engine、建立情境、地面站、感測器、範圍限制與 SGP4 衛星：

```python
import pathlib
from ansys.stk.core.stkengine import STKEngine
from ansys.stk.core.stkobjects import (
    STKObjectType,
    SensorPattern,
    AccessConstraintType,
    PropagatorType,
)

# 1. 啟動 STK Engine
stk = STKEngine.start_application(no_graphics=False)
print(f"Using {stk.version}")

# 2. 建立情境與時間範圍
root = stk.new_object_root()
root.new_scenario("SatelliteAccessScenario")
scenario = root.current_scenario
scenario.set_time_period("5 Jun 2022", "6 Jun 2022")
root.rewind()

# 3. 建立地面站並設定經緯高（先將單位切換為 deg）
facility = scenario.children.new(STKObjectType.FACILITY, "Philadelphia")
root.units_preferences.item("LatitudeUnit").set_current_unit("deg")
root.units_preferences.item("LongitudeUnit").set_current_unit("deg")
facility.position.assign_planetodetic(39.95, -75.16, 0)

# 4. 加入 Complex Conic 感測器與最大距離 40 km 限制
sensor = facility.children.new(STKObjectType.SENSOR, "MySensor")
sensor.set_pattern_type(SensorPattern.COMPLEX_CONIC)
sensor.common_tasks.set_pattern_complex_conic(50, 90, 0, 90)
range_constraint = sensor.access_constraints.add_constraint(AccessConstraintType.RANGE)
range_constraint.enable_maximum = True
range_constraint.maximum = 40

# 5. 加入 SGP4 衛星並自 TLE 檔傳播軌道
satellite = scenario.children.new(STKObjectType.SATELLITE, "MySatellite")
satellite.set_propagator_type(PropagatorType.SGP4)
tle_file = pathlib.Path("data") / "iss_5Jun2022.tle"
satellite.propagator.common_tasks.add_segments_from_file("25544", str(tle_file.resolve()))
satellite.propagator.propagate()
```

*(選用)* 在 Jupyter 環境可透過 `ansys.stk.core.experimental.jupyterwidgets.GlobeWidget(root, 640, 480).show()` 顯示 3D 地球儀視窗。

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

**核心套件結構（`ansys.stk`）**：
- `ansys.stk.core`：核心子套件包含 `stkengine`, `stkobjects`, `stkrfchannelmodeler`, `utilities`, `experimental`；子模組包含 `analysis_workbench`, `graphics`, `stkdesktop`, `stkruntime`, `stkutil`, `stkx`, `uiapplication`, `uicore`。
- `ansys.stk.extensions`：高階自動化工作流，包含 `data_analysis` 與 `scenario_construction`（如 `construct_scenario_from_dict`）。

| 呼叫鏈 | Input（主要參數） | Output / 行為 |
| --- | --- | --- |
| `STKEngine.start_application(no_graphics=...)` | `no_graphics: bool` | 啟動本地 STK Engine 實例 |
| `stk.new_object_root()` | 無 | 建立並回傳 `StkObjectRoot`（單一時間僅能開啟一個 scenario） |
| `root.new_scenario(name)` / `root.current_scenario` | 情境名稱 | 建立/取得目前 Scenario 物件 |
| `scenario.set_time_period(start, stop)` / `root.rewind()` | 時間字串（如 `"5 Jun 2022"`） | 設定情境起迄時間並重置時間軸 |
| `root.units_preferences.item(name).set_current_unit(unit)` | 單位項目名與單位字串（如 `"deg"`） | 切換全域單位偏好 |
| `parent.children.new(STKObjectType.*, name)` | `STKObjectType` enum、名稱 | 建立子物件（Facility, Sensor, Satellite 等，回傳 `ISTKObject`） |
| `parent.children.contains(obj_type, name)` / `root.get_object_from_path(path)` | 物件型別/路徑 | 檢查或查詢既有物件 |
| `facility.position.assign_planetodetic(lat, lon, alt)` / `query_planetodetic_array()` | 緯度、經度、高度 | 設定/讀取大地座標 |
| `sensor.access_constraints.add_constraint(AccessConstraintType.*)` | `AccessConstraintType` enum | 回傳 `IAccessConstraintMinMax`，可設 `enable_maximum`、`maximum` |
| `satellite.set_propagator_type(PropagatorType.SGP4)` → `propagator.propagate()` | TLE 來源 | 設定軌道傳播器並計算軌道 |
| `StkObjectRoot.execute_command(...)` | Connect 命令字串 | 執行 STK Connect 指令 |
| `ansys.stk.extensions.scenario_construction.construct_scenario_from_dict(root, dictionary)` | `root: STKObjectRoot`, `dictionary: dict`（含 `type`, `name`, `children`） | 依字典階層建立 Scenario 及其子物件（回傳 `Scenario`，結構錯誤拋 `RuntimeError`） |

**官方進階範例 API 亮點**：
- `communication-link-calculator.html`：`root.execute_command("GetDirectory / STKHome")[0]` 取得內建地形檔，`scenario.terrain.item("Earth").terrain_collection.add(terrain_path, TerrainFileType.PDTT)`。
- `satellite-coverage-analysis.html`：`PropagatorType.J2_PERTURBATION` + `propagator.initial_state.representation.convert_to(OrbitStateType.CLASSICAL)` + `ClassicalSizeShape.SEMIMAJOR_AXIS`。
- `radar-cross-section-detection.html`：新增 `MapWidget(root, 640, 480)`（2D 地圖）與 `STKObjectType.AIRCRAFT` great arc waypoints。

---

## 5. 限制、已知坑點或與 IronPython/ACT 的差異

1. **Alpha 階段限制**：PySTK `0.4.0` 官方明確標註為 **alpha release**，目的為蒐集回饋與迭代改善；**既有舊版 STK Python API 程式碼必須遷移**（命名已依 PEP8 重整並移除晦澀縮寫、合併冗餘介面與類別）。
2. **不支援 UI / Engine 插件**：目前不支援 UI plugins 與 Engine plugins。
3. **Socket Connect 受限**：目前不支援將 `STKXApplication.enable_connect` 設為 `True` 來啟用 socket connection；若需使用 Connect commands，須改透過 `StkObjectRoot.execute_command()` 呼叫。
4. **gRPC 模式下部分 plugin 物件不可用**：官方明載透過 gRPC 時，以下方法/屬性永遠回傳 `None`：
   - `AccessConstraintPluginMinMax.get_raw_plugin_object()`
   - `VehiclePluginPropagator.get_raw_plugin_object()`
   - `ScatteringPointProviderPlugin.raw_plugin_object`
   - `ScatteringPointModelPlugin.raw_plugin_object`
   - `IRadarClutterGeometryModelPlugin.raw_plugin_object`
   - `RadarProbabilityOfDetectionPlugin.raw_plugin_object`
   - `IRadarClutterMapModelPlugin.raw_plugin_object`
   - `RadarCrossSectionComputeStrategyPlugin.raw_plugin_object`
   - `RadarStcAttenuationPlugin.raw_plugin_object`
5. **單一情境限制**：同時間僅能開啟一個 scenario。
6. **與 IronPython/ACT 的差異**：PySTK 屬於航天/任務模擬領域（STK），運行於外部 CPython `3.11+` 並可透過 gRPC 或 Docker 執行（Linux 僅支援 STK Engine），完全不同於 Mechanical/Workbench 內嵌的 IronPython 2.7 ACT。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 尚未深入的子連結（`[待爬]`）
- 本批原列 `[待爬]` 項目均已完成深挖並移至下方狀態表。

### 已追蹤連結狀態表

| URL | 層級 | 狀態 | 備註 |
| --- | --- | --- | --- |
| `https://stk.docs.pyansys.com/version/stable/` | L0 | `[已讀]` | 專案首頁，確認文件版號 `0.4.0` |
| `https://stk.docs.pyansys.com/version/stable/getting-started.html` | L1 | `[已讀]` | Getting started 索引 |
| `https://stk.docs.pyansys.com/version/stable/user-guide.html` | L1 | `[已讀]` | User guide 索引 |
| `https://stk.docs.pyansys.com/version/stable/api.html` | L1 | `[已讀]` | API 索引 |
| `https://stk.docs.pyansys.com/version/stable/examples.html` | L1 | `[已讀]` | Examples 索引 |
| `https://stk.docs.pyansys.com/version/stable/getting-started/about.html` | L2 | `[已讀]` | Alpha 定位與已知限制清單 |
| `https://stk.docs.pyansys.com/version/stable/getting-started/prerequisites.html` | L2 | `[已讀]` | Python `3.11+` 與完整版本相容表 |
| `https://stk.docs.pyansys.com/version/stable/getting-started/install.html` | L2 | `[已讀]` | 平台安裝索引頁 |
| `https://stk.docs.pyansys.com/version/stable/getting-started/install/windows.html` | L3 | `[已讀]` | Windows local/docker 索引 |
| `https://stk.docs.pyansys.com/version/stable/getting-started/install/windows/local.html` | L4 | `[已讀]` | `ansys-stk==0.4.0`、wheel/source/wheelhouse 與 extras 清單 |
| `https://stk.docs.pyansys.com/version/stable/getting-started/install/windows/docker.html` | L4 | `[已讀]` | Windows container 建置步驟與 `AgAsCode500.dll` |
| `https://stk.docs.pyansys.com/version/stable/getting-started/install/linux.html` | L3 | `[已讀]` | Linux local/docker 索引 |
| `https://stk.docs.pyansys.com/version/stable/getting-started/install/linux/local.html` | L4 | `[已讀]` | Linux local pip/wheel/wheelhouse 指令 |
| `https://stk.docs.pyansys.com/version/stable/getting-started/install/linux/docker.html` | L4 | `[已讀]` | Linux container 建置（Docker Compose >= 2.36.2） |
| `https://stk.docs.pyansys.com/version/stable/artifacts.html` | L2 | `[已讀]` | 雙平台 wheel/source 與 Python 3.11–3.14 wheelhouse |
| `https://stk.docs.pyansys.com/version/stable/api/ansys/stk/extensions/scenario_construction/construct_scenario_from_dict.html` | L2 | `[已讀]` | 字典建構 Scenario API 簽名 |
| `https://stk.docs.pyansys.com/version/stable/examples/communication-link-calculator.html` | L2 | `[已讀]` | 鏈路預算與地形 `PDTT` |
| `https://stk.docs.pyansys.com/version/stable/examples/satellite-coverage-analysis.html` | L2 | `[已讀]` | 衛星覆蓋與 J2 軌道 |
| `https://stk.docs.pyansys.com/version/stable/examples/radar-cross-section-detection.html` | L2 | `[已讀]` | RCS 雷達偵測與 2D `MapWidget` |
| `https://stk.docs.pyansys.com/version/stable/api/ansys/stk/core.html` | L2 | `[已讀]` | `ansys.stk.core` 子套件清單 |
| `https://stk.docs.pyansys.com/version/stable/api/ansys/stk/extensions.html` | L2 | `[已讀]` | `ansys.stk.extensions` 子套件清單 |
| `https://stk.docs.pyansys.com/version/stable/examples/facility-to-satellite-access.html` | L2 | `[已讀]` | 核心 MWE 來源範例 |
| `https://stk.docs.pyansys.com/version/stable/contribute.html` | L1 | `[略過-非核心]` | 貢獻指南 |
| `https://stk.docs.pyansys.com/version/stable/changelog.html` | L1 | `[略過-非核心]` | 變更日誌 |
