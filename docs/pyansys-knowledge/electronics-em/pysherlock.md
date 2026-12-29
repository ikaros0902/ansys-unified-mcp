# PySherlock (`ansys-sherlock-core`)

> 來源文件：[`https://sherlock.docs.pyansys.com/version/stable/`](https://sherlock.docs.pyansys.com/version/stable/)

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PySherlock（套件名稱：`ansys-sherlock-core`；相依 protobuf/gRPC 介面套件：`ansys-api-sherlock`；模組：`ansys.sherlock.core`）。
- **適用 Ansys 產品**：**Ansys Sherlock 2022 R2 或更新版本**（電子產品可靠度工程軟體）。
- **Python 版本相容性**：明載支援 **Python 3.12 through Python 3.14 on Windows and Linux**。
- **通訊架構**：**gRPC client-server**（需啟動 Sherlock gRPC server，預設 port `9090`）。
- **官方版本對應表（`getting_started/installation.html`）**：

| PySherlock 版本 | 對應 Sherlock 版本 |
| --- | --- |
| `0.4` | 2024 R1 |
| `0.6` | 2024 R2 |
| `0.8` | 2025 R1 |
| `0.9` | 2025 R2 |
| `1.0` | 2026 R1 |
| `2.1` | 2027 R1 |

## 2. 核心依賴套件與安裝指令

```bash
# 安裝最新版（pip 會自動一併安裝 ansys-api-sherlock）
pip install ansys-sherlock-core

# 安裝指定版本以匹配本機 Sherlock 版本
pip install ansys-sherlock-core==<version>

# 從原始碼安裝（開發模式）
git clone https://github.com/ansys/ansys-api-sherlock.git
cd ansys-api-sherlock && pip install -e .

git clone https://github.com/ansys/pysherlock.git
cd pysherlock && pip install -e .
```

## 3. 最小可行程式碼範例 (MWE)

### 啟動 Sherlock gRPC Server 並執行健康檢查

```python
from ansys.sherlock.core import launcher

# 預設搜尋本機最新版並啟動於 port 9090
sherlock, install_dir = launcher.launch_and_connect()

# 亦可指定自訂 port
# sherlock = launcher.launch_and_connect(port=11000)

# 健康檢查
sherlock.common.check()
```

### 端對端可靠度分析流程（ODB++ 匯入 → 零件庫更新 → 隨機振動分析 → PDF 報告）

```python
from ansys.sherlock.core import launcher
from ansys.api.sherlock.v0 import (
    SherlockCommonService_pb2,
    SherlockPartsService_pb2,
    SherlockAnalysisService_pb2,
)

sherlock, install_dir = launcher.launch_and_connect()

# 1. 匯入 ODB++ 並建立專案與 CCA
sherlock.project.import_odb_archive(
    "C:\\Temp\\ODB++ Tutorial.tgz",
    True, True, True, True,
    project="Tutorial",
    cca_name="Main Board",
)

# 2. 更新零件清單
sherlock.parts.update_parts_list(
    "Tutorial",
    "Main Board",
    "Sherlock Part Library",
    SherlockCommonService_pb2.MatchingMode.Both,
    SherlockPartsService_pb2.DuplicationMode.Error,
)

# 3. 新增隨機振動事件與 PSD 頻譜
sherlock.lifecycle.add_random_vibe_event(
    "Tutorial", "Phase 1", "RVEvent 1",
    100, "ms", 0.5, "PER MIN", "0,0", "Uniaxial", "0,0,-1",
)
sherlock.lifecycle.add_random_vibe_profiles(
    "Tutorial",
    [(
        "Phase 1", "RVEvent 1", "Profile 1", "HZ", "G2/Hz",
        [(30.4, 7.61e-5), (204, 0.1), (296, 0.06), (385, 0.06), (454, 0.03), (497, 0.06)],
    )],
)

# 4. 執行隨機振動分析
sherlock.analysis.run_analysis(
    "Tutorial",
    "Main Board",
    [(
        SherlockAnalysisService_pb2.RunAnalysisRequest.Analysis.AnalysisType.RandomVibe,
        [("Phase 1", ["RVEvent 1"])],
    )],
)

# 5. 輸出 PDF 報告
sherlock.project.generate_project_report(
    "Tutorial", "User Name", "Ansys, Inc", "C:\\Temp\\tutorial_project_report.pdf",
)
```

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

- **啟動與連線（`ansys.sherlock.core.launcher`）**：
  - `launch_and_connect([host, port, ...])` → 啟動 Sherlock、開啟 gRPC（預設 port `9090`）並等待連線，回傳 `(sherlock, install_dir)` 或連線物件（埠已被佔用時拋 `SherlockCannotUsePortError`）。
  - `launch([host, port, single_project_path, ...])` → 僅啟動 Sherlock 與 gRPC 服務。
  - `connect([port, timeout, transport_mode, ...])` → 連線至既有本機 Sherlock 實例。
- **核心服務模組（對應 `sherlock.<service>` 與型別子模組）**：
  - `ansys.sherlock.core.common` (`types.common_types`) → 如 `sherlock.common.check()` 健康檢查。
  - `ansys.sherlock.core.project` (`types.project_types`) → 類別 `Project(channel, server_version)`，如 `import_odb_archive(...)`、`generate_project_report(...)`。
  - `ansys.sherlock.core.parts` (`types.parts_types`) → 如 `update_parts_list(...)`。
  - `ansys.sherlock.core.layer` (`types.layer_types`) → 圖層管理。
  - `ansys.sherlock.core.stackup` → 類別 `Stackup(channel, server_version)`，疊層管理。
  - `ansys.sherlock.core.lifecycle` (`types.lifecycle_types`) → 如 `add_random_vibe_event(...)`、`add_random_vibe_profiles(...)`。
  - `ansys.sherlock.core.model` → 模型產生。
  - `ansys.sherlock.core.analysis` (`types.analysis_types`) → 類別 `Analysis(channel, server_version)`，如 `run_analysis(...)`。

## 5. 限制、已知坑點或與 IronPython/COM/ACT 的差異

- **強制對應版本**：`ansys-sherlock-core` 與 Sherlock 主程式版本高度綁定（如 `0.9` ↔ 2025 R2、`1.0` ↔ 2026 R1、`2.1` ↔ 2027 R1），跨版混用易發生 gRPC / protobuf 協定不相容。
- **直接使用 `pb2` 列舉型別**：部分呼叫（如 `update_parts_list`、`run_analysis`）需直接匯入 `ansys.api.sherlock.v0.*_pb2` 中的 protobuf enum（如 `MatchingMode.Both`、`DuplicationMode.Error`、`AnalysisType.RandomVibe`）。
- **埠衝突例外**：若指定的 gRPC port（預設 `9090`）已被其他行程佔用，`launch_and_connect` 會拋出 `SherlockCannotUsePortError`。
- **官方文件回傳值簽名細節差異**：`getting_started/launch_sherlock.html` 同時出現 `sherlock, install_dir = launcher.launch_and_connect()` 與 `sherlock = launcher.launch_and_connect(port=11000)` 兩種寫法，呼叫時應依實際安裝版本確認回傳型別是否為 tuple。
- **純 gRPC 現代架構**：不依賴 Windows COM 或 IronPython；必須確保 Sherlock gRPC server 已啟動。

## 6. 尚未深入的子連結清單（`[待爬]`）與已追蹤連結狀態表

| 狀態 | URL | 說明 |
| --- | --- | --- |
| `[已讀]` | `https://sherlock.docs.pyansys.com/version/stable/index.html` | 首頁（支援 Sherlock 2022R2+） |
| `[已讀]` | `https://sherlock.docs.pyansys.com/version/stable/getting_started/index.html` | 入門導覽 |
| `[已讀]` | `https://sherlock.docs.pyansys.com/version/stable/getting_started/installation.html` | 安裝、Python 3.12~3.14、版本對應表 |
| `[已讀]` | `https://sherlock.docs.pyansys.com/version/stable/getting_started/launch_sherlock.html` | 啟動與健康檢查 |
| `[已讀]` | `https://sherlock.docs.pyansys.com/version/stable/user_guide/index.html` | 端對端隨機振動工作流 MWE |
| `[已讀]` | `https://sherlock.docs.pyansys.com/version/stable/api/index.html` | 15 個服務與型別模組清單 |
| `[已讀]` | `https://sherlock.docs.pyansys.com/version/stable/api/launcher.html` | `launcher` 三大函式 |
| `[已讀]` | `https://sherlock.docs.pyansys.com/version/stable/api/project.html` | 僅列模組摘要與 `Project(channel, server_version)`（未展開方法清單） |
| `[已讀]` | `https://sherlock.docs.pyansys.com/version/stable/api/analysis.html` | 僅列模組摘要與 `Analysis(channel, server_version)`（未展開方法清單） |
| `[已讀]` | `https://sherlock.docs.pyansys.com/version/stable/api/stackup.html` | 僅列模組摘要與 `Stackup(channel, server_version)`（未展開方法清單） |
| `[略過-非核心]` | `https://sherlock.docs.pyansys.com/version/stable/contributing.html` | 貢獻指南 |
| `[略過-非核心]` | `https://sherlock.docs.pyansys.com/version/stable/examples/index.html` | 範例索引（核心流程已涵蓋於 User Guide） |
