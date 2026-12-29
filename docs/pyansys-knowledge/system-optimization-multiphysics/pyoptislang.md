# PyOptiSLang (`ansys-optislang-core`)

> **官方文件**：<https://optislang.docs.pyansys.com/version/stable/>（文件版本 `1.7.0`）
> **本地交叉參考**：`D:\ANSYS_DOC\Documentation_clean\optiSLang_Customization_API_and_Remote_Control.md`（Release 2026 R1）、`optiSLang_Whats_New.md`、`optiSLang_Users_Guide.md`

---

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

| 項目 | 官方明載內容 |
| --- | --- |
| 專案 / 套件名稱 | PyOptiSLang（PyPI 套件：`ansys-optislang-core`） |
| 官方文件版本 | `1.7.0` |
| 適用 ANSYS optiSLang 版本 | 最低支援 `2023 R1`（需本地已授權安裝或連線至遠端執行中的 optiSLang instance） |
| Python 版本相容性 | Python `3.12` – `3.14` |
| 作業系統支援 | Windows、Linux |
| 通訊架構 | Client-Server 架構；預設使用 `CommunicationChannel.LOCAL_DOMAIN`（Windows Named Pipe / Linux Unix Domain Socket），可切換為 `CommunicationChannel.TCP`（plain TCP/IP） |

---

## 2. 核心依賴套件與安裝指令

- **使用者安裝（PyPI）**：
  ```bash
  pip install ansys-optislang-core
  ```
- **從 GitHub 安裝最新版**：
  ```bash
  pip install git+https://github.com/ansys/pyoptislang.git
  ```
- **開發者模式安裝**：
  ```bash
  git clone https://github.com/ansys/pyoptislang.git
  cd pyoptislang
  pip install -e .
  ```
- **離線安裝（Wheelhouse）**：
  ```bash
  unzip PyOptiSLang-v0.1.0-wheelhouse-Linux-3.12.zip wheelhouse
  pip install ansys-optislang-core -f wheelhouse --no-index --upgrade --ignore-installed
  ```
- **環境前置需求**：需有可用的 optiSLang 執行檔與授權（可用 `ansys.optislang.core.utils.find_all_osl_exec()` 查詢本機已支援的執行檔清單）。

---

## 3. 最小可行程式碼範例 (MWE)

### 3.1 驗證安裝與生命週期管理（建議使用 Context Manager）

```python
from ansys.optislang.core import Optislang

with Optislang() as osl:
    print(osl)
    print(f"Version: {osl.application.get_version_string()}")
    print(f"Working directory: {osl.application.project.get_working_dir()}")
```

### 3.2 建立節點、連接 Slot 並執行設計評估

```python
from pathlib import Path
from ansys.optislang.core import Optislang
from ansys.optislang.core.nodes import DesignFlow
import ansys.optislang.core.node_types as node_types
from ansys.optislang.core.project_parametric import Design, DesignVariable

with Optislang() as osl:
    root_system = osl.application.project.root_system

    # 建立 Sensitivity 系統與 CalculatorSet 節點
    sensitivity = root_system.create_node(type_=node_types.Sensitivity)
    calculator = sensitivity.create_node(
        type_=node_types.CalculatorSet,
        design_flow=DesignFlow.RECEIVE_SEND,
    )

    # 或透過 Slot 手動連接
    ii_design = root_system.get_inner_input_slots("IIDesign")[0]
    io_design = root_system.get_inner_output_slots("IODesign")[0]
    i_ref = sensitivity.get_input_slots("IReferenceDesign")[0]
    o_ref = sensitivity.get_output_slots("OReferenceDesign")[0]
    io_design.connect_to(i_ref)
    o_ref.connect_to(ii_design)

    # 儲存專案（預設建立於暫存目錄）
    osl.application.save_as(Path.cwd() / "test_project.opf")
```

### 3.3 根系統層級 Design Evaluation

```python
from ansys.optislang.core import Optislang, examples
from ansys.optislang.core.project_parametric import DesignVariable

parametric_project = examples.get_files("calculator_with_params")[1][0]
with Optislang(project_path=parametric_project) as osl:
    root_system = osl.application.project.root_system
    ref_design = root_system.get_reference_design()
    ref_design.set_parameter_by_name(name="a", value=12)
    # 亦可傳入 DesignVariable(name="a", value=12)
    result_design = root_system.evaluate_design(design=ref_design)
```

> 進階範例（`01_ten_bar_truss.html`）：透過 `root_system.parameter_manager.get_parameters_names()` 取得參數數量，每次迭代以 `successful_designs[-1].copy_unevaluated_design()` 複製最後成功設計並調整 `design.parameters[j].value`；評估後依 `evaluated_design.feasibility` 判斷約束是否滿足，並從 `evaluated_design.objectives` 與 `evaluated_design.responses`（`{item.name: item.value}`）萃取結果。

### 3.4 `ParametricDesignStudyManager` 與 ProxySolver / MOP 範本流程

```python
from math import sin
from pathlib import Path

import ansys.optislang.core.node_types as nt
from ansys.optislang.core.project_parametric import (
    Design, DesignVariable, ObjectiveCriterion, OptimizationParameter, Response,
)
from ansys.optislang.parametric.design_study import ParametricDesignStudyManager
from ansys.optislang.parametric.design_study_templates import (
    GeneralAlgorithmTemplate, OptimizationOnMOPTemplate, ProxySolverNodeSettings,
)

def callback(designs: list[Design]) -> list[Design]:
    results = []
    for design in designs:
        X1 = design.parameters[design.parameters_names.index("X1")].value
        X2 = design.parameters[design.parameters_names.index("X2")].value
        X3 = design.parameters[design.parameters_names.index("X3")].value
        X4 = design.parameters[design.parameters_names.index("X4")].value
        X5 = design.parameters[design.parameters_names.index("X5")].value
        Y = 0.5 * X1 + X2 + 0.5 * X1 * X2 + 5 * sin(X3) + 0.2 * X4 + 0.1 * X5
        results.append(Design(responses=[DesignVariable("Y", Y)], design_id=design.id))
    return results

parameters = [OptimizationParameter(name=f"X{i}", reference_value=0.0, range=(-3.14, 3.14)) for i in range(1, 6)]
responses = [Response(name="Y", reference_value=0.0)]
criteria = [ObjectiveCriterion("minY", expression="Y")]
solver_settings = ProxySolverNodeSettings(callback=callback, multi_design_launch_num=-1)

# 1) 單一演算法最佳化（01_general_algorithm.html）
nlpqlp_template = GeneralAlgorithmTemplate(
    parameters=parameters, criteria=criteria, responses=responses,
    algorithm_type=nt.NLPQLP, solver_type=nt.ProxySolver, solver_settings=solver_settings,
)
manager = ParametricDesignStudyManager(project_path=Path.cwd() / "design_manager_example.opf")
study = manager.create_design_study(template=nlpqlp_template)
study.execute()
manager.save()

# 2) AMOP 接 Optimization on MOP（02_optimization_on_mop.html）
# 若改用 amop_template（algorithm_type=nt.AMOP, criteria=[]）先執行完成：
# amop_system = study.managed_instances[0].instance
# opt_template = OptimizationOnMOPTemplate(
#     parameters=parameters, criteria=criteria, responses=responses,
#     mop_predecessor=amop_system, callback=callback,
# )
# manager.create_design_study(opt_template).execute()
# manager.save()
manager.optislang.dispose()
```

### 3.5 由既有 `.opf` 專案組裝 `ParametricDesignStudy`（`03_design_study_from_existing_project.html`）

- 透過 `rs.find_nodes_by_name("<name>")[0]` 與 `system.get_nodes()[0]` 取得既有 `ParametricSystem`、`ProxySolverNode`、`IntegrationNode`。
- 依節點類型分別以 `ProxySolverManagedParametricSystem(algorithm=..., solver_node=..., callback=...)`、`ManagedParametricSystem(parametric_system=..., solver_node=...)` 或 `ManagedInstance(node)` 包裝。
- 以 `ExecutableBlock(((instance, ExecutionOption.ACTIVE | ExecutionOption.STARTING_POINT | ExecutionOption.END_POINT), ...))` 宣告執行順序與邊界；多節點區塊可分別指定 `STARTING_POINT`、`ACTIVE`、`END_POINT`。
- 呼叫 `ParametricDesignStudy(osl_instance=osl, managed_instances=..., execution_blocks=...)` → `manager.append_design_study(design_study=...)` → `manager.reset()` → `manager.save()` → `design_study.execute()` → `manager.save()` → `manager.dispose()`。

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 呼叫鏈 | Input（主要參數） | Output / 行為 |
| --- | --- | --- |
| `Optislang(...)` | `local_server_id`, `host`, `port`, `executable`, `project_path`, `batch=True`, `service=False`, `communication_channel`, `shutdown_on_finished=True`, `ini_timeout=60`, `loglevel` | 啟動本地或連線遠端 optiSLang Server，回傳 `Optislang` 實例 |
| `Optislang.application` → `Application` | property | 取得控制應用程式與專案的 `Application` 實例 |
| `Application.new()` / `open()` / `save()` / `save_as(project_path)` / `save_copy()` | `project_path` (`Path`/`str`) | 建立、開啟或儲存 `.opf` 專案檔 |
| `Application.project` → `Project` | property | 取得目前作用中的 `Project` 實例 |
| `Project.start(wait_for_started, ...)` / `stop(wait_for_finished)` / `reset(run_async)` | 控制旗標 | 啟動、停止或重置專案執行 |
| `Project.run_python_script(script, args, ...)` / `run_python_file(file_path, args)` | Python 字串或檔案路徑 | 在 optiSLang 內部 Python Context 執行原生 Python API 指令 |
| `Project.root_system` → `RootSystem` | property | 存取根系統（另提供 `parameter_manager`, `response_manager`, `criteria_manager`） |
| `RootSystem.create_node(type_, name, ...)` | `type_` (`node_types.*` 或 `NodeType(id, subtype)`)、`design_flow` | 在系統內建立新節點（Actor） |
| `Node.get_input_slots([name])` / `get_output_slots([name])` | 選填 slot 名稱 | 回傳 Slot 清單，供 `connect_to(...)` 建立連線 |
| `RootSystem.get_reference_design()` | 無 | 取得含預設參數值的 `Design` 實例 |
| `RootSystem.get_missing_parameters_names(design)` / `get_undefined_parameters_names(design)` | `design: Design` | 驗證設計參數完整性 |
| `RootSystem.evaluate_design(design, run_async)` | `design: Design` | 執行單一設計評估並回傳更新結果後的 `Design`（含 `.feasibility`、`.objectives`、`.responses`；可由 `.copy_unevaluated_design()` 衍生下一輪設計） |
| `ansys.optislang.parametric.design_study`：`ParametricDesignStudyManager` | `project_path` | 高階設計研究工作流管理；提供 `create_design_study(template)`、`append_design_study(design_study)`、`reset()`、`save()`、`dispose()`，並以 `.optislang` 存取底層 `Optislang` 實例 |
| `ParametricDesignStudy` / `ExecutableBlock` / `ExecutionOption` | `osl_instance`, `managed_instances`, `execution_blocks`；`ExecutionOption` 位元旗標（`ACTIVE`、`STARTING_POINT`、`END_POINT`） | 包裝既有 `.opf` 節點（`ProxySolverManagedParametricSystem`、`ManagedParametricSystem`、`ManagedInstance`）並呼叫 `.execute()` |
| `ansys.optislang.parametric.design_study_templates`：`GeneralAlgorithmTemplate` / `OptimizationOnMOPTemplate` / `ProxySolverNodeSettings` | `parameters` (`OptimizationParameter`)、`responses` (`Response`)、`criteria` (`ObjectiveCriterion`)、`algorithm_type` (`nt.NLPQLP`/`nt.AMOP`)、`solver_type` (`nt.ProxySolver`)、`solver_settings` (`callback`, `multi_design_launch_num`)、`mop_predecessor` | 範本類別（另含 `GeneralNodeSettings`, `MopSolverNodeSettings`, `PythonSolverNodeSettings`, `GeneralParametricSystemSettings`, `GeneralAlgorithmSettings` 與 `go_to_optislang(project_path, ...)`） |
| `node_types.Sensitivity` | `<NodeType id=Sensitivity, subtype=AddinType.BUILT_IN, osl_class_type=NodeClassType.PARAMETRIC_SYSTEM>` | 建置並回傳 `ParametricSystem` 節點 |
| `TcpOslServer.send_command(...)` + `tcp.server_commands` / `tcp.server_queries` | JSON 指令字串（如 `apply_wizard`, `add_criterion`, `connect_nodes`, `create_node`, `evaluate_design`, `export_designs`, `register_listener`；查詢如 `actor_info`, `actor_properties`, `full_project_tree`, `doe_size`, `get_criteria`） | 底層 optiSLang Server 指令/查詢協定 |
| `ansys.optislang.core.logging.OslLogger([loglevel, log_to_file, ...])` | 基於標準 Python `logging` 模組 | 每個 `Optislang` session 建立獨立 logger（`osl.log`），格式 `LEVEL - MODULE - CLASS - FUNCTION - MESSAGE` |
| `Optislang.shutdown()` / `Optislang.dispose()` | 無 | `shutdown()` 關閉 Server；`dispose()` 僅關閉連線（`shutdown_on_finished=True` 時會一併結束 Server） |

---

## 5. 限制、已知坑點或與 IronPython/ACT 的差異

1. **通訊安全警告**：使用 `CommunicationChannel.TCP` 會採用**無 TLS 加密的 plain TCP/IP**，官方明確警告不建議用於遠端不安全網路；本地執行應優先使用預設的 `CommunicationChannel.LOCAL_DOMAIN`（Named Pipe / Unix Domain Socket）。
2. **`batch` 與 `service` 模式互斥**：`Optislang(..., batch=True, service=True)` 不可併用；`no_run`、`no_save`、`force`、`reset`、`auto_relocate`、`shutdown_on_finished`、`export_project_properties_file`、`export_placeholders_file`、`output_file`、`dump_project_state`、`opx_project_definition_file` 均**僅支援 batch mode**。
3. **`shutdown()` vs `dispose()` 混淆**：當 `shutdown_on_finished=False`（或連線到未帶 `--shutdown-on-finished` 的遠端 Server）時，呼叫 `dispose()` 不會停止 optiSLang 程序，必須先呼叫 `shutdown()` 再呼叫 `dispose()`。
4. **`run_python_script()` 無狀態**：官方文件明確指出，每次呼叫 `Project.run_python_script()` 都會在 optiSLang 內建立**全新的 Python context**，前一次呼叫的變數不會保留。
5. **暫存目錄風險**：以預設參數啟動 `Optislang()` 時，專案位於暫存目錄，必須呼叫 `save_as()` 或 `save_copy()` 才會永久保存。
6. **RootSystem 僅保留最後一次評估結果**：`evaluate_design()` 只在根系統保留最後評估的設計，若需保留歷史結果，必須於外部 Python 端自行保存 `Design` 物件。且 Design evaluation 用例要求工作流必須預先在 root system 註冊參數與回應，並以 Receive/Send designs 連接。
7. **L3 範例實證之命名空間與使用注意事項**：
   - `ParametricDesignStudyManager` 與範本類別位於 `ansys.optislang.parametric.design_study` / `ansys.optislang.parametric.design_study_templates`（非 `ansys.optislang.core.*`）。
   - `ProxySolverNodeSettings(callback=callback, multi_design_launch_num=-1)` 的 `callback(designs: list[Design]) -> list[Design]` 必須在回傳的每個 `Design` 中保留原始 `design_id=design.id`。
   - `OptimizationOnMOPTemplate` 的 `mop_predecessor` 需傳入前一階段 `study.managed_instances[0].instance`（如已執行的 AMOP 系統，且該 AMOP 階段 `criteria=[]`）。
   - 由既有專案組裝 `ExecutableBlock` 時，同一區塊若包含多個節點（例如 `filter` → `validator` → `append` → `postprocessing`），必須以位元旗標明確標記 `ExecutionOption.STARTING_POINT`、`ACTIVE`、`END_POINT`。
   - `03_design_study_from_existing_project.html` 依賴前驅 `rdo_workflow.opf`（未內建產生流程），若路徑不存在會拋出 `FileNotFoundError`。
8. **與本地內嵌 Python API / Server Package / ACT 的差異**（交叉參考 `optiSLang_Customization_API_and_Remote_Control.md`）：
   - **執行環境**：PyOptiSLang 運行於外部 CPython `3.12–3.14`，透過 IPC/TCP 控制 optiSLang 程序；可與其他 PyAnsys 與外部科學套件整合。
   - **內嵌 API（optiSLang Python API Guide）**：直接於 optiSLang 內部載入 `_optiSLang_Actors`、`_optiSLang_Kernel`、`py_os_parameter`、`py_os_design`、`py_os_criterion`、`py_omdb`、`PyNOA`、`PyARSM`、`PyNLPQLP`、`PySimplex`、`PyMemetic`、`reliability` 等模組（亦支援 Python `2.7, 3.5–3.12` 整合節點）。PyOptiSLang 可透過 `run_python_script()` / `run_python_file()` 橋接這批內嵌 API。
   - **舊版 optiSLang as a Server Package**：提供 `simple_server.py`（`OslServer` 類別）與 `registry_query.py` 等 TCP/IP 範本腳本，與現代 `ansys-optislang-core` 的 `Optislang` 類別相比屬較低階範本。
   - **本地文件驗證**：`optiSLang_Whats_New.md` 亦載明 PyOptiSLang 1.0 起已內嵌至 Ansys unified installer，並新增直接存取演算法、定義 parametric 與建立 design studies 的能力；`optiSLang_Users_Guide.md` 記錄了 plain TCP/IP 與 SSL/TLS encrypted TCP/IP 的 remote surveillance/listener 機制。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 尚未深入的子連結（`[待爬]`）
- 無。所有 L0–L3 追蹤連結均已讀取並移至下方狀態表。

### 已追蹤連結狀態表

| URL | 層級 | 狀態 | 備註 |
| --- | --- | --- | --- |
| `https://optislang.docs.pyansys.com/version/stable/` | L0 | `[已讀]` | 專案首頁，確認文件版號 `1.7.0` |
| `https://optislang.docs.pyansys.com/version/stable/getting_started/index.html` | L1 | `[已讀]` | 安裝模式、Python `3.12–3.14`、2023 R1+ |
| `https://optislang.docs.pyansys.com/version/stable/user_guide/index.html` | L1 | `[已讀]` | 使用者指南目錄 |
| `https://optislang.docs.pyansys.com/version/stable/user_guide/launch.html` | L1 | `[已讀]` | 實例管理、LOCAL_DOMAIN/TCP、shutdown vs dispose |
| `https://optislang.docs.pyansys.com/version/stable/user_guide/functions.html` | L1 | `[已讀]` | 基本操作 `application`/`project`/`save_as` |
| `https://optislang.docs.pyansys.com/version/stable/user_guide/run_python.html` | L1 | `[已讀]` | `run_python_script` / `run_python_file` 與無狀態說明 |
| `https://optislang.docs.pyansys.com/version/stable/user_guide/design_evaluation.html` | L1 | `[已讀]` | `RootSystem.evaluate_design` 與 `Design` |
| `https://optislang.docs.pyansys.com/version/stable/user_guide/create_workflow.html` | L1 | `[已讀]` | `create_node`、Slot 連接 |
| `https://optislang.docs.pyansys.com/version/stable/api/index.html` | L1 | `[已讀]` | API 索引 |
| `https://optislang.docs.pyansys.com/version/stable/osl_server_api/index.html` | L1 | `[已讀]` | Server API 索引 |
| `https://optislang.docs.pyansys.com/version/stable/examples/index.html` | L1 | `[已讀]` | Examples 索引 |
| `https://optislang.docs.pyansys.com/version/stable/api/_autosummary/ansys.optislang.core.optislang.Optislang.html` | L2 | `[已讀]` | `Optislang` 完整建構子參數與例外 |
| `https://optislang.docs.pyansys.com/version/stable/api/_autosummary/ansys.optislang.core.application.Application.html` | L2 | `[已讀]` | `Application` 類別（已抓取） |
| `https://optislang.docs.pyansys.com/version/stable/api/_autosummary/ansys.optislang.core.project.Project.html` | L2 | `[已讀]` | `Project` 方法與管理器屬性 |
| `https://optislang.docs.pyansys.com/version/stable/api/_autosummary/ansys.optislang.core.nodes.RootSystem.html` | L2 | `[已讀]` | `RootSystem` 方法清單 |
| `https://optislang.docs.pyansys.com/version/stable/api/_autosummary/ansys.optislang.core.project_parametric.Design.html` | L2 | `[已讀]` | `Design` 類別（已抓取） |
| `https://optislang.docs.pyansys.com/version/stable/api/design_study.html` | L2 | `[已讀]` | `ParametricDesignStudy` 系列類別 |
| `https://optislang.docs.pyansys.com/version/stable/api/design_study_templates.html` | L2 | `[已讀]` | 範本類別與 `go_to_optislang` helper |
| `https://optislang.docs.pyansys.com/version/stable/api/node_types/parametric_systems/_autosummary/ansys.optislang.core.node_types.Sensitivity.html` | L2 | `[已讀]` | `Sensitivity` NodeType 定義 |
| `https://optislang.docs.pyansys.com/version/stable/api/logging.html` | L2 | `[已讀]` | `OslLogger` 與預設格式 |
| `https://optislang.docs.pyansys.com/version/stable/osl_server_api/optislang_server_commands.html` | L2 | `[已讀]` | `tcp.server_commands` JSON 指令清單 |
| `https://optislang.docs.pyansys.com/version/stable/osl_server_api/optislang_server_queries.html` | L2 | `[已讀]` | `tcp.server_queries` JSON 查詢清單 |
| `https://optislang.docs.pyansys.com/version/stable/osl_server_api/_autosummary/ansys.optislang.core.tcp.osl_server.TcpOslServer.html` | L2 | `[已讀]` | `TcpOslServer` 類別方法 |
| `https://optislang.docs.pyansys.com/version/stable/examples/gallery_examples/evaluate_design/index.html` | L2 | `[已讀]` | 取得 `01_ten_bar_truss.html` 子連結 |
| `https://optislang.docs.pyansys.com/version/stable/examples/gallery_examples/parametric_design_study_manager/index.html` | L2 | `[已讀]` | 取得 3 份 design study 範例連結 |
| `https://optislang.docs.pyansys.com/version/stable/examples/gallery_examples/evaluate_design/01_ten_bar_truss.html` | L3 | `[已讀]` | `RootSystem.evaluate_design`、`copy_unevaluated_design`、`feasibility`/目標/回應萃取 |
| `https://optislang.docs.pyansys.com/version/stable/examples/gallery_examples/parametric_design_study_manager/01_general_algorithm.html` | L3 | `[已讀]` | `ParametricDesignStudyManager` + `GeneralAlgorithmTemplate(NLPQLP)` + `ProxySolverNodeSettings` |
| `https://optislang.docs.pyansys.com/version/stable/examples/gallery_examples/parametric_design_study_manager/02_optimization_on_mop.html` | L3 | `[已讀]` | `AMOP` 接 `OptimizationOnMOPTemplate(mop_predecessor=...)` 兩階段流程 |
| `https://optislang.docs.pyansys.com/version/stable/examples/gallery_examples/parametric_design_study_manager/03_design_study_from_existing_project.html` | L3 | `[已讀]` | 既有 `.opf` 包裝為 `ExecutableBlock` / `ExecutionOption` / `ParametricDesignStudy` |
| `https://optislang.docs.pyansys.com/version/stable/api/nodes.html` | L2 | `[已讀]` | 已抓取頁面 |
| `https://optislang.docs.pyansys.com/version/stable/api/_autosummary/ansys.optislang.core.node_types.NodeType.html` | L2 | `[已讀]` | 已抓取頁面 |
| `https://optislang.docs.pyansys.com/version/stable/contributing/index.html` | L1 | `[略過-非核心]` | 貢獻指南 |
| `https://optislang.docs.pyansys.com/version/stable/genindex.html` | L1 | `[略過-非核心]` | Sphinx 索引頁 |
| `https://optislang.docs.pyansys.com/version/stable/_sources/index.rst.txt` | L1 | `[略過-非核心]` | 原始 RST |
