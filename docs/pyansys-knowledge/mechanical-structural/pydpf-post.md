# PyDPF - Post

> 官方文件入口：`https://post.docs.pyansys.com/version/stable`（本次讀取版本：**0.11.0**）

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **套件名稱**：`ansys-dpf-post`（模組匯入路徑 `ansys.dpf.post`）
- **定位**：建立在 `PyDPF-Core` 之上的精簡化高階後處理 Python 介面，提供直覺的結果載入、metadata 瀏覽、應力/位移提取與雲圖繪製。
- **平台支援**：Windows 10 與 CentOS 7 以上；其他平台可透過 Docker / Kubernetes 容器化使用。
- **前置需求**：必須安裝 `PyDPF-Core`，且需本機安裝 **Ansys 2021 R1+** 或獨立 **DPF Server**。
- **PyDPF 套件相容矩陣**（取自 `getting_started/compatibility.html`）：

| DPF Server / Ansys 版本 | PyDPF-Core 版本 | PyDPF-Post 版本 |
| --- | --- | --- |
| 10.0（Ansys 2025 R2） | `>= 0.13.4` | `>= 0.9.3` |
| 9.1（Ansys 2025 R1） | `>= 0.13.4` | `>= 0.9.0` |
| 8.2（Ansys 2024 R2） | `>= 0.12.1` | `>= 0.8.0` |
| 7.1（Ansys 2024 R1） | `>= 0.10.1` | `>= 0.6.0` |
| 6.2（Ansys 2023 R2） | `>= 0.9.0` | `>= 0.5.0` |
| 5.0（Ansys 2023 R1） | `>= 0.6.0` | `>= 0.3.0` |
| 4.0（Ansys 2022 R2） | `>= 0.5.0` | `>= 0.3.0` |
| 3.0（Ansys 2022 R1） | `0.4.0` – `0.9.0` | `0.1.0` – `0.5.0` |
| 2.0（Ansys 2021 R2） | `0.3.0` – `0.9.0`* | `0.1.0` – `0.5.0` |
| 1.0（Ansys 2021 R1） | `0.2.0` – `0.2.x` | `0.1.0` |

*\*註：DPF 2.0 與 PyDPF-Core 0.5.0–0.9.0 的相容性為 assumed but not certified。*

---

## 2. 核心依賴套件與安裝指令

- **標準安裝**：
  ```bash
  pip install ansys-dpf-post
  ```
- **含繪圖依賴（PyVista）**：
  ```bash
  pip install ansys-dpf-post[graphics]
  ```
  *（註：`[plotting]` 即將棄用，官方建議改用 `[graphics]`。）*
- **離線安裝（Wheelhouse）**：
  ```bash
  pip install --no-index --find-links=. ansys-dpf-post
  ```
  *（註：離線 wheel 不含 PyVista，繪圖需另行下載 PyVista wheel 放入同一目錄。）*
- **安裝驗證**：
  ```python
  from ansys.dpf import post
  from ansys.dpf.post import examples

  simulation = post.load_simulation(examples.simple_bar)
  print(simulation)
  ```

---

## 3. 最小可行程式碼範例 (MWE)

### 3.1 Ansys 2023 R1 及以上（現代 API：`load_simulation`）
```python
from ansys.dpf import post
from ansys.dpf.post import examples

simulation = post.load_simulation(examples.download_crankshaft())
displacement = simulation.displacement()
print(displacement)
displacement.plot()

stress_eqv = simulation.stress_eqv_von_mises_nodal()
stress_eqv.plot()
```

### 3.2 Ansys 2021 R1 – 2022 R2（Legacy API：`load_solution`）
```python
from ansys.dpf import post
from ansys.dpf.post import examples

solution = post.load_solution(examples.download_crankshaft())
stress = solution.stress()
stress.eqv.plot_contour(show_edges=False)
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| API 世代 | 呼叫鏈 | Input | Output / 行為 |
| --- | --- | --- | --- |
| Modern (2023 R1+) | `ansys.dpf.post.load_simulation(path)` | 結果檔路徑（自動啟動 DPF Server） | 回傳 `Simulation` 物件（支援 `Static` / `Modal` / `Harmonic` / `Transient` 機械分析；需要 IDE 自動補全時可直接建構 `StaticMechanicalSimulation`、`TransientMechanicalSimulation`、`ModalMechanicalSimulation`、`HarmonicMechanicalSimulation`） |
| Modern (2023 R1+) | `Simulation.mesh` | 無 | 僅瀏覽網格 metadata（節點數、元素數、單位、元素型態） |
| Modern (2023 R1+) | `Simulation.displacement()` → `.plot()` | 可選 scoping / time | 回傳位移結果物件（DataFrame 風格列印）並可繪圖 |
| Modern (2023 R1+) | `Simulation.stress_eqv_von_mises_nodal()` → `.plot()` | 可選 scoping / time | 回傳節點等價 von Mises 應力並可繪圖 |
| Server Context | `post.set_default_server_context(post.AvailableServerContexts.entry)` | `entry` / `premium`（預設 `premium`） | 控制 DPF 6.0+ (2023 R2+) 是否允許 checkout 授權（亦可設環境變數 `ANSYS_DPF_SERVER_CONTEXT`） |
| 銜接 PyDPF-Core | `core.Operator("vtk_export")` / `core.Operator("serialize_to_hdf5")` | `mesh`、`file_path`、`fields1` / `data` | 將 `fields_container` 匯出為 `.vtk` 或 `.h5`（HDF5） |
| Legacy (2021 R1–2022 R2) | `ansys.dpf.post.load_solution(path, physics_type=..., analysis_type=...)` → `.stress().eqv.plot_contour(...)` | 結果檔路徑（亦支援 thermal / electrical 結果） | 透過舊版 `Solution` API 繪製雲圖 |

*API 子套件結構*（取自 `api/ansys.dpf.post.html`）：`ansys.dpf.post.examples`、`ansys.dpf.post.helpers`、`ansys.dpf.post.result_workflows`（namespace）。

*官方 User Guide 主軸工作流*：Load a result file → Browse metadata → Access results → Plot results → Change server context（控制授權互動）→ Use PyDPF-Core operators。

### 結果擷取、繪圖與代表範例重點（取自 `accessing_results.html`、`plotting.html`、`examples/`）
- **結構結果（`.rst`，Legacy `Solution` 與現代 `Simulation`）**：
  - `displacement`（vector，`.y.get_data_at_field()`）、`stress`（tensor，`.yy.get_data_at_field()`）、`elastic_strain` / `plastic_strain`（tensor，`.xy.get_data_at_field()`）、`structural_temperature`（scalar，`.scalar.get_data_at_field()`）。
  - 雜項結果：`solution.misc.nodal_acceleration(subresult="Y")`（除 `location` 外其餘關鍵字引數皆可用）。
- **熱/電結果（`.rth`，官方明載僅 Legacy `load_solution()` 支援）**：`temperature`（scalar）、`heat_flux`（vector）、`electric_field`（vector）、`electric_potential`（scalar）。
- **繪圖選項與限制**（`plotting.html`）：
  - **不支援直接繪製 Gauss points 原始資料**，必須先平均至 nodal 或 elemental。
  - 現代 API 透過 `DataFrame` 繪圖並存檔：`simulation.displacement(norm=True).plot(screenshot="crankshaft_disp.png")`、`simulation.stress_nodal(components=["XX"]).plot(screenshot="crankshaft_stress_xx.png")`。
- **代表範例重點**：
  - 靜態模擬（`01-static-simulation.html`）：`post.StaticMechanicalSimulation(path)` 可啟用 IDE 自動補全；子集合篩選可用 `displacement.select(components="X")` / `displacement.select(node_ids=[1, 10, 100])`（或直接傳給 `simulation.displacement(...)`）。
  - 循環對稱（`03-Cyclic-Examples/01-cyclic-results.html`）：`post.ModalMechanicalSimulation(path)` 搭配 `simulation.displacement(norm=True, expand_cyclic=True)` 展開並繪製全環模態。

---

## 5. 限制、已知坑點或與 IronPython/ACT 的差異

- **版本混用崩潰風險**：官方明確警告 `PyDPF-Post <= 0.2.2` 搭配 `PyDPF-Core >= 0.5.2` 可能導致 crash；務必對照相容矩陣鎖定版本。
- **新舊 API 分水嶺**：Ansys 2023 R1+ 應優先使用 `load_simulation()`；`load_solution()` 屬於 2021 R1–2022 R2 之 legacy API。
- **`[plotting]` 棄用**：應使用 `[graphics]`。
- **常見 Troubleshooting 坑點**（取自 `user_guide/troubleshooting.html`）：
  1. `load_simulation()` 自動偵測型態可能使 IDE 自動補全失效，可改直接實例化 `StaticMechanicalSimulation` 等子類別。
  2. 安裝舊版 PyDPF 若遇 `setuptools` Invalid specifier `'>=3.7.*'`，須降版 `pip install "setuptools<67.0.0"`。
  3. `libprotobuf ERROR ... invalid UTF-8 data`：須確保 `PyDPF-Post > 0.2.1` 且 `PyDPF-Core > 0.3.2`。
  4. Thermal 與 Electrical 結果目前僅見於 legacy `Solution` 物件說明（現代 `Simulation` 文件列舉四種機械分析）。
- **授權控制**：在 PyDPF-Post 中若需呼叫部分 PyDPF-Core operators，官方提供 `set_default_server_context()` 機制來控制 Ansys 授權互動（`Entry` 僅於 DPF 6.0 / 2023 R2+ 支援）。
- **與 Mechanical ACT / IronPython 的差異**：PyDPF-Post 專為純 CPython、無 GUI 快速後處理設計（例如 `PyDYNA` 官方 User Guide 亦直接推薦搭配 `ansys-dpf-post` 讀取結果），不依賴 Mechanical 內部 IronPython 2.7。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 尚未深入的子連結
*本檔原列 3 項 `[待爬]` 已全數實抓並整合至第 4 節與下方狀態表（零剩餘 `[待爬]`）。*

### 已追蹤連結狀態表

| 頁面 | URL | 狀態 |
| --- | --- | --- |
| 首頁 | `https://post.docs.pyansys.com/version/stable/index.html` | `[已讀]` |
| Getting started | `https://post.docs.pyansys.com/version/stable/getting_started/index.html` | `[已讀]` |
| Installation | `https://post.docs.pyansys.com/version/stable/getting_started/install.html` | `[已讀]` |
| Compatibility | `https://post.docs.pyansys.com/version/stable/getting_started/compatibility.html` | `[已讀]` |
| Software requirements | `https://post.docs.pyansys.com/version/stable/getting_started/software_requirements.html` | `[已讀]` |
| Brief demo | `https://post.docs.pyansys.com/version/stable/getting_started/demo.html` | `[已讀]` |
| User guide | `https://post.docs.pyansys.com/version/stable/user_guide/index.html` | `[已讀]` |
| UG - Load result file | `https://post.docs.pyansys.com/version/stable/user_guide/post_processing.html` | `[已讀]` |
| UG - Browse metadata | `https://post.docs.pyansys.com/version/stable/user_guide/accessing_file_metadata.html` | `[已讀]` |
| UG - Access results | `https://post.docs.pyansys.com/version/stable/user_guide/accessing_results.html` | `[已讀]` |
| UG - Plotting | `https://post.docs.pyansys.com/version/stable/user_guide/plotting.html` | `[已讀]` |
| UG - Server context | `https://post.docs.pyansys.com/version/stable/user_guide/server_context.html` | `[已讀]` |
| UG - Use PyDPF-Core operators | `https://post.docs.pyansys.com/version/stable/user_guide/extending_to_core.html` | `[已讀]` |
| UG - Troubleshoot | `https://post.docs.pyansys.com/version/stable/user_guide/troubleshooting.html` | `[已讀]` |
| API reference (`index` / `ansys.dpf.post.html`) | `https://post.docs.pyansys.com/version/stable/api/ansys.dpf.post.html` | `[已讀]`（子套件結構） |
| Examples 索引 + 代表範例（Static / Cyclic） | `examples/index.html`, `01-static-simulation.html`, `01-cyclic-results.html` | `[已讀]` |
| Contribute | `contributing.html` | `[略過-非核心]` |
