---
name: ansys-spaceclaim
description: "Model and inspect geometry in SpaceClaim or PyAnsys Geometry. Use for CAD scripts, midsurface, and meter-unit Named Selections."
---

# ANSYS SpaceClaim 幾何建模與腳本自動化主控手冊

本技能支援透過三種不同的通道驅動 SpaceClaim 幾何：

1. **PyAnsys Geometry (`ansys.geometry.core`) gRPC 原生工具**：透過 MCP `geometry_*` 工具調用（如 `geometry_create_block`、`geometry_get_bounding_box`），適用於現代化 Python 直驅、無主機板 RAM 簡化與尺寸量測。
2. **即時 gRPC 腳本直驅 (`geometry_run_script` / `modeler.run_script_file`)**：透過 Port 50051 的 gRPC 通道直接將 IronPython 2.7 腳本送入獨立開啟的 SpaceClaim / Discovery 視窗執行。**不依賴 Workbench bridge，是獨立 SpaceClaim 視窗執行高階 CAD 操作（如 Share Topology、Combine、裝配體操作）的首選通道**。
3. **Workbench Bridge 路線 (`execute_spaceclaim_script_live`)**：僅適用於從 Workbench 專案啟動並掛載了 journal 輪詢的 SpaceClaim 實例。若為獨立開啟的視窗則 bridge 無法連通，不可走此路徑。

---

## 一、核心設計原則與防呆邊界

> [!CAUTION]
> 1. **通道路由防呆（獨立視窗 vs Workbench 橋接）**：
>    若 SpaceClaim 是使用者直接獨立開啟（監聽於 Port 50051），嚴禁調用 `execute_spaceclaim_script_live` 或依賴 Workbench bridge 的工具；必須走 `geometry_run_script` 或 MCP 原生 `geometry_*` gRPC 工具。
> 2. **嚴禁重複創建新 Design**：
>    一律在當前開啟的作用中設計（Current / Active Design）直接繪製幾何，絕對不要調用 `geometry_create_design()`。
> 3. **嚴格單位換算（公尺 SI 制）**：
>    PyAnsys Geometry 工具尺寸參數強制為公尺 (m)。若使用者給予毫米 (mm)，必須先除以 1000 換算後再傳入。
> 4. **IronPython 編碼安全底線**：
>    腳本內部物件命名、Named Selection 與註解一律全英文 ASCII。嚴禁在中文語系環境下對物件名稱調用 `str()`，必須使用 `unicode(obj.Name.ToString())` 防止 `UnicodeEncodeError`。

---

## 二、模組路由表 (Module Router)

深入操作請查閱 `references/` 對應文件：

### 1. PyAnsys Geometry 路線
| 功能分類 | 參考文件 | 內容說明 |
| :--- | :--- | :--- |
| **連線與 Session** | [`references/session.md`](references/session.md) | Modeler 啟動、連線與 Body 列舉 |
| **2D 草圖繪製** | [`references/sketching.md`](references/sketching.md) | `Sketch` 平面、圓形、多段線與圓弧 |
| **3D 幾何成形** | [`references/modeling.md`](references/modeling.md) | `extrude_sketch`、`revolve_sketch` 拉伸與旋轉 |
| **組件與具名選擇** | [`references/design_and_bodies.md`](references/design_and_bodies.md) | 拓撲樹、元件層級與 Named Selection |
| **模型匯入匯出** | [`references/import_export.md`](references/import_export.md) | STEP / IGES 匯入與導出 |
| **裝配體元件擷取／查表建庫** | [`元件擷取與查表建庫手冊`](references/component_library/overview.md) | 真實工作階段查證、BOM／GUI 分類、開啟元件另存、重新匯入驗證 |

### 2. 原生 SpaceClaim IronPython 路線
| 功能分類 | 參考文件 | 內容說明 |
| :--- | :--- | :--- |
| **API 查證** | `api_search(query, product="spaceclaim")` | 原生 `SpaceClaim.Api.V<ver>.Scripting` 類別/成員存在性查證，避免幻覺 API |
| **版本與 Session** | [`references/native_session_and_versions.md`](references/native_session_and_versions.md) | `SpaceClaim.Api` 載入、單位與更新步進 |
| **實體選擇器** | [`references/native_selection.md`](references/native_selection.md) | `Selection` 拓撲過濾與 `PowerSelection` |
| **特徵與拓撲命令** | [`references/native_commands.md`](references/native_commands.md) | `Midsurface` 中面、`ForceShare` 拓撲共享、`Fill` 填補 |
| **RM 群組、Defeature 與大地平面** | [`references/rm_group_and_defeature_workflow.md`](references/rm_group_and_defeature_workflow.md) | RM 孔邊配對、`Defeature` 簡化、Share Topology NS、落摔大地平面與模板 [`scripts/sc_rm_group_template.py`](scripts/sc_rm_group_template.py) |
| **原生草圖** | [`references/native_sketch_and_geometry.md`](references/native_sketch_and_geometry.md) | `SketchRectangle`、`Point2D` 原生幾何建構 |
| **SpaceClaim 幾何指南** | [`references/sc_geometry_guide.md`](references/sc_geometry_guide.md) | 原生幾何 API 主題索引與快速導覽 |
| **實體建模與變換** | [`references/sc_solid_modeling.md`](references/sc_solid_modeling.md) | 實體建模、布林操作、矩陣幾何變換與邊特徵範例 |
| **Wizard 控制與介面** | [`references/sc_wizard_control.md`](references/sc_wizard_control.md) | SpaceClaim ACT Wizard 介面、屬性與互動控制模式 |
| **BGA 錫球、焊盤與陣列幾何** | [`references/simplification/bga_parameters.md`](references/simplification/bga_parameters.md)、[`scripts/bga_ball_creator.ironpy`](scripts/bga_ball_creator.ironpy)／[`scripts/bga_array_creator.ironpy`](scripts/bga_array_creator.ironpy)（範例）；MCP `geometry_create_bga_array` 在目前 Geometry session 載入封裝腳本，尺寸參數使用 mm |
| **Named Selection／Remote Point 跨產品命名與消費** | [`references/named_selections/naming_convention_reference.md`](references/named_selections/naming_convention_reference.md)、[`cross_product_consumption_matrix.md`](references/named_selections/cross_product_consumption_matrix.md)、[`Mechanical contact guard`](../../structural-mechanics/ansys-mechanical/references/connections/contact_verification_and_overconstraint_guard.md) |
| **常見錯誤排查** | [`ansys-error-catalog`](../../mcp-foundation/ansys-error-catalog/references/spaceclaim_pygeometry.md) | 唯讀屬性、編碼陷阱與確定性建構模式 |

## PyAnsys 實作案例

依任務閱讀 [官方範例操作與程式模式](references/pyansys_workflows.md)，核對服務模式、版本與驗證範圍。
