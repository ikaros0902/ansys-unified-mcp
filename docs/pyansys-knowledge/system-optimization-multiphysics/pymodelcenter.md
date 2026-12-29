# PyModelCenter (`ansys-modelcenter-workflow`)

> **官方文件**：<https://modelcenter.docs.pyansys.com/version/stable/>（文件版本 `0.1.4`）

---

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

| 項目 | 官方明載內容 |
| --- | --- |
| 專案 / 套件名稱 | Ansys ModelCenter Workflow（PyPI 套件：`ansys-modelcenter-workflow`） |
| 官方文件版本 | `0.1.4` |
| 適用 ANSYS 版本 | 頁面**未明確標註**最低 ModelCenter 版本；`grpc_modelcenter` 說明其會尋找本地安裝的 ModelCenter 並啟動後以 gRPC 通訊 |
| Python 版本相容性 | Python `3.10` – `3.14` |
| 作業系統支援 | Linux、macOS、Windows |
| 通訊架構 | gRPC（`ansys.modelcenter.workflow.grpc_modelcenter` 實作 `ansys.modelcenter.workflow.api` 介面） |

---

## 2. 核心依賴套件與安裝指令

- **使用者安裝（PyPI）**：
  ```bash
  pip install ansys-modelcenter-workflow
  ```
- **從 GitHub 安裝最新版**：
  ```bash
  pip install git+https://github.com/ansys/pymodelcenter
  ```
- **環境前置需求**：本地需安裝 ModelCenter（由 `grpc_modelcenter` 自動尋找並啟動，透過 gRPC 通訊）。

---

## 3. 最小可行程式碼範例 (MWE)

官方 User Guide 提供之標準範例：建立 `.pxcz` workflow、加入 Quadratic 元件、執行驗證並儲存：

```python
import ansys.modelcenter.workflow.grpc_modelcenter as grpcmc

with grpcmc.Engine() as mc:
    print("Creating workflow...")
    with mc.new_workflow("d:\\example.pxcz") as workflow:
        print("Creating quadratic...")
        workflow.create_component(
            server_path="common:\\Functions\\Quadratic",
            name="NewQuadratic",
            parent="Model",
        )

        print("Running...")
        workflow.run(validation_names=["Model.NewQuadratic.y"])

        print("Saving...")
        workflow.save_workflow()

        print("Done.")
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

目前官方文件分層如下：
- 抽象介面套件：`ansys.modelcenter.workflow.api`
- gRPC 實作套件：`ansys.modelcenter.workflow.grpc_modelcenter`

| 呼叫鏈 | Input（主要參數） | Output / 行為 |
| --- | --- | --- |
| `grpc_modelcenter.Engine(is_run_only=False, force_local=False, heartbeat_interval=30000, allowed_heartbeat_misses=3)` | `is_run_only`（較低授權需求但禁止編輯）、`force_local`、heartbeat 參數（支援 `with`） | 啟動並連線至 ModelCenter Desktop gRPC 服務（屬性：`is_closed`, `is_local`, `channel`, `process_id`） |
| `Engine.new_workflow(name, workflow_type=WorkflowType.DATA)` / `load_workflow(file_name, ignore_connection_errors=None)` | Workflow 檔案路徑（如 `*.pxcz`） | 建立或載入 Workflow 並回傳 `Workflow` 物件（另提供 `get_formatter`, `get_preference`, `set_preference`, `get_units`, `get_run_only_mode`, `get_server_info`, `close`） |
| `Workflow.create_component(server_path, name, parent)` / `create_assembly(...)` / `remove_component(...)` / `move_component(...)` | `server_path`（如 `"common:\\Functions\\Quadratic"`）、`name`、`parent` | 在指定父層（如 `"Model"`）管理元件與組件（另提供 `get_root`, `get_element_by_name`, `get_component`, `get_assembly`） |
| `Workflow.get_datapin(...)` / `get_datapin_state(...)` / `get_datapin_meta_data(...)` / `set_value(...)` | 變數名稱與值 | 存取/修改 datapin 狀態與 metadata |
| `Workflow.create_link(...)` / `auto_link(...)` / `get_links()` | 變數與方程式 | 建立或查詢元件間變數連結 |
| `Workflow.run(validation_names=[...])` / `start_run(...)` / `halt()` / `get_state()` | 欲驗證輸出的變數完整名稱清單 | 同步/非同步執行、中止與查詢工作流狀態 |
| `Workflow.save_workflow()` / `save_workflow_as(...)` / `close_workflow()` / `get_workflow_uuid()` | 選填檔名 | 儲存/關閉 `.pxcz` 工作流檔案與取得 UUID（屬性：`workflow_directory`, `workflow_file_name`） |

**`api` 套件定義的核心模組（抽象介面）**：
- `iengine`（Engine）、`iworkflow`（Workflow）、`iassembly`（Assembly）、`icomponent`（Component）、`idrivercomponent`（Driver component）
- `igroup`（變數群組）、`idatapin` / `idatapin_link` / `idatapinreferencebase`（變數與連結基底介面）
- 型別化 Datapin：`ibooleandatapin`、`ibooleanarraydatapin`、`iintegerdatapin`、`iintegerarraydatapin`、`irealdatapin`、`irealarraydatapin`、`istringdatapin`、`istringarraydatapin`、`ifiledatapin`、`ifilearraydatapin`、`ireferencedatapin`、`ireferencearraydatapin`、`ireferenceproperty`
- `iformat`、`irenamable_elements`

**`grpc_modelcenter` 套件對應模組（gRPC 實作）**：
- `engine`、`workflow`、`assembly`、`component`、`driver_component`、`group`、`datapin_link`、`mcd_process`（ModelCenter Desktop 程序工具）
- `boolean_datapin`、`integer_datapin`、`real_datapin`、`string_datapin`、`file_datapin`、`reference_datapin`、`unsupported_type_datapin`
- `grpc_error_interpretation`（標準例外型別與裝飾器）、`var_metadata_convert`、`var_value_convert`

---

## 5. 限制、已知坑點或與 IronPython/ACT 的差異

1. **早期版本（`0.1.4`）文件內容精簡**：官方文件目前未包含完整的 Installation 授權說明、進階範例與相容性矩陣（僅 User Guide 附單一 MWE，並指引參考 repo 的 `/examples` 資料夾）。
2. **未支援的變數狀態型別**：`grpc_modelcenter` 特別提供 `unsupported_type_datapin` 模組，表示部分 ModelCenter 變數型別在 gRPC 介面下可能不被直接支援。
3. **跨平台說明落差**：Getting Started 標示支援 Linux、macOS 與 Windows，但 User Guide 範例路徑使用 Windows 格式（`d:\\example.pxcz` 與 `common:\\Functions\\Quadratic`），且 `grpc_modelcenter` 依賴尋找本地 ModelCenter 安裝；非 Windows 環境的實際可用性需另行驗證。
4. **與 optiSLang / ACT 的定位差異**：
   - 本地 `optiSLang_Customization_API_and_Remote_Control.md` 顯示 optiSLang 2026 R1 已支援整合 ModelCenter `2026 R1`。
   - 與 ACT/IronPython 2.7 內嵌腳本不同，PyModelCenter 運行於外部 Python `3.10–3.14`，透過 gRPC 遠端驅動 ModelCenter Desktop 程序。
5. **GitHub 官方 `/examples` 範例清單（經 API 確認）**：`BasicExample.py`（配 `BasicExample.pxcz`）、`CreateWorkflow.py`、`Datapins.py`、`Datapins_FileVariables.py`、`NewComponentsAndLinks.py`、`RunWorkflow_dynamicVars.py`、`RunWorkflow_hardcodedVars.py`、`SequencesAndArrays.py`、`TradeStudy_Optimization.py`、`WorkflowTraversal.py`（配 `TraversalExample.pxcz`）、`WorkingWithNames.py`。
6. **`is_run_only=True` 模式**：官方說明 run-only 模式授權需求較低，但**不允許編輯 workflow**。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 尚未深入的子連結（`[待爬]`）
- 本批原列 `[待爬]` 項目均已完成首輪深挖並移至下方狀態表。

### 已追蹤連結狀態表

| URL | 層級 | 狀態 | 備註 |
| --- | --- | --- | --- |
| `https://modelcenter.docs.pyansys.com/version/stable/` | L0 | `[已讀]` | 專案首頁，確認文件版號 `0.1.4` |
| `https://modelcenter.docs.pyansys.com/version/stable/getting_started/index.html` | L1 | `[已讀]` | 安裝指令、Python `3.10–3.14` |
| `https://modelcenter.docs.pyansys.com/version/stable/user_guide/index.html` | L1 | `[已讀]` | `Engine` / `Workflow` MWE |
| `https://modelcenter.docs.pyansys.com/version/stable/api/index.html` | L1 | `[已讀]` | API 索引 |
| `https://modelcenter.docs.pyansys.com/version/stable/api/ansys/modelcenter/workflow/index.html` | L2 | `[已讀]` | 主套件總覽 |
| `https://modelcenter.docs.pyansys.com/version/stable/api/ansys/modelcenter/workflow/api/index.html` | L2 | `[已讀]` | `api` 抽象介面子模組清單 |
| `https://modelcenter.docs.pyansys.com/version/stable/api/ansys/modelcenter/workflow/grpc_modelcenter/index.html` | L2 | `[已讀]` | `grpc_modelcenter` 實作子模組清單 |
| `https://modelcenter.docs.pyansys.com/version/stable/api/ansys/modelcenter/workflow/grpc_modelcenter/engine/Engine.html` | L3 | `[已讀]` | `Engine` 建構子、`is_run_only`、方法與屬性 |
| `https://modelcenter.docs.pyansys.com/version/stable/api/ansys/modelcenter/workflow/grpc_modelcenter/workflow/Workflow.html` | L3 | `[已讀]` | `Workflow` 完整方法與屬性清單 |
| `https://api.github.com/repos/ansys/pymodelcenter/contents/examples` | L2 | `[已讀]` | 取得完整 14 項官方範例檔案清單 |
| `https://modelcenter.docs.pyansys.com/version/stable/contributing/index.html` | L1 | `[略過-非核心]` | 貢獻指南 |
| `https://modelcenter.docs.pyansys.com/version/stable/_sources/index.rst.txt` | L1 | `[略過-非核心]` | 原始 RST |
