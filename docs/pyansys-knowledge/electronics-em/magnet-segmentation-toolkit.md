# Magnet Segmentation Toolkit (`ansys-magnet-segmentation-toolkit`)

> 官方文件：<https://magnet.segmentation.toolkit.docs.pyansys.com/version/stable/index.html>
> 文件版本：`0.9.0`

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **套件名稱**：`ansys-magnet-segmentation-toolkit`（Magnet Segmentation Toolkit）
- **定位**：透過 Python / PyAEDT 自動化 **Maxwell 3D** 內轉子 IPM（Interior Permanent Magnet）與 SPM（Surface Permanent Magnet）電機的**磁鐵分段（segmentation）**、**轉子斜極（skew）**、驗證求解與磁鐵損耗（Magnet Loss）報表生成。
- **支援介面**：
  1. AEDT 內嵌 Wizard（`desktop.add_custom_toolkit("MagnetSegmentationWizard")`）
  2. 獨立桌面 UI（Windows 安裝檔 `Magnet-Segmentation-Toolkit-Installer.exe` 或 Ubuntu 22.04 / 24.04 安裝包）
  3. Python Backend API（`ToolkitBackend`）
- **官方文件實證環境**：
  - 範例程式碼目標版本設定為 **AEDT `2026.1`**。
  - 獨立安裝包支援 OS：**Windows**、**Ubuntu 22.04**、**Ubuntu 24.04**。
  - 官方頁面未明列最低 Python 版本下限與最舊支援 AEDT 版本。

## 2. 核心依賴套件與安裝指令

### 從 PyPI 安裝

```bash
# 僅安裝 Backend API
pip install ansys-magnet-segmentation-toolkit

# 安裝 Backend + UI
pip install ansys-magnet-segmentation-toolkit[all]
```

### 開發者模式安裝與測試

```bash
git clone https://github.com/ansys/magnet-segmentation-toolkit
cd magnet-segmentation-toolkit
pip install -e .
run_toolkit

# 開發與測試環境
python -m pip install -e .[tests,doc]
pytest tests -v
```

### 啟動獨立 UI（透過 Python）

```powershell
python .venv\Lib\site-packages\ansys\aedt\toolkits\magnet_segmentation\run_toolkit.py
```

### 打包為獨立可執行檔

```bash
pip install -e .[freeze]
run pyinstaller frozen.spec
# 輸出：dist/magnet_segmentation_toolkit/Magnet Segmentation Toolkit.exe
```

## 3. 最小可行程式碼範例 (MWE)

```python
from ansys.aedt.toolkits.magnet_segmentation.backend.api import ToolkitBackend

toolkit = ToolkitBackend()
properties = toolkit.get_properties()

properties["aedt_version"] = "2026.1"
properties["non_graphical"] = False
properties["active_project"] = "e9_eMobility_IPM_3D"
properties["active_design"] = "e9_eMobility_IPM_3D_test"
properties["design_list"] = {properties["active_project"]: [properties["active_design"]]}
properties["is_skewed"] = False
properties["rotor_material"] = "M250-35A_20C"
properties["stator_material"] = "M250-35A_20C"
properties["magnets_material"] = "N30UH_65C"
properties["magnet_segments_per_slice"] = 2
properties["rotor_slices"] = 2
properties["apply_mesh_sheets"] = True
properties["mesh_sheets_number"] = 3
properties["skew_angle"] = "2deg"

toolkit.set_properties(properties)

toolkit.launch_aedt()
toolkit.open_project(r"path\to\e9_eMobility_IPM_3D.aedt")
toolkit.connect_design("Maxwell3D")

toolkit.segmentation()
toolkit.apply_skew()

toolkit.release_aedt()
```

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

### `ToolkitBackend`（`ansys.aedt.toolkits.magnet_segmentation.backend.api.ToolkitBackend`）

繼承並擴展 `ansys-aedt-toolkits-common` 的工作流模式：

- `ToolkitBackend()` → 初始化後端物件
- `.get_properties()` / `.set_properties(data)` → 讀取/更新內部屬性（`set_properties` 回傳 `(bool, str)`）
- `.aedt_sessions()` / `.installed_aedt_version()` → 查詢執行中工作階段與已安裝版本
- `.launch_aedt()` / `.connect_aedt()` / `.is_aedt_connected()` → 啟動/連線/檢查 AEDT
- `.launch_thread(process, *args)` / `.get_thread_status()` / `.wait_to_be_idle([timeout])` → 背景執行緒控制
- `.open_project([project_name])` / `.save_project([project_path, ...])` / `.get_project_name(project_path)` → 專案存取
- `.connect_design([app_name])` / `.get_design_names()` → 連線 Maxwell 3D 設計
- `.segmentation()` → 執行磁鐵分段
- `.apply_skew()` → 對轉子切片（rotor slices）套用斜極（skew）
- `.validate_and_analyze()` → 驗證並求解設計
- `.get_magnet_loss()` → 自動於 AEDT 計算並生成 Magnet Loss 報表
- `.export_aedt_model([obj_list, ...])` / `.serialize_obj_base64(file_path)` → 模型匯出與編碼
- `.release_aedt([...])` → 釋放 AEDT

### Wizard UI 工作流順序

`Settings`（Connect to AEDT）→ `Home`（選取 Project/Design）→ `Segmentation`（設定參數 → `Perform Segmentation` → `Apply Skew`）→ `Post-processing`（選擇 setup 驗證求解 → `Get Magnet Loss`）→ `Design`（視覺化分段磁鐵）。

## 5. 限制、已知坑點或與 IronPython/PyAEDT/GUI 的差異

- **強制幾何與設計設定前提**（官方 API 頁 Warning）：
  - 執行 `segmentation()` 時，AEDT 作用中設計**必須已定義 `SymmetryFactor` 與 `HalfAxial`** 設計變數/設定。
  - 執行 `apply_skew()` 時，轉軸物件名稱**必須為 `Shaft`**。
- **UI 操作序列鎖定**：Wizard 內每個操作都必須等待前一個操作釋放 toolkit（觀察進度圈與 logger），不可並行觸發。
- **官方文件範例實測瑕疵**（忠實記錄）：
  - `examples/maxwell3d_segmentation_skew.html` 在 Windows runner 建置時，使用 `str(Path(URL_BASE) / (AEDT_PROJECT + ".aedt"))` 將 HTTPS URL 轉為反斜線 `https:\\raw.githubusercontent.com\\...`，導致 `InvalidURL` 例外，後續 cell 亦觸發 `NameError: name 'active_design' is not defined`；因此該官方範例的最後執行結果並未跑通。
  - `getting_started/user_guide.html` 的範例最後一行誤寫 `service.release_aedt()`（實際變數名稱為 `toolkit`）。
- **版本限制**：官方範例僅涵蓋 Maxwell 3D 內轉子 IPM/SPM 電機模型，不適用於外轉子或其他求解器（如 HFSS/Q3D）。

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 已追蹤連結狀態表

| 狀態 | 連結 | 說明 |
| --- | --- | --- |
| `[已讀]` | `https://magnet.segmentation.toolkit.docs.pyansys.com/version/stable/index.html` | 首頁與工具定位 |
| `[已讀]` | `https://magnet.segmentation.toolkit.docs.pyansys.com/version/stable/getting_started/installation.html` | 安裝檔、PyPI、開發模式與 PyInstaller |
| `[已讀]` | `https://magnet.segmentation.toolkit.docs.pyansys.com/version/stable/getting_started/user_guide.html` | AEDT Wizard / Python UI / API 啟動指南 |
| `[已讀]` | `https://magnet.segmentation.toolkit.docs.pyansys.com/version/stable/Toolkit/ui.html` | Wizard UI 操作步驟 |
| `[已讀]` | `https://magnet.segmentation.toolkit.docs.pyansys.com/version/stable/Toolkit/index.html` | API 總覽與強制前提 Warning |
| `[已讀]` | `https://magnet.segmentation.toolkit.docs.pyansys.com/version/stable/Toolkit/_autosummary/ansys.aedt.toolkits.magnet_segmentation.backend.api.ToolkitBackend.html` | `ToolkitBackend` 方法總表 |
| `[已讀]` | `https://magnet.segmentation.toolkit.docs.pyansys.com/version/stable/examples/maxwell3d_segmentation_skew.html` | Maxwell 3D 分段與斜極範例（含官方建置報錯紀錄） |
| `[略過-非核心]` | `https://magnet.segmentation.toolkit.docs.pyansys.com/version/stable/Contributing.html` | 貢獻指南 |
| `[略過-非核心]` | `https://magnet.segmentation.toolkit.docs.pyansys.com/version/stable/changelog.html` | 版本變更紀錄 |

### `[待爬]` 尚未深入的子連結

無（核心文件與所有公開 API / 範例頁面已全數讀齊）。
