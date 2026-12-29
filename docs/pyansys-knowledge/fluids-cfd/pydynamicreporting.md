# PyDynamicReporting (`ansys-dynamicreporting-core`)

> 資料來源：https://dynamicreporting.docs.pyansys.com/version/stable/（抓取方式：`curl.exe -sL`）

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

| 項目 | 官方規格 |
| :--- | :--- |
| **套件名稱** | `ansys-dynamicreporting-core`（PyDynamicReporting / ADR / Nexus） |
| **官方定位** | 彙整多來源模擬資料（圖片、動畫、AVZ 3D 場景、表格、樹狀結構、HTML/LaTeX 文字、檔案）並產生互動式報表。支援 **Service 模式**（連線/啟動 ADR 伺服器）與 **Serverless ADR**（免伺服器、直接讀寫 SQLite/PostgreSQL 並輸出 HTML）。 |
| **支援 ANSYS ADR 版本** | **Ansys Dynamic Reporting 2023 R2 及更新版本**（亦可透過 Docker image 啟動）。<br>安裝位置備註：2023 R2 以前隨 EnSight 安裝；**2024 R1 起可獨立安裝**於 Fluids 區塊；若已安裝 EnSight、Forte、Fluent、Polyflow 或 Icepack 則會自動安裝 ADR。 |
| **Python 版本** | Python **3.9 – 3.12**（Windows、Linux） |
| **開源授權** | MIT license（需合法授權之 Ansys 產品支援 ADR） |

---

## 2. 核心依賴套件與安裝指令

```bash
# PyPI 安裝
pip install ansys-dynamicreporting-core

# 開發模式安裝
git clone https://github.com/ansys/pydynamicreporting.git
cd pydynamicreporting
virtualenv venv
# Linux: source venv/bin/activate | Windows: .\venv\Scripts\activate
pip install .[dev]
make install-dev
```

---

## 3. 最小可行程式碼範例 (MWE)

### 模式 A：Service 模式（啟動本機 ADR 服務並推送項目）
```python
import ansys.dynamicreporting.core as adr

# 建立並啟動本機 ADR 服務（預設啟用 iframe embedding）
adr_service = adr.Service(
    ansys_installation=r"C:\Program Files\ANSYS Inc\v232",
    db_directory=r"D:\tmp\db_directory",
    port=8010,
)
session_guid = adr_service.start(create_db=True, username="MyUser", password="abcd")

# 建立文字與圖片項目
first_text = adr_service.create_item()
first_text.item_text = "<h1>My Title</h1>This is the first example"

first_image = adr_service.create_item()
first_image.item_image = r"location\image\file.png"

# 檢視報表與查詢
adr_service.visualize_report()
only_images = adr_service.query(item_filter="A|i_type|cont|image|")
```

### 模式 B：Serverless ADR（免伺服器，SQLite 直接渲染 HTML）
節錄自官方 [serverless/quickstart.html](https://dynamicreporting.docs.pyansys.com/version/stable/serverless/quickstart.html)：

```python
from ansys.dynamicreporting.core.serverless import ADR, BasicLayout, String

adr = ADR(
    ansys_installation=r"C:\Program Files\ANSYS Inc\v252",
    db_directory=r"C:\ADR\DBs\ogdocex",
)
adr.setup()

item = adr.create_item(
    String,
    name="intro_text",
    content="This is a quickstart demo for Serverless ADR.",
    tags="section=intro",
    source="quickstart-example",
)

template = adr.create_template(
    BasicLayout,
    name="Quickstart Report",
    parent=None,
    tags="section=quickstart",
)
template.set_filter("A|i_tags|cont|section=intro;")
template.save()

html_content = adr.render_report(
    name="Quickstart Report",
    context={},
    item_filter="A|i_tags|cont|section=intro;",
)
with open("quickstart_report.html", "w", encoding="utf-8") as f:
    f.write(html_content)
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 模式 / 類別 | 核心方法 |
| :--- | :--- |
| `adr.Service(ansys_installation, db_directory, data_directory, port)` | `start(create_db, username, password)` / `connect(url, username, password, session)` → `create_item()` → `query(item_filter)` → `get_list_reports()` / `get_report(report_name)` → `visualize_report()`。 |
| `Item` | `item_image`, `item_text`, `visualize()`, `url()`, `get_iframe()`（支援重新賦值即時更新資料庫）。 |
| `Report` | 報表範本物件與 `.visualize()` 渲染。 |
| `serverless.ADR` | `ADR(...)` → `setup()`（單一行程限呼叫一次）→ `create_item(...)` / `create_template(...)` → `render_report(...)`；另提供 `ADR.get_instance()` 取得當前行程實例。 |
| Docker 模式 | `adr.Service(ansys_installation="docker", data_directory=r"C:\tmp\docker")`（`data_directory` 必須已存在且為**空目錄**）。 |

---

## 5. 限制、已知坑點或與 IronPython/ACT/GUI 腳本的差異

1. **外部啟動 ADR 服務的 iframe 嵌入坑點**：若手動連線既有 ADR 服務，必須確認該服務以 `--allow_iframe_embedding` 旗標啟動，否則無法在瀏覽器/Notebook 內嵌視覺化元件（由 `PyDynamicReporting.start()` 啟動者預設已啟用）。
2. **Docker 模式 `data_directory` 要求**：傳給 `ansys_installation="docker"` 的 `data_directory` 必須**預先存在且為空目錄**。
3. **Serverless ADR 多行程 / 多執行緒重大限制**（官方 [serverless/caveats.html](https://dynamicreporting.docs.pyansys.com/version/stable/serverless/caveats.html)）：
   - `ADR.setup()` 會修改整個 Python 行程環境並快取路徑/URL，**每個行程只能呼叫一次**。
   - **Multiprocessing**：每個新 spawned 子行程都必須各自呼叫 `ADR.setup()`（建議檢查 `if not adr.is_setup:`）。
   - **Threading**：由主執行緒在啟動子執行緒前呼叫一次 `ADR.setup()`，切勿在多執行緒中重複或並發呼叫 `setup()`（會引發 race condition）。
   - **多組 DB/Media/Static 目錄隔離**：同一行程內重新設定目錄會導致衝突或不可預期行為，官方強制建議改用 **subprocess** 為每組設定建立獨立 Python 行程。
4. **Python 版本範圍**：官方文件列為 Python **3.9 – 3.12**。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 已追蹤連結狀態表

| 狀態 | URL | 備註 |
| :---: | :--- | :--- |
| `[已讀]` | `https://dynamicreporting.docs.pyansys.com/version/stable/` | 首頁總覽與 Serverless ADR 介紹 |
| `[已讀]` | `https://dynamicreporting.docs.pyansys.com/version/stable/gettingstarted/index.html` | 安裝、Python 3.9–3.12、2023 R2+/2024 R1 安裝變化與 iframe 旗標 |
| `[已讀]` | `https://dynamicreporting.docs.pyansys.com/version/stable/userguide/index.html` | `Service`/`Item`/`Report` 核心工作流與查詢語法 |
| `[已讀]` | `https://dynamicreporting.docs.pyansys.com/version/stable/class_documentation.html` | API reference 總覽 |
| `[已讀]` | `https://dynamicreporting.docs.pyansys.com/version/stable/_autosummary/ansys.dynamicreporting.core.Service.html` | `Service` API 細目（已抓檔） |
| `[已讀]` | `https://dynamicreporting.docs.pyansys.com/version/stable/_autosummary/ansys.dynamicreporting.core.Item.html` | `Item` API 細目（已抓檔） |
| `[已讀]` | `https://dynamicreporting.docs.pyansys.com/version/stable/_autosummary/ansys.dynamicreporting.core.Report.html` | `Report` API 細目（已抓檔） |
| `[已讀]` | `https://dynamicreporting.docs.pyansys.com/version/stable/serverless/index.html` | Serverless ADR 目錄 |
| `[已讀]` | `https://dynamicreporting.docs.pyansys.com/version/stable/serverless/quickstart.html` | Serverless ADR 完整 MWE |
| `[已讀]` | `https://dynamicreporting.docs.pyansys.com/version/stable/serverless/caveats.html` | 多行程/多執行緒/subprocess 隔離警告 |
| `[已讀]` | `https://dynamicreporting.docs.pyansys.com/version/stable/api_docs_serverless.html` | Serverless ADR API Reference（已抓檔） |
| `[已讀]` | `https://dynamicreporting.docs.pyansys.com/version/stable/examples/index.html` | Examples 目錄（已抓檔） |
| `[略過-非核心]` | `https://dynamicreporting.docs.pyansys.com/version/stable/contributing.html` | 貢獻指南 |
| `[略過-非核心]` | `https://dynamicreporting.docs.pyansys.com/version/stable/genindex.html` | 自動產生索引 |
| `[略過-非核心]` | `https://dynamicreporting.docs.pyansys.com/version/stable/_sources/index.rst.txt` | RST 原始檔 |

### 尚未深入的子連結清單（`[待爬]`）
- `[待爬]` `https://dynamicreporting.docs.pyansys.com/version/stable/serverless/querying.html`（Serverless ADR 查詢語法細目）
- `[待爬]` `https://dynamicreporting.docs.pyansys.com/version/stable/serverless/templates.html`（Serverless ADR 範本類型細目）
