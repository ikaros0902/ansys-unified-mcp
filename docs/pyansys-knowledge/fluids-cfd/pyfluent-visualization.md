# PyFluent-Visualization (`ansys-fluent-visualization`)

> 資料來源：https://visualization.fluent.docs.pyansys.com/version/stable/（文件版本 **0.26.1**，抓取方式：`curl.exe -sL`）

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

| 項目 | 官方規格 |
| :--- | :--- |
| **套件名稱** | `ansys-fluent-visualization` |
| **文件版本** | `0.26.1` |
| **官方定位** | 針對 PyFluent 求解結果進行後處理、2D/3D 視覺化繪圖（基於 PyVista 與 Matplotlib）及 surface-based NumPy 場資料存取。 |
| **支援 ANSYS Fluent 版本** | Ansys Fluent **2022 R2 及更新版本**。 |
| **授權限制** | **不支援 Fluent Pro license**。互動式控制需本機合法授權之 Ansys Fluent。 |
| **Python 版本** | Python **3.10 – 3.14** |
| **作業系統** | Windows、Linux |
| **開源授權** | MIT license |

---

## 2. 核心依賴套件與安裝指令

```bash
# PyPI 安裝（整合 PyVista 與 Matplotlib）
pip install ansys-fluent-visualization

# 從 GitHub 安裝最新版
pip install git+https://github.com/ansys/pyfluent-visualization.git

# 開發模式安裝
git clone https://github.com/ansys/pyfluent-visualization.git
cd pyfluent-visualization
pip install -e .
```

搭配套件：`ansys-fluent-core`（啟動與提供 `solver_session`）、`ansys.units.VariableCatalog`（欄位變數列舉）、`PyVista`、`Matplotlib`。

---

## 3. 最小可行程式碼範例 (MWE)

整理自官方 [User guide](https://visualization.fluent.docs.pyansys.com/version/stable/users_guide/index.html)：

```python
import ansys.fluent.core as pyfluent
from ansys.fluent.core import examples
from ansys.fluent.core.solver import WallBoundaries, VelocityInlets
from ansys.fluent.visualization import (
    GraphicsWindow, Mesh, Contour, Vector, Pathline, Monitor, PlaneSurface, config
)
from ansys.units import VariableCatalog

config.interactive = False
config.view = "isometric"

import_case = examples.download_file("exhaust_system.cas.h5", "pyfluent/exhaust_system")
import_data = examples.download_file("exhaust_system.dat.h5", "pyfluent/exhaust_system")

solver_session = pyfluent.launch_fluent(
    precision=pyfluent.Precision.DOUBLE,
    processor_count=2,
    mode=pyfluent.FluentMode.SOLVER,
)
solver_session.settings.file.read_case(file_name=import_case)
solver_session.settings.file.read_data(file_name=import_data)

# 多視圖排版顯示 Mesh、Contour、Pathline 與殘差 Monitor
window = GraphicsWindow()
mesh = Mesh(solver=solver_session, show_edges=True, surfaces=WallBoundaries(settings_source=solver_session))
contour = Contour(solver=solver_session, field=VariableCatalog.TEMPERATURE, surfaces=WallBoundaries(settings_source=solver_session))
pathline = Pathline(solver=solver_session, field=VariableCatalog.VELOCITY_MAGNITUDE, surfaces=VelocityInlets(settings_source=solver_session))
residual = Monitor(solver=solver_session, monitor_set_name="residual")

window.add_graphics(mesh, position=(0, 0))
window.add_graphics(contour, position=(0, 1))
window.add_graphics(pathline, position=(1, 0))
window.add_plot(residual, position=(1, 1))
window.show()
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 類別 / 函式 | 核心用途與方法 |
| :--- | :--- |
| `GraphicsWindow(renderer=None)` | 統一繪圖視窗容器：`add_graphics(graphics_obj, position=(0,0), opacity=1, title=None)`、`add_plot(plot_obj, position=(0,0), title=None)`、`show()`、`refresh(session_id='', overlay=False)`、`animate(session_id='')`、`close(session_id='')`、`real_time_update(events)`。 |
| `Mesh(solver, show_edges, surfaces)` | 顯示幾何與網格。 |
| `PlaneSurface` | `PlaneSurface.create_xy_plane(solver, z)`、`PlaneSurface.create_from_point_and_normal(solver, point, normal)` 建立切面。 |
| `IsoSurface` | `IsoSurface.create(solver, field, iso_value)` 建立等值面。 |
| `Contour(solver, field, surfaces)` | 顯示表面物理量雲圖。 |
| `Vector(solver, field, surfaces, scale)` | 顯示速度/向量場。 |
| `Pathline(solver, field, surfaces)` | 顯示流線/軌跡線。 |
| `XYPlot(solver, surfaces, y_axis_function)` | 顯示 2D XY 曲線圖。 |
| `Monitor(solver, monitor_set_name)` | 顯示殘差（`"residual"`）與收斂監控曲線。 |
| `config` | 模組層級設定（如 `config.interactive`、`config.view`）。 |

---

## 5. 限制、已知坑點或與 IronPython/ACT/GUI 腳本的差異

1. **授權限制**：與 PyFluent 相同，不支援 Fluent Pro license。
2. **無頭環境設定**：於批次或無互動環境執行時，建議先設定 `config.interactive = False`。
3. **與 PyFluent 內建 graphics 的差異**：本套件在客戶端使用 **PyVista / Matplotlib** 繪圖並支援 Jupyter 互動與即時 `EventsManager` / `SolverEvent` 更新；不同於 Fluent 伺服器端透過 `solver.settings.results.graphics.picture.save_picture()` 匯出圖片。
4. **`GraphicsWindow.animate()`**：官方簽名明載若後端未實作會拋出 `NotImplementedError`。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 已追蹤連結狀態表

| 狀態 | URL | 備註 |
| :---: | :--- | :--- |
| `[已讀]` | `https://visualization.fluent.docs.pyansys.com/version/stable/` | 首頁、版本 `0.26.1` 與相容性 |
| `[已讀]` | `https://visualization.fluent.docs.pyansys.com/version/stable/getting_started/index.html` | 安裝指令與 Python 3.10–3.14 |
| `[已讀]` | `https://visualization.fluent.docs.pyansys.com/version/stable/users_guide/index.html` | 完整繪圖與即時更新工作流 |
| `[已讀]` | `https://visualization.fluent.docs.pyansys.com/version/stable/visualization/visualization_contents.html` | API 類別索引 |
| `[已讀]` | `https://visualization.fluent.docs.pyansys.com/version/stable/visualization/GraphicsWindow.html` | `GraphicsWindow` 方法簽名 |
| `[已讀]` | `https://visualization.fluent.docs.pyansys.com/version/stable/visualization/Contour.html` | `Contour` API 頁（已抓檔） |
| `[已讀]` | `https://visualization.fluent.docs.pyansys.com/version/stable/visualization/Vector.html` | `Vector` API 頁（已抓檔） |
| `[已讀]` | `https://visualization.fluent.docs.pyansys.com/version/stable/visualization/Pathline.html` | `Pathline` API 頁（已抓檔） |
| `[已讀]` | `https://visualization.fluent.docs.pyansys.com/version/stable/visualization/Mesh.html` | `Mesh` API 頁（已抓檔） |
| `[已讀]` | `https://visualization.fluent.docs.pyansys.com/version/stable/visualization/Surface.html` | `Surface` API 頁（已抓檔） |
| `[已讀]` | `https://visualization.fluent.docs.pyansys.com/version/stable/visualization/XYPlot.html` | `XYPlot` API 頁（已抓檔） |
| `[已讀]` | `https://visualization.fluent.docs.pyansys.com/version/stable/visualization/Monitor.html` | `Monitor` API 頁（已抓檔） |
| `[已讀]` | `https://visualization.fluent.docs.pyansys.com/version/stable/examples/index.html` | Examples 目錄（已抓檔） |
| `[略過-非核心]` | `https://visualization.fluent.docs.pyansys.com/version/stable/contributing/index.html` | 貢獻指南 |
| `[略過-非核心]` | `https://visualization.fluent.docs.pyansys.com/version/stable/genindex.html` | 自動產生索引 |
| `[略過-非核心]` | `https://visualization.fluent.docs.pyansys.com/version/stable/_sources/index.rst.txt` | RST 原始檔 |

### 尚未深入的子連結清單（`[待爬]`）
- 無（本專案 L1/L2 核心 API 頁面已全數清零）。
