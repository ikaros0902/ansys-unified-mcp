# PyMAPDL

> 官方文件入口：`https://mapdl.docs.pyansys.com/version/stable`

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **套件名稱**：`ansys-mapdl-core`（模組匯入路徑 `ansys.mapdl.core`）
- **定位**：透過 Python gRPC 介面啟動並操作 Ansys Mechanical APDL (MAPDL)，將經典 APDL 指令包裝為 Pythonic 方法，並即時將 MAPDL 錯誤與警告轉換為 Python 例外（`MapdlRuntimeError`）。
- **Python 版本支援**：官方安裝文件明載目前 `ansys.mapdl.core` 支援 **Python 3.10 至 Python 3.13**（Windows、macOS、Linux）。
- **MAPDL 版本與介面**（取自 `getting_started/versioning.html`、`install_mapdl.html`）：
  - 須本機或遠端安裝已授權之 Ansys / MAPDL（安裝勾選 `Structural Mechanics` → `Mechanical Products`）；亦可使用 Student Version（年曆制，節點/元素數受限）或 Docker。
  - 最新功能建議 **Ansys 2021 R1+**；三種連線介面支援矩陣如下：
    - **gRPC**（預設且推薦）：**Ansys 2021 R1 – 2025 R1** 支援（註：文件表格中 2020 R2 以前標示 ❌，但前段文字亦提及 2020 R1+ 支援 gRPC，實務以 2021 R1+ 為準）；支援遠端管理、串流 mesh/results 與 Docker。
    - **CORBA**（`ansys.mapdl.corba`，**已於 PyMAPDL v0.68 完全移除**）：舊版 Ansys 17.0 – 2021 R2 使用，因 CORBA 函式庫不支援 Python 3.8 以上而被移除。
    - **Console**（僅 Linux）：Ansys 13.0 – 2020 R2，僅純文字交換，未來預計棄用。
- **生態延伸**：官方首頁提供 `PyMAPDL MCP`（`https://mapdl-mcp.docs.pyansys.com/`），為透過 PyMAPDL 整合 AI 助理（Claude Code、VS Code 等）與 MAPDL 之 MCP 伺服器。

---

## 2. 核心依賴套件與安裝指令

- **標準安裝（PyPI）**：
  ```bash
  pip install ansys-mapdl-core
  ```
- **從 GitHub 安裝最新版**：
  ```bash
  pip install git+https://github.com/ansys/pymapdl.git
  ```
- **本機開發模式**：
  ```bash
  git clone https://github.com/ansys/pymapdl.git
  cd pymapdl
  pip install -e .
  ```
- **離線安裝（Wheelhouse）**：
  自 GitHub Releases 下載對應平台與 Python 版本的 wheelhouse 壓縮檔（例：`PyMAPDL-v0.68.dev1-wheelhouse-Linux-3.10.zip`）：
  ```bash
  unzip PyMAPDL-v0.68.dev1-wheelhouse-Linux-3.10.zip wheelhouse
  pip install ansys-mapdl-core -f wheelhouse --no-index --upgrade --ignore-installed
  ```
- **安裝驗證**：
  ```python
  from ansys.mapdl import core as pymapdl
  ```

---

## 3. 最小可行程式碼範例 (MWE)

```python
import os
import numpy as np
from ansys.mapdl.core import launch_mapdl

path = os.getcwd()
mapdl = launch_mapdl(run_location=path)

# 方式一：透過 run() 傳送原始 APDL 指令
mapdl.run("/PREP7")
mapdl.run("K, 1, 0, 0, 0")
mapdl.run("K, 2, 1, 0, 0")
mapdl.run("K, 3, 1, 1, 0")
mapdl.run("K, 4, 0, 1, 0")
mapdl.run("L, 1, 2")
mapdl.run("L, 2, 3")
mapdl.run("L, 3, 4")
mapdl.run("L, 4, 1")
mapdl.run("AL, 1, 2, 3, 4")

# 方式二：Pythonic 方法呼叫（等效於 mapdl.run("K, 1, 0, 0, 0")）
points = np.random.random((10, 3))
for i, (x, y, z) in enumerate(points):
    mapdl.k(i + 1, x, y, z)
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 呼叫鏈 | Input | Output / 行為 |
| --- | --- | --- |
| `ansys.mapdl.core.launch_mapdl(run_location=...)` | 工作目錄路徑 `run_location`（預設為暫存目錄）、`start_instance=True` | 以 gRPC 模式在背景啟動 MAPDL 並回傳 `Mapdl` 實例；`start_instance=False` 可連既有實例 |
| `ansys.mapdl.core.launcher.launch_mapdl_process(nproc=4, port=50052)` | 核心數、埠號 | 僅啟動 MAPDL 程序不建立 client，回傳 `(ip, port, pid)` |
| `ansys.mapdl.core.Mapdl(ip, port)` | 預設 `127.0.0.1:50052` | 連線至已啟動的本機/遠端/Docker MAPDL gRPC server |
| `Mapdl` → `run(command)` | APDL 指令字串（如 `"/PREP7"`, `"AL, 1, 2, 3, 4"`） | 執行並回傳 MAPDL 文字輸出（同步記錄於 logging）；錯誤時即時拋出 `MapdlRuntimeError` |
| `Mapdl` → `<apdl_cmd>(...)`（例：`mapdl.k(n, x, y, z)`） | Python 數值/變數參數（免手動字串格式化） | 內部格式化並送出對應 APDL 指令，錯誤拋出 `MapdlRuntimeError` |
| `with mapdl.non_interactive:` / `mapdl.input()` / `mapdl.input_strings()` | 批次 APDL 區塊 | 執行非互動專用指令（如 `*CREATE`、`CFOPEN`/`CFCLOSE`、`*VWRITE`、`*MWRITE`） |
| `mapdl.clear()` / `mapdl.graphics("POWER")` | — | 重置資料庫（比重建程序高效）；切換 Power / Full Graphics 対齊 GUI 結果 |

### 執行檔偵測與 CLI 啟動（取自 `getting_started/launcher.html`）
- **環境變數優先順序**：`AWP_ROOTXXX`（如 `AWP_ROOT241`）或 `PYMAPDL_MAPDL_EXEC`（指定完整執行檔路徑）。
- **手動啟動 gRPC server**：Windows `ANSYS241.exe -port 50005 -grpc`；Linux `ansys241 -port 50005 -grpc`（預設埠號 `50052`）。

**官方分類之 MAPDL 指令對應領域**（取自 `mapdl_commands/index.html`）：
- `Session` (`session/index.html`)、`Database` (`database/index.html`)、`Graphics` (`graphics/index.html`)、`APDL`
- `Preprocessing` (`prep7/index.html`)、`Solution` (`solution/index.html`)、`POST1` (`post1/index.html`，資料庫後處理)、`POST26` (`post26/index.html`，時間歷程後處理)
- `AUX2` (`aux2/index.html`，二進位檔檢視)、`AUX3` (`aux3/index.html`，結果檔刪改)、`AUX12` (`aux12/index.html`，熱輻射)、`AUX15` (`aux15/index.html`，IGES 匯入)
- `MAP` (`map/index.html`，外部資料映射)、`Connection` (`conn.html`，外部 CAD 讀取)、`Miscellaneous` / `Undocumented inquire` (`inqfun.html`，官方警示：未文件化指令支援受限)

### PyMAPDL-MCP 工具清單與 Tool Sets（取自 `mapdl-mcp.docs.pyansys.com/version/stable/user_guide/tools_and_capabilities.html`）
- **連線前動態暴露（5 個工具）**：`check_mapdl_installed`、`list_mapdl_instances`、`connect_to_mapdl`、`launch_mapdl_session`、`get_guidelines_for`。
- **連線後額外暴露（11 個工具）**：`check_mapdl_status`、`run_mapdl_command`、`run_multiple_mapdl_commands`（底層用 `input_strings` 批次加速）、`disconnect_from_mapdl`、`screenshot`（原生 `APLOT`/`LPLOT`/`KPLOT`/`VPLOT`/`EPLOT`/`NPLOT`/`PLNSOL`/`PLESOL`/`PLDISP`，支援 `commands` 與 `show_plot_on_popup`）、`run_python_code`、`custom_plot`（Matplotlib/PyVista）、`upload_file`、`download_file`（支援 glob 如 `file*`）、`resume_model`（`.db`/`.cdb`）、`open_results`（進 POST1）。
- **5 個 Tool Sets**（透過 `toolsets://definition` 與 `list_tool_sets()` 暴露）：`session_management`、`file_management`、`command_execution`、`visualization`、`python_execution`。
- **3 個檔案路徑 Resources**：`files://mapdl/working_directory`、`files://mapdl/rst_path`、`files://mapdl/db_path`。
- **啟動參數**：使用 `--connect-on-startup` 時自動連線並鎖定 `connect_to_mapdl`、`launch_mapdl_session`、`disconnect_from_mapdl`。

### Docker 部署與異常終止取檔（取自 `getting_started/docker.html`，文件版本 `0.74.1`）
- **合規警示**：官方禁止將 MAPDL Docker image 上傳至公開/免費 registry；私有 GHCR 須透過 `GH_TOKEN.txt | docker login ghcr.io`。
- **啟動與 compose**：`docker run -e ANSYSLMD_LICENSE_FILE=1055@<host> -p 50053:50052 <image> -smp -np 8`；亦支援 `docker-compose -f docker-compose.yml up -d mapdl`（`mapdl-pool` **不支援**遠端或 Docker 容器）。
- **`--restart` 無限重啟陷阱**：MAPDL 異常崩潰後會保留 `LOCK` 檔，導致 `--restart always` 進入崩潰→重啟→遇 LOCK 退出之無限迴圈；若必用 `--restart`，須加 `-e ANSYS_LOCK="OFF"`。
- **異常終止取檔**：`docker ps -a` 取得容器名 → `docker exec -it mapdl /bin/bash` 將 `/file*.out` 與 `/file*.err` 集中複製到 `/mapdl_logs` → `docker cp mapdl:/mapdl_logs/. .` 匯出。

### 官方獨立範例站索引（取自 `examples.mapdl.docs.pyansys.com`）
- **Verification Manual**（25 則，經典解析解對照）：涵蓋 `vm-001`（靜不定反力）、`vm-002`（梁應力撓度）、`vm-003`（熱應力）、`vm-006`（受捏圓柱）、`vm-011`（殘餘應力）、`vm-014`（細長柱大撓度）、`vm-291`（Boussinesq 半無限體）、`vm-295`（Terzaghi 固結）、`vm-298`（40 層樓風載 PSD）、`vm-299`（房間聲擴散）、`vm-nr1677-01-1a`（NRC 管線基準）。
- **Technology Showcase**（7 則）：`techdemo-1`（煞車異音）、`techdemo-15`（超彈性本構校正）、`techdemo-20`（PCBA 動態模擬）、`techdemo-21`（環筋圓柱挫屈與後挫屈）、`techdemo-25`（心血管支架）、`techdemo-28`（摩擦攪拌焊 FSW）、`techdemo-62`（心血管逆向求解）。

---

## 5. 限制、已知坑點或與 IronPython/ACT 的差異

- **不支援與非互動專用 APDL 指令**（取自 `user_guide/mapdl.html`）：
  - **Unavailable**：如 User Programmable Features（`/UPF`）與無 GUI 意義的畫面清除指令（`/ERASE`、`ERASE`）。
  - **Non-interactive only**（不可直接單行互動呼叫，須包在 `with mapdl.non_interactive:` 或使用 `mapdl.input()`）：`*CREATE`、`CFOPEN`、`CFCLOSE`、`*VWRITE`、`*MWRITE`（官方建議改用 Python 函式與 `open()`）。
  - **分散式 MAPDL 限制**：Command chaining 不支援於 distributed MAPDL，效能最佳化應改用 `mute=True` 或 `Mapdl.non_interactive`。
- **GUI 與 PyMAPDL 結果差異坑點**（取自 `getting_started/faq.html`）：MAPDL GUI 預設採用 **Power Graphics**，而 PyMAPDL（batch 模式）預設使用 **Full Graphics**，會影響節點平均與邊界顯示；須檢查 `mapdl.graphics("POWER")`、`avres()`、`efacet()` 設定是否一致。另 `post.element_displacement()` 內部使用 `PRETAB`/`ETAB`，可能與 `presol()` 輸出有別。
- **常見 Troubleshooting 項目**（取自 `getting_started/troubleshoot.html`）：涵蓋 MPI 問題、授權環境變數錯誤、VPN 干擾、Linux 缺少相依套件、Student Version 衝突、Proxy/Firewall 設定、NumPy 陣列匯入/匯出問題，以及使用 `mute=True` 提升穩定性。
- **未文件化查詢指令風險**：官方對 `Undocumented inquire commands` 標示明確 DISCLAIMER，不建議依賴。
- **工作目錄預設為暫存資料夾**：`launch_mapdl()` 預設在暫存目錄啟動 MAPDL，若需讀寫目前目錄檔案必須明確傳入 `run_location=os.getcwd()`。
- **與 IronPython / ACT 的架構差異**：PyMAPDL 透過外部 CPython + gRPC 直接驅動獨立 MAPDL 求解器，而非在 Workbench / Mechanical 內部透過 IronPython 2.7 或 `ExtAPI` 操作（見本地 `Ansys_Scripting_in_Mechanical_Guide.md` 對 ACT/Mechanical 腳本引擎之描述）。對於無法在 Mechanical GUI 直接表達或需大量批次求解的 APDL 流程，PyMAPDL 具備較完整的 Python 例外處理（`MapdlRuntimeError`）與 `numpy` 整合優勢。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 尚未深入的子連結
*本檔原列 4 項 `[待爬]` 已全數實抓並整合至第 4 節與下方狀態表（零剩餘 `[待爬]`）。*

### 已追蹤連結狀態表

| 頁面 | URL | 狀態 |
| --- | --- | --- |
| 首頁 | `https://mapdl.docs.pyansys.com/version/stable/index.html` | `[已讀]` |
| Getting started | `https://mapdl.docs.pyansys.com/version/stable/getting_started/index.html` | `[已讀]` |
| Install PyMAPDL | `https://mapdl.docs.pyansys.com/version/stable/getting_started/install_pymapdl.html` | `[已讀]` |
| Install MAPDL | `https://mapdl.docs.pyansys.com/version/stable/getting_started/install_mapdl.html` | `[已讀]` |
| Launch PyMAPDL | `https://mapdl.docs.pyansys.com/version/stable/getting_started/launcher.html` | `[已讀]` |
| Versions and interfaces | `https://mapdl.docs.pyansys.com/version/stable/getting_started/versioning.html` | `[已讀]` |
| FAQ | `https://mapdl.docs.pyansys.com/version/stable/getting_started/faq.html` | `[已讀]` |
| Troubleshooting | `https://mapdl.docs.pyansys.com/version/stable/getting_started/troubleshoot.html` | `[已讀]`（標題索引與重點） |
| MAPDL and Docker | `https://mapdl.docs.pyansys.com/version/stable/getting_started/docker.html` | `[已讀]`（含 compose、LOCK 陷阱與異常取檔） |
| User guide | `https://mapdl.docs.pyansys.com/version/stable/user_guide/index.html` | `[已讀]` |
| User guide - MAPDL (`#ref-unsupported-commands`) | `https://mapdl.docs.pyansys.com/version/stable/user_guide/mapdl.html` | `[已讀]`（不支援與非互動指令） |
| API reference | `https://mapdl.docs.pyansys.com/version/stable/api/index.html` | `[已讀]` |
| MAPDL commands | `https://mapdl.docs.pyansys.com/version/stable/mapdl_commands/index.html` | `[已讀]`（含全部 15 分類與對應子頁連結） |
| Examples Gallery | `https://mapdl.docs.pyansys.com/version/stable/examples/index.html` | `[已讀]` |
| Verification Manual 範例站 | `https://examples.mapdl.docs.pyansys.com/verif-manual/index.html` | `[已讀]` |
| Technology Showcase 範例站 | `https://examples.mapdl.docs.pyansys.com/technology_showcase_examples/index.html` | `[已讀]` |
| PyMAPDL MCP 首頁 | `https://mapdl-mcp.docs.pyansys.com/` | `[已讀]` |
| PyMAPDL MCP tools & capabilities | `https://mapdl-mcp.docs.pyansys.com/version/stable/user_guide/tools_and_capabilities.html` | `[已讀]` |
| Contributing / Write docs / Develop | `contribution.html` 等 | `[略過-非核心]` |
