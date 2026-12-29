# PyEDB-Core (`ansys-edb-core`)

> **共用 URL 與實際獨立文件站說明（實測查證）**
> - 本任務清單原指定來源 URL：[`https://edb.docs.pyansys.com/version/stable`](https://edb.docs.pyansys.com/version/stable)（與 `PyEDB` 共用）。
> - 在 `edb.docs.pyansys.com` 文件首頁與 `getting_started/index.html` 中，官方明確指出高階套件 `PyEDB` 是透過與 `PyEDB-Core` 互動來操作 EDB，並提供外部連結指向 [`https://github.com/ansys/pyedb-core`](https://github.com/ansys/pyedb-core)。
> - 進一步查證該 GitHub 倉庫的 About 區塊後，確認 `ansys/pyedb-core` 另行託管有**獨立官方文件站**：[`https://edb.core.docs.pyansys.com/version/stable/`](https://edb.core.docs.pyansys.com/version/stable/)（文件版本：**0.3.3**，HTTP 200 可達）。
> - 以下內容嚴格依據上述三個官方頁面（共用站 `edb.docs.pyansys.com`、GitHub `ansys/pyedb-core`、獨立站 `edb.core.docs.pyansys.com`）明載資訊整理，不作推測。

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PyEDB-Core（PyPI 套件：`ansys-edb-core`；原始碼路徑：`src/ansys/edb/core`）。
- **授權**：MIT License（使用仍需合法授權的 Ansys Electronics Desktop）。
- **與 `PyEDB` 的定位差異（依據官方明載）**：

| 維度 | `PyEDB` (`pyedb`) | `PyEDB-Core` (`ansys-edb-core`) |
| --- | --- | --- |
| 定位層級 | **高階（high-level）**、user-friendly / app-oriented Python API | **底層（lower-level）** Python API / gRPC Client Package |
| 文件站 | `https://edb.docs.pyansys.com/version/stable/` (0.90.0) | `https://edb.core.docs.pyansys.com/version/stable/` (0.3.3) |
| GitHub 倉庫 | `https://github.com/ansys/pyedb` | `https://github.com/ansys/pyedb-core` |
| 對應服務 | 封裝底層 EDB，提供 `Edb`、`Stackup`、`Components` 等高階工作流 | 直接向本機或遠端 **EDB server** 發出呼叫，建立/編輯/讀寫 `.aedb` 資料庫 |
| 適用對象 | 多數 PCB / SI/PI 自動化使用者 | 需要直接操作底層 EDB 資料結構或建置高階封裝的開發者 |

- **適用 Ansys 版本 / Python 版本**：
  - `edb.core.docs.pyansys.com/version/stable/getting_started/index.html` 僅明載：「To run PyEDB-Core, you must have a licensed copy of AEDT installed.」**未在該頁明列具體 Python 版本上下限或最低 AEDT 版本號**。
  - 若搭配高階 `PyEDB` 的 gRPC 後端使用，`edb.docs.pyansys.com` (0.90.0) 首頁註明 gRPC 後端需 **Ansys release 2026.1+**（且 Service Pack **2026.1.2** 引入 fast mode）。

## 2. 核心依賴套件與安裝指令

```bash
# 先更新 pip
python -m pip install -U pip

# 安裝 PyEDB-Core
python -m pip install ansys-edb-core

# 若由 PyEDB 端升級其底層 gRPC client 依賴
pip install --upgrade ansys-edb-core
```

> 註：在 `edb.docs.pyansys.com/version/stable/getting_started/installation.html` 中指出，安裝 AEDT 時已內建 `ansys-edb-core` server 服務，Python 端的 `ansys-edb-core` 套件會隨 `pyedb` 自動安裝。

## 3. 最小可行程式碼範例 (MWE)

官方已讀取的 `edb.core.docs.pyansys.com` L1 頁面（首頁、`getting_started`、`user_guide`、`api/index`）**未提供完整的 PyEDB-Core Python 程式碼範例**（範例位於 `examples/index.html` 子頁，尚未爬取）。若透過高階 `PyEDB` 呼叫底層 `ansys-edb-core` 服務，官方 `edb.docs.pyansys.com` 提供的最小驗證碼為：

```python
# 高階 PyEDB 驗證連線至 ansys-edb-core 服務
from pyedb import Edb

edb = Edb(version="2026.1")
```

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

依據 `edb.core.docs.pyansys.com/version/stable/api/index.html` 明載的模組清單（`src/ansys/edb/core`），PyEDB-Core 的底層 API 依以下領域模組組織：

- `database`（`api/database.html`）— EDB 資料庫存取與管理；核心類別：`Database(msg)`、`ProductIdType(value)`（enum，代表支援 EDB 的 Ansys 產品 ID）。
- `definition`（`api/definition.html`）— 定義物件（材料、Padstack、Component 定義等）
- `geometry`（`api/geometry.html`）— 幾何物件與運算
- `hierarchy`（`api/hierarchy.html`）— 設計階層
- `layer`（`api/layer.html`）— 疊層（Layers）
- `layout`（`api/layout.html`）— 佈局（Layout）
- `layout_instance`（`api/layout_instance.html`）— 佈局實例（Layout instance）
- `net`（`api/net.html`）— 網路（Nets）
- `primitive`（`api/primitive.html`）— 基本圖元（Primitives）
- `session`（`api/session.html`）— EDB server Session 連線；核心函式：`attach_session([ip_address, port_num, ...])`、`launch_session(ansys_em_root[, port_num, ...])`、`session(ansys_em_root[, port_num, ...])`（context manager，自動啟動本機 EDB API server 並建立 channel）。
- `simulation_setup`（`api/simulation_setup.html`）— 模擬設定
- `terminal`（`api/terminal.html`）— 端子（Terminals）
- `utility`（`api/utility.html`）— 輔助工具

> 註：個別 Class / Method 簽名與參數需進一步讀取上述 L2 模組頁取得，本檔不腦補未讀取的簽名。

## 5. 限制、已知坑點或與 IronPython/COM/ACT 的差異

- **官方文件之間的術語衝突（重要事實記錄）**：
  - 在 `edb.docs.pyansys.com/version/stable/getting_started/index.html` 舊段落中，仍寫著：
    - 「PyEDB-Core: A lower-level Python API (**not to be confused with ansys-edb-core**) that provides direct .NET bindings to the EDB libraries.」
    - 「ansys-edb-core: A Python package that provides gRPC client capabilities for future client-server architecture. Currently installed as a dependency but the gRPC server features are not yet active.」
  - 然而在 `github.com/ansys/pyedb-core` 與獨立文件站 `edb.core.docs.pyansys.com` (0.3.3) 中，**`PyEDB-Core` 這個名稱就是直接對應 `ansys-edb-core` 套件**（`pip install ansys-edb-core`，原始碼 `src/ansys/edb/core`，用於呼叫本機或遠端 EDB server）。
  - 這是兩站文件同步落差所致，查閱資料或報錯排查時須特別留意自己安裝的是 `pyedb`、`ansys-edb-core`（gRPC client）還是舊版 `.NET` 綁定層。
- **使用門檻**：`PyEDB-Core` 屬底層 API，官方明載直接使用需要深入了解 EDB 架構與類別階層；一般自動化專案建議優先使用高階 `PyEDB`。
- **授權需求**：即使純操作 `.aedb` 檔案，仍須具備合法授權的 AEDT。
- **Release v1.0 已知問題（`api/release_notes.html`，issue `#154`）**：**關閉一個 database 後再開啟新 database 時，server 可能無法正確取得新開啟後建立的物件**。
- **範例執行需求（`examples/index.html`）**：官方範例以 Jupyter notebooks 形式提供（該頁未內嵌程式碼），需執行 `python -m pip install .[notebook]` 並以 `jupyter-notebook` 開啟。

## 6. 尚未深入的子連結清單（`[待爬]`）與已追蹤連結狀態表

| 狀態 | URL | 說明 |
| --- | --- | --- |
| `[已讀]` | `https://edb.docs.pyansys.com/version/stable/index.html` | 共用來源站首頁（PyEDB 0.90.0） |
| `[已讀]` | `https://edb.docs.pyansys.com/version/stable/getting_started/index.html` | 共用站中對 PyEDB-Core / `ansys-edb-core` 的說明 |
| `[已讀]` | `https://github.com/ansys/pyedb-core` | 官方 GitHub 倉庫 README 與目錄結構 |
| `[已讀]` | `https://edb.core.docs.pyansys.com/version/stable/` | 獨立文件站首頁（0.3.3） |
| `[已讀]` | `https://edb.core.docs.pyansys.com/version/stable/getting_started/index.html` | 安裝指令 `pip install ansys-edb-core` |
| `[已讀]` | `https://edb.core.docs.pyansys.com/version/stable/user_guide/index.html` | `.aedb` 目錄定位說明 |
| `[已讀]` | `https://edb.core.docs.pyansys.com/version/stable/api/index.html` | 13 個核心 API 模組清單 |
| `[已讀]` | `https://edb.core.docs.pyansys.com/version/stable/api/session.html` | `attach_session` / `launch_session` / `session` 3 個連線函式 |
| `[已讀]` | `https://edb.core.docs.pyansys.com/version/stable/api/database.html` | `Database(msg)` 與 `ProductIdType(value)` |
| `[已讀]` | `https://edb.core.docs.pyansys.com/version/stable/examples/index.html` | Jupyter notebook 執行環境設定說明（無內嵌範例碼） |
| `[已讀]` | `https://edb.core.docs.pyansys.com/version/stable/api/release_notes.html` | Release v1.0 已知問題（issue `#154`） |
| `[略過-非核心]` | `https://edb.core.docs.pyansys.com/version/stable/contribute.html` | 貢獻指南 |
