# PyMAPDL Reader (`ansys-mapdl-reader`)

> 來源：`https://reader.docs.pyansys.com/version/stable/`

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PyMAPDL Reader — Legacy Binary and Archive File Reader（套件名稱 `ansys-mapdl-reader`，模組路徑 `ansys.mapdl.reader`）
- **定位**：直接讀取 MAPDL 產生的二進位與 ASCII 檔案（透過內建 C library 直接解析），無需啟動 MAPDL server 即可擷取結果、矩陣與網格資料。授權為 MIT license。
- **重要官方棄用提醒**：官方明確標註此模組為 **Legacy**，未來可能變更或棄用（deprecated），建議新專案改用 **DPF-Core** 與 **DPF-Post**。
- **支援檔案格式**：
  - `*.rst`：結構分析結果檔
  - `*.rth`：熱傳分析結果檔
  - `*.rfl` / `*.rmg`：流體/磁場等結果檔（`user_guide/loading_results.html` 明載）
  - `*.emat`：單元矩陣資料檔
  - `*.full`：完整剛性-質量矩陣檔
  - `*.cdb` / `*.dat`：MAPDL ASCII block archive 與 Workbench input 檔
- **適用 ANSYS 版本**：支援 **ANSYS v14.5+** 產生的二進位檔。
- **Python 版本相容性**：64-bit Windows、macOS、Linux，Python `3.10` 至 `3.14`。

## 2. 核心依賴套件與安裝指令

- **安裝指令**：
  ```bash
  pip install ansys-mapdl-reader
  ```
- **常見搭配套件（依官方範例明載）**：
  - `numpy`
  - `scipy`（稀疏矩陣 `scipy.sparse`、`linalg.eigsh`；若未安裝或設 `as_sparse=False` 則回傳 dense NumPy array）
  - `pyvista`（3D 視覺化與模態動畫）

## 3. 最小可行程式碼範例 (MWE)

### 讀取 `.rst` 結果檔

```python
from ansys.mapdl import reader as pymapdl_reader

result = pymapdl_reader.read_binary("rotor.rst")

# 查看基本資訊與時間/頻率值
print(result)
print(result.time_values)

# 讀取第 0 個 result set 的節點位移與主應力
nnum_d, disp = result.nodal_displacement(0)
nnum_s, stress = result.principal_nodal_stress(0)

# 讀取單元應力
estress, elem, enode = result.element_stress(0)

# 繪製節點位移
result.plot_nodal_displacement(0)
```

### 讀取 `.full` 剛性與質量矩陣

```python
import numpy as np
from scipy import sparse
from scipy.sparse import linalg
from ansys.mapdl import reader as pymapdl_reader
from ansys.mapdl.reader import examples

full = pymapdl_reader.read_binary(examples.fullfile)
dof_ref, k, m = full.load_km(sort=True)

# ANSYS FULL 檔只儲存上三角矩陣，需自行補齊對稱下三角
k += sparse.triu(k, 1).T
m += sparse.triu(m, 1).T
```

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 入口 / 類別 | 關鍵屬性 / 方法 | 輸入 / 輸出 |
| :--- | :--- | :--- |
| `pymapdl_reader.read_binary(filename)` | 自動偵測檔頭回傳對應物件 | `.rst`/`.rth` → `Result`；`.full` → `FullFile`；`.emat` → `EmatFile` |
| `Result` | `time_values`、`geometry.nnum`、`geometry.enum`、`mesh` | 回傳時間/頻率陣列、節點/元素編號與 `ansys.mapdl.reader.mesh.Mesh` 物件 |
| `Result` | `nodal_displacement(rnum)`、`principal_nodal_stress(rnum)` | 回傳 `(nnum, values)` NumPy 陣列 |
| `Result` | `element_stress(rnum)` | 回傳 `(estress, elem, enode)` |
| `Result` | `plot_nodal_displacement(rnum)` | 以 PyVista 繪製位移場 |
| `Archive(filename)` | `parse_vtk()`、`ekey`、`elem` | 讀取/解析 `.cdb`/`.dat` 並轉為 VTK unstructured grid |
| `FullFile(filename)` | `load_km(as_sparse=True, sort=False)` | 回傳 `(dof_ref, k, m)`；`k`、`m` 預設為 SciPy CSC 稀疏矩陣（上三角） |
| `FullFile` | `const`、`dof_ref`、`k`、`m`、`load_vector`、`neqn`、`filename`、`pathlib_filename` | 存取受約束自由度、排序後矩陣、負載向量與方程式總數 |
| `EmatFile(filename)` | `read_element(index, stress=True, mass=True, damping=True, stress_stiff=True, applied_force=True, newton_raphson=True, imaginary_load=True)`、`global_applied_force()`、`read_element_matrix_header(f_index)`、`read_header()`；屬性：`eeqv`、`neqv`、`enum`、`nnum`、`n_dof`、`n_elements`、`n_nodes`、`element_matrices_index_table` | 讀取 `.emat` 單元矩陣（回傳 `(dof_idx, element_data)`）與全節點外力向量 `(n_nodes, n_dof)` |
| `CyclicResult(filename, read_mesh=True)` | `full_rotor`、`harmonic_indices`、`mode_table`、`harmonic_index_to_cumulative(hindex, mode)`、`nodal_displacement(rnum, phase=0, full_rotor=False, as_complex=False)`、`nodal_elastic_strain(...)`、`nodal_plastic_strain(...)`、`animate_nodal_displacement(...)` | 循環對稱模態結果展開至完整轉子與相位旋轉動畫 |
| `quality(grid)` | `ansys.mapdl.reader.cell_quality.quality(grid)` | 計算 `pyvista.UnstructuredGrid` / `StructuredGrid` 之 minimum scaled Jacobian（`-1` 至 `1`，負值表示無效 cell） |

### 官方範例高價值 API 用法摘錄（8 個範例實測）

- **`mesh` vs `grid` 與缺值繪圖**（`custom_visualization.html`）：`result.mesh` 為 MAPDL FEM 表現（`ANSYS Mesh`），`result.grid` 為 `pyvista.UnstructuredGrid`；缺值節點（如 midside nodes）可設為 `np.nan` 後直接 `grid.plot(scalars=scalars)`。
- **圓柱座標節點應力**（`load_corner_result.html`）：`rst.cylindrical_nodal_stress(0)`（等價於 MAPDL `RSYS, 1`）回傳 `(nnum, stress)`，shape `(N, 6)` 欄位順序為 **`R, THETA, Z, RTHETA, THETAZ, RZ`**；繪圖用 `rst.plot_cylindrical_nodal_stress(0, "R" \| "THETA")`。
- **模態元件與動畫**（`load_shaft_result.html`）：`shaft.element_components.keys()` 查元件；`shaft.plot_nodal_solution(rnum, element_components=[...], show_displacement=True, displacement_factor=..., overlay_wireframe=True, cpos=cpos)`；`shaft.animate_nodal_solution(5, ..., movie_filename="demo.gif", n_frames=30)` 輸出 GIF。
- **熱應變與殼單元**（`load_thermal_result.html`、`pontoon.html`）：`vm33.nodal_thermal_strain(0)` / `plot_nodal_thermal_strain(10, "X", n_colors=10, interpolate_before_map=True, lighting=False)`；`pontoon.available_results` 列出 `EMS/ENF/ENS/ENG/EEL/ETH/EUL/EPT/NSL/RF`。
- **循環對稱結果**（`academic_sector_nd.html`、`academic_sector_stress_strain.html`、`sector_model.html`）：
  - 索引可傳 0-based cumulative int 或 1-based Fortran tuple `(load_step, sub_step)`；扇區旋轉依右手定則（XY 平面逆時針）。
  - `rotor.plot_sectors(cpos="xy", scalar_bar_args={"title": "Sector"})`；`rotor.nodal_elastic_strain(3, full_rotor=True)`；`plot_nodal_stress` 支援 `['Y', 'Z', 'XY', 'YZ', 'XZ']`、`plot_principal_nodal_stress` 支援 `['S1', 'S2', 'S3', 'SINT', 'SEQV']`。
  - 離線自動截圖可傳 `screenshot='file.png', off_screen=True`。

## 5. 限制、已知坑點或與 IronPython/ACT 的差異

- **官方標示 Legacy / Deprecated 風險**：相較於現代 gRPC 架構的 DPF-Core / DPF-Post，`ansys-mapdl-reader` 未來可能停止維護或變更。
- **`.full` 矩陣只含上三角**：呼叫 `full.load_km()` 取得 `k`、`m` 後，若要給 SciPy 或完整線性代數使用，必須執行 `k += sparse.triu(k, 1).T` 補齊對稱矩陣。
- **受約束自由度已移除**：`FullFile.load_km()` 回傳的 `k`、`m` 已移除 constrained DOF，若需將模態振型對應回完整網格節點，需透過 `full.const` 與 `full.dof_ref` 處理。
- **`.emat` 索引與矩陣儲存細節**：`read_element(index)` 的 `index` 為**檔案儲存順序索引**而非實際元素編號（須查 `eeqv` 對應表）；對稱矩陣僅存下三角（長度 `nmrow*(nmrow+1)/2`），`nmrow < 0` 代表下三角格式。DOF 索引 `1–6` 為 `UX..ROTZ`、`7–12` 為 `AX..VZ`、`16–26` 為 `WARP/CONC/HDSP/PRES/TEMP/VOLT/MAG/ENKE/ENDS/EMF/CURR`。
- **循環對稱 `.rst` 記錄差異**：ANSYS `v15.0` 至 `v18.2` 之間停止將重複扇區寫入 `.rst`，改以正負 `harmonic_indices`（如 `1, -1`）成對記錄模態。
- **循環對稱結果與 MAPDL PowerGraphics 差異**（`academic_sector_stress_strain.html`）：MAPDL 預設 `\EDGE,,,45` 會停用超過 45° 特徵邊的應力平均，而 `pymapdl-reader` **一律進行平均**，因此兩者提取值可能不一致；另外較新 PyVista 版本會對 `extract_surface()` 與 `.copy(False)` 發出 `PyVistaFutureWarning` / `PyVistaDeprecationWarning`。
- **免 License / 免 Server 優勢**：直接讀取本機二進位檔，無需啟動 MAPDL server 或消耗 solver license。
- **與 IronPython/ACT 的差異**：內含編譯後的 C extension（僅支援 64-bit CPython `3.10–3.14`），無法在 Mechanical IronPython 2.7 / ACT 內部執行；適合外部 Python 後處理或輕量級 CI 驗證工具。

## 6. 尚未深入的子連結清單（`[待爬]`）與已追蹤連結狀態表

### 已追蹤連結狀態表

| URL | 標籤 | 狀態 |
| :--- | :--- | :--- |
| `https://reader.docs.pyansys.com/version/stable/` | Home (PyMAPDL Reader) | `[已讀]` |
| `https://reader.docs.pyansys.com/version/stable/getting_started.html` | Getting started | `[已讀]` |
| `https://reader.docs.pyansys.com/version/stable/user_guide/index.html` | User Guide | `[已讀]` |
| `https://reader.docs.pyansys.com/version/stable/user_guide/loading_results.html` | Reading MAPDL Result Files（前 160 行） | `[已讀]` |
| `https://reader.docs.pyansys.com/version/stable/user_guide/archive.html` | Reading and Writing Mapdl Archive Files | `[已讀]`（已下載，未全文展開） |
| `https://reader.docs.pyansys.com/version/stable/user_guide/loading_km.html` | Working with a MAPDL Full File (full) | `[已讀]` |
| `https://reader.docs.pyansys.com/version/stable/api/index.html` | API Reference | `[已讀]` |
| `https://reader.docs.pyansys.com/version/stable/api/rst.html` | Result Class | `[已讀]`（已下載，未全文展開） |
| `https://reader.docs.pyansys.com/version/stable/api/archive.html` | Archive Class and Functions | `[已讀]`（已下載，未全文展開） |
| `https://reader.docs.pyansys.com/version/stable/api/full.html` | Full File Class | `[已讀]` |
| `https://reader.docs.pyansys.com/version/stable/examples/index.html` | Examples | `[已讀]` |
| `https://reader.docs.pyansys.com/version/stable/user_guide/loading_emat.html` | Working with `.emat` | `[已讀]` |
| `https://reader.docs.pyansys.com/version/stable/user_guide/quality.html` | Compute Cell Quality | `[已讀]` |
| `https://reader.docs.pyansys.com/version/stable/api/cyclic_result.html` | API: Cyclic Result Class（前 160 行） | `[已讀]` |
| `https://reader.docs.pyansys.com/version/stable/api/emat.html` | API: Element Matrix Class | `[已讀]` |
| `https://reader.docs.pyansys.com/version/stable/api/mesh_quality.html` | API: Compute Cell Quality | `[已讀]` |
| `https://reader.docs.pyansys.com/version/stable/examples/00-read_binary/custom_visualization.html` | Example: Custom Scalar Visualization | `[已讀]` |
| `https://reader.docs.pyansys.com/version/stable/examples/00-read_binary/load_corner_result.html` | Example: Cylindrical Nodal Stress | `[已讀]` |
| `https://reader.docs.pyansys.com/version/stable/examples/00-read_binary/load_shaft_result.html` | Example: Shaft Modal Analysis | `[已讀]` |
| `https://reader.docs.pyansys.com/version/stable/examples/00-read_binary/load_thermal_result.html` | Example: Thermal Analysis | `[已讀]` |
| `https://reader.docs.pyansys.com/version/stable/examples/00-read_binary/pontoon.html` | Example: Shell Static Analysis | `[已讀]` |
| `https://reader.docs.pyansys.com/version/stable/examples/01-cyclic_results/academic_sector_nd.html` | Example: Understanding Nodal Diameters | `[已讀]` |
| `https://reader.docs.pyansys.com/version/stable/examples/01-cyclic_results/academic_sector_stress_strain.html` | Example: Stress and Strain from Cyclic Modal Analysis | `[已讀]` |
| `https://reader.docs.pyansys.com/version/stable/examples/01-cyclic_results/sector_model.html` | Example: Cyclic Model Visualization | `[已讀]` |
| `https://reader.docs.pyansys.com/version/stable/contributing.html` | Contribute | `[略過-非核心]` |
| `https://github.com/ansys/pymapdl-reader` | GitHub | `[略過-非核心]` |

### 尚未深入的子連結清單

- （已全部清零，無剩餘 `[待爬]` 項目）
