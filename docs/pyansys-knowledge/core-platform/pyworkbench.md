# PyWorkbench (`ansys-workbench-core`)

> 來源文件：[`https://workbench.docs.pyansys.com/version/stable/`](https://workbench.docs.pyansys.com/version/stable/)（文件版本 `0.15.0`）

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PyWorkbench（套件／模組：`ansys-workbench-core` / `ansys.workbench.core`）
- **文件版本**：`0.15.0`
- **適用 ANSYS 版本**：需具備授權的 **Ansys Workbench 24.2 或以上版本**（官方 `Getting started` 明載："version 24.2 or later"；範例中亦使用 `version="251"`）。
- **支援作業系統**：支援 Windows 與 Linux 本機啟動，並支援透過認證遠端啟動 Windows 機器上的 Workbench server。
- **Python 版本相容性**：已讀所有官方頁面（包含 `installing/windows.html`、`installing/linux.html`、`installing/development.html`、`cheatsheet.pdf`）**均未明列 Python 版本上下限**；僅明載需搭配有效授權的 Ansys Workbench 24.2+。

## 2. 核心依賴套件與安裝指令

- **Windows / Linux 本機安裝（PyPI）**：
  ```bash
  python -m pip install ansys-workbench-core
  ```
- **離線 Artifacts 安裝（`0.15.0`）**：
  - Wheel：`python -m pip install ansys_workbench_core-0.15.0-py3-none-any.whl`（0.02 MB，SHA-256：`da7661ff2ab1f23275ec91cfe6e53b9111ed2e58c4ac3f274b6751b59e2a0e5a`）
  - Source：`python -m pip install ansys_workbench_core-0.15.0.tar.gz`（0.02 MB，SHA-256：`af9e0de0ffc55b98f8571331f434d57d9f1bfc1add7bd05a808624d8e75cdf70`）
- **開發者模式安裝**：
  ```bash
  git clone git@github.com:ansys/pyworkbench
  py -m venv <venv>        # Windows；Linux/UNIX 用 python -m venv <venv>
  <venv>\Scripts\Activate.ps1   # PowerShell；CMD 用 activate.bat；Linux 用 source <venv>/bin/activate
  python -m pip install --editable .
  ```
- **安裝驗證指令**：
  ```python
  from ansys.workbench.core import launch_workbench
  launch_workbench()
  ```
- **官方文件狀態**：已讀頁面未獨立列出 `ansys-workbench-core` 的底層相依套件清單。
- **可選整合套件（依 User Guide / Cheat Sheet 範例）**：
  - `ansys.mechanical.core`（`connect_to_mechanical`）
  - `ansys.fluent.core`（`connect_to_fluent`）
  - `ansys.sherlock.core`（`launcher.connect_grpc_channel`）

## 3. 最小可行程式碼範例 (MWE)

### 本機或遠端啟動 Workbench Server 並連線

```python
from ansys.workbench.core import launch_workbench

# 本機啟動 (Windows 或 Linux)
wb = launch_workbench(
    show_gui=False,
    version="251",
    server_workdir="path_to_a_dir_on_server",
    client_workdir="path_to_a_dir_on_client",
)

# 執行 IronPython Workbench 腳本並以 JSON 回傳結果
import json
result = wb.run_script_string(r"""import json
messages = [m.Summary for m in GetMessages()]
wb_script_result = json.dumps(messages)
""")
```

### 連線至既有的 Workbench Server

```python
# 1. 先於既有 Workbench Command Window 執行：StartServer() 取得 port
from ansys.workbench.core import connect_workbench

wb = connect_workbench(host="server_machine_name_or_IP", port=server_port_number)
```

### 在 Workbench 內啟動 PyMechanical 服務

```python
from ansys.mechanical.core import connect_to_mechanical

sys_name = wb.run_script_string(r"""import json
wb_script_result=json.dumps(GetTemplate(TemplateName="Static Structural (ANSYS)").CreateSystem().Name)
""")
server_port = wb.start_mechanical_server(system_name=sys_name)
mechanical = connect_to_mechanical(ip="localhost", port=server_port)

# 結束時停止服務
wb.stop_mechanical_server(system_name=sys_name)
```

### 在 Workbench 內啟動 PyFluent / PySherlock（自官方 Cheat Sheet）

```python
import ansys.fluent.core as pyfluent

sys_name = wb.run_script_string(r"""import json
wb_script_result = json.dumps(GetTemplate(TemplateName="FLUENT").CreateSystem().Name)
""")
server_info_file = wb.start_fluent_server(system_name=sys_name)
fluent = pyfluent.connect_to_fluent(server_info_file_name=server_info_file)
```

```python
from ansys.sherlock.core import launcher as pysherlock

sys_name = wb.run_script_string(r"""import json
wb_script_result = json.dumps(GetTemplate(TemplateName="SherlockPre").CreateSystem().Name)
""")
server_port = wb.start_sherlock_server(system_name=sys_name)
sherlock = pysherlock.connect_grpc_channel(port=server_port)
```

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

以下皆萃取自官方 `User guide` 與 `api/ansys/workbench/core/index.html`：

- **模組結構**：`ansys.workbench.core`
  - Submodules：`public_api`、`workbench_client`、`workbench_launcher`
  - Attribute：`__version__`
- **連線與啟動（`public_api.py` 完整簽名）**：
  - `ansys.workbench.core.launch_workbench(show_gui=True, version=None, client_workdir=None, server_workdir=None, port=-1, use_insecure_connection=False, host=None, username=None, password=None) -> WorkbenchClient`
    - `version`：必須為 3 碼 `"242"` 或以上（`None` 使用最新安裝版本）。
    - `port=-1`：自動決定 port；`client_workdir=None` 使用系統暫存目錄；`server_workdir=None` 使用 Workbench 偏好設定暫存目錄。
    - `use_insecure_connection`：預設 `False`。
    - 遠端啟動（Windows）需提供 `host`、`username`、`password`。
  - `ansys.workbench.core.connect_workbench(port, client_workdir=None, host=None, security='mtls') -> WorkbenchClient`
    - `security`：支援 `'mtls'`（預設）、`'wnua'`、`'insecure'`。
- **類別摘要**：
  - `workbench_client.WorkbenchClient`：PyWorkbench client 方法封裝。
  - `workbench_launcher.Launcher`：本機或遠端啟動 Workbench server。
- **腳本執行（Server 端 IronPython）**：
  - `wb.run_script_file(filename, log_level="info")` → 執行位於 client 工作目錄的腳本檔（`log_level` 預設 `"error"`，可輸出 info/warning/error）。
  - `wb.run_script_string(script_str)` → 執行字串腳本；可透過腳本內全域變數 `wb_script_result`（JSON 字串）回傳資料。
- **檔案傳輸與封存**：
  - `wb.upload_file("model?.prt", "*.agdb", "/path/to/some/file")` → 支援萬用字元，從 client 工作目錄或絕對路徑上傳至 server 工作目錄。
  - `wb.download_file("*.out", show_progress=False)` → 從 server 工作目錄下載至 client（預設顯示進度條）。
  - `wb.upload_file_from_example_repo("pymechanical-integration/agdb/two_pipes.agdb")` → 自 `ansys/example-data` 儲存庫的 `pyworkbench` 子目錄直接上傳。
  - `wb.download_project_archive(archive_name="my_project_archive", include_solution_result_files=False)` → 儲存、封存並下載 Workbench 專案。
- **子系統 PyAnsys gRPC 服務生命週期**：
  - `wb.start_mechanical_server(system_name=sys_name)` → 回傳 `server_port`；`wb.stop_mechanical_server(system_name=sys_name)`
  - `wb.start_fluent_server(system_name=sys_name)` → 回傳 `server_info_file`；`wb.stop_fluent_server(system_name=sys_name)`
  - `wb.start_sherlock_server(system_name=sys_name)` → 回傳 `server_port`；`wb.stop_sherlock_server(system_name=sys_name)`

## 5. 限制、已知坑點或與 IronPython/ACT/Workbench Journal 的差異

- **混合執行模型（CPython gRPC Client + Server 端 IronPython）**：PyWorkbench client 本身運行於外部 CPython，但透過 `run_script_string` / `run_script_file` 送出的腳本仍是 **IronPython-based Workbench 腳本**（與 ACT/Workbench Journal 相同），必須遵守 IronPython 語法與 Workbench API（如 `GetTemplate`、`CreateSystemFromTemplate`、`GetMessages()`、`GetServerWorkingDirectory()`）。
- **回傳值序列化的顯式約定**：`run_script_string` / `run_script_file` 不會自動回傳任意 Python 物件，必須在 server 腳本中將結果轉成 JSON 字串並指派給全域變數 `wb_script_result`。
- **雙端工作目錄隔離**：client 與 server 各自維護工作目錄（`client_workdir` / `server_workdir`），需透過 `upload_file` / `download_file` 交換檔案；server 端腳本須呼叫 `GetServerWorkingDirectory()` 取得檔案位置。
- **服務端啟動依賴**：連線既有 Workbench 時，必須先在 Workbench Command Window 呼叫 `StartServer()` 取得 port。
- **文件層級差異**：`getting-started.html` 明載僅支援 Workbench 24.2+；更早版本（如 24.1）未列於支援範圍。

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 尚未深入的子連結（`[待爬]`）

- 無（原第 6 節 8 項 `[待爬]` 連結已於 Phase 2 續爬完成；`examples.workbench.docs.pyansys.com` 為外部範例索引頁，版本 `0.6.0`，含 Basic / Advanced examples 入口）。

### 已追蹤連結狀態表

| 層級 | URL | 狀態 | 備註 |
| --- | --- | --- | --- |
| L0 | `https://workbench.docs.pyansys.com/version/stable/` | `[已讀]` | 首頁，版本 0.15.0 |
| L1 | `https://workbench.docs.pyansys.com/version/stable/getting-started.html` | `[已讀]` | Workbench 24.2+ 需求 |
| L1 | `https://workbench.docs.pyansys.com/version/stable/user-guide.html` | `[已讀]` | 核心工作流與 PyMechanical/PyFluent/PySherlock 整合 |
| L1 | `https://workbench.docs.pyansys.com/version/stable/api/index.html` | `[已讀]` | API 索引 |
| L1 | `https://workbench.docs.pyansys.com/version/stable/examples.html` | `[已讀]` | 外連至 examples.workbench.docs.pyansys.com |
| L1 | `https://workbench.docs.pyansys.com/version/stable/changelog.html` | `[略過-非核心]` | 版本異動日誌 |
| L1 | `https://workbench.docs.pyansys.com/version/stable/artifacts.html` | `[略過-非核心]` | 建置產物 |
| L2 | `https://workbench.docs.pyansys.com/version/stable/getting-started/installing.html` | `[已讀]` | 僅含平台連結 |
| L2 | `https://workbench.docs.pyansys.com/version/stable/getting-started/connection.html` | `[已讀]` | 本機/遠端連線步驟 |
| L2 | `https://workbench.docs.pyansys.com/version/stable/api/ansys/workbench/core/index.html` | `[已讀]` | 子模組清單 |
| L3 | `https://workbench.docs.pyansys.com/version/stable/getting-started/installing/windows.html` | `[已讀]` | `pip install ansys-workbench-core`、wheel/sdist 0.15.0 SHA-256，未列 Python 版本上下限 |
| L3 | `https://workbench.docs.pyansys.com/version/stable/getting-started/installing/linux.html` | `[已讀]` | Linux 安裝指令與 artifacts，未列 Python 版本上下限 |
| L3 | `https://workbench.docs.pyansys.com/version/stable/getting-started/installing/development.html` | `[已讀]` | 開發者 editable 安裝步驟 |
| L3 | `https://workbench.docs.pyansys.com/version/stable/api/ansys/workbench/core/public_api/index.html` | `[已讀]` | `launch_workbench` / `connect_workbench` 完整簽名與預設值 |
| L3 | `https://workbench.docs.pyansys.com/version/stable/api/ansys/workbench/core/workbench_client/index.html` | `[已讀]` | 僅列 `WorkbenchClient` 類別摘要 |
| L3 | `https://workbench.docs.pyansys.com/version/stable/api/ansys/workbench/core/workbench_launcher/index.html` | `[已讀]` | 僅列 `Launcher` 類別摘要 |
| L3 | `https://workbench.docs.pyansys.com/version/stable/_static/cheatsheet.pdf` | `[已讀]` | 2 頁 PDF，補齊 PyFluent / PySherlock 與 Unarchive 工作流範例 |
| L3 | `https://examples.workbench.docs.pyansys.com` | `[已讀]` | 範例首頁（0.6.0，僅 Basic/Advanced 入口連結） |
