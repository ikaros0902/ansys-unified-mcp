# PySpeos (`ansys-speos-core`)

> 官方文件：`https://speos.docs.pyansys.com/version/stable/index.html`（最新 release：`v0.10.0`，2026-11-12）

---

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PySpeos（套件名稱：`ansys-speos-core`）
- **定位**：透過 **gRPC** 與 **Ansys SpeosRPC server** 通訊的 Python 用戶端函式庫，可在不啟動任何 CAD 的情況下執行光學資料準備、模擬求解與結果後處理，支援 Linux 與 Windows（可跨主機或容器化執行）。
- **ANSYS / Speos 版本相容性**：
  - `getting_started/launcher/index.html` 範例以 `version='251'`（Ansys 2025 R1）為主，並說明 PIM 遠端啟動需 **Ansys 2025 R1 或更新版本**。
  - `overview/index.html` 指出：在 **Speos 2027 R1 或更新版本**上，開啟已存專案時會自動還原模擬 job 屬性（如 stop conditions 等）。
- **Python 版本需求**（`api/ansys/speos/core/index.html`）：
  - `core.LATEST_EOL_PYTHON_VERSION = (3, 10)`（Python 3.10 已標記 EOL 警告，未來版本將移除支援）。
  - `core.LATEST_DEPRECATED_PYTHON_VERSION = (3, 11)`（Python 3.11 為最新 deprecated 警告版本）。
- **三層架構設計**（`overview/index.html`）：
  1. **`core`**：主要入口層，對應經典 Speos UI 使用方式（建立專案、新增光源/感測器/模擬/材料/幾何、執行計算）。
  2. **`workflow`**：高階工作流層，封裝多步驟操作（如合併多個 Speos 檔案、在 Windows 環境顯示模擬結果、匯出 VTP）。
  3. **`kernel`**：低階 gRPC Wrapper 層，接近 SpeosRPC Template/Instance 原生介面（**官方建議僅進階使用者使用**）。

---

## 2. 核心依賴套件與安裝指令

### 安裝指令（官方 PyPI）
```bash
pip install ansys-speos-core
```

### 啟動或連線 SpeosRPC 服務三種模式
1. **Docker 容器（官方首選高效能模式）**：
   - Speos 服務後端目前以 **Linux Docker container** 形式發佈（註：`getting_started/docker/index.html` 正文提及 "Build a Windows Docker container..." 但上方明確寫 "Currently, the Speos service backend is delivered as a Linux Docker container."，以實際取得映像檔為準）。
2. **本機啟動服務**：
   - Python：`launch_local_speos_rpc_server(version='251')`
   - Windows PowerShell：`& "$env:AWP_ROOT251\Optical Products\SPEOS_RPC\SpeosRPC_Server.exe"`（停止加 `--stop portNumber`）
   - Linux：`$AWP_ROOT251/OpticalProducts/SPEOS_RPC/SpeosRPC_Server.x`（停止加 `--stop portNumber`）
3. **連線既有服務**：`Speos()`（預設連至 `localhost:50098`）。

### 重要相依套件（`changelog.html` v0.10.0）
- `ansys-api-speos`（v0.16.3）、`ansys-tools-common`（v0.5.1）、`grpcio`（v1.82.1）
- 選用視覺化依賴：`ansys-tools-visualization-interface`（v0.14.0）、`trame-client`（v4.0.1）

---

## 3. 最小可行程式碼範例 (MWE)

### MWE 1：啟動本機 SpeosRPC server 並建立幾何（`migrations/index.html` v0.8.0+ Property API）
```python
from ansys.speos.core import Project, Speos
from ansys.speos.core.launcher import launch_local_speos_rpc_server

# 啟動本機 SpeosRPC Server（亦可用 Speos() 連至既有服務）
speos = launch_local_speos_rpc_server(version="251")

p = Project(speos=speos)
root_part = p.create_root_part().commit()
body_b1 = root_part.create_body(name="TheBodyB1").commit()
face_f1 = body_b1.create_face(name="TheFaceF1").commit()

# v0.8.0+ 使用 Python properties 取代舊版 set_*() 串接
face_f1.vertices = [0, 0, 0, 1, 0, 0, 1, 1, 0]
face_f1.facets = [0, 1, 2]
face_f1.normals = [0, 0, 1, 0, 0, 1, 0, 0, 1]
face_f1.commit()

# 結束 session
speos.close()
```

### MWE 2：連線既有 SpeosRPC 服務並檢查健康狀態（`getting_started/existing/index.html`）
```python
from ansys.speos.core import Speos

speos = Speos()
print(speos.client)
# Target:     localhost:50098
# Connection: Healthy
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 呼叫鏈 / 模組 | 輸入參數 | 回傳 / 效果 |
| :--- | :--- | :--- |
| `ansys.speos.core.launcher.launch_local_speos_rpc_server(version=None, port=DEFAULT_PORT, server_message_size=MAX_SERVER_MESSAGE_LENGTH, client_message_size=MAX_CLIENT_MESSAGE_SIZE, logfile_loc=None, log_level=20, speos_rpc_path=None, use_insecure=False)` | 版本字串（如 `'251'`）、埠號、訊息上限（預設 env `SPEOS_MAX_MESSAGE_LENGTH` 或 `268 435 456`）、log 路徑/層級、明確執行檔路徑、`use_insecure` | 啟動本機 `SpeosRPC_Server` 並回傳 `Speos` session（數值轉型失敗拋 `ValueError`；找不到安裝拋 `FileNotFoundError`） |
| `ansys.speos.core.launcher.launch_remote_speos(version=None)` | 版本字串（如 `'242'`，可選） | 透過 PyPIM 啟動遠端服務（須先以 `pypim.is_configured` 確認環境） |
| `ansys.speos.core.launcher.launch_speos(version=None)` | 版本字串（可選） | 透過 PIM 啟動遠端服務（**僅限 Ansys 內部員工**） |
| `ansys.speos.core.Speos()` | host/port（預設 `localhost:50098`） | 連線既有 SpeosRPC server |
| `speos.client` / `speos.close()` | 無 | 檢視連線狀態 / 關閉連線 |
| `Project(speos=speos)` → `.create_root_part()` → `.commit()` | `Speos` 實例 | 建立專案與根零件並提交至 server |
| `root_part.create_body(name=...)` → `.create_face(name=...)` → 設定 `.vertices`/`.facets`/`.normals` → `.commit()` | 頂點/面片/法向量陣列 | 建立網格化幾何面 |
| 主要子套件（`ansys.speos.core.*`） | — | `generic`、`input_files`（含 BSDF 工具）、`kernel`、`workflow` |
| 主要子模組（`ansys.speos.core.*`） | — | `body`、`face`、`part`、`geo_ref`、`ground_plane`、`opt_prop`、`spectrum`、`intensity`、`source`、`sensor`、`simulation`、`lxp`、`component`、`fast_transmission_gathering`、`bsdf` |

> **官方範例分類索引（`examples.html`）**：
> - **Workflow**：開啟結果、從 `xmp`/`xm3` 匯出 VTP（**僅限 Windows**）、合併 Speos 檔案、workflow transforms 移動/複製特徵。
> - **Core**：建立 project / optical property / texture / source / sensor / part / component / simulation、預覽 light expert、prism、anisotropic BSDF、Speos input files、timeline。
> - **Kernel**：常數定義、scene/job 操作與修改 scene elements。

> **v0.10.0（2026-11-12）新增功能重點**：`diffraction effects`、`cie overcast`、`ambient us standard`、Observer/Polar intensity/Irradiance v2/Radiance/3D irradiance/Immersive/Camera/Human eye/3D energy density 等感測器實作、`workflow` 匯出 HPC VTP 與移動/旋轉特徵、`gltf` 匯入、`load job properties` 與 `fast_transmission_gathering`。

---

## 5. 限制、已知坑點或與 IronPython/ACT/GUI 腳本的差異

1. **SpeosRPC Server 為單一使用者設計**：官方明確警告 *"the server is intended to work with a single user"*，切勿多用戶同時共享同一實例。
2. **功能仍在開發中**：部分 Speos GUI/CAD 功能尚未完整暴露於 SpeosRPC API。
3. **v0.8.0 重大破壞性變更（Breaking Change）**：大量 `set_*()` 方法已移除，改為 Python properties（如 `face_f1.vertices = [...]` 後再 `.commit()`）。遷移舊腳本時需對照 `migrations/index.html`。
4. **安全性警告與 transport 版本門檻（`launch_local_speos_rpc_server()`）**：
   - 該函式會依參數與環境變數（如 `AWP_ROOT`）啟動本機執行檔；若用於接受不可信外部輸入的服務，必須嚴格驗證路徑與環境變數或寫死路徑。
   - 僅支援具備 UDS 或 WNUA transport 的 SpeosRPC server：**251 版最低需求 `2025.1.4`**、**252 版最低需求 `2025.2.4`**、**261 版起全面支援 gRPC transport**。
5. **PIM 啟動限制**：`launcher.launch_speos()` 需 PIM 與內部 Artifact Repository 權限，官方標註僅供 Ansys 員工使用。
6. **結果顯示限制**：部分 `workflow` 視覺化（顯示模擬結果）僅支援 **Windows** 環境。
7. **與 IronPython/ACT 差異**：PySpeos 為純 CPython gRPC 用戶端，不依賴 SpaceClaim/Workbench ACT 或 IronPython 2.7，無需啟動 CAD GUI。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

| 狀態 | 連結 | 說明 |
| :--- | :--- | :--- |
| `[已讀]` | `https://speos.docs.pyansys.com/version/stable/index.html` | 首頁、v0.10.0 |
| `[已讀]` | `https://speos.docs.pyansys.com/version/stable/overview/index.html` | 架構圖、gRPC 與三層結構 |
| `[已讀]` | `https://speos.docs.pyansys.com/version/stable/getting_started/index.html` | 安裝、三模式與安全性考量 |
| `[已讀]` | `https://speos.docs.pyansys.com/version/stable/getting_started/launcher/index.html` | `launch_local_speos_rpc_server`、CLI 指令與 PIM |
| `[已讀]` | `https://speos.docs.pyansys.com/version/stable/getting_started/existing/index.html` | 連線既有服務與健康檢查 |
| `[已讀]` | `https://speos.docs.pyansys.com/version/stable/getting_started/docker/index.html` | Docker 容器模式概要 |
| `[已讀]` | `https://speos.docs.pyansys.com/version/stable/api/index.html` | API reference 總覽 |
| `[已讀]` | `https://speos.docs.pyansys.com/version/stable/api/ansys/speos/core/index.html` | 子套件、子模組與 Python EOL 常數 |
| `[已讀]` | `https://speos.docs.pyansys.com/version/stable/migrations/index.html` | v0.8.0 Property API 遷移指南 |
| `[已讀]` | `https://speos.docs.pyansys.com/version/stable/changelog.html` | v0.10.0 Release notes |
| `[已讀]` | `https://speos.docs.pyansys.com/version/stable/api/ansys/speos/core/launcher/index.html` | `launcher` 完整參數簽名 |
| `[已讀]` | `https://speos.docs.pyansys.com/version/stable/examples.html` | `core` / `workflow` / `kernel` 範例索引 |
| `[略過-非核心]` | `https://speos.docs.pyansys.com/version/stable/contributing.html` | 貢獻指南 |
| `[略過-非核心]` | `https://speos.docs.pyansys.com/version/stable/getting_started/faq.html` | FAQ |
| `[略過-非核心]` | `https://speos.docs.pyansys.com/version/stable/_static/cheat_sheet_script.pdf` | PDF 速查表 |
