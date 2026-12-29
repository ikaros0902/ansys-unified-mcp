# PyCFX (`ansys-cfx-core`)

> 資料來源：https://cfx.docs.pyansys.com/version/stable/（文件版本 **0.6.0**，抓取方式：`curl.exe -sL`）

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

| 項目 | 官方規格 |
| :--- | :--- |
| **套件名稱** | `ansys-cfx-core`（PyCFX） |
| **文件版本** | `0.6.0` |
| **官方定位** | 無 GUI 的現代化 Python 介面，透過 gRPC 連線本機或遠端 Ansys CFX（涵蓋 CFX-Pre、CFX-Solver、CFD-Post 三段工作流）。 |
| **支援 ANSYS CFX 版本** | **Ansys CFX 2025 R2 Service Pack 3 及更新版本**。 |
| **Python 版本** | Python **3.10 – 3.14** |
| **作業系統** | Windows、Linux |
| **安裝路徑偵測** | 依序檢查 `product_version` 參數 → 最新已支援版本（透過 `AWP_ROOT<ver>` 環境變數，例：`AWP_ROOT252`）。 |

---

## 2. 核心依賴套件與安裝指令

### 使用者安裝
```bash
pip install ansys-cfx-core
```

### 開發者安裝（含 API 自動生成）
```bash
git clone https://github.com/ansys/pycfx
cd pycfx
pip install -e .[doc,tests,style]
python codegen/allapigen.py   # 需本機授權 Ansys CFX 安裝；支援 --verbose
```

建議搭配：`jupyterlab-lsp` + `python-lsp-server`（避免動態 gRPC 補全逾時）。若使用 Ansys 內建 Python（例：`v252\commonfiles\CPython\3_10\winx64\Release\python.exe`），請務必建立虛擬環境隔離套件。

---

## 3. 最小可行程式碼範例 (MWE)

節錄自官方範例 [01-introductory-example-static-mixer.html](https://cfx.docs.pyansys.com/version/stable/examples/01-introductory-example-static-mixer.html)（三段式檔案驅動工作流：PreProcessing → Solver → PostProcessing）：

```python
import os
import ansys.cfx.core as pycfx
from ansys.tools.common.example_download import download_manager

mesh_file_name = download_manager.download_file(
    "StaticMixerMesh.gtm",
    "pycfx/static_mixer",
    destination=os.getcwd(),
)

# 1. CFX-Pre 前處理
pypre = pycfx.PreProcessing.from_install()
pypre.file.new_case()
pypre.file.import_mesh(file_name=mesh_file_name)

default_domain = pypre.setup.flow["Flow Analysis 1"].domain["Default Domain"]
default_domain.fluid_definition["Fluid 1"].material = "Water"
default_domain.domain_models.reference_pressure.reference_pressure = "1 [atm]"
default_domain.fluid_models.heat_transfer_model.option = "Thermal Energy"
default_domain.fluid_models.turbulence_model.option = "k epsilon"

default_domain.boundary.create("in1")
in1 = default_domain.boundary["in1"]
in1.boundary_type = "INLET"
in1.location = "in1"
in1.boundary_conditions.mass_and_momentum.option = "Normal Speed"
in1.boundary_conditions.mass_and_momentum.normal_speed = "2 [m s^-1]"
in1.boundary_conditions.heat_transfer.static_temperature = "315 [K]"

# 複製邊界設定建立第二入口
default_domain.boundary["in2"] = default_domain.boundary["in1"].get_state()
default_domain.boundary["in2"].location = "in2"
default_domain.boundary["in2"].boundary_conditions.heat_transfer.static_temperature = "285 [K]"

# 寫出 .def 並結束前處理
solver_input_file_name = "static_mixer.def"
pypre.file.write_solver_input_file(file_name=solver_input_file_name)
pypre.exit()

# 2. CFX-Solver 求解（僅支援本機）
pysolve = pycfx.Solver.from_install(solver_input_file_name=solver_input_file_name)
pysolve.solution.start_run()
pysolve.solution.wait_for_run()
results_file = pysolve.solution.get_results_file_name()
pysolve.exit()

# 3. CFD-Post 後處理
pypost = pycfx.PostProcessing.from_install(results_file_name=results_file)
case_name = pypost.results.data_reader.case.get_object_names()[0]
pypost.results.plane.create("Plane 1")
plane = pypost.results.plane["Plane 1"]
plane.suspend()
plane.option = "ZX Plane"
plane.plane_type = "Slice"
plane.unsuspend()
pypost.results.contour["Contour 1"] = {
    "colour_variable": "Pressure",
    "location_list": "/PLANE:Plane 1",
}
pypost.file.save_picture(file_name="static_mixer_boundary.png")
pypost.exit()
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 呼叫鏈 | 說明 |
| :--- | :--- |
| `pycfx.PreProcessing.from_install(...)` | 啟動 CFX-Pre session（支援 `file.new_case()`, `file.import_mesh()`, `setup.flow[...].domain[...]`, `setup.get_physics_messages(severity="All")`, `file.write_solver_input_file()`）。 |
| `pycfx.Solver.from_install(solver_input_file_name=...)` | 啟動本機 CFX-Solver session：`solution.start_run()` → `solution.wait_for_run()` → `solution.get_results_file_name()` → `exit()`。 |
| `pycfx.PostProcessing.from_install(results_file_name=...)` | 啟動 CFD-Post session：`results.data_reader.case.get_object_names()`, `results.plane.create()`, `plane.suspend()`/`unsuspend()`, `results.contour[...] = {...}`, `results.hardcopy`, `file.save_picture()`。 |
| `boundary.get_state()` | 擷取物件設定 dict 狀態，可直接指派給其他物件進行複製或一次套用。 |
| `pypre.setup.simulation_control.execution_control.solver_step_control.parallel_environment` | 設定 `start_method`（例：`"Intel MPI Local Parallel"`）與 `maximum_number_of_processes`。 |

---

## 5. 限制、已知坑點或與 IronPython/ACT/GUI 腳本的差異

1. **最低版本要求高**：需 **Ansys CFX 2025 R2 SP3+**，舊版 CFX 無法使用。
2. **無 GUI**：PyCFX 不提供圖形介面，純透過 Python 腳本或互動式環境驅動。
3. **Solver 僅限本機**：官方 Static Mixer 範例明確註記 *"Only local CFX-Solver runs are supported."*。
4. **CFD-Post 重算效能坑點**：平面幾何預設每次修改屬性即重新計算；連續修改多個屬性時務必使用 `plane.suspend()` ... `plane.unsuspend()` 或以字典一次賦值。
5. **JupyterLab 補全逾時**：與 PyFluent 相同，動態補全經 gRPC 查詢較慢，建議安裝 `jupyterlab-lsp` 與 `python-lsp-server`。
6. **CCL 物理量字串格式**：設定值採帶單位字串（如 `"1 [atm]"`, `"2 [m s^-1]"`, `"315 [K]"`），不同於 PyFluent 預設 SI 浮點數。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 已追蹤連結狀態表

| 狀態 | URL | 備註 |
| :---: | :--- | :--- |
| `[已讀]` | `https://cfx.docs.pyansys.com/version/stable/` | 首頁、版本 `0.6.0` 與 CFX 2025 R2 SP3+ 相容性 |
| `[已讀]` | `https://cfx.docs.pyansys.com/version/stable/getting_started/getting_started_contents.html` | Getting started 目錄 |
| `[已讀]` | `https://cfx.docs.pyansys.com/version/stable/getting_started/installation.html` | 安裝指令與 `codegen/allapigen.py` |
| `[已讀]` | `https://cfx.docs.pyansys.com/version/stable/getting_started/faqs.html` | 版本偵測順序、Python 路徑與 JupyterLab LSP |
| `[已讀]` | `https://cfx.docs.pyansys.com/version/stable/user_guide/user_guide_contents.html` | User guide 目錄 |
| `[已讀]` | `https://cfx.docs.pyansys.com/version/stable/user_guide/launching_cfx.html` | 啟動設定（已抓檔） |
| `[已讀]` | `https://cfx.docs.pyansys.com/version/stable/user_guide/session.html` | Session 操作（已抓檔） |
| `[已讀]` | `https://cfx.docs.pyansys.com/version/stable/user_guide/environment_variables.html` | 環境變數（已抓檔） |
| `[已讀]` | `https://cfx.docs.pyansys.com/version/stable/api/api_contents.html` | API 模組總覽 |
| `[已讀]` | `https://cfx.docs.pyansys.com/version/stable/examples/index.html` | Examples 目錄 |
| `[已讀]` | `https://cfx.docs.pyansys.com/version/stable/examples/01-introductory-example-static-mixer.html` | 三段式完整 MWE 範例 |
| `[已讀]` | `https://cfx.docs.pyansys.com/version/stable/changelog.html` | Release notes（已抓檔） |
| `[略過-非核心]` | `https://cfx.docs.pyansys.com/version/stable/contributing/contributing_contents.html` | 貢獻指南 |
| `[略過-非核心]` | `https://cfx.docs.pyansys.com/version/stable/_sources/index.rst.txt` | RST 原始檔 |

### 尚未深入的子連結清單（`[待爬]`）
- `[待爬]` `https://cfx.docs.pyansys.com/version/stable/examples/02-fourier-transformation-blade-flutter.html`（直接跨元件互動範例）
- `[待爬]` `https://cfx.docs.pyansys.com/version/stable/api/pre_processing/_autosummary/settings/root.html`（CFX-Pre Settings API 完整樹）
- `[待爬]` `https://cfx.docs.pyansys.com/version/stable/api/post_processing/_autosummary/settings/root.html`（CFD-Post Settings API 完整樹）
