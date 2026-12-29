# PyGranta (`pygranta` metapackage)

> 官方文件：`https://grantami.docs.pyansys.com/version/stable/`（最新 metapackage release：`2027.1.0`）

---

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PyGranta（metapackage 名稱：`pygranta`）
- **定位**：**元套件（metapackage）**，本身不提供業務 API（僅暴露 `__version__`），用來確保與特定 **Ansys Granta MI** 版本相容且彼此相容的一組 Python 子套件版本。
- **包含的 5 大子套件（及 OpenAPI 依賴）**（`package_versions.html` `2027.1.0`）：

| 套件名稱 | 2027.1.0 對應版本 | 用途定位 |
| :--- | :--- | :--- |
| `ansys-grantami-bomanalytics` | `2.5.0` | **BoM Analytics**：永續性與限用物質（Restricted Substances / Sustainability）分析（REST API） |
| `ansys-grantami-bomanalytics-openapi` | `5.1.0` | BoM Analytics OpenAPI 用戶端 |
| `ansys-grantami-recordlists` | `2.2.0` | **RecordLists**：以 Python 管理 Granta MI 收藏/紀錄清單（Lists API） |
| `ansys-grantami-jobqueue` | `1.4.0` | **JobQueue**：非同步匯入/匯出文字與 Excel 資料（JobQueue API） |
| `ansys-grantami-system` | `1.1.0` | **System**：存取 Granta MI 系統管理功能（System Administration） |
| `ansys-grantami-serverapi-openapi` | `6.0.0` | Granta MI Server API OpenAPI 用戶端 |
| `ansys-grantami-dataflow-extensions` | `0.3.1` | **Data Flow Extensions**：Granta MI Data Flow 與自訂 Python 腳本（含 Scripting Toolkit）互通 |

- **版本編號規則**：採用 `XXXX.Y.ZZ`（`XXXX` = Ansys 年份，`Y` = R1/R2 發布編號，`ZZ` = patch 版號），例如 `2024.1.0` 對應 Granta MI 2024 R1。
- **前後相容性原則**（`package_versions.html`）：
  - 自 `2025.2.0` 起，PyGranta 套件在可能情況下對當時受支援的 Granta MI 舊版維持**向下相容**（非 100% 保證，需查各子套件文件）。
  - **不保證向上相容**未來新版 Granta MI；升級 Granta MI 伺服器後應同步升級 PyGranta。
- **Python 版本**：入口首頁未硬性限定單一 Python 版本；官方離線安裝範例以 Python 3.12 演示（各子套件實際支援範圍須依子套件 `Getting started` 確認）。

---

## 2. 核心依賴套件與安裝指令

### 線上安裝（官方 PyPI）
```bash
# 安裝對應最新 Granta MI 的全部 PyGranta 套件
python -m pip install -U pip
python -m pip install pygranta

# 安裝對應特定 Granta MI 版本的 metapackage（例如 2023 R2 / 2024 R1）
python -m pip install pygranta==2023.2.0
python -m pip install pygranta==2024.1.0
```

### 離線安裝（Wheelhouse）
於 GitHub Releases 下載對應平台與 Python 版本的 wheelhouse 壓縮檔後：
```bash
unzip pygranta-v2023.2.0-wheelhouse-Linux-3.12-core.zip wheelhouse
pip install pygranta -f wheelhouse --no-index --upgrade --ignore-installed
```

### 前置需求
- 絕大多數套件需連線至已授權的 **Ansys Granta MI** 伺服器。
- `ansys-grantami-bomanalytics` 需搭配 **Granta MI Restricted Substances and Sustainability Reports** 中的 **BoM Analytics Services REST API**；同一版 Granta MI 可能對應多個 Reports 版本，須依資料庫版本選擇。

---

## 3. 最小可行程式碼範例 (MWE)

`pygranta` 元套件本身無業務 API，官方唯一提供的程式碼範例為查詢版本號（`api.html`）：
```python
from pygranta import __version__

print(__version__)
# 例如: '2023.2.0' 或 '2027.1.0'
```

> 各項材料/BoM/清單/工作佇列/系統管理/Data Flow 的實際呼叫範例皆位於對應的 5 個子套件獨立文件站（見第 6 節連結表）。

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

由於 `pygranta` 為純版本鎖定 metapackage，實際 API 分散在以下 5 個子套件：

| 子套件 | API 總覽頁涵蓋模組 / 結構 | 對應 Granta MI 服務 |
| :--- | :--- | :--- |
| `ansys-grantami-bomanalytics` | Common（連線/schema 客製/查詢執行）、Log messages、Exceptions、BoM helpers；三大分析 API：**Impacted substances**、**Compliance**、**Sustainability** | Granta BoM Analytics Services REST API |
| `ansys-grantami-recordlists` | Connection builder、`RecordLists` client；Models：`Record list`、`Record list item`、`User and user groups`、`Search criteria`、`Search results`、`Audit log entries` | Granta Lists API |
| `ansys-grantami-jobqueue` | Granta MI connection（Server API 連線與 client 操作）、Models | Granta JobQueue API（非同步文字/Excel 匯出入） |
| `ansys-grantami-system` | Connection builder、`PyGranta System` client；Models：`Activity log` | Granta MI System Administration API |
| `ansys-grantami-dataflow-extensions` | 見下方完整類別與方法表 | Granta MI Data Flow ↔ Python / Scripting Toolkit 互通 |

### `ansys-grantami-dataflow-extensions` 核心 API
| 類別 / 方法 / 屬性 | 輸入參數 | 回傳 / 效果 |
| :--- | :--- | :--- |
| `MIDataflowIntegration(use_https=True, verify_ssl=True, certificate_file=None)` | HTTPS/SSL 驗證與憑證檔（支援相對/絕對路徑；`None` 用 `certifi`） | 解析 Data Flow stdin JSON 並建立整合實例 |
| `.from_dict_payload(dataflow_payload, **kwargs)` / `.from_string_payload(...)` | 測試用字典或 JSON 字串 | 離線測試用，免從 Data Flow 觸發 |
| `.get_payload_as_dict(include_credentials=False)` / `.get_payload_as_string(indent=False, **kwargs)` | 是否保留認證標頭（預設置換為 `"<HeaderRemoved>"`） | 匯出目前 payload 供測試重播 |
| `.service_layer_url` / `.supporting_files_dir` | 屬性 | Granta MI service layer URL / workflow supporting files `Path` |
| `.configure_pygranta_connection(pygranta_connection_class, session_configuration=...)` | PyGranta `Connection` 類別（非實例） | 回傳已帶入 Data Flow 憑證的 `Connection`（續呼 `.connect()`） |
| `.get_scripting_toolkit_session(timeout=None, max_retries=None)` | 逾時（ms）、重試次數 | 回傳 `mpy.Session`（缺套件拋 `MissingClientModuleException`） |
| `.resume_bookmark(exit_code)` | `str \| int` | 呼叫 Data Flow API 讓暫停的 workflow 繼續執行 |
| `.log_msg_to_instance(msg, level)` / `.get_api_log_handler(...)` | 訊息與層級（`Verbose`/`Debug`/`Info`/`Warn`/`Error`/`Fatal`） | 即時寫入 Data Flow workflow log / 取得 `MIDataflowApiLogHandler` |

---

## 5. 限制、已知坑點或與 IronPython/ACT/GUI 腳本的差異

1. **Metapackage 本身沒有業務 API**：`import pygranta` 僅能讀取 `__version__`，實際功能須 `import` 對應子套件（如 `ansys.grantami.bomanalytics` 等）。
2. **BoM Analytics 版本與資料庫強耦合**：`ansys-grantami-bomanalytics` 與 `-openapi` 對齊的是 **BoM Analytics Services（Reports 套件）**，而非單純對齊 Granta MI 主版號。
3. **無向上相容保證**：伺服器升級 Granta MI 後必須同步升級 PyGranta。
4. **與 IronPython/ACT 差異**：PyGranta 是標準 CPython REST/OpenAPI 用戶端套件集合，並非跑在 Workbench/Mechanical ACT 的 IronPython 2.7 內；若需在離線內網環境使用，請採用官方 wheelhouse 方案。
5. **`dataflow-extensions` 已知坑點與安全提醒**：
   - `MIDataflowIntegration.mi_session` 屬性自 `v0.2` 起已 **deprecated**，請改用 `get_scripting_toolkit_session()`。
   - Workflow 呼叫 Python 腳本時會暫停，腳本結束前必須呼叫 `resume_bookmark(exit_code)`，否則 workflow 會持續掛起。
   - `get_payload_as_dict()` 預設將 `AuthorizationHeader` 替換為 `"<HeaderRemoved>"` 以防憑證外洩；若設 `include_credentials=True`，務必妥善保管輸出。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

| 狀態 | 連結 | 說明 |
| :--- | :--- | :--- |
| `[已讀]` | `https://grantami.docs.pyansys.com/version/stable/index.html` | PyGranta 2027.1.0 入口與子套件清單 |
| `[已讀]` | `https://grantami.docs.pyansys.com/version/stable/getting_started.html` | 安裝、離線 wheelhouse 與版號規則 |
| `[已讀]` | `https://grantami.docs.pyansys.com/version/stable/user_guide.html` | 5 大子套件 User Guide 路由 |
| `[已讀]` | `https://grantami.docs.pyansys.com/version/stable/api.html` | `__version__` 範例與子套件 API 路由 |
| `[已讀]` | `https://grantami.docs.pyansys.com/version/stable/package_versions.html` | 2027.1.0 子套件版本矩陣與相容性 |
| `[已讀]` | `https://grantami.docs.pyansys.com/version/stable/examples.html` | 5 大子套件範例路由 |
| `[已讀]` | `https://bomanalytics.grantami.docs.pyansys.com/version/stable/index.html` | BoM Analytics v2.5.0 首頁 |
| `[已讀]` | `https://recordlists.grantami.docs.pyansys.com/version/stable/index.html` | RecordLists v2.2.0 首頁 |
| `[已讀]` | `https://jobqueue.grantami.docs.pyansys.com/version/stable/index.html` | JobQueue v1.4.0 首頁 |
| `[已讀]` | `https://system.grantami.docs.pyansys.com/version/stable/index.html` | System v1.1.0 首頁 |
| `[已讀]` | `https://dataflow-extensions.grantami.docs.pyansys.com/version/stable/index.html` | Data Flow Extensions v0.3.1 首頁 |
| `[已讀]` | `https://bomanalytics.grantami.docs.pyansys.com/version/stable/api/index.html` | BoM Analytics API 總覽頁（模組結構索引） |
| `[已讀]` | `https://recordlists.grantami.docs.pyansys.com/version/stable/api/index.html` | RecordLists API 總覽頁（TOC 索引） |
| `[已讀]` | `https://jobqueue.grantami.docs.pyansys.com/version/stable/api/index.html` | JobQueue API 總覽頁 |
| `[已讀]` | `https://system.grantami.docs.pyansys.com/version/stable/api/index.html` | System API 總覽頁（TOC 索引） |
| `[已讀]` | `https://dataflow-extensions.grantami.docs.pyansys.com/version/stable/api/index.html` | Data Flow Extensions 完整 API 簽名 |
| `[略過-非核心]` | `https://grantami.docs.pyansys.com/version/stable/development_and_release_processes.html` | 開發與發佈流程 |
