# PyMotorCAD (`ansys-motorcad-core`)

> 來源文件：[`https://motorcad.docs.pyansys.com/version/stable/`](https://motorcad.docs.pyansys.com/version/stable/)（文件版本：**0.9.1**）

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PyMotorCAD（套件名稱：`ansys-motorcad-core`；模組：`ansys.motorcad.core`）。
- **授權**：MIT License（互動控制仍需合法授權的 Ansys Motor-CAD）。
- **適用 Ansys 版本**：**Ansys Motor-CAD v2023R1 或更新版本**（自 v2023R1 起內建於 Motor-CAD 內部 Python 直譯器供 Scripting 分頁使用）。
- **Python 版本相容性**：明載支援 **Python 3.11 through Python 3.15 on Windows**。
- **Linux 支援**：自 **Motor-CAD 27R1** 起支援於 Linux 上執行 PyMotorCAD 腳本（官方文件另附可用指令清單）。
- **通訊架構**：基於 **JSON-RPC over HTTP**（遠端或本機啟動／連線），取代舊版 Windows ActiveX / COM。

## 2. 核心依賴套件與安裝指令

```bash
# 建議先更新 pip
python -m pip install -U pip

# 從 PyPI 安裝
pip install ansys-motorcad-core

# 從 GitHub 安裝最新版
pip install git+https://github.com/ansys/pymotorcad.git

# 開發模式安裝
git clone https://github.com/ansys/pymotorcad.git
cd pymotorcad
pip install -e .
```

## 3. 最小可行程式碼範例 (MWE)

### 啟動或連線至 Motor-CAD 實例

```python
import ansys.motorcad.core as pymotorcad

# 啟動新的 Motor-CAD 實例（預設 open_new_instance=True）
mcApp = pymotorcad.MotorCAD()
```

### 執行電磁計算並以例外處理讀取圖表點（新版標準寫法）

```python
import ansys.motorcad.core as pymotorcad
from ansys.motorcad.core import MotorCADError

mcApp = pymotorcad.MotorCAD()
mcApp.do_magnetic_calculation()

i = 0
torque = []
reading_graph = True
while reading_graph is True:
    try:
        x, y = mcApp.get_magnetic_graph_point("TorqueVW", i)
        torque.append(y)
        i += 1
    except MotorCADError:
        reading_graph = False
```

### 舊版 ActiveX 腳本最小改動相容寫法

```python
import ansys.motorcad.core as pymotorcad

# 取代 win32com.client.Dispatch("MotorCAD.AppAutomation")
mcApp = pymotorcad.MotorCADCompatibility()
```

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

- **主類別**：`ansys.motorcad.core.motorcad_methods.MotorCAD`
  ```python
  MotorCAD(
      port=-1,
      open_new_instance=True,
      enable_exceptions=True,
      enable_success_variable=False,
      reuse_parallel_instances=False,
      keep_instance_open=False,
      url="",
      use_blackbox_licence=None,
      use_new_license_type=None,
      show_gui=None,
      full_headless=False,
  ) -> MotorCAD
  ```
  - `full_headless=True`：改用 `MotorCAD_Console` 可執行檔啟動（官方標註為 beta 設定，未來將併入 `show_gui`）。
  - `reuse_parallel_instances=True`：並行執行時重複使用既有實例（使用完畢必須手動釋放）。
  - `use_blackbox_licence=True`：要求使用 blackbox 授權。
- **相容類別**：`MotorCADCompatibility`（用於舊版 ActiveX 腳本平滑過渡）。
- **API 模組分類（`methods/MotorCAD_object.html` 導覽）**：
  - `Calculations`（如 `do_magnetic_calculation`、`do_magnetic_thermal_calculation`、`do_mechanical_calculation`、`do_multi_force_calculation`、`do_steady_state_analysis`、`do_transient_analysis`、`do_weight_calculation`）
  - `Lab`（如 `build_model_lab`、`calculate_magnetic_lab`、`calculate_thermal_lab`、`calculate_duty_cycle_lab`、`calculate_test_performance_lab`、`calculate_torque_envelope`、`calculate_saturation_map`、`export_concept_ev_model`、`export_lab_model`）
  - `Geometry`、`FEA Geometry`、`Adaptive Geometry`（對應 `geometry_tree`、`geometry_drawing`、`geometry_shapes`、`geometry_fitting`）
  - `Materials`、`Thermal`、`Variables`（`get_variable`、`get_array_variable`、`get_array_variable_2d`）、`Graphs`（`get_magnetic_graph_point`、`get_fea_graph`、`get_temperature_graph` 等）
  - `General`、`Internal Scripting`、`UI`、`Utility`、`Message Config`
- **例外類別**：`ansys.motorcad.core.MotorCADError`（`MotorCAD_errors.html` 僅列此單一類別：於 Motor-CAD 執行檔引發問題時拋出，無額外錯誤代碼表）。
- **Adaptive Templates 幾何腳本 API（需求：Motor-CAD v2024.1.2+ 與 PyMotorCAD v0.4.1+）**：
  - 核心方法：`mc.reset_adaptive_geometry()`（呼叫任何 get/set 幾何前必須執行）、`mc.get_region(name)`、`mc.set_region(region)`、`mc.get_region_dxf(...)`、`Region.replace()`、`Region.subtract(other)`。
  - Adaptive Parameters：`mc.set_adaptive_parameter_default(name, val)`、`mc.set_adaptive_parameter_value(...)`、`mc.get_adaptive_parameter_value(name)`；批次清空：`mc.set_variable("Num_AdaptiveTemplates_Parameters", 0)`。
  - 幾何與繪圖套件：`ansys.motorcad.core.geometry`（`Region`, `RegionType`, `Line`, `Arc`）、`ansys.motorcad.core.geometry_shapes`（如 `triangular_notch`）、`ansys.motorcad.core.geometry_drawing.draw_objects(objs, draw_internal=True, label_regions=True, draw_points=True)`。
- **內部 Scripting 分頁（`Run During Analysis` 勾選時載入之 5 個固定類別）**：
  - `thermal_steady`、`thermal_transient`（含 `initial`、`main`、`final`；`main` 於每時間步前呼叫）
  - `emagnetic`、`mechanical_stress`、`mechanical_forces`（含 `initial`、`final`）

## 5. 限制、已知坑點或與 IronPython/COM/ACT 的差異

- **ActiveX / COM 全面轉移為 JSON-RPC**：
  - 舊版使用 `win32com.client.Dispatch("MotorCAD.AppAutomation")` 與 PascalCase 方法（如 `GetVariable()`），新版統一為 **PEP 8 `snake_case`**（如 `get_variable()`）。
  - 舊版回傳 `(success, value)` 元組，若未每次檢查 `success` 容易靜默失敗；新版預設 `enable_success_variable=False`、`enable_exceptions=True`，錯誤時直接拋出 `MotorCADError`。
- **相容模式副作用**：使用 `MotorCADCompatibility()` 雖可最小改動執行舊腳本，但官方明載會**關閉部分 PyMotorCAD 新功能**。
- **`full_headless` 狀態**：官方文件明確標示 `full_headless=False` 為 **beta 設定**，未來版本預計整合進 `show_gui`。
- **Linux 指令可用性差異**：Linux 支援自 **27R1** 才開始提供，並非所有 Windows GUI 指令皆可用；部署前須對照 `linux_scripting.html` 清單。
- **外部整合**：支援與 **Ansys optiSLang** 串接並行驅動多個 Motor-CAD 實例，亦提供 `export_concept_ev_model` 輸出模型給 ConceptEV。
- **Adaptive Templates 已知坑點與最佳實踐**：
  - **外部 IDE 連線**：需使用 `MotorCAD(open_new_instance=False)`；且修改幾何前必須呼叫 `mc.reset_adaptive_geometry()`。
  - **實體順序與封閉檢查**：`Region.add_entity()` / `insert_entity()` 的 `Line`/`Arc` 必須依**逆時針（anticlockwise）**順序加入，送出前以 `region.is_closed()` 驗證，否則 FEA 可能失敗。
  - **圓角處理**：Standard Template 的 Corner Rounding 預設應設為 `None`，先建銳角幾何再用 `Region.round_corner()` / `round_corners(pts, r)` 處理。
  - **氣隙（airgap）網格保護**：修改氣隙形狀時須維持定子內緣與轉子外緣為等半徑連續圓弧；新增之 Rotor Air / Stator Air 區域最窄處至少 **0.1 mm** 厚（並相應縮減氣隙設定值），避免尖角導致 FEA 網格失敗。
  - **定子槽口調整**：若縮窄槽口，須同步調整 `Copper Depth [%]` 並從 `Wedge` 區域減去 `modified_stator`。
- **內部 Scripting 彈窗抑制**：`mcApp.set_variable("MessageDisplayState", 2)` 會將訊息導向獨立視窗並**停用存檔/覆寫等關鍵彈窗**，腳本結束後應重設回 `0`。

## 6. 尚未深入的子連結清單（`[待爬]`）與已追蹤連結狀態表

| 狀態 | URL | 說明 |
| --- | --- | --- |
| `[已讀]` | `https://motorcad.docs.pyansys.com/version/stable/index.html` | 首頁（0.9.1、JSON-RPC 架構） |
| `[已讀]` | `https://motorcad.docs.pyansys.com/version/stable/getting_started/index.html` | 安裝、Python 3.11~3.15、Motor-CAD v2023R1+ |
| `[已讀]` | `https://motorcad.docs.pyansys.com/version/stable/user_guide/index.html` | User Guide 總覽 |
| `[已讀]` | `https://motorcad.docs.pyansys.com/version/stable/user_guide/external_scripting.html` | 外部 Python 使用與開發者安裝 |
| `[已讀]` | `https://motorcad.docs.pyansys.com/version/stable/user_guide/backwards_compatibility.html` | ActiveX/COM → PyMotorCAD 轉移與例外差異 |
| `[已讀]` | `https://motorcad.docs.pyansys.com/version/stable/user_guide/linux_scripting.html` | Linux 27R1+ 可用指令清單（部分讀） |
| `[已讀]` | `https://motorcad.docs.pyansys.com/version/stable/methods/MotorCAD_object.html` | `MotorCAD` 建構子完整參數簽名 |
| `[已讀]` | `https://motorcad.docs.pyansys.com/version/stable/methods/index.html` | API 目錄索引 |
| `[已讀]` | `https://motorcad.docs.pyansys.com/version/stable/user_guide/adaptive_templates.html` | Adaptive Templates 自訂幾何腳本、Region API 與氣隙/圓角最佳實踐 |
| `[已讀]` | `https://motorcad.docs.pyansys.com/version/stable/user_guide/internal_scripting.html` | 內部 Scripting 分頁細節（5 個分析生命週期類別與 `MessageDisplayState`） |
| `[已讀]` | `https://motorcad.docs.pyansys.com/version/stable/methods/MotorCAD_errors.html` | 僅列單一例外類別 `MotorCADError`（無額外錯誤代碼表） |
| `[略過-非核心]` | `https://motorcad.docs.pyansys.com/version/stable/contributing.html` | 貢獻指南 |
| `[略過-非核心]` | `https://motorcad.docs.pyansys.com/version/stable/user_guide/matlab_scripting.html` | MATLAB 呼叫教學 |
