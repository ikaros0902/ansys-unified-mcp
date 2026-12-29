# PyAnsys 官方專案 Phase 1 索引地圖（Projects Index）

- **索引來源**：`https://docs.pyansys.com/version/dev/projects.html`（直接抓取原始 HTML 並解析全部 `.project-card` 卡片）
- **擷取日期**：2026-12-28
- **專案總數**：**48** 個官方 PyAnsys 子專案卡片
- **官方 `✨ MCP` 徽章數**：**7** 個專案（`PyFluent`、`PyMAPDL`、`PyAEDT`、`PyMechanical`、`PyAnsys Geometry`、`PyLumerical`、`PyHPS`）
- **與 `pyproject.toml` `[official-mcp]` 口徑差異（6 vs 7）**：
  - 本專案 `pyproject.toml` `[project.optional-dependencies.official-mcp]` 目前列出 **6** 套套件：`ansys-mechanical-mcp>=0.3.1`、`ansys-fluent-mcp>=0.8.0`、`ansys-mapdl-mcp>=0.3.2`、`ansys-aedt-mcp>=0.3.2`、`ansys-cfx-mcp>=0.2.0`、`ansys-lumerical-mcp>=0.1.0`。
  - `projects.html` 官方目錄實際有 **7** 個專案掛載 `✨ MCP` 徽章（多出 `PyAnsys Geometry` 與 `PyHPS`；而 `PyCFX` 在 `projects.html` 卡片上未標註 `✨ MCP` 徽章，兩組口徑應分開對照追蹤）。
- **狀態標記定義與防腦補邊界（Phase 1 Only）**：
  - `[已讀]`：代表已直接讀取 `projects.html` 首頁索引卡片本身所載明的中繼資料（專案名稱、領域標籤、`✨ MCP` 徽章、官方文件 URL 與卡片一句話定位）；**各專案的獨立文件子頁面皆尚未讀取，屬於未執行的 Phase 2 目標**。
  - `[略過-非核心]`：本索引保留完整 48 個官方卡片，無任何項目略過（0 筆）。
  - `[讀取失敗]`：無（0 筆；`projects.html` 全頁正常取得並解析）。
  - **嚴禁腦補原則**：以下所有「一句話功能定位」均嚴格依據 `projects.html` 卡片原文轉譯，未補入任何未讀取子頁面之 API、參數或實作細節。
- **Phase 1 停止聲明**：
  - **Phase 1 索引地圖至此已完成並停止。** 本階段僅建立全景目錄，不越界展開 Phase 2–3（子頁面文件精讀、API 萃取或架構深挖）；待使用者後續指定欲深入的領域分類或特定專案後，再啟動 Phase 2–3。

---

## 依領域分類之 PyAnsys 專案索引表

### 1. Mechanical / Structural（結構分析與後處理，`Structures` — 11 項）

| 領域分類 | 專案名稱 | 官方文件 URL | 一句話功能定位 | 狀態 |
| :--- | :--- | :--- | :--- | :--- |
| Mechanical / Structural (`Structures`) | PyMAPDL ✨ MCP | https://mapdl.docs.pyansys.com/version/stable | 提供 Ansys MAPDL（Mechanical APDL）的 Python 用戶端函式庫。 | [已讀] |
| Mechanical / Structural (`Structures`) | PyMechanical ✨ MCP | https://mechanical.docs.pyansys.com/version/stable | 提供 Ansys Mechanical 的 Pythonic 介面。 | [已讀] |
| Mechanical / Structural (`Structures`) | PyDYNA | https://dyna.docs.pyansys.com/version/stable | 提供建置 Ansys DYNA 輸入檔、送交 Ansys LS-DYNA 求解器並進行結果後處理的 Pythonic 介面。 | [已讀] |
| Mechanical / Structural (`Structures` / `Composites`) | PyACP | https://acp.docs.pyansys.com/version/stable | 提供 Ansys Composite PrepPost（ACP）的 Pythonic 介面。 | [已讀] |
| Mechanical / Structural (`Structures` / `Composites`) | PyAdditive | https://additive.docs.pyansys.com/version/stable | 提供 Ansys Additive 服務的 Pythonic 介面。 | [已讀] |
| Mechanical / Structural (`Structures`) | PyAnsys Math | https://math.docs.pyansys.com/version/stable | 提供 PyAnsys Math 函式庫的 Pythonic 介面。 | [已讀] |
| Mechanical / Structural (`Structures`) | PyMAPDL Reader | https://reader.docs.pyansys.com/version/stable | 用於讀取 MAPDL（14.5 及之後版本）結果檔的舊版（legacy）Python 函式庫。 | [已讀] |
| Mechanical / Structural (`Structures`, `Multiphysics`, `Fluids` / `Post-processing`) | PyDPF - Core | https://dpf.docs.pyansys.com/version/stable | 提供 Data Processing Framework（DPF）的 Pythonic 介面，用於建置進階與客製化工作流程。 | [已讀] |
| Mechanical / Structural (`Structures`, `Multiphysics`, `Fluids` / `Post-processing`) | PyDPF - Post | https://post.docs.pyansys.com/version/stable | 提供存取與後處理 Ansys 求解器結果檔的 Pythonic 介面。 | [已讀] |
| Mechanical / Structural (`Structures` / `Post-processing`, `Composites`) | PyDPF - Composites | https://composites.dpf.docs.pyansys.com/version/stable | 提供層疊與短纖複合材料模型後處理的 Pythonic 介面。 | [已讀] |
| Mechanical / Structural (`Structures` / `Post-processing`) | PyResultExplorer | https://result-explorer.docs.pyansys.com/version/stable | 提供 Ansys Result Explorer 的 Python 用戶端函式庫，用於探索與視覺化結構模擬結果。 | [已讀] |

### 2. Fluids / CFD（流體與多相/化學反應模擬，`Fluids` — 8 項）

| 領域分類 | 專案名稱 | 官方文件 URL | 一句話功能定位 | 狀態 |
| :--- | :--- | :--- | :--- | :--- |
| Fluids / CFD (`Fluids`, `Meshing` / `Visualization`) | PyFluent ✨ MCP | https://fluent.docs.pyansys.com/version/stable | 提供 Ansys Fluent 的 Pythonic 介面（卡片同時標註 `Meshing` 與 `Visualization`）。 | [已讀] |
| Fluids / CFD (`Fluids` / `Visualization`) | PyFluent - Visualization | https://visualization.fluent.docs.pyansys.com/version/stable | 提供將 Ansys Fluent 模擬結果視覺化的 Pythonic 介面。 | [已讀] |
| Fluids / CFD (`Fluids`) | PyCFX | https://cfx.docs.pyansys.com/version/stable | 提供 Ansys CFX 的 Pythonic 介面。 | [已讀] |
| Fluids / CFD (`Fluids`) | PyRocky | https://rocky.docs.pyansys.com/version/stable | 透過 Rocky PrePost API 提供 Ansys Rocky 的 Python 介面。 | [已讀] |
| Fluids / CFD (`Fluids`) | PyTurboGrid | https://turbogrid.docs.pyansys.com/version/stable | 提供渦輪機械網格生成軟體 Ansys TurboGrid 的 Pythonic 介面。 | [已讀] |
| Fluids / CFD (`Fluids`) | PyChemkin | https://chemkin.docs.pyansys.com/version/stable | 提供 Ansys Chemkin 公用程式與反應器模型的 Pythonic API。 | [已讀] |
| Fluids / CFD (`Fluids`) | PyEnSight | https://ensight.docs.pyansys.com/version/stable | 提供 Ansys 模擬後處理器 EnSight 的 Pythonic 介面。 | [已讀] |
| Fluids / CFD (`Fluids`, `Electronics`) | PyDynamicReporting | https://dynamicreporting.docs.pyansys.com/version/stable | 提供 Ansys Dynamic Reporting 的 Pythonic 介面，用於服務與控制其資料庫及報告。 | [已讀] |

### 3. Electronics / EM（電子、電磁與可靠度，`Electronics` — 11 項）

| 領域分類 | 專案名稱 | 官方文件 URL | 一句話功能定位 | 狀態 |
| :--- | :--- | :--- | :--- | :--- |
| Electronics / EM (`Electronics`) | PyAEDT ✨ MCP | https://aedt.docs.pyansys.com/version/stable | 提供 Ansys Electronics Desktop（AEDT）的 Pythonic 介面。 | [已讀] |
| Electronics / EM (`Electronics`) | PyMotorCAD | https://motorcad.docs.pyansys.com/version/stable | 提供 Ansys Motor-CAD 的 Pythonic 介面。 | [已讀] |
| Electronics / EM (`Electronics`) | PyEDB | https://edb.docs.pyansys.com/version/stable | 提供 Ansys Electronics Database（EDB）用戶端函式庫的 Pythonic 介面。 | [已讀] |
| Electronics / EM (`Electronics`) | PyEDB - Core | https://edb.docs.pyansys.com/version/stable | 提供 Ansys Electronics Database（EDB）的 Pythonic 介面（與 `PyEDB` 在 `projects.html` 指向相同文件 URL）。 | [已讀] |
| Electronics / EM (`Electronics`, `Multiphysics`, `Structures` / `Thermal`) | PySherlock | https://sherlock.docs.pyansys.com/version/stable | 提供 Ansys Sherlock 的 Pythonic 介面。 | [已讀] |
| Electronics / EM (`Electronics`) | PyConceptEV | https://conceptev.docs.pyansys.com/version/stable | 提供 Ansys ConceptEV 函式庫的 Pythonic 介面。 | [已讀] |
| Electronics / EM (`Electronics`) | PyAEDT Antenna Toolkit | https://aedt.antenna.toolkit.docs.pyansys.com/version/stable/index.html | 透過 PyAEDT 使用 Ansys Electronics Desktop（AEDT）建立天線模型的 Python 包裝套件。 | [已讀] |
| Electronics / EM (`Electronics`) | PyAEDT Common Toolkit | https://aedt.common.toolkit.docs.pyansys.com/version/stable/index.html | 共用的 Ansys Electronics Desktop（AEDT）工具包元件，用於促進套件互通性並降低維護成本。 | [已讀] |
| Electronics / EM (`Electronics`) | Magnet Segmentation Toolkit | https://magnet.segmentation.toolkit.docs.pyansys.com/version/stable/index.html | 使用 Ansys Electronics Desktop（AEDT）自動化執行 IPM 與 SPM 馬達磁鐵分段與斜極的 Python 包裝套件。 | [已讀] |
| Electronics / EM (`Electronics`) | Electronic Transformer ToolKit | https://etk.docs.pyansys.com/version/stable/index.html | 提供電子變壓器完整設定的使用者友善介面。 | [已讀] |
| Electronics / EM (`Electronics`) | Radar Explorer Toolkit | https://aedt.radar.explorer.toolkit.docs.pyansys.com/version/stable/index.html | 提供建立與分析雷達模擬的使用者友善介面。 | [已讀] |

### 4. Geometry & Meshing（幾何與網格前處理，`CAD` / `Meshing` — 2 項）

| 領域分類 | 專案名稱 | 官方文件 URL | 一句話功能定位 | 狀態 |
| :--- | :--- | :--- | :--- | :--- |
| Geometry / Meshing (`CAD`) | PyAnsys Geometry ✨ MCP | https://geometry.docs.pyansys.com/version/stable | 提供 Ansys Geometry 服務的 Pythonic 介面。 | [已讀] |
| Geometry / Meshing (`Meshing`, `CAD`) | PyPrimeMesh | https://prime.docs.pyansys.com/version/stable | 用於取得幾何並為多種求解器準備表面與體積網格的 Python 函式庫。 | [已讀] |

### 5. Optics / Photonics（光學與光子模擬，`Optics` — 2 項）

| 領域分類 | 專案名稱 | 官方文件 URL | 一句話功能定位 | 狀態 |
| :--- | :--- | :--- | :--- | :--- |
| Optics / Photonics (`Optics`) | PyLumerical ✨ MCP | https://lumerical.docs.pyansys.com/version/stable | 提供 Ansys Lumerical 產品的 Pythonic 介面。 | [已讀] |
| Optics / Photonics (`Optics`) | PySpeos | https://speos.docs.pyansys.com/version/stable/index.html | Ansys Speos 的 Python 包裝套件。 | [已讀] |

### 6. Core / Platform Infrastructure（平台、HPC 與執行期基礎設施，`Platform` — 5 項）

| 領域分類 | 專案名稱 | 官方文件 URL | 一句話功能定位 | 狀態 |
| :--- | :--- | :--- | :--- | :--- |
| Core / Platform (`Platform`, `Multiphysics`) | PyWorkbench | https://workbench.docs.pyansys.com/version/stable | 提供 Ansys Workbench 的 Pythonic 介面。 | [已讀] |
| Core / Platform (`Platform`) | PyHPS ✨ MCP | https://hps.docs.pyansys.com/version/stable | 提供 Ansys HPC Platform Services（HPS）的 Pythonic 介面。 | [已讀] |
| Core / Platform (`Platform`) | PyHPS Data Transfer | https://data-transfer.hps.docs.pyansys.com/version/stable | Ansys HPC Platform Services 中資料傳輸（Data Transfer）的 Python 用戶端。 | [已讀] |
| Core / Platform (`Platform`) | PyPIM | https://pypim.docs.pyansys.com/version/stable | 提供 Ansys PIM（Product Instance Management）API 的 Pythonic 介面。 | [已讀] |
| Core / Platform (`Platform`, `Connect`) | PySAM SysML2 | https://sysml2.docs.pyansys.com/version/stable | 用於處理 SysML v2 模型的 Python 介面。 | [已讀] |

### 7. System / Optimization & Multiphysics（系統連結、最佳化與數位分身，`Connect` / `Multiphysics` / `Digital Twin` / `Digital Mission Engineering` — 5 項）

| 領域分類 | 專案名稱 | 官方文件 URL | 一句話功能定位 | 狀態 |
| :--- | :--- | :--- | :--- | :--- |
| System / Optimization (`Connect`) | PyOptislang | https://optislang.docs.pyansys.com/version/stable | 提供 Ansys optiSLang 的 Pythonic 介面。 | [已讀] |
| System / Optimization (`Connect`) | PyModelCenter | https://modelcenter.docs.pyansys.com/version/stable | 提供 Ansys ModelCenter 的 Pythonic 介面。 | [已讀] |
| Multiphysics (`Multiphysics`, `Fluids`, `Structures`) | PySystemCoupling | https://systemcoupling.docs.pyansys.com/version/stable | 提供 Ansys System Coupling 的 Pythonic 介面。 | [已讀] |
| Digital Twin (`Digital Twin`) | PyTwin | https://twin.docs.pyansys.com/version/stable | 提供與 Ansys 數位雙生（digital twins）消費工作流程通訊的 Pythonic 介面。 | [已讀] |
| Digital Mission Engineering (`Digital Mission Engineering`) | PySTK | https://stk.docs.pyansys.com/version/stable | STK 的次世代 Python API。 | [已讀] |

### 8. Materials / Acoustics / AI / Embedded Software（材料、聲學、AI 與嵌入式軟體 — 4 項）

| 領域分類 | 專案名稱 | 官方文件 URL | 一句話功能定位 | 狀態 |
| :--- | :--- | :--- | :--- | :--- |
| Materials / Data (`Materials`) | PyGranta | https://grantami.docs.pyansys.com/version/stable | 提供 Ansys Granta MI 服務的 Pythonic 介面。 | [已讀] |
| Acoustics / Post-processing (`Acoustics`) | PyAnsys Sound | https://sound.docs.pyansys.com/version/stable | 提供 Ansys Sound 的 Pythonic 介面（卡片標籤：`Post-processing`）。 | [已讀] |
| AI (`AI`) | PySimAI | https://simai.docs.pyansys.com/version/stable | 提供 SimAI 的 Pythonic 介面。 | [已讀] |
| Embedded Software (`Embedded Software`) | PyScadeOne | https://scadeone.docs.pyansys.com/version/stable | 提供 Ansys Scade One 的 Pythonic 介面。 | [已讀] |

---

## 盤點結算

- **索引狀態統計**：`[已讀]` 48 項、`[略過-非核心]` 0 項、`[讀取失敗]` 0 項（共 48 項，與 `projects.html` `.project-card` 數量 1:1 吻合）。
- **下一步**：Phase 1 索引地圖已完成並止步於此。請使用者指定欲深挖的領域分類或專案名稱，再行啟動 Phase 2（官方文件子頁面精讀與核心 API 盤點）及 Phase 3（與 `ansys-unified-mcp` 工具映射分析）。
