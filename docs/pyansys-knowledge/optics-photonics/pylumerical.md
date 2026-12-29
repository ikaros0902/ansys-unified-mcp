# PyLumerical (`ansys-lumerical-core`)

> 官方文件：`https://lumerical.docs.pyansys.com/version/stable/`（最新 release：`v0.5.0`，2026-12-15）  
> 官方生態標籤：`✨ MCP`

---

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PyLumerical（套件名稱：`ansys-lumerical-core`）
- **定位**：Ansys Lumerical 光子學模擬軟體的 Python 自動化函式庫，透過 Python 直接驅動 **Ansys Lumerical FDTD™**、**MODE™**、**Multiphysics™ (`DEVICE`)** 與 **INTERCONNECT™**，並整合光子逆向設計模組 `lumopt2`。
- **ANSYS / Lumerical 版本需求**：
  - 核心自動化（`lumapi`）：需安裝 **Lumerical 2022 R1 或更新版本**，並具備有效的 **Ansys Lumerical GUI license**。
  - 光子逆向設計模組（`lumopt2`）：需安裝 **Ansys Lumerical FDTD™ 2026 R1.2 或更新版本**。
- **Python 版本需求**：
  - 依 `v0.3.0`（2026-06-11）Changelog 記載已支援至 **Python 3.14**（官方首頁提示於虛擬環境使用支援之 Python 版本；未在首頁明列下限，建議對齊 Lumerical 對應版本與 pip wheel）。
- **近期關鍵演進**（`changelog.html`）：
  - `v0.5.0`（2026-12-15）：新增從安裝目錄載入 `lumapi`（PR #202）；新增 `diffraction grating rcwa`、`lumopt2 Color Router lens`、`grating coupler` 範例；完成 **2027 R1** 文件更新與 `2026 R1.4` 對應更新。
  - `v0.4.0`（2026-08-28）：新增 `lumopt2 Y branch`、`lumopt2 parameter tracking` 與 HEAT thermal waveguide tuner 範例。
  - `v0.3.0`（2026-06-11）：強化 autodiscovery 以檢查 `LUMERICAL_HOME` 環境變數；支援匯入 `lumopt`；更新支援 Python 3.14。

---

## 2. 核心依賴套件與安裝指令

### 安裝指令（官方 PyPI）
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -U pip
python -m pip install ansys-lumerical-core

# 更新 Lumerical 產品後同步更新 PyLumerical
python -m pip install -U ansys-lumerical-core
```

### 授權與模組分發說明
- **必須先在本機安裝 Ansys Lumerical**（含 GUI license）；`ansys-lumerical-core` wheel **不包含** `lumopt`、`lumopt2` 與 HPC 排程自動化函式庫 `lumslurm`（這些隨 Lumerical 產品本體安裝）。
- **匯入方式**：
  - 一般模擬自動化：`import ansys.lumerical.core as lumapi`（相容既有 `lumapi` 腳本）。
  - 光子逆向設計：`import ansys.lumerical.core.lumopt2 as lmpt`。
- **Lumerical 安裝路徑自動偵測（Autodiscovery）優先順序**（`api/autodiscovery.html`）：
  1. **直接指定**：`lumapi.set_lumerical_install(r"C:\Program Files\Lumerical\v261")`
  2. **環境變數**：`LUMERICAL_HOME`（例如 `C:\Program Files\Lumerical\v271`）— **注意：若設定錯誤，PyLumerical 不會 fallback 回下列方法**。
  3. **Windows Registry / 預設安裝路徑**：
     - Windows：`C:\Program Files\Lumerical\`、`C:\Program Files\Ansys Inc\`
     - Linux：`/opt/lumerical/`、`~/Ansys/ansys_inc/`、`/usr/ansys_inc/`、`/ansys_inc/`

---

## 3. 最小可行程式碼範例 (MWE)

### 建立並執行 FDTD 模擬、讀取穿透/反射光譜（`getting_started/index.html`）
```python
from collections import OrderedDict
import matplotlib.pyplot as plt
import ansys.lumerical.core as lumapi

filename = "Nanohole_array.fsp"
periodicity = 400e-9
film_thickness = 100e-9
hole_radius = 100e-9
substrate_thickness = 1e-6
substrate_span = 1.2e-6

# 1. 建立模擬與幾何（hide=False 顯示 GUI；hide=True 隱藏）
with lumapi.FDTD(hide=False) as fdtd:
    fdtd.addrect(
        name="substrate",
        x_span=substrate_span, y_span=substrate_span,
        z_max=0, z_min=substrate_thickness,
        material="SiO2 (Glass) - Palik",
    )
    fdtd.addrect(
        name="film",
        x_span=substrate_span, y_span=substrate_span,
        z_max=film_thickness, z_min=0,
        material="Au (Gold) - CRC",
    )
    fdtd.addobject("rect_pc")
    fdtd.set({
        "name": "nanoholes", "material": "etch", "radius": hole_radius,
        "z": film_thickness / 2, "z span": film_thickness,
        "nx": 3, "ny": 3, "ax": periodicity, "ay": periodicity,
    })

    fdtd_props = OrderedDict({
        "x": 0, "x span": periodicity, "y": 0, "y span": periodicity,
        "z": 0, "z span": 1e-6,
        "allow symmetry on all boundaries": 1,
        "x min bc": "anti-symmetric", "x max bc": "anti-symmetric",
        "y min bc": "symmetric", "y max bc": "symmetric",
        "z min bc": "PML", "z max bc": "PML", "pml profile": 3,
    })
    fdtd.addfdtd(properties=fdtd_props)
    fdtd.addplane(injection_axis="z-axis", direction="backward", x_span=substrate_span, y_span=substrate_span, z=0.3e-6)
    fdtd.setglobalsource("wavelength start", 0.4e-6)
    fdtd.setglobalsource("wavelength stop", 0.7e-6)
    fdtd.setglobalmonitor("frequency points", 50)
    fdtd.adddftmonitor(name="T_monitor", monitor_type="2D Z-normal", x_span=substrate_span, y_span=substrate_span, z=0.4e-6)
    fdtd.adddftmonitor(name="R_monitor", monitor_type="2D Z-normal", x_span=substrate_span, y_span=substrate_span, z=-0.2e-6)
    fdtd.save(filename)

# 2. 開啟並背景求解、擷取結果
with lumapi.FDTD(filename, hide=True) as fdtd:
    fdtd.run()
    T = fdtd.getresult("T_monitor", "T")
    R = fdtd.getresult("R_monitor", "T")

    fig, ax = plt.subplots()
    ax.plot(T["lambda"] * 1e9, T["T"], label="Transmission")
    ax.plot(R["lambda"] * 1e9, -1 * R["T"], label="Reflection")
    ax.set_xlabel("Wavelength [nm]")
    ax.set_ylabel("T/R")
    ax.legend()
    plt.show()
```

### 傳遞命令列參數與顯式 `eval` 批次執行（`session_management.html`、`passing_data.html`）
```python
import ansys.lumerical.core as lumapi

# 等價於 fdtd-solutions -threads 2 -platform offscreen -use-solve
with lumapi.FDTD(serverArgs={"use-solve": True, "platform": "offscreen", "threads": "2"}) as fdtd:
    fdtd.eval('function return_complex(){return 1+1i;}')
    c = fdtd.return_complex()  # 回傳 1x1 numpy.ndarray ([1.+1.j])
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 呼叫鏈 | 輸入參數 | 回傳 / 效果 |
| :--- | :--- | :--- |
| `lumapi.FDTD(filename=..., hide=..., serverArgs=...)` | `.fsp`/`.lsf` 路徑、`hide`、CLI 參數 dict | 啟動互動式 **FDTD** session（支援 `with` 自動關閉） |
| `lumapi.MODE(...)` / `lumapi.DEVICE(...)` / `lumapi.INTERCONNECT(...)` | 同上 | 分別啟動 **MODE**、**Multiphysics**、**INTERCONNECT** session |
| `lumapi.set_lumerical_install(path)` | 安裝目錄字串 | 顯式指定載入 `lumapi` 的 Lumerical 安裝路徑 |
| `ansys.lumerical.core.autodiscovery.locate_lumerical_install()` | 無 | 偵測並回傳 Lumerical 安裝目錄 |
| `ansys.lumerical.core.autodiscovery.get_lumerical_api_python_path(...)` | 安裝路徑等 | 取得 `api/python` 目錄 |
| `session.addrect(...)` / `.addobject(name)` / `.set(props_dict)` / `.addfdtd(properties=...)` | 名稱、幾何、邊界 dict | 在 Lumerical 建模與設定求解區域 |
| `session.addplane(...)` / `.adddftmonitor(...)` / `.setglobalsource(...)` / `.setglobalmonitor(...)` | 光源/監測器屬性 | 配置波源與頻域監測器 |
| `session.save(filename)` → `.run()` → `.getresult(monitor, data)` | 檔名、監測器名稱、資料名 | 儲存 `.fsp`、求解、回傳 Dataset（Python `dict`，含 `Lumerical_dataset` metadata key） |
| `session.getdata(monitor, attr)` | 監測器名稱、屬性名 | 直接取回原始矩陣資料（`numpy.ndarray`） |
| `lumapi.FDTD(script=["MyFuncs.lsf", ...])` | `.lsf` 檔案清單 | 啟動 session 時自動匯入自訂 LSF 函式並同步為 Python 方法 |
| `help(session.addfdtd)` | 方法物件 | 檢視本機 Lumerical script 指令 docstring |
| `SimObject` / `SimObjectResults` / `SimObjectId` | 不可直接實例化 | 物件樹節點、結果容器、弱參考 ID（由介面方法回傳） |
| `session.eval(lsf_code)` | Lumerical Script Language 字串 | 在 Lumerical 工作區單次執行腳本，減少跨行程來回成本 |
| `session.getv(name)` / `session.putv(name, value)` | 變數名、Python 值 | 顯式在 Python 與 Lumerical 工作區間搬運變數 |
| `session.close()` | 無 | 手動關閉 session（使用 `with` 或變數離開作用域亦會自動關閉） |

### `lumopt2` 光子逆向設計核心 API 分類（Lumerical FDTD 2026 R1.2+）
| 分類 | 核心類別 / 函式 |
| :--- | :--- |
| **Optimization project** | `Optimization`, `OptimizationResult`, `Project`, `ProjectConfig`, `FdtdSession`, `SimulationStatus`, `SimulationError` |
| **Results & FoM** | `PortResults`, `FieldResults`, `FarfieldResults`, `FarfieldFom`；函式：`Fom`, `PNorm`, `BoundedMatch` |
| **Parametrization** | `Parametrization`, `ClosedCurve`, `ClosedCurveLinearSegment`, `ClosedCurveCubicSegment`, `LayoutShape`, `Polygon`, `CombinedParametrization`, `Segment`, `EqualSplit`, `Parametrize`, `ParamVertex`, `Box` |
| **Optimizers** | `ScipyOptimizer`（封裝 L-BFGS-B 等）, `GradientAscentOptimizer`, `ParameterScaler`；函式：`validate_bounds`, `extract_fom`, `extract_fom_and_gradient`, `finite_difference_gradient`, `validate_gradient`, `fd_sweep_perturbation`, `visualize_d_eps` |
| **Resources** | `LocalRunner`, `SlurmRunner`, `Job`, `SlurmConfig`；函式：`run_on_burst` |
| **Visualization** | `BaseCallback`, `CallbackList`, `FileLogger`, `GraphicalVisualizer`, `Panel`, `PanelState`, `FomPanel`, `GeometryPanel`, `GradientNormPanel`, `MonitorPanel`, `ConstraintViolationPanel`, `ManufacturingMetricsPanel`, `ShapeGradientPanel`, `ManufacturingMetricsLogger`, `ConstraintLogger`；函式：`plot_shape_gradient` |
| **Constraints** | `BaseConstraint`, `MinAreaConstraint`, `MinAngleConstraint`, `MinDistanceConstraint`, `MinEdgeLengthConstraint` |
| **Simplified setup** | `Transmission`, `DesignRules`；函式：`optimize_shape`（單一 GDS mask 最佳化與驗證匯出） |
| **Other** | `Profiler`, `DetailedLogging`；函式：`setup_default_logging` |

> 子模組結構：`lumopt2.core`、`lumopt2.fom`、`lumopt2.parametrization`、`lumopt2.constraints`、`lumopt2.gradient`、`lumopt2.shape_optimization`、`lumopt2.optimizer`、`lumopt2.utils`。

### Dataset 型別與 `numpy.ndarray` 維度規則（`accessing_simulation_results.html`）
| Dataset 型別 | Scalar Attribute 維度 | Vector Attribute 維度 | Tensor Attribute 維度 |
| :--- | :--- | :--- | :--- |
| **Matrix Dataset** | `[N_p1, N_p2, ..., N_pn]` | `[N_p1, ..., N_pn, 3]` | — |
| **Rectilinear Dataset** | `[N_x, N_y, N_z, N_p1, ..., N_pn]` | `[N_x, N_y, N_z, N_p1, ..., N_pn, 3]` | `[N_x, N_y, N_z, N_p1, ..., N_pn, 9]` |
| **Unstructured Dataset** | `[N_N, N_p1, ..., N_pn, 1]` | `[N_N, N_p1, ..., N_pn, 3]` | `[N_N, N_p1, ..., N_pn, 9]`（另含 `connectivity`） |

---

## 5. 限制、已知坑點或與 IronPython/ACT/GUI 腳本的差異

1. **禁止手動修改 `sys.path` 載入 `lumopt2`**：官方明確警告僅能透過 `import ansys.lumerical.core.lumopt2 as lmpt` 匯入；手動覆寫 `sys.path` 不受支援，且隨產品附帶的 `lumopt2` 會靜默優先覆蓋。
2. **In-product Script Editor 與 PyLumerical 匯入語法不同**：在 Lumerical 內建 Script Editor（自帶 bundled Python）中須用 `import lumopt2 as lmpt`，而在外部 CPython/PyLumerical 中須用 `import ansys.lumerical.core.lumopt2 as lmpt`。
3. **錯誤的 `LUMERICAL_HOME` 不會自動 fallback**：一旦設定了 `LUMERICAL_HOME`，若路徑無效，PyLumerical 不會退回查 Registry 或預設安裝路徑。
4. **Python 與 Lumerical 不共用記憶體空間（資料型別轉換陷阱）**：
   - Lumerical **沒有整數型別**：任何 Python `int` 傳入後都會轉為 `float`，取回也是 `float`。
   - **複數（Complex）**：Python 用 `j`、Lumerical 用 `i`；傳入 Lumerical 時**必須包成單元素 `numpy.ndarray`**，從 Lumerical 取回複數則為 `1×1 numpy.ndarray`。
   - `dict`（Struct）轉移時不保留 key 順序；`list` 轉為 cell array；`numpy.ndarray` 轉為 matrix。
   - 頻繁在迴圈中呼叫跨行程 API 傳輸大量資料會變慢，官方建議改用 `session.eval()` 在 Lumerical script 環境中批次完成。
5. **需要 GUI License 與本機產品安裝**：不同於無本機求解器的雲端 SDK（如 PySimAI），PyLumerical 直接驅動本機 Lumerical GUI/solver 可執行檔（與 ACT/IronPython 2.7 無關，為標準外部 CPython）。
6. **`lumopt` / `lumopt2` / `lumslurm` 不在 PyPI wheel 內**：升級 Lumerical 版本時必須同步 `pip install -U ansys-lumerical-core`。
7. **非建構子 script 指令與自訂 `.lsf` 函式不支援 keyword arguments**：例如 `fdtd.set(property="x span", value=1e-6)` 會報錯，必須改用 positional arguments `fdtd.set("x span", 1e-6)`；只有 `add*` 類建構子支援 keyword arguments（屬性名空白改底線，如 `x_span=1e-6`），且若屬性具相依順序（例如 `override global monitor settings` 須先於 `frequency points`），必須使用 `OrderedDict`。
8. **保留關鍵字與 LSF 運算子未重載**：如光速 `c` 不可直接存取；算術/邏輯運算子與 `?` 顯示運算子皆未重載，須改用 Python 原生語法或 `session.eval()`。
9. **Dataset dict roundtrip 與 singleton 維度**：`getresult()` 回傳的 `dict` 內含特殊 metadata key `Lumerical_dataset`；缺少該 key 的 dict 傳回 Lumerical 只會被轉為一般 struct。移除 2D/1D dataset 的 singleton 維度可使用 `numpy.squeeze()`（對應 LSF 的 `pinch`）。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

| 狀態 | 連結 | 說明 |
| :--- | :--- | :--- |
| `[已讀]` | `https://lumerical.docs.pyansys.com/version/stable/index.html` | 首頁、產品定位、v0.5.0 |
| `[已讀]` | `https://lumerical.docs.pyansys.com/version/stable/getting_started/index.html` | 安裝、版本需求、完整 FDTD MWE |
| `[已讀]` | `https://lumerical.docs.pyansys.com/version/stable/user_guide/index.html` | User Guide 導覽與 `lumopt2` 入口 |
| `[已讀]` | `https://lumerical.docs.pyansys.com/version/stable/user_guide/session_management.html` | Session 管理、`with`、`serverArgs` |
| `[已讀]` | `https://lumerical.docs.pyansys.com/version/stable/user_guide/passing_data.html` | 型別轉換、`getv`/`putv`、`eval` 最佳實務 |
| `[已讀]` | `https://lumerical.docs.pyansys.com/version/stable/user_guide/photonic_inverse_design_with_lumopt2.html` | `lumopt2` 安裝、匯入差異與工作流 |
| `[已讀]` | `https://lumerical.docs.pyansys.com/version/stable/api/index.html` | API reference 總覽 |
| `[已讀]` | `https://lumerical.docs.pyansys.com/version/stable/api/interface_class.html` | `FDTD` / `MODE` / `DEVICE` / `INTERCONNECT` |
| `[已讀]` | `https://lumerical.docs.pyansys.com/version/stable/api/autodiscovery.html` | Autodiscovery 順序與函式 |
| `[已讀]` | `https://lumerical.docs.pyansys.com/version/stable/changelog.html` | Release notes (v0.3.0–v0.5.0) |
| `[已讀]` | `https://lumerical.docs.pyansys.com/version/stable/api/simobject_class.html` | Auxiliary / SimulationObject 類別細節 |
| `[已讀]` | `https://lumerical.docs.pyansys.com/version/stable/api/lumopt2/index.html` | `lumopt2` 完整 API 參考 |
| `[已讀]` | `https://lumerical.docs.pyansys.com/version/stable/user_guide/script_commands_as_methods.html` | LSF 指令映射為 Python 方法細節 |
| `[已讀]` | `https://lumerical.docs.pyansys.com/version/stable/user_guide/accessing_simulation_results.html` | Dataset 存取與處理細節 |
| `[略過-非核心]` | `https://lumerical.docs.pyansys.com/version/stable/contributing.html` | 貢獻指南 |
| `[略過-非核心]` | `https://lumerical.docs.pyansys.com/version/stable/_static/pylumerical_cheat_sheet.pdf` | PDF 速查表 |
