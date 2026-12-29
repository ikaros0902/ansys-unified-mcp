# PyMechanical

> 官方文件入口：`https://mechanical.docs.pyansys.com/version/stable`

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **套件名稱**：`ansys-mechanical-core`（模組匯入路徑 `ansys.mechanical.core`）
- **定位**：透過 Python 操作 Ansys Mechanical（結構工程 FEA），支援兩種執行模式：
  - **Embedding mode**（`App` 類別）：在 Python 程序內直接載入 Mechanical（固定為 batch mode，無 GUI），啟動快、具完整物件模型存取，適合 Jupyter Notebook 與互動式腳本。
  - **Remote session mode**（`launch_mechanical()`）：以獨立伺服器程序啟動 Mechanical，透過 gRPC 通訊，可選 batch 或 GUI 模式，適合 CI/CD、Docker 與多實例自動化。
- **平台支援**：官方支援 Windows 與 Linux 的 Ansys Mechanical **2025 R1 及之後版本**；`ansys.mechanical.core` 套件支援於 Windows、Linux 與 macOS（但仍需本機或遠端授權之 Mechanical）。
- **官方版本相容表**（取自 `getting_started/version-support.html`）：

| Ansys Mechanical | Python 3.10–3.11 | Python 3.12–3.13 | Python 3.14 |
| --- | --- | --- | --- |
| 2027 R1 (271) | 不支援 | `0.13.x` (dev only) | `0.13.x` (dev only) |
| 2026 R1 (261) | `0.12.4` – `0.12.12` | `0.12.4` – `0.13.x` | `0.12.8` – `0.13.x` |
| 2025 R2 (252) | `0.11.27` – `0.12.12` | `0.11.27` – `0.13.x` | `0.12.8` – `0.13.x` |
| 2025 R1 (251) | `0.11.12` – `0.12.12` | `0.11.12` – `0.13.x` | `0.12.8` – `0.13.x` |

- **歷史版本參考**：
  - `0.13.0` – `0.13.5`：Python 3.12–3.14（Mechanical 25R1–26R1）。
  - `0.12.8` – `0.12.12`：Python 3.10–3.14。
  - `0.11.2` – `0.11.7`：Python 3.9–3.12。
  - 官方說明：文件內 `0.13.x` 指目前 dev build；PyPI 最新已發布版本為 `0.13.5`。Mechanical 2024 R2 以前或 Python 3.9 屬於歷史相容區間，不在開發版官方支援範圍。

---

## 2. 核心依賴套件與安裝指令

- **前置條件**：本機須安裝已授權的 Ansys Mechanical（安裝程式勾選 `Structures` → `Mechanical Products`）。
- **標準安裝**：
  ```bash
  pip install ansys-mechanical-core
  ```
- **選用擴充依賴（extras）**：
  - `graphics`（3D 視覺化）：`pip install ansys-mechanical-core[graphics]`
  - `rpc`（rpyc 遠端程序呼叫）：`pip install ansys-mechanical-core[rpc]`
  - `mcp`（PyMechanical-MCP AI 整合）：`pip install ansys-mechanical-core[mcp]`
- **離線安裝（Wheelhouse）**：
  自 PyMechanical GitHub Releases 下載對應平台與 Python 版本的 wheelhouse 壓縮檔（例如 Linux Python 3.12）：
  ```bash
  unzip ansys-mechanical-core-v0.12.dev0-wheelhouse-Linux-3.12 wheelhouse
  pip install --no-index --find-links=wheelhouse ansys-mechanical-core
  ```
  *（註：官方頁面擷取時顯示 `unzip ... wheelhouse`；離線安裝標準 pip 命令以 `--no-index --find-links=.` 為主，詳細參數以該頁全文為準。）*

---

## 3. 最小可行程式碼範例 (MWE)

### 3.1 Embedding mode（同程序內嵌）
```python
from ansys.mechanical.core import App

app = App(globals=globals())  # always batch mode
print(app)
Model.AddStaticStructuralAnalysis()
```

### 3.2 Remote session mode（gRPC 遠端／獨立程序）
```python
from ansys.mechanical.core import launch_mechanical

mechanical = launch_mechanical(
    exec_file=path,
    batch=False,
    cleanup_on_exit=False,
)
result = mechanical.run_python_script("2+3")
proj_dir = mechanical.run_python_script("ExtAPI.DataModel.Project.ProjectDirectory")
```

*說明：若僅有單一版本或已設定 PyPIM，文件首頁亦展示無參數呼叫 `app = launch_mechanical()` 後執行 `app.run_python_script("Model.AddStaticStructuralAnalysis()")`。*

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 模式 | 呼叫鏈 | Input | Output / 行為 |
| --- | --- | --- | --- |
| Embedding | `ansys.mechanical.core.App` → `App(globals=globals())` | `globals` dict（將 Mechanical 物件注入全域命名空間） | 回傳 `App` 實例（固定 batch mode）；Linux/WSL 須先以 `mechanical-env python` 啟動 |
| Embedding | `Model` → `AddStaticStructuralAnalysis()` | 無 | 於 Mechanical data model 新增靜態結構分析系統 |
| Remote | `ansys.mechanical.core.launch_mechanical(...)` | `exec_file`, `batch: bool`, `cleanup_on_exit: bool`, `verbose_mechanical: bool`（註：`version` 僅在設定 PyPIM 時使用，一般情況請用 `exec_file`） | 啟動 Mechanical server 並回傳 `Mechanical` 實例 |
| Remote | `ansys.mechanical.core.Mechanical(ip, port, transport_mode)` / `connect_to_mechanical(ip, port)` | `ip`（預設 `127.0.0.1`）、`port`（預設 `10000`）、`transport_mode`（`wnua` / `mtls` / `insecure`） | 連線至既有本機/遠端/Docker Mechanical server |
| Remote | `Mechanical` → `run_python_script(script)` | `str`（欲於 Mechanical 執行的 Python 字串） | 回傳執行結果並寫入 logging；語法或執行錯誤會立即拋出 `grpc.RpcError` |
| Remote | `ExtAPI.DataModel.Project.ProjectDirectory`（透過 `run_python_script`） | 無 | 回傳專案目錄路徑字串 |
| Scripting 入口點 | `ExtAPI`、`DataModel`、`Model`、`Tree`、`Graphics` | — | Embedding 與 Remote 共用之 Mechanical 核心 API 入口（`GeoData` 與 `Geometry`、`Mesh` 與 `MeshData` 分屬不同入口） |
| 批次延遲更新 | `with Transaction():` | Python block | 暫緩背景更新任務至 block 結束後統一套用，大幅加速批次修改 Outline 物件 |
| CLI | `ansys-mechanical [OPTIONS]` | 見下方 CLI 常用參數 | 直接以 server / GUI / batch 模式啟動 Mechanical |

### `ansys-mechanical` CLI 常用參數（取自 `user_guide/cli/ansys-mechanical.html`）
- `-r, --revision <rev>`：指定 Ansys 版本號（如 `261`、`271`），預設由 `ansys-tools-path` 決定。
- `-g, --graphical` / `--readonly`：啟動 GUI 模式；`--readonly` 僅於 GUI 模式有效。
- `--port <port>`：以 gRPC server 模式啟動於指定埠號。
- `--transport-mode <mode>`：`wnua`（Windows 預設，僅 Windows 支援）/ `mtls`（Linux 預設）/ `insecure`。
- `--grpc-host <host>` / `--certs-dir <dir>`：gRPC host（`wnua`/`insecure` 預設 `localhost`）與 `mtls` 憑證目錄。
- `-p, --project-file <file>`：開啟 `.mechdb`（不可與 `-i` 併用）。
- `-i, --input-script <file>` / `--script-args "arg1,arg2"` / `--exit`：執行腳本並傳參（`-i` 不可與 `-p` 併用；非 GUI 下 `--exit` 預設為 true，支援 2024 R1+）。
- `--enginetype <ironpython|cpython>`：指定 `-i` 腳本引擎（**261 起適用**，預設 `ironpython`）。
- `--features <list>`：分號分隔 beta feature flags（選項：`CPython`、`MultistageHarmonic`、`ThermalShells`）。
- `--private-appdata`：隔離 AppData 目錄以支援多實例平行啟動。
- `--info` / `--debug` / `-s, --show-welcome-screen`：顯示系統資訊、啟動除錯視窗或歡迎畫面。

### Docker / WSL 部署重點（取自 `getting_started/docker.html`, `wsl.html`）
- **Docker gRPC 預設安全性**：2025 R2 (252) SP03 及 2026 R1 (261) 之後版本容器預設啟用安全 gRPC（Linux 為 `mtls`）；若需不加密測試，須覆寫 entrypoint 明確加上 `--transport-mode insecure` 並於用戶端傳入 `Mechanical(port=10000, transport_mode="insecure")`。
- **Docker / WSL 授權連線**：透過 `-e ANSYSLMD_LICENSE_FILE=1055@<host>` 傳入授權伺服器，並在 Windows 防火牆放行 `1055` / `2325`。WSL 連線既有容器時亦可用環境變數 `PYMECHANICAL_START_INSTANCE=False`、`pymechanical_port`、`pymechanical_ip`。
- **官方範例分類**（`examples/index.html` 與獨立站）：
  - 主站 Embedding 基礎範例 8 則（bolt pretension、cooling holes thermal、contact debonding fracture、harmonic/modal acoustics、steady state thermal、topology optimization cantilever、valve）。
  - Embedding 進階獨立站（`embedding.examples.mechanical.docs.pyansys.com`）Technology showcase 5 則：Inverse-Solving rotor fan blade with disk、Contact Surface Wear Simulation、Thermal-Stress Cooled Turbine Blade、Nonlinear Rubber Boot Seal、Shape Optimization of a Bracket。
  - Remote session 獨立站（`examples.mechanical.docs.pyansys.com`）含 4 區：Simple workflows（static solve、capture images、show object properties）、PyMechanical tips（output formats & error handling、variable/function scope）、Basic（bolt pretension、LS-DYNA Taylor bar、Trace Mapping）、Technology showcase（Rubber Boot Seal `td_026`、Contact Wear `td_043`）。

### gRPC 安全連線與 Service Pack 對照（取自 `user_guide/remote_session/grpc_security.html`）
- `transport_mode` 參數自 **PyMechanical 0.12.0** 引入；預設為 Windows `wnua`、Linux `mtls`。
- **Service Pack 門檻**：
  - `2027 R1 (271)` / `2026 R1 (261)` 全版本：支援 `insecure`、`wnua` (Win)、`mtls` (Win/Linux)。
  - `2025 R2 (252)`：**SP03+** 支援安全連線；SP03 前僅 `insecure`。
  - `2025 R1 (251)`：**SP04+** 支援安全連線；SP04 前僅 `insecure`。
  - `2024 R2` 及以前：不再官方支援；`2024 R1` 及以前僅支援 `insecure`。可透過安裝目錄 `builddate.txt` 檢查 SP 版本。
- **mTLS 憑證與環境變數**：憑證目錄須含 `ca.crt`、`client.crt`、`client.key`。環境變數 `ANSYS_GRPC_CERTIFICATES` 在 **Windows 僅讀取 User-level（System-level 會被忽略）**，Linux 可設於任意層級。
- **自訂 gRPC channel options**：若連線 IP 與憑證 CN (`localhost`) 不符，可傳 `grpc_options=[("grpc.default_authority", "localhost")]`；`grpc.max_receive_message_length` 由系統自動設定且**不可覆寫**。

### `v271` Mechanical Scripting Stubs 命名空間結構（取自 `api/ansys/mechanical/stubs/v271/index.html`）
- 總計收錄 **1,994** 個獨立 stub 頁面，三大頂層命名空間：
  - `Ansys.ACT`（1,080 頁）：`Automation` (965)、`Mechanical` (50)、`Interfaces` (37)、`Core` (13)、`Common` (11)、`Math` (3)。
  - `Ansys.Mechanical`（910 頁）：`DataModel` (831)、`Graphics` (28)、`ExternalData` (15)、`Table` (8)、`Interfaces` (7)、`Application` (6)、`UI` (6)、`Selection` (4)、`Materials` (2)、`Math` (2)。
  - `Ansys.Core`（3 頁）：含 `Units` (2)。
- `Ansys.ACT.Automation.Mechanical` 主要子命名空間：`Results` (426)、`BoundaryConditions` (108)、`FE` (80)、`ImportedLoads` (26)、`AdditiveManufacturing` (25)、`MeshControls` (22)、`Connections` (15)、`AnalysisSettings` (6)、`GeometryEngine` (6)、`GeometryEngineById` (5)。

---

## 5. 限制、已知坑點或與 IronPython/ACT 的差異

### 官方 PyMechanical 文件明載
- **Embedding mode = Batch mode**：腳本若在 Mechanical GUI Scripting window 正常、但在 PyMechanical Embedding mode 失敗，**未必是 PyMechanical bug**，很可能是 Mechanical batch mode 限制。可用 CLI `ansys-mechanical -i script.py` 驗證。
- **Remote mode 的 `version` 參數陷阱**：`launch_mechanical()` 的 `version` 參數僅在設定 **PyPIM** 時生效；一般本機環境應明確傳入 `exec_file`。
- **錯誤攔截**：Remote mode 的 `run_python_script()` 會即時拋出 `grpc.RpcError`（例如語法錯誤 `"unexpected token '**'"`）。
- **Troubleshooting 常見排查**（取自 `getting_started/troubleshooting.html`）：找不到執行檔時傳入 `exec_file`（Windows 為 `.../aisol/bin/winx64/AnsysWBU.exe`，Linux 為 `.../aisol/.workbench`）並可加 `verbose_mechanical=True` 印出主控台除錯輸出；命令列測試 `ansys-mechanical -g --port 10000` 若失敗，常見原因為授權伺服器設定、VPN 干擾或缺少相依套件。Linux 上 VS Code 除錯可先執行 `mechanical-env -r 271 env > .vscode/.env` 並於 `launch.json` 指向該 `envFile`。
- **Docker `.dockerignore` 最小化陷阱**：官方倉庫之 Docker 設定僅為實驗性最小化映像，`.dockerignore` 刻意排除大量安裝檔案；若容器內缺少特定功能，須自行檢視並調整 `.dockerignore`。
- **工具定位差異**：
  - `ACT in Mechanical`：客製化框架，可擴充 data model、註冊 callback、整合外部求解器。
  - `Scripting in Mechanical`：共用同一套 Mechanical API，但僅能於 Mechanical 內部執行，預設使用 **IronPython 2.7**。
  - `PyMechanical`：可在外部標準 CPython 環境驅動 Mechanical API。

### 本地 `D:\ANSYS_DOC` 交叉證據（`Ansys_Scripting_in_Mechanical_Guide.md`, Release 2026 R1）
- **Python 引擎切換**：自 2026 R1 起，Mechanical 內部支援 **IronPython (Python 2.x，預設)** 與 **CPython (Python 3.x)** 雙引擎。ACT XML 可透過 `<engine context="Mechanical" type="CPython"></engine>` 切換（**CPython 僅支援 Mechanical**）。
- **IronPython vs CPython / Python.NET 關鍵差異**：
  1. C# `out` 參數：IronPython 不必傳入 `out` 引數；CPython (Python.NET) **必須傳入 `out` 引數**（雖不可修改，但可解包回傳值）。
  2. `ToString()` 與 `Count`：改用 `str()` 取代 `ToString()`、改用 `len()` 取代 Python list 的 `Count`。
  3. Enum 匯入與保留字：Python.NET 須用 `from Namespace.Namespace import EnumName as NewEnumName`；遇到 `None` 等保留字 enum 值（如 `SpringPreloadType.None`）須改用 `System.Enum.Parse(EnumType, "None")`。
  4. `import System` 順序：Python.NET 中**必須先 `import clr` 再 `import System`**。
  5. JSON 套件：Python.NET 不支援 `Newtonsoft.Json`，須改用標準庫 `json`。
  6. UI Toolkit 限制：`Ansys.UI.Toolkit` 含隱藏屬性（hiding properties）問題，在 CPython 下未完整支援；且 Linux 上不支援 `FileOpen`、`FolderOpen`、`PropertyTable` 控制項。
  7. ACT 2026 R1 已知限制：`ExtAPI.Graphics.ExportScreenToImage()` 在 Mechanical 未開啟（batch / DX DoE）時無法運作；External Model 單一 body part 的 `Tree.AllObjects` 可能回傳 2 筆同名物件（須用 `DataModel.Tree.Find` 或檢查 `GetType()`）；`SetLoadCombinationType/GetLoadCombinationType` 改採 `LoadCombinationType` enum 而非 int。
  8. 擴充檔名與引擎一致：以 CPython 撰寫之 ACT 擴充必須使用唯一檔名，且 Extension 與 Scripting Console 引擎必須一致才能互動。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 尚未深入的子連結
*本檔原列 4 項 `[待爬]` 已全數實抓並整合至第 4 節與下方狀態表（零剩餘 `[待爬]`）。*

### 已追蹤連結狀態表

| 頁面 | URL | 狀態 |
| --- | --- | --- |
| 首頁 | `https://mechanical.docs.pyansys.com/version/stable/index.html` | `[已讀]` |
| Getting started | `https://mechanical.docs.pyansys.com/version/stable/getting_started/index.html` | `[已讀]` |
| Installation | `https://mechanical.docs.pyansys.com/version/stable/getting_started/installation.html` | `[已讀]` |
| Version support | `https://mechanical.docs.pyansys.com/version/stable/getting_started/version-support.html` | `[已讀]` |
| Choose your mode | `https://mechanical.docs.pyansys.com/version/stable/getting_started/choose_your_mode.html` | `[已讀]` |
| Launching PyMechanical | `https://mechanical.docs.pyansys.com/version/stable/getting_started/running_mechanical.html` | `[已讀]` |
| Docker setup | `https://mechanical.docs.pyansys.com/version/stable/getting_started/docker.html` | `[已讀]` |
| WSL | `https://mechanical.docs.pyansys.com/version/stable/getting_started/wsl.html` | `[已讀]` |
| Troubleshooting | `https://mechanical.docs.pyansys.com/version/stable/getting_started/troubleshooting.html` | `[已讀]` |
| Embedding overview | `https://mechanical.docs.pyansys.com/version/stable/user_guide/embedding/overview.html` | `[已讀]` |
| Remote session overview | `https://mechanical.docs.pyansys.com/version/stable/user_guide/remote_session/overview.html` | `[已讀]` |
| gRPC security & SP matrix | `https://mechanical.docs.pyansys.com/version/stable/user_guide/remote_session/grpc_security.html` | `[已讀]` |
| Scripting fundamentals | `https://mechanical.docs.pyansys.com/version/stable/user_guide/scripting/overview.html` | `[已讀]` |
| CLI `ansys-mechanical` | `https://mechanical.docs.pyansys.com/version/stable/user_guide/cli/ansys-mechanical.html` | `[已讀]` |
| Mechanical Scripting API (`v271` stubs 結構) | `https://scripting.mechanical.docs.pyansys.com/version/stable/api/ansys/mechanical/stubs/v271/index.html` | `[已讀]` |
| Examples | `https://mechanical.docs.pyansys.com/version/stable/examples/index.html` | `[已讀]` |
| Embedding examples 獨立站 | `https://embedding.examples.mechanical.docs.pyansys.com/examples/index.html` | `[已讀]` |
| Remote session examples 獨立站 | `https://examples.mechanical.docs.pyansys.com/examples/index.html` | `[已讀]` |
| API reference | `https://mechanical.docs.pyansys.com/version/stable/api/index.html` | `[已讀]` |
| FAQs | `https://mechanical.docs.pyansys.com/version/stable/faq.html` | `[已讀]` |
| Contribute / Blog | `contribute.html` / `blog/index.html` | `[略過-非核心]` |
