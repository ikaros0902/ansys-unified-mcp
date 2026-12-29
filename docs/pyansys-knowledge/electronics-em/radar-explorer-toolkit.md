# Radar Explorer Toolkit (`ansys-aedt-toolkits-radar-explorer`)

> 官方文件：<https://aedt.radar.explorer.toolkit.docs.pyansys.com/version/stable/index.html>
> 文件版本：`0.4.0`

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **套件名稱**：`ansys-aedt-toolkits-radar-explorer`（Radar Explorer Toolkit）
- **定位**：針對 **HFSS SBR+** 雷達模擬的前後處理與視覺化工具，支援 **RCS（Radar Cross-Section）**、**Range Profile**、**Waterfall** 與 **2D/3D ISAR（Inverse Synthetic Aperture Radar）**。
- **支援介面**：
  1. 獨立桌面 UI（Windows 安裝檔 `Radar-Explorer-Toolkit-Installer-windows.exe` 或 Ubuntu 22.04 / 24.04 安裝包）
  2. Python Backend 工作流 API（`ToolkitBackend`）
  3. 獨立 RCS 後處理視覺化模組（`MonostaticRCSData` / `MonostaticRCSPlotter`，可離線讀取 JSON metadata）
- **官方文件實證環境**：
  - 範例執行紀錄顯示 **AEDT `2026.1`**、**PyAEDT `1.11.0`**、**Python `3.14.10`**（Linux UDS gRPC transport）。
  - 獨立安裝包支援 OS：**Windows**、**Ubuntu 22.04**、**Ubuntu 24.04**。
  - 官方頁面未明列最低 Python 版本下限與最舊支援 AEDT 版本。

## 2. 核心依賴套件與安裝指令

### 從 PyPI 安裝

```bash
# 僅安裝 API（含後處理與 RCS 視覺化）
pip install ansys-aedt-toolkits-radar-explorer

# 安裝 API + UI
python -m pip install "ansys-aedt-toolkits-radar-explorer[ui]"
```

### 啟動獨立 UI（透過 Python）

```bash
python -m ansys.aedt.toolkits.radar_explorer.run_toolkit
```

### 相關依賴

- `ansys-aedt-core`（PyAEDT，如 `Hfss.get_rcs_data()` 與 `MonostaticRCSExporter`）
- `ansys-aedt-toolkits-common`（共用後端執行緒與屬性管理架構）
- **PyVista**（3D 場景渲染、colormap 與透明度設定）

## 3. 最小可行程式碼範例 (MWE)

### A. 直接從 PyAEDT HFSS 取得並繪製 Monostatic RCS

```python
from ansys.aedt.core import Hfss
from ansys.aedt.toolkits.radar_explorer.rcs_visualization import MonostaticRCSPlotter

app = Hfss(version="2026.1", design="Antenna")
rcs_object = app.get_rcs_data()
rcs_plotter = MonostaticRCSPlotter(rcs_data=rcs_object.rcs_data)
rcs_plotter.plot_rcs()
```

### B. 離線讀取匯出的 RCS Metadata JSON 並繪圖

```python
from ansys.aedt.toolkits.radar_explorer.rcs_visualization import (
    MonostaticRCSData,
    MonostaticRCSPlotter,
)

rcs_data = MonostaticRCSData(input_file=r"path_to_data\pyaedt_rcs_metadata.json")
rcs_plotter = MonostaticRCSPlotter(rcs_data)
rcs_plotter.plot_rcs(
    primary_sweep="IWavePhi",
    secondary_sweep_value=rcs_data.incident_wave_theta,
)
```

### C. 使用 `ToolkitBackend` 執行端到端 SBR+ 工作流

```python
import sys
from ansys.aedt.toolkits.radar_explorer.backend.api import ToolkitBackend

toolkit_api = ToolkitBackend()
toolkit_api.set_properties({
    "non_graphical": True,
    "aedt_version": "2026.1",
    "num_phi": 101,
    "aspect_ang_phi": 80.0,
    "num_theta": 51,
    "aspect_ang_theta": 2.0,
})
toolkit_api.update_rcs_properties(
    range_is_system=True, azimuth_is_system=True, elevation_is_system=True
)

toolkit_api.launch_thread(toolkit_api.launch_aedt)
if not toolkit_api.wait_to_be_idle():
    sys.exit(1)

component_file = toolkit_api.generate_3d_component()
toolkit_api.insert_sbr_design(component_file, name="Trihedral_RCS")
v_pw = toolkit_api.add_plane_wave(name="IncWaveVpol", polarization="Vertical")
h_pw = toolkit_api.add_plane_wave(name="IncWaveHpol", polarization="Horizontal")
toolkit_api.add_setup()
toolkit_api.analyze()
toolkit_api.save_project()

rcs_metadata_vh = toolkit_api.export_rcs(h_pw, "ComplexMonostaticRCSTheta", encode=False)
toolkit_api.release_aedt()
```

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

### `ToolkitBackend`（`ansys.aedt.toolkits.radar_explorer.backend.api.ToolkitBackend`）

- 連線與專案：`launch_aedt()`、`connect_aedt()`、`is_aedt_connected()`、`open_project()`、`save_project()`、`connect_design()`、`get_design_names()`、`release_aedt()`
- 執行緒：`launch_thread(process, *args)`、`get_thread_status()`、`wait_to_be_idle([timeout])`
- 屬性與雷達設定：
  - `get_properties()` / `set_properties(data)`
  - `update_rcs_properties([...])`
  - `update_range_profile_properties([...])`
  - `update_waterfall_properties([...])`
  - `update_isar_2d_properties([...])`
- SBR+ 建模與求解：
  - `generate_3d_component()` → 從目前設計產生 3D component
  - `insert_sbr_design(input_file)` / `duplicate_sbr_design([name])` / `is_sbr_design()`
  - `insert_cad_sbr([name])` → 匯入 CAD（UI 支援 STL/OBJ/GLTF/GLB）
  - `add_plane_wave([name, ...])` / `get_plane_waves()`
  - `add_setup([name])` / `get_setups()` / `get_sweeps()` / `get_materials()`
  - `analyze()` → 求解
- 資料匯出：`export_rcs([excitation, ...])`、`export_aedt_model([obj_list, ...])`、`serialize_obj_base64(file_path)`

### `MonostaticRCSData`（`ansys.aedt.toolkits.radar_explorer.rcs_visualization.MonostaticRCSData`）

- 建構子：`MonostaticRCSData(input_file)` → 讀取 PyAEDT `MonostaticRCSExporter` 產生的 JSON metadata
- 方法：`phase_shift(data, ...)`、`window_function([window, size])`
- 主要屬性：`frequencies`, `frequency`, `frequency_units`, `incident_wave_phi`, `incident_wave_theta`, `rcs`, `rcs_active_frequency`, `rcs_active_phi`, `rcs_active_theta`, `rcs_active_theta_phi`, `range_profile`, `waterfall`, `isar_2d`, `isar_3d`, `gridsize`, `aspect_range`, `upsample_azimuth`, `upsample_elevation`, `upsample_range`, `window`, `window_size`, `extrapolate`, `interpolation`, `metadata`, `raw_data`

### `MonostaticRCSPlotter`（`ansys.aedt.toolkits.radar_explorer.rcs_visualization.MonostaticRCSPlotter`）

- 2D 繪圖：`plot_rcs(...)`、`plot_range_profile(...)`、`plot_waterfall(...)`、`plot_isar_2d(...)`、`plot_isar_3d(...)`（3D-ISAR 2D 切面）
- 3D 場景疊加：`add_rcs(...)`、`add_range_profile(...)`、`add_waterfall(...)`、`add_isar_2d(...)`、`add_isar_3d(...)`、`add_*_settings(...)`、`add_incident_*_settings(...)`、`plot_scene([show])`、`clear_scene([...])`
- 幾何/資料輔助：`get_plane_cut_from_3d_isar(...)`、`rotate_point(...)`、`stretch_data(...)`

## 5. 限制、已知坑點或與 IronPython/PyAEDT/GUI 的差異

- **官方文件 API 範例明顯錯誤**（忠實記錄）：
  - `toolkit/api.html` 第一段誤貼 Antenna Toolkit 文字："This API provides methods for synthesizing and creating an antenna."
  - `toolkit/api.html` 工作流範例的 import 誤寫為 `from ansys.aedt.toolkits.template.backend.api import ToolkitBackend`，正確模組路徑應為 `ansys.aedt.toolkits.radar_explorer.backend.api`（已由 `import_cad.html` 與 autosummary 頁證實）。
  - 同範例中 `rcs_data_vv = MonostaticRCSData(metadata_file)` 變數 `metadata_file` 未先定義。
- **UI 模式與鎖定規則**：
  - `AEDT Mode`（Import geometry / Load design / Duplicate design）必須連線至 AEDT 才能使用；`Import geometry` 按 `Load` 後按鈕會停用以防止重複上傳。
  - 載入已求解的 SBR+ 設計（`Get solution`）或匯入含結果的 metadata 檔（`File Mode`）後，**無法修改雷達設定（radar configuration）**；若要修改，需使用 `New solution` 複製設計。
  - 幾何匯入支援格式：**STL、OBJ、GLTF、GLB**，且材料名稱必須存在於 HFSS 材料庫中。
- **離線後處理優勢**：模擬啟動時輸出的 metadata 位於 `*YourProjectName*.pyaedt` 目錄，可透過 `File Mode` 或 `MonostaticRCSData` 離線載入分析，不需啟動或佔用 HFSS 授權。

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 已追蹤連結狀態表

| 狀態 | 連結 | 說明 |
| --- | --- | --- |
| `[已讀]` | `https://aedt.radar.explorer.toolkit.docs.pyansys.com/version/stable/index.html` | 首頁與支援模擬模式 |
| `[已讀]` | `https://aedt.radar.explorer.toolkit.docs.pyansys.com/version/stable/getting_started/installation.html` | 安裝檔與 PyPI 安裝 |
| `[已讀]` | `https://aedt.radar.explorer.toolkit.docs.pyansys.com/version/stable/toolkit/ui.html` | UI 指南索引 |
| `[已讀]` | `https://aedt.radar.explorer.toolkit.docs.pyansys.com/version/stable/toolkit/user_interface/workflows.html` | Home 面板 4 大工作流與 3D 設定 |
| `[已讀]` | `https://aedt.radar.explorer.toolkit.docs.pyansys.com/version/stable/toolkit/api.html` | API 總覽與工作流範例（含官方筆誤記錄） |
| `[已讀]` | `https://aedt.radar.explorer.toolkit.docs.pyansys.com/version/stable/toolkit/_autosummary/ansys.aedt.toolkits.radar_explorer.backend.api.ToolkitBackend.html` | `ToolkitBackend` 方法總表 |
| `[已讀]` | `https://aedt.radar.explorer.toolkit.docs.pyansys.com/version/stable/toolkit/_autosummary/ansys.aedt.toolkits.radar_explorer.rcs_visualization.MonostaticRCSData.html` | `MonostaticRCSData` 方法與屬性總表 |
| `[已讀]` | `https://aedt.radar.explorer.toolkit.docs.pyansys.com/version/stable/toolkit/_autosummary/ansys.aedt.toolkits.radar_explorer.rcs_visualization.MonostaticRCSPlotter.html` | `MonostaticRCSPlotter` 方法與屬性總表 |
| `[已讀]` | `https://aedt.radar.explorer.toolkit.docs.pyansys.com/version/stable/examples/import_cad.html` | 匯入 CAD（STL）與建立 SBR+ 範例 |
| `[已讀]` | `https://aedt.radar.explorer.toolkit.docs.pyansys.com/version/stable/examples/post/rcs.html` | RCS 後處理範例（已抓取解析） |
| `[已讀]` | `https://aedt.radar.explorer.toolkit.docs.pyansys.com/version/stable/examples/post/isar_2d.html` | 2D ISAR 後處理範例（已抓取解析） |
| `[略過-非核心]` | `https://aedt.radar.explorer.toolkit.docs.pyansys.com/version/stable/contributing.html` | 貢獻指南 |
| `[略過-非核心]` | `https://aedt.radar.explorer.toolkit.docs.pyansys.com/version/stable/changelog.html` | 版本變更紀錄 |

### `[待爬]` 尚未深入的子連結

- `[待爬]` `https://aedt.radar.explorer.toolkit.docs.pyansys.com/version/stable/toolkit/user_interface/settings.html`
- `[待爬]` `https://aedt.radar.explorer.toolkit.docs.pyansys.com/version/stable/toolkit/user_interface/radar_configuration.html`
- `[待爬]` `https://aedt.radar.explorer.toolkit.docs.pyansys.com/version/stable/toolkit/user_interface/post_3d.html`
- `[待爬]` `https://aedt.radar.explorer.toolkit.docs.pyansys.com/version/stable/toolkit/user_interface/post_2d.html`
- `[待爬]` `https://aedt.radar.explorer.toolkit.docs.pyansys.com/version/stable/examples/post/range_profile.html`
- `[待爬]` `https://aedt.radar.explorer.toolkit.docs.pyansys.com/version/stable/examples/post/waterfall.html`
