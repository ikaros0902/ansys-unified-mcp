# PyScadeOne (`ansys-scadeone-core`)

> 官方文件：`https://scadeone.docs.pyansys.com/version/stable/`（版本：`0.9`）

---

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PyScadeOne（套件名稱：`ansys-scadeone-core`）
- **定位**：**Ansys Scade One** 模型導向嵌入式軟體開發環境（Swan 語言）的 Python 函式庫，支援讀取/編輯專案與 Swan 模型、執行 Jobs（程式碼生成/模擬/測試/模型檢查）、讀寫模擬資料檔、讀取測試結果與 `cg mapping` 檔，以及將生成之程式碼封裝為 Python proxy。
- **Python 版本需求**：**Python 3.11 – 3.13**（官方測試支援 3.11、3.12、3.13）。
- **主機執行期需求**：
  - **.NET Runtime 8**（底層 Swan 語言剖析器使用隨套件附帶的 `FsYaccFsLex` 與 `FSharp` DLLs）。
  - 執行 Jobs 與 Python Wrapper（需要先執行 Code Generation Job）時，必須在本機安裝 **Scade One** 工具。
- **支援格式版本**（`getting_started/index.html`）：
  - Swan language：`2027.0`
  - Swan Test Harness：`1.1`
  - Scade One project（`.sproj`）：`1.0`
  - Graphical information format：`2.1`
  - Code generation mapping：`1.0`
  - Project jobs：`2.3`
  - Simulation data format：`1.2`
  - Test results format：`1.0`
  - PyScadeOne Wrapper：`1.0`

---

## 2. 核心依賴套件與安裝指令

### 安裝指令（官方 PyPI 或 Scade One 內附 wheel）
```bash
# 預設模式（Direct dependencies：最低需求版本）
pip install ansys-scadeone-core

# 凍結相依模式（Frozen dependencies：與官方驗證完全相同的精確版本，建議於 venv 使用）
pip install "ansys-scadeone-core[frozen-dependencies]"
```

### 安裝目錄指定優先順序（`user_guide/cli.html`）
1. 命令列選項（如 `--install-dir`）
2. 環境變數 `SCADE_ONE_INSTALL_DIR`
3. 套件預設設定檔（`Configuration/modulesLocation.config`）

### 內建 CLI 工具：`pyscadeone`
自動安裝於 Python 的 `Scripts` 目錄，包含 3 個子指令：
- `pyscadeone pycodewrap --install-dir <DIR> -j <JOB> [-o <OUTPUT>] [--target-dir <TARGET_DIR>] <project>`：產生 Python wrapper
- `pyscadeone simdata`：檢視模擬資料檔（搭配 `--show`）
- `pyscadeone job`：列出或執行 Scade One jobs
- 通用選項：`-h/--help`、`--version`、`--formats`、`--log DIR`、`-v/--verbosity`

---

## 3. 最小可行程式碼範例 (MWE)

### MWE 1：載入 Scade One 專案與取得 Swan 模型（`getting_started/index.html`）
```python
from ansys.scadeone.core import ScadeOne

my_project = "some_project.sproj"

with ScadeOne() as app:
    project = app.load_project(my_project)
    swan_model = project.model
    # 導覽與操作 swan_model
```

### MWE 2：載入、修改、儲存並執行 Test Execution Job（`api/svc/jobs.html`）
```python
from ansys.scadeone.core import ScadeOne

app = ScadeOne(install_dir="C:/Scade One")
project = app.load_project("path/to/project.sproj")

jobs = project.load_jobs()
job = project.get_job("TestExecutionJob0")

job.input_paths = ["assets/testEnumsModule.swant"]
job.properties.test_harness = "testEnumsModule::harness_Operator2forEnums"
job.properties.use_cycle_time = True
job.cycle_time = 25  # 可直接設定，不必經過 .properties

job.save()
result = job.run()
if result.code == 0:
    print("Execution successful!")
else:
    print(f"Execution failed. Error: {result.message}")
```

### MWE 3：產生並執行 Python Wrapper Proxy（`api/svc/pywrapper.html`）
```python
from ansys.scadeone.core import ScadeOne
from ansys.scadeone.core.svc.pywrapper import PythonWrapper

# 前置條件：必須先執行過對應的 Code Generation job
app = ScadeOne(install_dir="C:/Scade One")
project = app.load_project("path/to/project.sproj")

wrapper = PythonWrapper(project, job="CodeGenJob0", output="my_proxy", target_dir="out_dir")
wrapper.generate()

# 之後即可在 Python 中直接呼叫生成的 proxy 模組
# import my_proxy
# op = my_proxy.<root_operator_name>()
# op.inputs.<var> = value
# my_proxy.sensors.<sensor> = value
# op.cycle()       # 或 op.cycle(5)
# print(op.outputs.<var>)
# op.reset()
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 呼叫鏈 | 輸入參數 | 回傳 / 效果 |
| :--- | :--- | :--- |
| `ansys.scadeone.core.ScadeOne(install_dir=None)` | Scade One 安裝目錄（可選） | 進入點實例（支援 `with` 與 `.close()`） |
| `app.load_project(storage)` / `app.new_project(path)` | `.sproj` 路徑或 `Project` | 載入或建立 `Project` |
| `app.find_project(path)` / `app.get_tool_path(ScadeOne.Tool.*)` | 路徑 / `Tool` Enum (`JOB_LAUNCHER`, `LIBRARIES`, `MINGW`, `SCADE_ONE_LOCATION`, `SIMULATOR`) | 尋找已載入專案或工具執行檔路徑 |
| `app.subst_in_path(path)` | 含 `$(SCADE_ONE_LIBRARIES_DIR)` 之字串 | 替換路徑變數 |
| `project.model` | 屬性 | 取得 Swan `Model` 物件（共用 `app.parser`） |
| `project.load_jobs()` / `project.get_job(name)` | job 名稱 | 取得 `CodeGenerationJob` / `SimulationJob` / `TestExecutionJob` / `ModelCheckJob` |
| `job.save()` → `job.run()` | 無 | 儲存 `.job` 設定並透過 Job Launcher 執行，回傳 `JobResult(code, message)` |
| `PythonWrapper(project, job, output=None, target_dir=None).generate()` | `Project`、codegen job 名稱、輸出模組名、目標資料夾 | 生成可從 Python 呼叫 `.cycle()` / `.reset()` 的 Proxy 模組 |
| 其他 Services（`api/svc/`） | — | `navigation`、`project_creator`、`assets`、`rules`（核心 4 項見下表） |

### 核心模型與後處理 Services API 摘要
| 模組 | 核心類別 / 方法 | 說明與輸入輸出 |
| :--- | :--- | :--- |
| **`model`** (`ansys.scadeone.core.model.Model`) | `filter_declarations(fn, all=True)`, `find_declaration(fn, all=True)`, `get_declarations(all=True)`, `get_module_body(name)`, `get_module_interface(name)`, `get_module_from_pathid(pathid, module)`, `get_path_in_module(decl, module)`, `load_all_modules(bodies=True, interfaces=True, test_modules=True, dependencies=True)`, `module_exists(m)`, `add_test_module(...)`, `get_test_module(name)` | Swan 原始碼採 lazy loading 並自動走訪 project dependencies（具 cycle protection）；屬性：`all_modules`, `modules`, `constants`, `declarations`, `groups`, `operator_declarations`, `operator_definitions`, `sensors`, `types`, `is_all_modules_loaded` |
| **`simdata`** (`ansys.scadeone.core.svc.simdata`) | 檔案：`open_file(path)` / `create_file(path)` / `edit_file(path)`（支援 `with`）→ `File`（`add_element`, `remove_element`, `get_version`, `close`）<br>型別：`create_array_type`, `create_struct_type`, `create_enum_type`, `create_variant_type`, `create_external_type`（另內建 `Char`, `Bool`, `Int8..64`, `UInt8..64`, `Float32`, `Float64`）<br>元素：`Element`（`add_child_element`, `remove_child_element`, `append_value`, `append_values_sequence(py_values, repeat_factor=1)`, `append_nones_sequence(count)`, `read_values(start=None, n=None)`, `clear_values`） | 讀寫 `.sd` 模擬資料檔；支援 `none` 值、struct / array（支援 `numpy.array` shape 對應）、enum（字串 tag）、variant（`(ctor, val)` tuple）、group（扁平化子元素）與 external（`bytes`） |
| **`test_results`** (`ansys.scadeone.core.svc.test.test_results`) | `TestResultsParser.load(file)` → `TestResults`（`version`, `check_version()`, `test_cases`）→ `TestCase`（`harness`, `status`, `cycles_count`, `start`, `end`, `test_items`）→ `TestItem`（`kind`, `model_path`, `passed_count`, `failures`）→ `Failure`（`cycle`, `actual`, `expected`, `float32/64_atol/rtol`, `parts_error_paths`） | 讀取 `testResults.json`；Enum：`TestStatus`（`Passed=1, Failed=2, Error=3`）、`TestItemKind`（`Assert=1, Oracle=2`） |
| **`cgmapping`** (`ansys.scadeone.core.svc.cgmapping`) | `CGMapping.from_file("cg_map.json")`：`version`, `get_statistics()`, `get_model_by_path/name()`, `get_all_operators/root_operators/constants/sensors/types()`, `get_code_by_name()`, `get_all_code_containers()`；雙向追蹤：`model_elem.get_generated_element()` / `code_elem.get_model_element()` | 探索 Swan 模型與生成 C 程式碼之對應；Operator 專用輔助：`get_cycle/init/reset()`, `get_function_name/header_name()`, `get_context_type/global_context/input_struct_type/obs_struct_type()`, `get_mono_operators()` |

---

## 5. 限制、已知坑點或與 IronPython/ACT/GUI 腳本的差異

1. **必須安裝 .NET Runtime 8**：因 Swan 剖析器依賴 `FsYaccFsLex` / `FSharp` DLLs，缺少 .NET Runtime 8 無法解析模型。
2. **Python Wrapper 已知限制**（`getting_started/index.html`、`api/svc/pywrapper.html`）：
   - 不同 module 中若存在**同名的兩個 sensors**，無法正確生成。
   - sensors 僅支援 **scalar** 型別。
   - inputs / outputs 僅支援 scalar、structure、enum（**不可含 `pragma enum_val`**）與 array；且 array/structure 只能由 scalar 組成。
   - **不支援 `char` 型別與 `external` 型別**。
   - 僅支援預設的「separate inputs and outputs」程式碼生成模式，不支援如 root interface as global variables 等選項。
3. **執行 Job / CodeGen 前提**：純解析模型不一定需要工具路徑，但只要涉及 Code Generation、Simulation 或 `PythonWrapper`，就必須提供 Scade One 安裝目錄（`install_dir`、`SCADE_ONE_INSTALL_DIR` 或 `modulesLocation.config`）。
4. **Frozen dependencies 衝突風險**：`ansys-scadeone-core[frozen-dependencies]` 會鎖定全部間接依賴版本，建議裝在獨立虛擬環境內避免與其他套件衝突。
5. **與 IronPython/ACT 差異**：PyScadeOne 是面向嵌入式安全關鍵軟體開發的 CPython 3.11–3.13 + .NET 8 函式庫，與 ANSYS Mechanical/Workbench ACT（IronPython 2.7）完全無關。
6. **`simdata` 已知限制與踩坑點**：
   - 不支援 partial data：複合型別（struct / array 等）必須給齊所有值。
   - `append_values_sequence()` 不可對 array 或 structure 型別使用 `repeat_factor`；且若該元素已有值，必須改用 `append_value()`。
   - Group 子元素命名必須符合正則 `^\((?:\.(?:\w+|\d+))+\)$`（如 `(.1)`、`(.b.1.x)`），否則拋出 `ScadeOneException`。
   - `.sd` 檔底層採 binary 儲存 + zlib 壓縮 + 64-bit seek（無 4 GB 上限），採按需讀取與增量寫入。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

| 狀態 | 連結 | 說明 |
| :--- | :--- | :--- |
| `[已讀]` | `https://scadeone.docs.pyansys.com/version/stable/index.html` | PyScadeOne 0.9 首頁與能力總覽 |
| `[已讀]` | `https://scadeone.docs.pyansys.com/version/stable/getting_started/index.html` | 安裝、.NET 8 需求、支援格式版本與快速開始 |
| `[已讀]` | `https://scadeone.docs.pyansys.com/version/stable/user_guide/index.html` | User Guide 導覽 |
| `[已讀]` | `https://scadeone.docs.pyansys.com/version/stable/user_guide/cli.html` | `pyscadeone` CLI 與安裝路徑優先順序 |
| `[已讀]` | `https://scadeone.docs.pyansys.com/version/stable/api/index.html` | API reference 總覽 |
| `[已讀]` | `https://scadeone.docs.pyansys.com/version/stable/api/scadeone.html` | `ScadeOne` 類別與 `Tool` Enum |
| `[已讀]` | `https://scadeone.docs.pyansys.com/version/stable/api/svc/jobs.html` | `Job` / `JobProperties` / `JobResult` 完整表格與範例 |
| `[已讀]` | `https://scadeone.docs.pyansys.com/version/stable/api/svc/pywrapper.html` | `PythonWrapper` 類別、CLI 與限制 |
| `[已讀]` | `https://scadeone.docs.pyansys.com/version/stable/api/model.html` | Swan `Model` 操作 API |
| `[已讀]` | `https://scadeone.docs.pyansys.com/version/stable/api/svc/simdata.html` | Simulation data 讀寫 API |
| `[已讀]` | `https://scadeone.docs.pyansys.com/version/stable/api/svc/test_results.html` | Test results 讀取 API |
| `[已讀]` | `https://scadeone.docs.pyansys.com/version/stable/api/svc/cgmapping/index.html` | Code generator mapping API |
| `[略過-非核心]` | `https://scadeone.docs.pyansys.com/version/stable/contrib.html` | 貢獻指南 |
| `[略過-非核心]` | `https://scadeone.docs.pyansys.com/version/stable/examples/index.html` | 範例集 |
