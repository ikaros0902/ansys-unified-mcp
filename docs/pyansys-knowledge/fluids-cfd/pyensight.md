# PyEnSight (`ansys-pyensight-core`)

> 資料來源：https://ensight.docs.pyansys.com/version/stable/（文件版本 **0.12.0**，抓取方式：`curl.exe -sL`）

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

| 項目 | 官方規格 |
| :--- | :--- |
| **套件名稱** | `ansys-pyensight-core`（PyEnSight） |
| **文件版本** | `0.12.0` |
| **官方定位** | 外部/遠端 Python 控制 Ansys EnSight（通用大型模擬資料視覺化與後處理工具），透過 gRPC 與 HTML/WebSocket 支援影像渲染、GLB 幾何匯出、遠端網頁互動與非同步事件系統。 |
| **支援 ANSYS EnSight 版本** | **Ansys EnSight 2022 R2 及更新版本**（亦支援 Docker 容器啟動 `DockerLauncher`）。 |
| **Python 版本** | 官方 Getting Started 標註支援 Python **3.8 – 3.11**（Windows、Linux）。 |
| **開源授權** | MIT license（互動控制需本機合法授權之 Ansys EnSight） |

---

## 2. 核心依賴套件與安裝指令

```bash
# PyPI 安裝
pip install ansys-pyensight-core

# 開發模式安裝
git clone https://github.com/ansys/pyensight
cd pyensight
virtualenv venv
# Linux: source venv/bin/activate | Windows: .\venv\Scripts\activate
pip install .[dev]
```

可透過環境變數 `PYENSIGHT_ANSYS_INSTALLATION` 指定本機 Ansys 安裝目錄（優先於自動掃描）。

---

## 3. 最小可行程式碼範例 (MWE)

整理自官方範例 [00-basic_example.html](https://ensight.docs.pyansys.com/version/stable/_examples/00-basic/00-basic_example.html)：

```python
from ansys.pyensight.core import LocalLauncher

# 啟動本機無頭 EnSight session
session = LocalLauncher().start()
core = session.ensight.objs.core

# 載入資料集與調整視角
session.load_data(f"{session.cei_home}/ensight{session.cei_suffix}/data/cube/cube.case")
session.ensight.view_transf.rotate(30, 30, 0)

# 建立切面並以溫度上色
clip_default = core.DEFAULTPARTS[session.ensight.PART_CLIP_PLANE]
clip = clip_default.createpart(name="Clip", sources=core.PARTS)[0]
clip.COLORBYPALETTE = core.VARIABLES["temperature"][0]

# 調整背景零件透明度與邊框顯示
core.PARTS.set_attr("ELTREPRESENTATION", session.ensight.objs.enums.BORD_FULL)
core.PARTS[0].OPAQUENESS = 0.1
core.setattrs(dict(HIDDENLINE=True, HIDDENLINE_USE_RGB=True, HIDDENLINE_RGB=[0, 0, 0]))

# 匯出高解析度 PNG 與 3D GLB 場景
pngdata = session.render(1920, 1080, aa=4)
with open("simple_example.png", "wb") as fp:
    fp.write(pngdata)

glbdata = session.geometry()
with open("simple_example.glb", "wb") as fp:
    fp.write(glbdata)

# 關閉工作階段
session.close()
```

### Docker 容器啟動模式
```python
from ansys.pyensight.core import DockerLauncher

launcher = DockerLauncher(data_directory=r"d:\data", use_dev=True)
launcher.pull()
session = launcher.start()
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 類別 / 方法 | 說明 / 參數重點 |
| :--- | :--- |
| `LocalLauncher(ansys_installation=None, application='ensight', batch=True, use_egl=False, use_sos=None, ...)` | 啟動本機 EnSight/EnVision，呼叫 `.start()` 回傳 `Session`。 |
| `DockerLauncher(data_directory=..., ...)` | 下載並啟動 EnSight 容器（`.pull()` → `.start()`）。 |
| `Session(host='127.0.0.1', grpc_port=12345, secret_key='', html_port=None, ws_port=None, rest_api=False, sos=False, ...)` | 封裝對既有 EnSight server 的 gRPC / HTML / WebSocket / REST 連線。 |
| `session.load_data(data_file, ...)` | 載入 CFX `.res`、EnSight `.case` 等多物理場結果。 |
| `session.cmd(value, do_eval=...)` | 直接於 EnSight Python 解譯器執行指令字串。 |
| `session.exec(function, *args, remote=...)` | 本機或遠端執行含 EnSight API 的函式。 |
| `session.render(width, height, aa=4)` / `session.geometry()` | 匯出反鋸齒 PNG 與 3D GLB。 |
| `session.show("image" | "remote", ...)` | 檢視靜態圖或開啟 Web 遠端互動視窗（回傳可 `.browser()` 之物件）。 |
| `session.ensight.objs.core` | 物件 API 入口（`PARTS`, `VARIABLES`, `DEFAULTPARTS`, `DEFAULTANNOTS`, `setattrs`）。 |
| `session.copy_to_session()` / `copy_from_session()` | 在客戶端與遠端 session 間傳檔。 |
| `session.close()` | 關閉連線與 EnSight 行程（若欲保留行程，可設 `halt_ensight_on_close = False`）。 |

---

## 5. 限制、已知坑點或與 IronPython/ACT/GUI 腳本的差異

1. **與 EnSight 內建 Python API 的兩大差異**（官方 [api_differences.html](https://ensight.docs.pyansys.com/version/stable/user_guide/api_differences.html)）：
   - **禁止建立游離 `ENS_GROUP`**：在 EnSight 內建環境可呼叫 `ensight.objs.core.create_group()`，但 **PyEnSight 已移除**該類方法（因物件不存在於遠端 session）。
   - **物件類別特化（Specialization）**：EnSight 內所有零件皆為 `ENS_PART`，但 PyEnSight 區分出子類別如 `ENS_PART_MODEL`、`ENS_PART_CLIP`（`ENS_ANNOT`、`ENS_TOOL` 亦然）。
2. **EnSight 2023 R1 已知 bug 與 workaround**：內附版本呼叫 `core.DEFAULTPARTS` 可能觸發 `AttributeError: 'objs' object has no attribute 'ENS_PART_BUILTUP'`，可改用 `session.cmd("ensight.objs.core.DEFAULTPARTS[ensight.PART_CLIP_PLANE]")`。
3. **gRPC 安全警告**：官方明確警告勿任意覆寫 `grpc_use_tcp_sockets`、`grpc_allow_network_connections` 與 `grpc_disable_tls` 預設值，否則可能開放遠端控制本機與資料。
4. **Python 版本標註較保守**：Getting started 頁面列為 Python **3.8 – 3.11**。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 已追蹤連結狀態表

| 狀態 | URL | 備註 |
| :---: | :--- | :--- |
| `[已讀]` | `https://ensight.docs.pyansys.com/version/stable/` | 首頁、版本 `0.12.0` |
| `[已讀]` | `https://ensight.docs.pyansys.com/version/stable/getting_started/index.html` | 安裝、Python 3.8–3.11、`LocalLauncher`/`DockerLauncher` |
| `[已讀]` | `https://ensight.docs.pyansys.com/version/stable/user_guide/index.html` | User guide 總覽 |
| `[已讀]` | `https://ensight.docs.pyansys.com/version/stable/user_guide/api_differences.html` | EnSight vs PyEnSight API 差異 |
| `[已讀]` | `https://ensight.docs.pyansys.com/version/stable/user_guide/ensight_scripts.html` | 腳本執行與除錯（已抓檔） |
| `[已讀]` | `https://ensight.docs.pyansys.com/version/stable/user_guide/cmdlang_native.html` | 原生命令語言 API（已抓檔） |
| `[已讀]` | `https://ensight.docs.pyansys.com/version/stable/user_guide/object_api.html` | 物件 API（已抓檔） |
| `[已讀]` | `https://ensight.docs.pyansys.com/version/stable/class_documentation.html` | API reference 總覽 |
| `[已讀]` | `https://ensight.docs.pyansys.com/version/stable/_autosummary/ansys.pyensight.core.Session.html` | `Session` 類別與安全警告 |
| `[已讀]` | `https://ensight.docs.pyansys.com/version/stable/_autosummary/ansys.pyensight.core.LocalLauncher.html` | `LocalLauncher` 參數與方法 |
| `[已讀]` | `https://ensight.docs.pyansys.com/version/stable/_autosummary/ansys.pyensight.core.DockerLauncher.html` | `DockerLauncher` API（已抓檔） |
| `[已讀]` | `https://ensight.docs.pyansys.com/version/stable/_examples/index.html` | Examples 目錄（17 項） |
| `[已讀]` | `https://ensight.docs.pyansys.com/version/stable/_examples/00-basic/00-basic_example.html` | 完整 MWE 範例與 2023 R1 workaround |
| `[略過-非核心]` | `https://ensight.docs.pyansys.com/version/stable/contributing.html` | 貢獻指南 |
| `[略過-非核心]` | `https://ensight.docs.pyansys.com/version/stable/genindex.html` | 自動產生索引 |
| `[略過-非核心]` | `https://ensight.docs.pyansys.com/version/stable/_sources/index.rst.txt` | RST 原始檔 |

### 尚未深入的子連結清單（`[待爬]`）
- `[待爬]` `https://ensight.docs.pyansys.com/version/stable/_examples/50-advanced/00-events.html`（非同步事件回呼範例）
- `[待爬]` `https://ensight.docs.pyansys.com/version/stable/_examples/50-advanced/01-remote_exec.html`（遠端函式執行範例）
- `[待爬]` `https://ensight.docs.pyansys.com/version/stable/rest_api/rest_api.html`（REST API 細目）
