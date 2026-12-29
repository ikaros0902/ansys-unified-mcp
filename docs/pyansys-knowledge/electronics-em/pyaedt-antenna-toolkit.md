# PyAEDT Antenna Toolkit (`ansys-aedt-toolkits-antenna`)

> 官方文件：<https://aedt.antenna.toolkit.docs.pyansys.com/version/stable/index.html>
> 文件版本：`0.10.0`

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **套件名稱**：`ansys-aedt-toolkits-antenna`（AEDT Antenna Toolkit）
- **定位**：用於加速 Ansys Electronics Desktop (AEDT) / HFSS 天線設計的 Python 介面、Wizard UI 與 CLI 工具，可獨立合成（synthesize）天線尺寸（不需啟動 AEDT），或連線 AEDT 建立 3D 模型與分析設定。
- **支援介面**：
  1. AEDT 內嵌 Wizard（`desktop.add_custom_toolkit("AntennaWizard")`）
  2. 獨立桌面 UI（PySide6，Windows 安裝檔 `Antenna-Toolkit-Installer.exe` 或 Ubuntu 22.04 / 24.04 安裝包）
  3. Python Backend / Model API
  4. PyAEDT CLI（`pyaedt antenna list | synthesize | create`）
- **官方文件實證環境**：
  - 範例執行紀錄顯示 **AEDT `2026.1`**、**PyAEDT `1.11.0`**、**Python `3.15.2`**（Linux UDS gRPC transport）。
  - 獨立安裝包支援 OS：**Windows**、**Ubuntu 22.04**、**Ubuntu 24.04**。
  - 官方頁面未明列最低 Python 版本下限與最舊支援 AEDT 版本。

## 2. 核心依賴套件與安裝指令

### 從 PyPI 安裝

```bash
# 僅安裝 Backend API（不含 UI）
pip install ansys-aedt-toolkits-antenna

# 安裝 Backend + UI（PySide6 桌面介面）
pip install "ansys-aedt-toolkits-antenna[ui]"
```

### 開發者模式安裝與測試

```bash
git clone https://github.com/ansys/pyaedt-toolkits-antenna
cd pyaedt-toolkits-antenna
pip install -e ".[ui]"
run_toolkit

# 含測試與文件依賴
python -m pip install -e . --group tests --group doc
pytest tests -v
```

### 啟動獨立 UI（透過 Python）

```powershell
python .venv\Lib\site-packages\ansys\aedt\toolkits\antenna\run_toolkit.py
```

### Linux（Ubuntu 22.04 / 24.04）安裝包系統依賴

官方文件要求安裝 `wget`、`gnome`、`libffi-dev`、`libssl-dev`、`libsqlite3-dev`、`libxcb-xinerama0`、`build-essential` 以及自行編譯安裝 `zlib`。

### 相關依賴

- `ansys-aedt-core`（PyAEDT，如 `Hfss`、`generate_unique_project_name`）
- `ansys-aedt-toolkits-common`（共用 `ToolkitBackend` 架構與 REST API）
- `PySide6`（`[ui]` extra 桌面介面）
- `PyInstaller`（`[freeze]` extra，可打包為 `dist/antenna_toolkit/Antenna Toolkit.exe`）
- `Pydantic`（CLI 自動由 `Synthesis` Pydantic 模型暴露參數選項）

## 3. 最小可行程式碼範例 (MWE)

### A. 離線合成與 HFSS 建模（Model Level API）

```python
from ansys.aedt.core import Hfss
from ansys.aedt.toolkits.antenna.backend.antenna_models.bowtie import BowTie

# 離線合成（不需 AEDT）
oantenna_synth = BowTie(None)
oantenna_synth.frequency = 12.0

# 連線 AEDT 並於 HFSS 建立天線與設定
aedtapp = Hfss(version="2026.1", non_graphical=True)
oantenna1 = BowTie(aedtapp)
oantenna1.frequency = 12.0
oantenna1.model_hfss()
oantenna1.setup_hfss()
aedtapp.release_desktop()
```

### B. 透過 ToolkitBackend 控制工作流（Toolkit Level API）

```python
from ansys.aedt.toolkits.antenna.backend.api import ToolkitBackend

toolkit = ToolkitBackend()
toolkit.available_antennas
toolkit.set_properties({"substrate_height": 0.1575, "length_unit": "cm"})

toolkit.launch_aedt()
toolkit.wait_to_be_idle()

toolkit.get_antenna("BowTie")
toolkit.release_aedt()
```

### C. CLI 合成與建模（`pyaedt antenna`）

```bash
# 列出支援天線類型（可加 --json 輸出 JSON）
pyaedt antenna list
pyaedt --json antenna list

# 離線合成（不需啟動 AEDT）
pyaedt antenna synthesize bowtie --frequency 2.4
pyaedt antenna synthesize bowtie --params-file my-antenna.yaml

# 連線執行中的 AEDT gRPC 並建立 HFSS 天線
pyaedt antenna create rectangular-patch-edge \
    --port 50051 \
    --frequency 5.8 \
    --substrate-height 1.524 \
    --create-setup \
    --component-3d \
    --sweep 20 \
    --num-cores 8
```

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

### `ToolkitBackend`（`ansys.aedt.toolkits.antenna.backend.api.ToolkitBackend`）

- `ToolkitBackend()` → 初始化後端控制實例
- `.aedt_sessions()` → 取得作用中的 AEDT 工作階段資訊
- `.installed_aedt_version()` → 取得已安裝的 AEDT 版本清單
- `.get_properties()` / `.set_properties(data)` → 讀寫內部屬性模型（如 `length_unit`、`substrate_height`）
- `.launch_aedt()` / `.connect_aedt()` / `.is_aedt_connected()` → 啟動/連線/檢查 AEDT
- `.launch_thread(process, *args)` / `.get_thread_status()` / `.wait_to_be_idle([timeout])` → 背景執行緒管理
- `.open_project([project_name])` / `.save_project([project_path, ...])` / `.get_project_name(project_path)` → 專案存取
- `.connect_design([app_name])` / `.get_design_names()` → 設計連線與查詢
- `.get_antenna(antenna, [synth_only])` → 合成並在 HFSS 建立指定天線
- `.update_hfss_parameters(key, val)` → 更新 HFSS 內參數
- `.analyze()` → 執行 HFSS 求解分析
- `.scattering_results()` → 取得天線散射參數（S-parameters）結果
- `.export_farfield([...])` → 匯出遠場資料（`encode` 啟用時回傳編碼內容）
- `.export_aedt_model([obj_list, ...])` → 匯出 OBJ 模型並支援編碼
- `.serialize_obj_base64(file_path)` → Base64 編碼
- `.release_aedt([...])` → 釋放 AEDT 工作階段

### Antenna Model Level API（`ansys.aedt.toolkits.antenna.backend.antenna_models.*`）

支援類別：`BowTie`、`BowTieRounded`、`BowTieSlot`、`Conical`（horn）、`RectangularPatchEdge`、`RectangularPatchInset` 等（涵蓋 Bowtie、Conical spiral、Custom、Helix、Horn、Patch）。

- `AntennaClass(app, [origin, name])` → `app=None` 時僅做離線合成
- `.frequency` / `.frequency_unit` / `.length_unit` / `.synthesis_parameters` → 調整頻率並取得合成幾何參數（如 `arm_length.value`）
- `.model_hfss()` → `bool`，於 HFSS 建立 3D 幾何模型
- `.setup_hfss()` → `bool`，建立邊界條件、激勵埠與分析設定

### 共用計算類別（`ansys.aedt.toolkits.antenna.backend.antenna_models.common`）

- `TransmissionLine([frequency, frequency_unit]).stripline_calculator(substrate_height, permittivity, impedance)` → 傳輸線阻抗/尺寸計算
- `StandardWaveguide([frequency, frequency_unit])` → 標準波導計算

## 5. 限制、已知坑點或與 IronPython/PyAEDT/GUI 的差異

- **官方文件匯入路徑不一致**：`toolkit/models/index.html` 寫 `from ansys.aedt.toolkits.antenna.backend.models.horn import Conical`，而 `user_guide.html`、`toolkit/models/common.html` 與 `examples/create_antenna_simple.html` 皆寫 `backend.antenna_models.*`；實務上應以實際安裝套件版本結構確認。
- **Wizard UI 單次建立限制**：在 Antenna Wizard 中按下 `Generate` 建立一座 HFSS 天線模型後，無法再建立第二座天線，`Synthesis` 與 `Generate` 按鈕會被停用，必須**重新啟動 toolkit** 才能建立另一座天線。
- **AEDT 內嵌啟動差異**：從 AEDT 內以 `AntennaWizard` 啟動時，`Settings` 分頁會隱藏（因已直接綁定目前 AEDT session）。
- **CLI 前提與旗標位置**：
  - `pyaedt antenna create` 必須先啟動 AEDT 並開啟 gRPC server，且須傳入 `--port`。
  - `--json` 必須放在 `antenna` **之前**（`pyaedt --json antenna ...`）。
  - 覆寫參數檔（YAML/JSON）中的布林值須用 `--no-create-setup`、`--no-component-3d` 等否定旗標。
- **非 IronPython 環境**：本工具為 CPython + PyAEDT gRPC 架構，不可直接於舊版 IronPython 2.7 腳本中呼叫；但可透過 AEDT 的 PyAEDT Console 註冊為 Toolbar Wizard。

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 已追蹤連結狀態表

| 狀態 | 連結 | 說明 |
| --- | --- | --- |
| `[已讀]` | `https://aedt.antenna.toolkit.docs.pyansys.com/version/stable/index.html` | 首頁與工具總覽 |
| `[已讀]` | `https://aedt.antenna.toolkit.docs.pyansys.com/version/stable/getting_started/installation.html` | 安裝、開發模式與打包 |
| `[已讀]` | `https://aedt.antenna.toolkit.docs.pyansys.com/version/stable/getting_started/cli_guide.html` | `pyaedt antenna` CLI 完整指南 |
| `[已讀]` | `https://aedt.antenna.toolkit.docs.pyansys.com/version/stable/getting_started/user_guide.html` | Wizard/UI/API 三種啟動模式 |
| `[已讀]` | `https://aedt.antenna.toolkit.docs.pyansys.com/version/stable/toolkit/ui.html` | Antenna Wizard UI 操作與限制 |
| `[已讀]` | `https://aedt.antenna.toolkit.docs.pyansys.com/version/stable/toolkit/index.html` | API 參考索引 |
| `[已讀]` | `https://aedt.antenna.toolkit.docs.pyansys.com/version/stable/toolkit/_autosummary/ansys.aedt.toolkits.antenna.backend.api.ToolkitBackend.html` | `ToolkitBackend` 方法總表 |
| `[已讀]` | `https://aedt.antenna.toolkit.docs.pyansys.com/version/stable/toolkit/models/index.html` | Antenna Model API 總覽 |
| `[已讀]` | `https://aedt.antenna.toolkit.docs.pyansys.com/version/stable/toolkit/models/common.html` | `TransmissionLine` / `StandardWaveguide` |
| `[已讀]` | `https://aedt.antenna.toolkit.docs.pyansys.com/version/stable/examples/create_antenna_simple.html` | `BowTieRounded` 離線合成與 HFSS 建模範例 |
| `[已讀]` | `https://aedt.antenna.toolkit.docs.pyansys.com/version/stable/examples/antenna_toolkit_example.html` | 完整範例（已抓取解析） |
| `[略過-非核心]` | `https://aedt.antenna.toolkit.docs.pyansys.com/version/stable/contributing.html` | 貢獻指南 |
| `[略過-非核心]` | `https://aedt.antenna.toolkit.docs.pyansys.com/version/stable/changelog.html` | 版本變更紀錄 |

### `[待爬]` 尚未深入的子連結

- `[待爬]` `https://aedt.antenna.toolkit.docs.pyansys.com/version/stable/toolkit/models/bowtie.html`
- `[待爬]` `https://aedt.antenna.toolkit.docs.pyansys.com/version/stable/toolkit/models/conical_spiral.html`
- `[待爬]` `https://aedt.antenna.toolkit.docs.pyansys.com/version/stable/toolkit/models/custom.html`
- `[待爬]` `https://aedt.antenna.toolkit.docs.pyansys.com/version/stable/toolkit/models/helix.html`
- `[待爬]` `https://aedt.antenna.toolkit.docs.pyansys.com/version/stable/toolkit/models/horn.html`
- `[待爬]` `https://aedt.antenna.toolkit.docs.pyansys.com/version/stable/toolkit/models/patch.html`
