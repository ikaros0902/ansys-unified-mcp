# PyAEDT Common Toolkit (`ansys-aedt-toolkits-common`)

> 官方文件：<https://aedt.common.toolkit.docs.pyansys.com/version/stable/index.html>
> 文件版本：`0.18.0`

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **套件名稱**：`ansys-aedt-toolkits-common`（PyAEDT Common Toolkit）
- **定位**：所有 AEDT Toolkits（如 Antenna、Magnet Segmentation、Radar Explorer、PyETK 等）的**共用基礎框架**，提供標準化前後端分離架構（Flask REST API + PySide6 GUI）、AEDT / EDB 工作階段管理、背景執行緒調度與 TOML 屬性模型。
- **官方文件實證環境**：
  - 範例執行紀錄顯示 **AEDT `2026.1`**、**PyEDB `legacy v0.88.0`**、**Python `3.15.2`**。
  - 若要啟用 EDB fast gRPC（shared-memory IPC），PyEDB 警告需升級至 **AEDT `2026.1.2` 或更高版本**。
  - Windows 安裝包打包流程以 **NSIS**（`makensis setup.nsi`）+ **PyInstaller**（`pyinstaller frozen.spec`）為主。
  - 官方頁面未明列最低 Python 版本下限與支援 OS 完整矩陣。

## 2. 核心依賴套件與安裝指令

### 從 PyPI 安裝

```bash
# 僅安裝 Backend API（不含 UI）
pip install ansys-aedt-toolkits-common

# 安裝 Backend + UI（PySide6）
pip install ansys-aedt-toolkits-common[all]
```

### 打包發佈相關工具（Windows）

```powershell
# 安裝 NSIS（透過 Chocolatey）
choco install nsis -y

# 安裝 PyInstaller 依賴群組並打包
pip install .[freeze]
python installer/extract_version.py
pyinstaller frozen.spec
makensis setup.nsi
```

### 核心依賴元件

- **PyAEDT**（`ansys.aedt.core`）：底層 AEDT 連線與建模引擎
- **Flask**：Backend REST API（HTTP + JSON，預設監聽 `127.0.0.1:5001`）
- **PySide6**：前端桌面 UI 元件庫與樣式模板
- **TOML**：`common_properties.toml` 定義前後端預設屬性

## 3. 最小可行程式碼範例 (MWE)

### A. 使用 `AEDTCommon` 啟動 AEDT、連線設計並建模

```python
import sys
from ansys.aedt.toolkits.common.backend.api import AEDTCommon

toolkit = AEDTCommon()
properties = toolkit.get_properties()

toolkit.set_properties({"non_graphical": True, "use_grpc": True})
toolkit.launch_thread(toolkit.launch_aedt)

if not toolkit.wait_to_be_idle():
    print("AEDT not initialized.")
    sys.exit(1)

toolkit.connect_design("HFSS")
coax = toolkit.aedtapp.modeler.create_coaxial([0, 0, 0], 1)

files = toolkit.export_aedt_model()
toolkit.release_aedt(close_projects=True, close_desktop=True)
```

### B. 使用 `EDBCommon` 開啟與儲存 EDB 專案

```python
from ansys.aedt.toolkits.common.backend.api import EDBCommon

toolkit = EDBCommon()
toolkit.load_edb("path/to/board.aedb")
cell_names = toolkit.edb.cell_names
toolkit.save_edb("path/to/new_edb.aedb")
toolkit.close_edb()
```

### C. 使用 `Common` 擴充自訂屬性

```python
from ansys.aedt.toolkits.common.backend.api import Common
from models import properties  # 搭配 TOML 定義的自訂屬性模型

toolkit = Common(properties)
toolkit.set_properties({"invented_property": [1, 2, 3]})
print(toolkit.get_properties())
```

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

### 架構繼承關係

- `Common`（基底流程與執行緒控制）
  - `AEDTCommon(Common)`（AEDT 工作階段與設計控制）
  - `EDBCommon(Common)`（EDB PCB 資料庫控制）

### `Common`（`ansys.aedt.toolkits.common.backend.api.Common`）

- `Common(backend_properties=None)` → 初始化共用屬性與執行緒管理器
- `.aedt_sessions()` → 取得目前執行中的 AEDT 工作階段
- `.installed_aedt_version()` → 取得本機已安裝 AEDT 版本
- `.get_properties()` / `.set_properties(data)` → 讀取或更新內部屬性字典（回傳 `(flag, msg)`）
- `.launch_thread(process, *args)` → 於背景執行緒啟動耗時工作（如 `launch_aedt`）
- `.get_thread_status()` → 查詢執行緒狀態（`ToolkitThreadStatus`）
- `.wait_to_be_idle([timeout])` → 等待背景執行緒回到閒置狀態
- `.serialize_obj_base64(file_path)` → 將檔案轉為 Base64 編碼

### `AEDTCommon`（繼承 `Common`）

- `.launch_aedt()` / `.connect_aedt()` / `.is_aedt_connected()` → 啟動/連線/狀態檢查
- `.open_project([project_name])` / `.save_project([project_path, ...])` / `.get_project_name(project_path)`
- `.connect_design([app_name])` / `.get_design_names()`
- `.export_aedt_model([obj_list, ...])` → 匯出 OBJ（可選編碼）
- `.release_aedt([close_projects, ...])` → 釋放/關閉 AEDT
- 屬性 `.aedtapp` → 直接存取底層 PyAEDT 應用實例

### `EDBCommon`（繼承 `Common`）

- `.load_edb([edb_path])` → 載入 `.aedb` 專案
- `.save_edb([edb_path])` → 儲存或另存 `.aedb`
- `.close_edb()` → 關閉 EDB 專案
- 屬性 `.edb` → 直接存取底層 PyEDB 物件

### 預設屬性鍵（`get_properties()` 實證輸出）

`aedt_version`, `non_graphical`, `active_project`, `active_design`, `project_list`, `design_list`, `selected_process`, `use_grpc`, `is_toolkit_busy`, `url` (`'127.0.0.1'`), `port` (`5001`), `debug`, `toolkit_name`, `log_file`, `state`, `progress`。

## 5. 限制、已知坑點或與 IronPython/PyAEDT/GUI 的差異

- **HTTP Request 預設超時 30 秒**：前後端分離架構下，UI 透過 HTTP（Flask）呼叫 Backend，預設 timeout 為 **30 秒**。若連線大型 AEDT 專案逾時，需設定環境變數：
  ```cmd
  set PYAEDT_TOOLKIT_REQUESTS_TIMEOUT=60
  ```
- **Deprecation 警告**：`EDBCommon.close_edb()` 內部呼叫已棄用的 `self.edb.close_edb()`（官方範例實測輸出 `FutureWarning: Call to deprecated function close_edb. Use close() instead.`）。
- **EDB RPC Shared-Memory IPC 版本門檻**：若 `EDB_RPC_Server` 版本低於 AEDT `2026.1.2`，會自動降級為標準 gRPC 通訊並輸出效能警告。
- **無狀態 REST API 與多執行緒**：REST 端點為 stateless CRUD（GET 屬性、PUT 更新、POST 動作），Backend 在獨立 Python 程序內持有 AEDT 連線，故長時間作業必須透過 `launch_thread` + `wait_to_be_idle` 管理，避免阻塞或請求超時。
- **文件筆誤備註**：官方首頁與 UI API 頁部分文字將 `PyAEDT` 拼寫為 `PyADT`。

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 已追蹤連結狀態表

| 狀態 | 連結 | 說明 |
| --- | --- | --- |
| `[已讀]` | `https://aedt.common.toolkit.docs.pyansys.com/version/stable/index.html` | 首頁與核心價值 |
| `[已讀]` | `https://aedt.common.toolkit.docs.pyansys.com/version/stable/getting_started/index.html` | Getting started 總覽 |
| `[已讀]` | `https://aedt.common.toolkit.docs.pyansys.com/version/stable/getting_started/installation.html` | 安裝指令 |
| `[已讀]` | `https://aedt.common.toolkit.docs.pyansys.com/version/stable/getting_started/architecture.html` | 前後端分離架構、目錄結構與 timeout 設定 |
| `[已讀]` | `https://aedt.common.toolkit.docs.pyansys.com/version/stable/getting_started/toolkit_setup.html` | CI/CD 與 GitHub Actions 概念 |
| `[已讀]` | `https://aedt.common.toolkit.docs.pyansys.com/version/stable/toolkit/api.html` | Backend API 總覽與範例 |
| `[已讀]` | `https://aedt.common.toolkit.docs.pyansys.com/version/stable/toolkit/_autosummary/ansys.aedt.toolkits.common.backend.api.AEDTCommon.html` | `AEDTCommon` 方法總表 |
| `[已讀]` | `https://aedt.common.toolkit.docs.pyansys.com/version/stable/toolkit/_autosummary/ansys.aedt.toolkits.common.backend.api.Common.html` | `Common` 方法總表 |
| `[已讀]` | `https://aedt.common.toolkit.docs.pyansys.com/version/stable/toolkit/_autosummary/ansys.aedt.toolkits.common.backend.api.EDBCommon.html` | `EDBCommon` 方法總表 |
| `[已讀]` | `https://aedt.common.toolkit.docs.pyansys.com/version/stable/toolkit/ui.html` | UI API 總覽（PySide6） |
| `[已讀]` | `https://aedt.common.toolkit.docs.pyansys.com/version/stable/distributing.html` | PyInstaller + NSIS Windows 打包流程 |
| `[已讀]` | `https://aedt.common.toolkit.docs.pyansys.com/version/stable/examples/aedt_common/api_aedt_simple.html` | `AEDTCommon` 範例 |
| `[已讀]` | `https://aedt.common.toolkit.docs.pyansys.com/version/stable/examples/edb_common/api_edb.html` | `EDBCommon` 範例（含棄用警告實證） |
| `[已讀]` | `https://aedt.common.toolkit.docs.pyansys.com/version/stable/examples/properties_common/api_properties.html` | 自訂屬性範例 |
| `[略過-非核心]` | `https://aedt.common.toolkit.docs.pyansys.com/version/stable/contributing.html` | 貢獻指南 |
| `[略過-非核心]` | `https://aedt.common.toolkit.docs.pyansys.com/version/stable/changelog.html` | 版本變更紀錄 |

### `[待爬]` 尚未深入的子連結

- `[待爬]` `https://aedt.common.toolkit.docs.pyansys.com/version/stable/toolkit/ui_reference/actions.html`
- `[待爬]` `https://aedt.common.toolkit.docs.pyansys.com/version/stable/toolkit/ui_reference/utils.html`
- `[待爬]` `https://aedt.common.toolkit.docs.pyansys.com/version/stable/toolkit/ui_reference/windows.html`
- `[待爬]` `https://aedt.common.toolkit.docs.pyansys.com/version/stable/examples/aedt_common/api_aedt_connect_session.html`
- `[待爬]` `https://aedt.common.toolkit.docs.pyansys.com/version/stable/examples/aedt_common/api_aedt_open_project.html`
- `[待爬]` `https://aedt.common.toolkit.docs.pyansys.com/version/stable/getting_started/example_toolkit.html`
