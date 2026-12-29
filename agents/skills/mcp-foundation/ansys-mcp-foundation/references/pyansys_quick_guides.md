# PyAnsys 套件快速開發指南彙編

彙整 PyAnsys 生態系總覽與 `ansys-geometry-core`、`ansys-mapdl-core`、`ansys-mechanical-core` 入門操作。

## 目錄

- 1. PyAnsys 生態系總覽
- 2. PyAnsys Geometry 幾何開發指南
- 3. PyMAPDL 自動化開發指南
- 4. PyMechanical 自動化開發指南

---

## 1. PyAnsys 生態系總覽


**PyAnsys** 是 Ansys 官方推出的一套現代化 Python 套件生態系，旨在讓開發人員、CAE 工程師能透過標準的 Python 代碼，直接控制、自動化與整合 Ansys 的各項求解器與幾何工具。

---

### 🌐 1. PyAnsys 的核心架構

相較於傳統基於 IronPython、且必須在 Ansys GUI 進程內部運行的 ACT (Ansys Customization Toolkit) 腳本，PyAnsys 採用了**現代化的客戶端-伺服器 (Client-Server) 架構**：

*   **gRPC 驅動 (Google Remote Procedure Call)**：Ansys 求解器本體（如 MAPDL, Mechanical, Discovery 等）在背景作為 gRPC 伺服器運行，而 PyAnsys 庫則作為 Python 客戶端。
*   **進程隔離 (Process Isolation)**：Python 程式碼可以運行在獨立的 IDE（如 VS Code、Jupyter Notebook），甚至可以在本機直接控制遠端伺服器或容器中的 Ansys。
*   **原生 Python 生態整合**：直接支援 NumPy, Pandas, PyVista, Matplotlib 等科學計算與視覺化庫，方便結果的處理與繪圖。

---

### 🔄 2. 連線模式比較：嵌入模式 vs 遠端/獨立模式

在使用 PyAnsys 庫時（特別是 `PyMechanical`），通常有以下兩種主要的運作與連線模式：

| 特性項目 | 嵌入模式 (Embedding Mode) | 遠端 / 獨立模式 (Remote Session Mode) |
| :--- | :--- | :--- |
| **運作原理** | Ansys 引擎的 DLLs 直接載入至 Python 進程中執行 | Ansys 作為單獨的外部進程啟動，透過 gRPC API 通訊 |
| **啟動速度** | 🚀 極快（進程內初始化） | 🐢 較慢（需要拉起外部伺服器進程） |
| **對話互動性** | 優（適合 Jupyter 進行快速測試） | 一般（跨進程通訊，但支援多重連線） |
| **環境隔離度** | 差（Python 與 Mechanical 共享記憶體，崩潰會一起死） | 🚀 極佳（Ansys 崩潰不影響 Python 主進程運行） |
| **適用場景** | 快速原型開發、簡單腳本、本地 Jupyter 環境 | 遠端執行、CI/CD 自動化流程、Docker 容器化部署 |

---

### 🗂️ 3. 核心 PyAnsys 套件總覽

本知識庫整理了以下三個關鍵的 PyAnsys 套件，並提供了專屬的開發指南：

#### 🟥 `PyMAPDL (ansys-mapdl-core)`
*   **控制對象**：Ansys MAPDL (Mechanical APDL) 求解器。
*   **定位**：提供將 APDL 指令包裝為 Python 函數的調用方式，並內建 PyVista 做有限元素模型與結果的 3D 互動繪圖。

#### 🟩 `PyMechanical (ansys-mechanical-core)`
*   **控制對象**：Ansys Mechanical (ANSYS 旗艦結構/熱分析環境)。
*   **定位**：支援以代碼直接操控 Mechanical 的樹狀數據模型，以及執行自訂 IronPython 腳本。

#### 🟨 `PyAnsys Geometry (ansys-geometry-core)`
*   **控制對象**：Ansys Geometry Service (Discovery / SpaceClaim 引擎)。
*   **定位**：用於 2D 草圖輪廓（Sketch）繪製、3D 幾何特徵建立（Extrude/Revolve）與幾何模型匯出，可作為結構分析的前處理自動化。

---

### 🔗 相關連結與參考
*   [PyAnsys 官方文件入口](https://docs.pyansys.com/)
*   `ACT 參考索引`
*   `mechanical_scripting_overview.md`

---

## 2. PyAnsys Geometry 幾何開發指南


**PyAnsys Geometry** (`ansys-geometry-core`) 是 Ansys 幾何服務、Discovery、SpaceClaim 的 Python 客戶端，讓開發人員能以純 Python 代碼進行 2D 輪廓繪製、3D 實體建模、幾何特徵編輯，並將模型導出為分析求解器所需的幾何格式。

---

### 🛠️ 1. 安裝與環境要求

*   系統需安裝有 **Ansys Discovery** 或 **Ansys SpaceClaim** 作為後端幾何服務引擎。
*   Python 3.9 ~ 3.12 環境。

#### 安裝套件
*   **使用 pip 安裝**：
    ```bash
    pip install ansys-geometry-core
    ```
*   **使用 Conda 安裝**：
    ```bash
    conda install -c conda-forge ansys-geometry-core
    ```

---

### 📐 2. 核心幾何物件與建模工作流

PyAnsys Geometry 提供非常直觀的幾何建模 API 結構：

1.  **定義坐標系與平面 (Plane & Frame)**：確定幾何繪製的參考原點與方向。
2.  **草圖繪製 (Sketch)**：在平面上繪製 2D 基元，例如圓 (`circle`)、矩形 (`box`)、多邊形、線條。
3.  **幾何模型控制端 (Modeler)**：連線至 Discovery/SpaceClaim 幾何伺服器。
4.  **設計與實體拉伸 (Design & Body)**：建立實體模型並進行特徵拉伸（Extrude）或旋轉（Revolve）。
5.  **視覺化與導出 (Plotting & Export)**：3D 視覺化渲染並導出為 `.scdocx` 格式。

---

### 📝 3. 經典圓柱體建模代碼範例

以下代碼展示如何連線至 Modeler 引擎、定義平面、繪製 2D 圓形草圖、拉伸為 3D 圓柱體並導出的完整流程：

```python
from ansys.geometry.core import launch_modeler
from ansys.geometry.core.math import Plane, Point3D, Point2D
from ansys.geometry.core.misc import UNITS, Distance
from ansys.geometry.core.sketch import Sketch

# 1. 定義草圖的基準原點與平面
# 原點在 (0, 0, 10) 毫米處，指定 X 軸與 Y 軸方向
origin = Point3D([0, 0, 10])
plane = Plane(origin, direction_x=[1, 0, 0], direction_y=[0, 1, 0])

# 2. 建立一個 2D 草圖，並在座標 (1, 1) 繪製半徑 30mm 的圓
sketch = Sketch(plane)
sketch.circle(Point2D([1, 1]), 30 * UNITS.m)

# 3. 啟動背景 Modeler 幾何服務
modeler = launch_modeler()
print(modeler)

# 4. 在 Modeler 中建立一個名為 "ModelingDemo" 的幾何設計
design = modeler.create_design("ModelingDemo")

# 5. 將 2D 草圖拉伸 80mm 長度，生成 3D 圓柱實體 Body
body = design.extrude_sketch(
    name="CylinderBody", 
    sketch=sketch, 
    distance=Distance(80, unit=UNITS.m)
)

# 6. 3D 可視化渲染 (需要系統支援圖形介面)
design.plot()

# 7. 導出為 SpaceClaim 原生 scdocx 格式，以供後續網格劃分與分析
design.export_to_scdocx("CylinderDesign.scdocx")
```

---

### 🔗 跨模組關聯
*   `sc_geometry_guide.md` — 對照傳統 SpaceClaim IronPython 實體建模 API
*   `sc_solid_modeling.md` — 實體建模與矩陣幾何變換比較
*   `pyansys_quick_guides.md` — 產出的幾何可直接載入 Mechanical 進行結構求解

---

## 3. PyMAPDL 自動化開發指南


**PyMAPDL** (`ansys-mapdl-core`) 是 Ansys MAPDL (Mechanical APDL) 求解器的 Python 客戶端，讓開發人員能以現代 Pythonic 的 API 寫法，取代傳統晦澀難懂的 APDL (Ansys Parametric Design Language) 腳本。

---

### 🛠️ 1. 安裝與環境準備

#### 系統要求
*   本地或遠端伺服器上需安裝有授權的 **Ansys MAPDL** 軟體本體。
*   Python 3.9 ~ 3.12 環境。

#### 安裝 core 套件
```bash
pip install ansys-mapdl-core
```
如果要使用 3D 繪圖與圖形顯示功能，建議加裝 `pyvista`：
```bash
pip install pyvista
```

---

### 🚀 2. 啟動與連接 MAPDL

使用 `launch_mapdl` 可以直接在背景拉起一個 MAPDL 的 gRPC 服務實例，並回傳操作物件：

```python
from ansys.mapdl.core import launch_mapdl

# 啟動本地的 MAPDL 實例
mapdl = launch_mapdl()
print(mapdl)  # 印出當前 MAPDL 版本與連線資訊

# 連線結束後關閉
mapdl.exit()
```

#### 常見啟動參數：
*   `exec_file`：手動指定 MAPDL 可執行檔路徑 (若未加入環境變數)。
*   `nproc`：指定求解器使用的 CPU 核心數 (例如 `nproc=4`)。
*   `run_location`：指定 MAPDL 工作目錄（暫存檔寫入位置）。

---

### 💡 3. API 設計與 APDL 命令呼叫

PyMAPDL 提供兩種呼叫 APDL 命令的方式：

#### A. Pythonic 方法（強烈推薦）
直接以 Python 方法的形式調用命令，參數以關鍵字引數傳遞：
```python
# 進入前處理器 (PREP7)
mapdl.prep7()

# 建立一個 3D 實體方塊 (X: 0~10, Y: 0~10, Z: 0~10)
mapdl.block(0, 10, 0, 10, 0, 10)
```

#### B. 原生字串執行 (`run`)
若有現成的 APDL 舊指令，可直接以字串形式執行：
```python
output = mapdl.run("/PREP7")
output += mapdl.run("BLOCK,0,10,0,10,0,10")
print(output)  # 印出 MAPDL 求解器的標準輸出
```

---

### 📝 4. 經典開發範例

以下展示如何使用 PyMAPDL 建立一個簡支梁模型、劃分網格並繪製模型的完整工作流：

```python
from ansys.mapdl.core import launch_mapdl

# 1. 啟動求解器
mapdl = launch_mapdl()

# 2. 進入前處理並定義材料/單元
mapdl.prep7()
mapdl.et(1, 185)           # 使用 SOLID185 實體單元
mapdl.mp("EX", 1, 2e11)    # 定義彈性模數 (200 GPa)
mapdl.mp("PRXY", 1, 0.3)   # 定義泊松比 (0.3)

# 3. 建立幾何 (簡支梁)
# 建立一個長 10m、寬 1m、高 1m 的長方體
volume_id = mapdl.block(0, 10, 0, 1, 0, 1)

# 4. 劃分網格
mapdl.esize(0.2)           # 設定網格單元大小為 0.2m
mapdl.vmesh("ALL")         # 劃分實體網格

# 5. 可視化網格 (需要 pyvista 套件)
mapdl.eplot()

# 6. 結束並退出
mapdl.exit()
```

---

### 🔗 跨模組關聯
*   `pyansys_quick_guides.md` — 瞭解 gRPC 的連線原理
*   `pyansys_quick_guides.md` — Mechanical API 的控制對照
*   `pyansys_quick_guides.md` — 使用現代 Geometry 庫建立幾何後再匯入 MAPDL

---

## 4. PyMechanical 自動化開發指南


**PyMechanical** (`ansys-mechanical-core`) 為 Ansys Mechanical (結構與熱分析) 提供 Pythonic 控制介面，支援在本地進程嵌入運行或透過 gRPC 對遠端伺服器進行程序隔離自動化。

---

### 🛠️ 1. 安裝與環境要求

*   系統需安裝有 **Ansys Mechanical** 2024 R2 或更新版本。
*   Python 3.9 ~ 3.12 環境。

#### 安裝套件
```bash
pip install ansys-mechanical-core
```
如果要對 IDE 的代碼自動完成（Autocomplete）進行優化，建議安裝 stubs 套件：
```bash
pip install ansys-mechanical-stubs
```

---

### 🚀 2. 兩種核心使用模式

PyMechanical 提供兩種完全不同的連線運作模式，適用於不同的應用場景：

#### A. 嵌入模式 (Embedding Mode) — 進程內直接控制
將 Mechanical 的 C++ DLLs 直接加載到 Python 進程內運行。啟動時間極快，可以直接訪問完整的 DataModel 物件。非常適合在 Jupyter Notebook 或本地調試時使用。

```python
from ansys.mechanical.core import App

# 初始化嵌入模式
app = App(globals=globals())
print(app)  # 印出 Mechanical 初始化資訊

# 直接對 DataModel 樹狀結構進行操作 (與 ACT API 語法完全一致)
model = app.Model
analysis = model.AddStaticStructuralAnalysis()
geometry = model.Geometry

# 關閉並釋放資源
app.close()
```

#### B. 遠端模式 (Remote Session Mode) — gRPC 進程隔離
在背景拉起一個獨立的 Mechanical 伺服器進程，透過 gRPC 通訊。即使 Mechanical 求解器因內存不足或極端錯誤而崩潰，Python 主程序也不會受影響。

```python
from ansys.mechanical.core import launch_mechanical

# 拉起獨立的 Mechanical 外部伺服器進程
mechanical = launch_mechanical()

# 透過傳遞 IronPython 腳本字串的方式，操控遠端 Mechanical 實例
output = mechanical.run_python_script("Model.AddStaticStructuralAnalysis()")
print(output)

# 關閉連線並終止背景伺服器進程
mechanical.exit()
```

---

### 📝 3. 開發範例與後處理整合

以下為使用 **Embedding Mode** 進行自動化建模、套用邊界條件並提取結果的範例：

```python
from ansys.mechanical.core import App

# 1. 啟動進程內應用
app = App(globals=globals())
model = app.Model

# 2. 建立靜態結構分析系統
analysis = model.AddStaticStructuralAnalysis()

# 3. 獲取幾何與網格物件
geometry = model.Geometry
mesh = model.Mesh

# 4. 套用支撐與載荷 (邊界條件)
# 這裡使用 ACT 物件模型語法來新增固定支撐與集中力
fixed_support = analysis.AddFixedSupport()
force = analysis.AddForce()
force.Magnitude.Inputs[0].Value = 1000.0  # 設定載荷大小為 1000N

# 5. 求解與讀取結果
analysis.Solve()

# 新增等效應力結果物件
stress_result = analysis.AddEquivalentStress()
stress_result.EvaluateAllResults()

# 批量提取節點的最大/最小應力值
max_stress = stress_result.Maximum
min_stress = stress_result.Minimum
print(f"Max Equivalent Stress: {max_stress} Pa")

# 6. 關閉
app.close()
```

---

### 🔗 跨模組關聯
*   `mechanical_scripting_overview.md` — 對照傳統的 ACT 數據模型走訪語法
*   `mechanical_results_processing.md` — 結果後處理與讀取器機制
*   `pyansys_quick_guides.md` — 深入比較 Embedding 與 gRPC 連線效能
