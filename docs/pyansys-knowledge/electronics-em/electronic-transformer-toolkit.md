# Electronic Transformer ToolKit — PyETK (`ansys-pyetk`)

> 官方文件：<https://etk.docs.pyansys.com/version/stable/index.html>
> 文件版本：`0.6.0`

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **套件名稱**：`ansys-pyetk`（Electronic Transformer ToolKit, PyETK）
- **定位**：基於 PyAEDT 與 PyAEDT Common Toolkit 的電子變壓器自動化設計與 Maxwell 3D 建模工具。支援兩大建構拓撲：**Wound（繞線式）**與 **Planar（平面 PCB 式）**。
- **支援介面**：
  1. 獨立桌面 UI（Windows 安裝檔 `PyETK-Installer-Windows.exe` 或 Ubuntu 22.04 / 24.04 安裝包）
  2. AEDT 內嵌啟動（自動綁定當前 AEDT session）
  3. Python Backend API（`ToolkitBackend`）
- **官方文件實證環境**：
  - 範例執行紀錄顯示 **AEDT `2027.1`**（`C:\Program Files\ANSYS Inc\v271\AnsysEM`）、**PyAEDT `1.12.0`**、**Python `3.14.11`**（Windows gRPC transport `wnua`）。
  - 獨立安裝包支援 OS：**Windows**、**Ubuntu 22.04**、**Ubuntu 24.04**。
  - 開發工具鏈採用 **`uv`**（`uv venv`、`uv pip install`、`uv run run_toolkit`）。

## 2. 核心依賴套件與安裝指令

### 從 PyPI 安裝

```bash
# 僅安裝 Backend API
pip install ansys-pyetk

# 安裝 Backend + UI
pip install "ansys-pyetk[ui]"
```

### 開發者模式安裝與測試（官方推薦 `uv`）

```bash
git clone https://github.com/ansys/ansys-pyetk
cd ansys-pyetk
python -m pip install -U pip uv
uv venv
uv pip install -e ".[ui]"
uv run run_toolkit

# 開發與測試環境
python -m uv pip install -e .[tests,doc]
uv run pytest tests -v
```

### 打包為獨立可執行檔（PyInstaller）

```bash
uv pip install -e .[freeze]
uv run pyinstaller frozen.spec
# 輸出：dist/ansys_pyetk/Electronic Transformer Toolkit.exe
```

## 3. 最小可行程式碼範例 (MWE)

```python
from pathlib import Path
import sys
from ansys.aedt.toolkits.electronic_transformer.backend.api import ToolkitBackend

toolkit_api = ToolkitBackend()
toolkit_api.properties.non_graphical = False
toolkit_api.properties.aedt_version = "2027.1"

# 載入變壓器設計 JSON（如 RM_wound_circular.json）
json_path = Path(r"path\to\RM_wound_circular.json")
toolkit_api.load_properties_from_json(json_path)

# 於背景執行緒啟動 AEDT 並等待就緒
toolkit_api.launch_thread(toolkit_api.launch_aedt)
if not toolkit_api.wait_to_be_idle():
    print("AEDT not initialized.")
    sys.exit(1)

# 建立完整變壓器模型（含 Core、Bobbin、Winding、Matrix、Maxwell Circuit 與報表）
setup = toolkit_api.create_model()
```

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

### `ToolkitBackend`（`ansys.aedt.toolkits.electronic_transformer.backend.api.ToolkitBackend`）

繼承自 `AEDTCommon`（可直接存取 `.properties`、`.launch_aedt()`、`.launch_thread()`、`.wait_to_be_idle()` 等方法）：

- `ToolkitBackend()` → 初始化控制物件
- `.load_properties_from_json(file_path: str)` → 載入變壓器配置 JSON
- `.validate_json(data: pathlib.Path)` → 驗證 JSON 格式
- `.validate_model(frontend_properties=None)` → 回傳 `(bool, list[str])`（驗證狀態與錯誤訊息清單）
- `.create_core_geometry(frontend_properties=None)` → 建立磁芯，回傳 `Core` 物件（`backend.workflows.core.Core`）
- `.create_bobbin_geometry(frontend_properties=None)` → 建立骨架，回傳 `Bobbin` 物件（`backend.workflows.bobbin.Bobbin`）
- `.create_winding_geometry(frontend_properties=None)` → 建立繞組，回傳 `Winding` 物件（`backend.workflows.winding.Winding`）
- `.create_model(frontend_properties=None)` → 建立完整變壓器模型（Maxwell 3D + Maxwell Circuit + Winding/CoilTerminal + Matrix），回傳 `ETK` 物件（`backend.workflows.etk.ETK`）

### JSON 配置與 ACT 遷移

- 舊版無版本號的 ACT ETK JSON（含 `core_dimensions`、`winding_definitions`、`setup_definitions`）可直接透過 PyETK UI **Open** 匯入，再用 **Save As** 轉存為版本化 PyETK JSON。
- Litz 導線設計存為 JSON 格式版本 **`0.3.0`**；舊格式 `Rectangular`、`Circular`、`Litz` 仍相容，矩形 Litz 儲存為 `Litz Rectangular`。

## 5. 限制、已知坑點或與 IronPython/PyAEDT/GUI 的差異

- **Planar 變壓器導線類型限制**：Planar 僅支援矩形導線：`Rectangular (Solid)` 與 `Rectangular (Litz)`。
- **Litz 股線建模機制**：
  - Litz 股線是以 **Maxwell 材料屬性**表示，而非建立多股實體幾何；同一側（side）的所有層共用同一個 Litz 材料與股線規格。
  - 總股線截面積不得超過束線（bundle）面積。
  - PyETK 會自動停用導線渦流效應（eddy effects）且不建立手動 skin layer，並自動建立 `StrandedLoss` / `StrandedLossAC` 對頻率報表。
  - 物理假設：Litz 損耗模型假設**單股直徑不大於關注頻率下的趨膚深度（skin depth）**。
  - JSON 必填欄位：Litz JSON 必須為每個導線材料提供 `materials` 條目，並為每一側提供非空的連接設定。
- **自訂材料與磁芯資料庫覆蓋限制**：
  - `material_properties.json` 與 `core_dimensions.json` 的使用者覆蓋檔（與內建資料 key-by-key 合併）**僅在 Standalone 應用**（`%APPDATA%\Ansys\Electronic Transformer toolKit\data`）或設定環境變數 `PYAEDT_TOOLKIT_CONFIG_DIR`（`<DIR>\data`）時生效。
  - **從原始碼或 `pip` 安裝執行時，不會載入使用者覆蓋檔。**
- **文件筆誤備註**：`installation.html` 與 `api_example.html` 內部分敘述誤寫 `PyEDT`（實指 `PyETK`）。
- **AEDT 內嵌 UI 差異**：從 AEDT 啟動 UI 時，左上/設定的 `Settings` 圖示會隱藏（直接綁定該 AEDT session）。

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 已追蹤連結狀態表

| 狀態 | 連結 | 說明 |
| --- | --- | --- |
| `[已讀]` | `https://etk.docs.pyansys.com/version/stable/index.html` | 首頁與工具定位 |
| `[已讀]` | `https://etk.docs.pyansys.com/version/stable/getting_started/installation.html` | 安裝檔、PyPI、`uv` 開發模式與打包 |
| `[已讀]` | `https://etk.docs.pyansys.com/version/stable/getting_started/dimensioning.html` | Wound / Planar 拓撲說明 |
| `[已讀]` | `https://etk.docs.pyansys.com/version/stable/user_guide/common_framework.html` | 共用框架、Settings、Log 與 Help |
| `[已讀]` | `https://etk.docs.pyansys.com/version/stable/user_guide/transformer_builder.html` | Transformer Builder、Litz 規則與 JSON `0.3.0` |
| `[已讀]` | `https://etk.docs.pyansys.com/version/stable/user_guide/custom_databases.html` | 自訂材料與磁芯資料庫覆蓋機制 |
| `[已讀]` | `https://etk.docs.pyansys.com/version/stable/api/index.html` | `ToolkitBackend` 完整 API 簽名 |
| `[已讀]` | `https://etk.docs.pyansys.com/version/stable/examples/api_example.html` | Python API 建立 RM Wound 變壓器完整實證 |
| `[已讀]` | `https://etk.docs.pyansys.com/version/stable/examples/act_to_pyetk_example.html` | ACT JSON 遷移至 PyETK JSON 指南 |
| `[略過-非核心]` | `https://etk.docs.pyansys.com/version/stable/changelog.html` | 版本變更紀錄 |

### `[待爬]` 尚未深入的子連結

- `[待爬]` `https://etk.docs.pyansys.com/version/stable/examples/ui_example.html`
- `[待爬]` `https://etk.docs.pyansys.com/version/stable/_modules/ansys/aedt/toolkits/electronic_transformer/backend/api.html`（原始碼參考頁）
