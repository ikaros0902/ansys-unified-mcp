# PyTurboGrid (`ansys-turbogrid-core`)

> 資料來源：https://turbogrid.docs.pyansys.com/version/stable/（文件版本 **0.9.4**，抓取方式：`curl.exe -sL`）

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

| 項目 | 官方規格 |
| :--- | :--- |
| **套件名稱** | `ansys-turbogrid-core`（PyTurboGrid） |
| **文件版本** | `0.9.4` |
| **官方定位** | 渦輪機械（turbomachinery）網格軟體 Ansys TurboGrid 的 Python 客戶端函式庫，透過 **plain TCP/IP** client-server 架構啟動、載入葉片模型、生成網格與查詢品質統計。 |
| **支援 ANSYS TurboGrid 版本** | **Ansys TurboGrid 2023 R2 及更新版本**；`TurboGridVersion` 列舉含 `23.2.0`、`24.1.0`、`24.2.0`、`25.1.0`、`25.2.0`、`26.1.0`、`27.1.0`。 |
| **Python 版本** | Python **3.9、3.10、3.11、3.12** |
| **作業系統** | Windows、Linux |
| **開源授權** | MIT license（控制功能需本機合法授權之 TurboGrid） |

---

## 2. 核心依賴套件與安裝指令

```bash
# 使用者安裝
python -m pip install -U pip
python -m pip install ansys-turbogrid-core

# 開發者安裝（使用 Poetry）
git clone https://github.com/ansys/pyturbogrid.git
cd pyturbogrid
python -m pip install poetry
python -m pip poetry lock
python -m pip poetry install --with doc,test
python -m pip poetry shell
```

執行檔偵測順序（`get_turbogrid_exe_path`）：
1. `turbogrid_path` 參數
2. `PYTURBOGRID_TURBOGRID_ROOT` 環境變數
3. 指定 `product_version` 對應之 `AWP_ROOTxxx`
4. 最新安裝版本之 `AWP_ROOTxxx`（Linux 需手動設定 `export AWP_ROOT232=/usr/ansys_inc/v232`）

---

## 3. 最小可行程式碼範例 (MWE)

節錄自官方範例 [basic_read_inf_rotor37.html](https://turbogrid.docs.pyansys.com/version/stable/examples/basic_read_inf_rotor37.html)：

```python
import json
import os.path as ospath
from ansys.turbogrid.core.launcher.launcher import (
    get_turbogrid_exe_path,
    launch_turbogrid,
)

# 啟動 TurboGrid 服務
turbogrid = launch_turbogrid()

# 定位官方 rotor37 範例檔
exec_path = get_turbogrid_exe_path()
turbogrid_install_location = "/".join(exec_path.parts[:-2]).replace("\\", "")
examples_path_str = turbogrid_install_location + "/examples"
if not ospath.isdir(examples_path_str):
    print("examples folder not found in the TurboGrid installation")
    raise SystemExit(1)

# 讀入 BladeGen INF 檔並生成網格
turbogrid.read_inf(examples_path_str + "/rotor37/BladeGen.inf")
turbogrid.unsuspend(object="/TOPOLOGY SET")

# 查詢網格統計並存檔 (.gtm)
stats = turbogrid.query_mesh_statistics()
print("Mesh statistics:", json.dumps(stats, indent=2))
turbogrid.save_mesh(filename="rotor37.gtm")

# 關閉工作階段
turbogrid.quit()
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 模組 / 類別 / 函式 | 說明 / 輸入輸出 |
| :--- | :--- |
| `ansys.turbogrid.core.launcher.launcher.launch_turbogrid(product_version=None, turbogrid_path=None, log_level=INFO, port=None, host='127.0.0.1', ...)` | 啟動本機 TurboGrid server，回傳 `PyTurboGrid` session。 |
| `launch_turbogrid_ansys_labs(...)` / `launch_turbogrid_container(...)` | Ansys Labs 與容器啟動介面。 |
| `get_latest_ansys_version()` / `get_turbogrid_exe_path(**launch_argvals)` | 偵測本機版本字串與 `cfxtg` 執行檔路徑。 |
| `turbogrid.read_inf(path)` → `turbogrid.unsuspend(object="/TOPOLOGY SET")` → `turbogrid.save_mesh(filename)` | 載入葉片 `.inf`、解除拓撲暫停以生成網格、匯出 `.gtm`。 |
| `MeshStatistics(turbogrid_instance, domain='ALL')` | 網格品質分析：`update_mesh_statistics(domain)`、`get_mesh_statistics(variable='ALL')`、`get_table_as_text()`、`get_table_rows()`、`write_table_to_csv(file_name)`、`create_histogram(variable, ...)`（Matplotlib）。 |
| 其他核心模組 | `multi_blade_row`（多葉列批次劃網格）、`ndf_parser`（NDF 解析器）、`pyturbogrid_core`（`PyTurboGrid` 核心類別）。 |

---

## 5. 限制、已知坑點或與 IronPython/ACT/GUI 腳本的差異

1. **通訊協定為 plain TCP/IP**：不同於多數 PyAnsys 專案使用 gRPC，PyTurboGrid 官方明載使用 plain TCP/IP（預設 `127.0.0.1`，自動選取可用 port）；跨機器部署須注意網路安全。
2. **網格生成需呼叫 `unsuspend`**：載入 INF 後必須呼叫 `turbogrid.unsuspend(object="/TOPOLOGY SET")` 才會觸發預設拓撲與網格建立。
3. **Python 版本上限較舊**：文件明列支援 Python **3.9 – 3.12**（尚未列出 3.13+）。
4. **開發文件筆誤提示**：Getting started 頁中的 Poetry 指令寫為 `python -m pip poetry lock` 等，實際應使用 `poetry lock` / `poetry install` / `poetry shell`。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 已追蹤連結狀態表

| 狀態 | URL | 備註 |
| :---: | :--- | :--- |
| `[已讀]` | `https://turbogrid.docs.pyansys.com/version/stable/` | 首頁、版本 `0.9.4`、plain TCP/IP 架構 |
| `[已讀]` | `https://turbogrid.docs.pyansys.com/version/stable/getting_started/index.html` | 安裝指令、Python 3.9–3.12、TurboGrid 2023 R2+ |
| `[已讀]` | `https://turbogrid.docs.pyansys.com/version/stable/api_reference/index.html` | API 模組清單 |
| `[已讀]` | `https://turbogrid.docs.pyansys.com/version/stable/api_reference/launcher.html` | `TurboGridVersion` 與啟動函式簽名 |
| `[已讀]` | `https://turbogrid.docs.pyansys.com/version/stable/api_reference/mesh_statistics.html` | `MeshStatistics` 類別方法 |
| `[已讀]` | `https://turbogrid.docs.pyansys.com/version/stable/api_reference/pyturbogrid_core.html` | 核心模組（已抓檔） |
| `[已讀]` | `https://turbogrid.docs.pyansys.com/version/stable/api_reference/multi_blade_row.html` | 多葉列模組（已抓檔） |
| `[已讀]` | `https://turbogrid.docs.pyansys.com/version/stable/api_reference/ndf_parser.html` | NDF 解析模組（已抓檔） |
| `[已讀]` | `https://turbogrid.docs.pyansys.com/version/stable/examples/index.html` | Examples 目錄 |
| `[已讀]` | `https://turbogrid.docs.pyansys.com/version/stable/examples/basic_read_inf_rotor37.html` | rotor37 完整 MWE 範例 |
| `[略過-非核心]` | `https://turbogrid.docs.pyansys.com/version/stable/contributing.html` | 貢獻指南 |
| `[略過-非核心]` | `https://turbogrid.docs.pyansys.com/version/stable/genindex.html` | 自動產生索引 |
| `[略過-非核心]` | `https://turbogrid.docs.pyansys.com/version/stable/_sources/index.rst.txt` | RST 原始檔 |

### 尚未深入的子連結清單（`[待爬]`）
- `[待爬]` `https://turbogrid.docs.pyansys.com/version/stable/examples/multi_blade_row_batch_example.html`（多葉列批次劃網格範例）
- `[待爬]` `https://turbogrid.docs.pyansys.com/version/stable/examples/mesh_statistics_report.html`（網格品質報表範例）
