# PyAEDT (`pyaedt` / `ansys.aedt.core`)

> 來源文件：[`https://aedt.docs.pyansys.com/version/stable/`](https://aedt.docs.pyansys.com/version/stable/)（文件版本：**1.12.0**；官方具 **✨ MCP Server available** 徽章，對應 [`https://github.com/ansys/pyaedt-mcp`](https://github.com/ansys/pyaedt-mcp) / [`https://aedt-mcp.docs.pyansys.com/`](https://aedt-mcp.docs.pyansys.com/)）

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PyAEDT（PyPI 套件：`pyaedt`；新命名空間：`ansys.aedt.core`，舊版為 `pyaedt`）。
- **授權**：MIT License（執行仍需合法授權的 Ansys Electronics Desktop）。
- **適用 Ansys 產品**：Ansys Electronics Desktop (AEDT) **2022 R1 或更新版本**（亦支援 AEDT Student Version）。官方重點測試涵蓋 **HFSS**、**Icepak**、**Maxwell 3D**，並支援 **Maxwell 2D**、**Maxwell Circuit**、**Q3D / Q2D Extractor**、**HFSS 3D Layout**、**Mechanical**、**RMXprt**、**EMIT**、**Circuit (Nexxim)**、**Twin Builder**、**FilterSolutions** 與 **EDB**。
- **AEDT 內建 PyAEDT**：自 **AEDT 2026 R2 Service Pack 2** 起，PyAEDT 隨 AEDT 安裝包附帶（僅含主要執行期依賴，不含 optional extras）。
- **Python 版本相容性**：
  - **Linux（AEDT 2024 R2+）**：明載支援 **CPython 3.12 through 3.15**。
  - **離線 Wheelhouse（Windows / Linux）**：官方 Releases 提供 CPython **3.12、3.13、3.14、3.15** wheelhouse。
  - **AEDT 內嵌 CPython / 安裝腳本對應**（Installation 頁 Note）：AEDT 2023 R1 以下對應 Python 3.7 wheelhouse；AEDT 2023 R2 ~ 2026 R2 對應 Python 3.10 wheelhouse；**AEDT 2027 R1+** 以 **Python 3.13** 為基礎直譯器。
- **通訊介面相容矩陣（`Versions and interfaces` 頁）**：

| Ansys 版本 | 建議介面 | gRPC 支援 | COM 支援 |
| --- | --- | --- | --- |
| AnsysEM 2025 R1 | gRPC | YES | NO*（已棄用） |
| AnsysEM 2024 R2 | gRPC | YES | NO*（已棄用） |
| AnsysEM 2024 R1 | gRPC | YES | NO*（已棄用） |
| AnsysEM 2023 R2 | gRPC | YES | YES*（不建議） |
| AnsysEM 2023 R1 | gRPC | YES | YES*（不建議） |
| AnsysEM 2022 R2 | gRPC | YES* | YES |
| AnsysEM 2022 R1 | — | NO | YES |
| AnsysEM 2021 R2 | — | NO | YES |

- **PyEDB gRPC 整合**：自 AEDT 2025 R2 起支援，**AEDT 2026 R1 起預設啟用**（透過 `settings.pyedb_use_grpc = True`）。
- **官方 MCP 徽章**：首頁明確標示 `MCP Server available — Use PyAEDT-MCP directly from your AI assistant`，對應開源專案 `ansys/pyaedt-mcp`（Apache-2.0 license，`src/ansys/aedt/mcp`）。

## 2. 核心依賴套件與安裝指令

```bash
# 基本安裝（PyPI / Conda-Forge）
pip install pyaedt
conda install -c conda-forge pyaedt

# 安裝完整依賴與選用元件
pip install pyaedt[all]

# 若不使用 gRPC（需舊版 .NET 依賴）
pip install pyaedt[dotnet]

# 離線 wheelhouse 安裝範例（Windows Python 3.12）
pip install --no-cache-dir --no-index --find-links=file:///<path_to_wheelhouse>/PyAEDT-v<release_version>-wheelhouse-Windows-3.12 pyaedt[all]
# 若需 .NET 依賴（AEDT 2026 R1 前使用 PyEDB）改用 pyaedt[all-dotnet]
```

安裝後將 PyAEDT 註冊至 AEDT Automation Ribbon / PersonalLib（或 syslib）：

```python
from ansys.aedt.core.extensions.installer.pyaedt_installer import (
    add_pyaedt_to_aedt,
    add_extension_manager,
)

# 完整安裝面板與 Extension Manager
add_pyaedt_to_aedt(r"path_to_aedtlib")
# 集中管理 venv 時可跳過 Version Manager
add_pyaedt_to_aedt(r"path_to_aedtlib", skip_version_manager=True)
# 搭配 AEDT 2026 R2 SP2 內建 PyAEDT 單獨安裝 Extension Manager
add_extension_manager("YourPersonalLibPath")
```

Linux 環境變數設定（必須在啟動 Python 前設定）：

```bash
export ANSYSEM_ROOT261=/path/to/AnsysEM/v261/AnsysEM
export LD_LIBRARY_PATH=$ANSYSEM_ROOT261:$LD_LIBRARY_PATH
# 若非 root 使用者 $PATH 缺 /usr/sbin（ss 工具用於 session 探索）
export PATH=$PATH:/usr/sbin
```

## 3. 最小可行程式碼範例 (MWE)

### 顯式 `Desktop` Context Manager（官方建議，確保確定性釋放）

```python
from ansys.aedt.core import Desktop, Hfss, Maxwell3d

with Desktop(
    version="2026.1",
    non_graphical=True,
    new_desktop=True,
) as d:
    version = d.aedt_version_id
    hfss = Hfss()
    maxwell = Maxwell3d()
    # ... 執行建模、求解與後處理 ...
# 離開 with 區塊自動關閉 AEDT
```

### 隱式啟動與儲存專案

```python
import ansys.aedt.core

cir = ansys.aedt.core.Circuit(non_graphical=False)
cir.save_project("my_project.aedt")
cir.release_desktop(close_projects=True, close_desktop=True)
```

### CLI 快速指令（全部支援 `--json`）

```bash
pyaedt --json version
pyaedt aedt-versions
pyaedt session start -v 2026.1 -ng --port 50051
pyaedt session list
pyaedt project list --port 50051
pyaedt session stop --port 50051
```

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

- **Session 啟動與管理（`ansys.aedt.core`）**：
  - `launch_desktop(version, non_graphical, new_desktop, close_on_exit, student_version) -> Desktop`
  - `Desktop(version, non_graphical, new_desktop, close_on_exit, student_version, port)`
    - 屬性：`aedt_version_id`
    - 方法：`release_desktop(close_projects=..., close_desktop=...)`
  - **Session 選擇優先序（`Desktop sessions` 頁）**：`port == 0` 分配可用埠 → `new_desktop=True` 優先開新實例（埠衝突自動另選空埠）→ 若設 `settings.remote_rpc_session` 則走遠端 RPyC → 同版本且埠相符則重用（顯示模式不同會自動翻轉 `non_graphical`）→ 不同版本佔埠則另開新埠與新實例。
- **核心 Application 類別（均繼承 `Desktop` 連線，可顯式或隱式初始化）**：
  - 3D/2D EM 與多物理：`Hfss`、`Hfss3dLayout`、`Maxwell3d`、`Maxwell2d`、`Q3d`、`Q2d`、`Icepak`、`Mechanical`、`Rmxprt`
  - 電路與系統：`Circuit`、`MaxwellCircuit`、`TwinBuilder`、`EMIT`、`FilterSolutions`
  - 佈局資料庫：`ansys.aedt.core.Edb("mylayout.aedb")`（或直接 `pyedb.Edb(...)`）
- **模組階層（`API reference` 目錄）**：
  - Material / Stackup：`Material management`、`Stackup management`
  - Geometry Modeler：`Modeler` / `Modeler2D` / `Primitives` / `Objects` / `MCAD assembly` / `Modeler in HFSS 3D Layout` / `Schematic in Circuit`
  - Boundary / Excitation：`BoundaryObject`、`FarFieldSetup`、`NearFieldSetup`、`MaxwellParameters`、`MaxwellMatrix`、`MaxwellForce`、`MaxwellTorque`、`NetworkObject`
  - Mesh：`Mesh`、`IcepakMesh`、`Mesh3d`
  - Setup & Sweep：`SetupHFSS`、`SetupHFSSAuto`、`SetupSBR`、`SetupQ3D`、`SetupMaxwell`、`Setup3DLayout`、`SetupCircuit`、`SweepHFSS`、`SweepHFSS3DLayout`、`SweepMatrix`
  - Optimetrics & Variables：`ParametricSetups`、`OptimizationSetups`、`VariableManager`、`Variable`、`DataSet`、`CSVDataset`
  - Visualization & Log：`Reports`、`Post-processing`、`Graphics`、`AedtLogger`
- **全域設定（`ansys.aedt.core.generic.settings.settings`）**：
  - `settings.use_grpc_api = False`：切回舊版 Windows COM 介面。
  - `settings.pyedb_use_grpc = True`：啟用 PyEDB gRPC（需 AEDT 2025 R2+）。
  - `settings.grpc_secure_mode = True`（預設）、`settings.grpc_local = True`（預設）：控制 WNUA / UDS / mTLS / insecure 傳輸模式；若設環境變數 `ANSYS_GRPC_CERTIFICATES=<path>`（且 `grpc_secure_mode=True`）則**強制啟用 mTLS**（優先於 `grpc_local`）。
- **Client-Server 與遠端服務管理器（`ClientServer.html`）**：
  - 遠端啟動 AEDT：`ansysedt.exe -grpcsrv <port>`（Windows）/ `ansysedt -grpcsrv <port>`（Linux），連線用 `Hfss(machine="host", port=<port>)`（除 EDB 外所有 App 皆支援）。
  - `ansys.aedt.core.common_rpc.pyaedt_service_manager()`：預設監聽 port `17878`（需求：Python 3.12+、`pyaedt > 0.6.0`）；客戶端以 `create_session(host, launch_aedt_on_server=True, aedt_port=17880, non_graphical=True)` 連線，並提供 `cl1.filemanager.upload(local_path, remote_path)`、`cl1.open_file(remote_file)`。
- **Field Expression Builder（`User_guide/field_expression_builder.html`）**：
  - 入口：`hfss.post.fields_calculator.expressions`（純 typed front end，不直接讀二進位場資料），將 RPN 字串堆疊封裝為 `ScalarReal`、`ScalarComplex`、`VectorReal`、`VectorComplex`。
  - 幾何參考與自由函式（`ansys.aedt.core.visualization.post.field_calculator_expressions`）：`Line`、`Surface`、`Volume`、`dot`、`cross`；完整對應 `expression_catalog.toml` 所有內建表達式（Python 數值自動轉 `Scalar_Constant` / `Complex_Constant`）。
  - 執行方法：`.add(name)`、`.evaluate(setup=...)`、`.export(path, solution=...)`、`.verify()`（本地堆疊平衡檢查）、`.checkpoint()`（註冊中繼命名表達式以縮短長鏈）。
- **PyAEDT-MCP（`https://aedt-mcp.docs.pyansys.com/`）**：以 **FastMCP** 建置，提供精簡工具集與持久化 PyAEDT-backed Python session，可設定啟動時自動連接既有執行中 AEDT 實例。

## 5. 限制、已知坑點或與 IronPython/COM/ACT 的差異

- **PyAEDT 1.0 重大破壞性變更（`release_1_0.html`）**：
  - 舊頂層套件 `pyaedt` 重構搬遷至 **`ansys.aedt.core`**（例：`from pyaedt import Circuit` → `from ansys.aedt.core import Circuit`）。
  - 大量模組檔案全面改為 **PEP 8 snake_case**（例：`Analysis3D.py` → `analysis_3d.py`、`LoadAEDTFile.py` → `internal/load_aedt_file.py`、`PostProcessor.py` → `modules/post_general.py`、`Primitives3D.py` → `modeler/cad/primitives_3d.py`）。
  - 舊關鍵字參數棄用（例：`Circuit(designname=...)` → `Circuit(design=...)`）。
  - **Linux 移除 `dotnetcore2`**：因內嵌舊版 .NET 與 Ubuntu 22.04+OpenSSL 不相容，需自行安裝系統 .NET。
- **COM vs gRPC 與安全傳輸門檻（`ClientServer.html`）**：舊版 COM 僅支援 Windows（`.NET COM`），在 AEDT 2024 R1+ 已標示 `NO*`（棄用）。gRPC 安全傳輸需求：`2024 R1 (241)` 僅支援 insecure；`2024 R2 (242)` 需 SP05+、`2025 R1 (251)` 需 SP04+、`2025 R2 (252)` 需 SP04+、`2026 R1+ (261+)` 全 SP 支援（Windows 預設 **WNUA**、Linux 預設 **UDS**，遠端支援 **mTLS**）；2025 R2 Student 及更早僅支援 insecure。連接舊版 gRPC 啟動參數需設 `PYAEDT_USE_PRE_GRPC_ARGS=True`。
- **AEDT 2027 R1 Python 3.13 升級陷阱**：官方 Warning 明載升級後必須刪除 `%APPDATA%`（Windows）或 `$HOME`（Linux）中的 venv 資料夾及 `PersonalLib/Toolkits`，再重跑安裝腳本重建。
- **Linux `libstdc++.so.6` 衝突**：PyAEDT 特意延後匯入 NumPy 依賴的 HFSS/Q3D 模組，以確保 Desktop plugin 先載入正確的 C++ runtime；但若外部程式先載入不相容版本，仍須在啟動 Python 前調整 launcher 環境。
- **`close_on_exit` 行為差異**：在 `with Desktop(...)` 內預設視為 `True`；在 `with` 外，若開新實例預設 `True`，若連既有實例預設 `False`。
- **Linux `ss` 工具路徑**：RHEL/CentOS 8 上 `/usr/sbin/ss` 可能不在非 root `$PATH` 中，PyAEDT 會自動探測並 fallback 至 `psutil`。

## 6. 尚未深入的子連結清單（`[待爬]`）與已追蹤連結狀態表

| 狀態 | URL | 說明 |
| --- | --- | --- |
| `[已讀]` | `https://aedt.docs.pyansys.com/version/stable/index.html` | 首頁（1.12.0、MCP 徽章） |
| `[已讀]` | `https://aedt.docs.pyansys.com/version/stable/Getting_started/index.html` | 入門導覽與 cheat sheets |
| `[已讀]` | `https://aedt.docs.pyansys.com/version/stable/Getting_started/Installation.html` | 安裝、wheelhouse、Extension/Version Manager、Linux |
| `[已讀]` | `https://aedt.docs.pyansys.com/version/stable/Getting_started/versioning.html` | 版本與 gRPC/COM 介面相容矩陣 |
| `[已讀]` | `https://aedt.docs.pyansys.com/version/stable/Getting_started/cli.html` | `pyaedt` CLI 指令群 |
| `[已讀]` | `https://aedt.docs.pyansys.com/version/stable/User_guide/index.html` | User Guide 總覽 |
| `[已讀]` | `https://aedt.docs.pyansys.com/version/stable/User_guide/intro.html` | Basic tutorial MWE |
| `[已讀]` | `https://aedt.docs.pyansys.com/version/stable/User_guide/desktop_sessions.html` | `Desktop` 生命週期與 session 優先序 |
| `[已讀]` | `https://aedt.docs.pyansys.com/version/stable/API/index.html` | API 模組與 App 清單 |
| `[已讀]` | `https://aedt.docs.pyansys.com/version/stable/release_1_0.html` | PyAEDT 1.0 重大破壞性變更 |
| `[已讀]` | `https://github.com/ansys/pyaedt-mcp` | 官方 MCP Server 倉庫（Apache-2.0） |
| `[已讀]` | `https://aedt.docs.pyansys.com/version/stable/Getting_started/ClientServer.html` | 安全 gRPC（WNUA/UDS/mTLS）進階設定與 `common_rpc` 服務管理器 |
| `[已讀]` | `https://aedt.docs.pyansys.com/version/stable/User_guide/field_expression_builder.html` | Fields Calculator typed API（4 強型別表達式類別與 `verify`/`checkpoint`） |
| `[已讀]` | `https://aedt-mcp.docs.pyansys.com/` | PyAEDT-MCP 官方獨立文件站（FastMCP 導覽入口） |
| `[略過-非核心]` | `https://aedt.docs.pyansys.com/version/stable/Getting_started/Contributing.html` | 貢獻指南 |
| `[略過-非核心]` | `https://aedt.docs.pyansys.com/version/stable/Getting_started/About.html` | 專案背景介紹 |
