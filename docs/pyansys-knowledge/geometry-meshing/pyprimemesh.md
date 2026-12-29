# PyPrimeMesh (`ansys-meshing-prime`)

> 官方文件：`https://prime.docs.pyansys.com/version/stable/`（目前文件版本：`0.11.1`）  
> 交叉參考：`D:\ANSYS_DOC\Documentation\Ansys_Mesh_課程心得.docx`（Ansys Meshing Intro FEA 2025R2）與 `D:\ANSYS_DOC\Documentation_clean\SpaceClaim_Documentation.md`

---

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PyPrimeMesh（套件名稱：`ansys-meshing-prime`）
- **定位**：Ansys Prime Server 的 Python gRPC 客戶端函式庫，提供跨求解器（Fluent、Mechanical、LS-DYNA）的幾何匯入、表面／體積網格生成、包覆（Wrap）、尺寸控制與品質診斷能力。
- **強制一對一相容性**（`getting_started/index.html`）：**PyPrimeMesh client 版本必須與對應的 Ansys Prime Server 版本完全一對一匹配**。

| PyPrimeMesh 版本 | Ansys Prime Server 版本 | 支援 Python 版本 |
| :--- | :--- | :--- |
| `0.2.x` | `23.1.0` (2023 R1) | 3.7 – 3.11 |
| `0.3.x` | `23.1.1` (2023 R1 SP1) | 3.7 – 3.11 |
| `0.4.x` | `23.2.0` (2023 R2) | 3.8 – 3.11 |
| `0.5.x` | `24.1.0` (2024 R1) | 3.8 – 3.11 |
| `0.6.x` | `24.2.0` (2024 R2) | 3.8 – 3.11 |
| `0.7.x` | `25.1.0` (2025 R1) | 3.10 – 3.12 |
| `0.8.x` | `25.1.1` / `25.1.2` (2025 R1 SP1/SP2) | 3.10 – 3.12 |
| `0.9.x` | `25.2.0` (2025 R2) | 3.10 – 3.13 |
| `0.10.x` | `26.1.0` (2026 R1) | 3.10 – 3.13 |
| `0.11.x` | `27.1.0` (2027 R1) | **3.12 – 3.14** |

- **支援作業系統**：Windows 與 Linux（Docker 映像檔僅支援 **Linux 容器**，自 2025 R1 起支援建置）。

---

## 2. 核心依賴套件與安裝指令

### 本機安裝與授權需求（`getting_started/index.html`）
- **必要前置**：本機須安裝 **Ansys 2023 R1 或更新版本**以提供 Ansys Prime Server；CAD readers 為選用設定。
- **授權檢核順序**（依序取用第一個可用授權）：
  1. `CFD PrepPost`
  2. `CFD PrepPost Pro`
  3. `Mechanical Enterprise PrepPost`
  4. `Mechanical Enterprise`
  5. `Mechanical Pro`
  6. `Mechanical Premium`
  7. `Ansys LS-DYNA`

### 安裝指令
```bash
# PyPI 完整安裝（推薦）
pip install ansys-meshing-prime[all]

# 從原始碼安裝
git clone https://github.com/ansys/pyprimemesh
cd pyprimemesh
pip install -e .[all]

# 僅基礎客戶端
pip install -e .
```

### Linux Docker 啟動環境變數
```bash
export PYPRIMEMESH_LAUNCH_CONTAINER=1
export PYPRIMEMESH_IMAGE_TAG=<latest>
export ANSYSLMD_LICENSE_FILE=<valid license server>
# 映像檔來源（需授權存取 ghcr.io）
docker pull ghcr.io/ansys/prime:27.1.0
# 或以本機安裝自建
$AWP_ROOT271/commonfiles/CPython/3_13/linx64/Release/python/bin/python build_docker_linux.py $AWP_ROOT271
```

---

## 3. 最小可行程式碼範例 (MWE)

### MWE 1：高階 `lucid.Mesh` 工作流（混合彎管 Poly + Prism 網格，`user_guide/lucid.html`）
```python
from ansys.meshing import prime

with prime.launch_prime() as prime_client:
    model = prime_client.model

    mesh_util = prime.lucid.Mesh(model=model)
    mesh_util.read("mixing_elbow.scdoc")

    mesh_util.surface_mesh(min_size=5, max_size=20)
    mesh_util.volume_mesh(
        volume_fill_type=prime.VolumeFillType.POLY,
        prism_surface_expression="* !inlet !outlet",
        prism_layers=3,
    )

    mesh_util.create_zones_from_labels()
    mesh_util.write("mixing_elbow.cas")
```

### MWE 2：低階 `AutoMesh` 二階四面體 + 品質診斷（`user_guide/automesh.html`、`user_guide/mesh_diagnostics.html`）
```python
import ansys.meshing.prime as prime

with prime.launch_prime() as prime_client:
    model = prime_client.model
    cad_file = prime.examples.download_elbow_scdoc()
    prime.FileIO(model).import_cad(cad_file, prime.ImportCadParams(model))

    part = model.parts[0]
    automesh_params = prime.AutoMeshParams(
        model=model,
        max_size=1.0,
        volume_fill_type=prime.VolumeFillType.TET,
        tet=prime.TetParams(model=model, quadratic=True),
    )
    prime.AutoMesh(model).mesh(part_id=part.id, automesh_params=automesh_params)

    # 品質檢查（SKEWNESS 0 最佳、1 最差）
    search = prime.VolumeSearch(model=model)
    qual_res = search.get_volume_quality_summary(
        prime.VolumeQualitySummaryParams(
            model=model,
            cell_quality_measures=[prime.CellQualityMeasure.SKEWNESS],
            quality_limit=[0.95],
        )
    )
    print(qual_res)
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

### 核心資料結構（`user_guide/concepts.html`）
- `Model`（頂層容器） → `model.parts`（`Part` 清單）
  - **TopoEntities**（CAD 匯入產生）：`TopoNode`、`TopoEdge`、`TopoFace`、`TopoVolume`
  - **Zonelets**（網格匯入產生）：`EdgeZonelet`、`FaceZonelet`、`CellZonelet`
  - **Zones**：互斥群組（一個 entity 只能屬於一個 zone；匯出 Fluent `.msh`/`.cas` 時需設邊界條件）
  - **Labels**：**可重疊群組**（CAD Named Selections 匯入為 Label；匯出 Mechanical `.cdb` 時轉為 component）

| 呼叫鏈 | 輸入參數 | 回傳 / 效果 |
| :--- | :--- | :--- |
| `prime.launch_prime()` | 可選環境變數控管容器 | 回傳 `Client` 實例（支援 `with` context manager） |
| `Client.model` | 屬性 | 回傳頂層 `Model` |
| `prime.FileIO(model).import_cad(file_name, params)` | `ImportCadParams`（`cad_reader_route`、`append`、`part_creation_type`: `MODEL`/`ASSEMBLY`/`PART`/`BODY`、`cad_update_parameters`） | 匯入 CAD 幾何；五大路由：`PROGRAMCONTROLLED`、`NATIVE`（FMD/X_T/X_B/JT/PLMXML/STL）、`SPACECLAIM`、`DISCOVERY`、`WORKBENCH` |
| `prime.FileIO(model).read_pmdat(file_name, params)` / `write_pmdat(...)` | `.pmdat` 路徑、`FileReadParams` / `FileWriteParams` | 讀寫 Prime 原生資料檔（含幾何、網格、拓樸、控制、Labels、Zones） |
| `prime.FileIO(model).import_abaqus_inp(file_name, params)` | `ImportAbaqusParams` | FE2Ansys 匯入 Abaqus `.inp`（保留節點/元素/材料/接觸/載荷 JSON 摘要），可續轉 `export_mapdl_cdb()` 或 `export_lsdyna_keyword_file()` |
| `prime.FileIO(model).export_lsdyna_keyword_file(file_name, params)` | `ExportLSDynaKeywordFileParams`（`SEATBELT`/`DOORSLAM`、spot weld、附掛卡片） | **Beta**：匯出 LS-DYNA `.k` 檔（另支援 `import_fluent_case` / `import_fluent_meshing_meshes` / `import_mapdl_cdb` / `export_fluent_case` / `export_fluent_meshing_mesh` / `read_size_field` / `write_size_field` `.psf` / `import_fluent_meshing_size_field` `.sf`） |
| `prime.lucid.Mesh(model)` | `model` | 高階簡化 API，提供 `.read()`、`.surface_mesh()`、`.wrap()`、`.volume_mesh()`、`.create_zones_from_labels()`、`.write()` |
| `model.control_data.create_size_control(sizing_type)` | `SizingType`：`CURVATURE` / `PROXIMITY` / `HARD` / `SOFT` / `MESHED` / `BOI` | 建立尺寸控制；配合 `CurvatureSizingParams` / `ProximitySizingParams`（`elements_per_gap`、`ignore_orientation`、`ignore_self_proximity`）/ `BoiSizingParams` 等 |
| `prime.SizeField(model).compute_volumetric(control_ids, params)` | `VolumetricSizeFieldComputeParams` | 計算尺寸場；`SizeFieldType` 支援 `CONSTANT`、`VOLUMETRIC`、`GEODESIC`、`GEOMETRIC`、`MESHEDGEODESIC` |
| `prime.Surfer(model).mesh_topo_faces(...)` / `remesh_face_zonelets(...)` | `SurferParams`（`constant_size` / `size_field_type` / `generate_quads`） | 表面網格劃分或對既有 STL/wrap 面重劃網格 |
| `prime.Wrapper(model).wrap(wrapper_control_id, params)` | `WrapParams`（需先設 `LIVE`/`DEAD` `material_point_data`、`WrapperControl`、`FeatureExtraction`） | 針對漏縫/重疊幾何抽出水密包覆面；後續可接 `improve_quality()` 或 `patch_flow_regions()`（**Beta**） |
| `prime.Connect(model)` / `prime.Scaffolder(model, part_id)` | `JoinParams` / `IntersectParams` / `FuseParams`（`TRIMONESIDE` 等）/ `ScaffolderParams` | 區域連接（`intersect`/`stitch`/`join`/`fuse`/`merge_boundary_nodes`）與拓樸支架連接（`scaffold_topo_faces_and_beams`，常用 `absolute_dist_tol = 0.1 * element_size`） |
| `model.control_data.create_multi_zone_control()` | `MultiZoneSizingParams`、`set_volume_scope`/`set_surface_scope` | **Beta**：自動分解映射六面體區與自由區（須將 ID 填入 `AutoMeshParams.multi_zone_control_ids`） |
| `prime.VolumeSweeper(model)` | `MeshStackerParams`（`direction`、`max_offset_size`、`delete_base`） | 2.5D 堆疊掃掠流程：`create_base_face()` → `Surfer.mesh_topo_faces(..., generate_quads=True)` → `stack_base_face()` |
| `model.control_data.create_prism_control()` | 無 | 建立邊界層稜柱控制；`set_surface_scope()` / `set_volume_scope()` / `set_growth_params()` |
| `model.control_data.create_volume_control()` | 無 | 設定 `CellZoneletType.FLUID` 等區域類型 |
| `model.control_data.create_thin_volume_control()` | 無 | 在 source/target 表面間建立薄體積稜柱層（`ThinVolumeMeshParams(n_layers=...)`） |
| `prime.AutoMesh(model).mesh(part_id, automesh_params)` | `part.id`、`AutoMeshParams` | 執行體積網格劃分（`TET` / `POLY` 等） |
| `prime.SurfaceSearch(model).get_surface_diagnostic_summary(params)` | `SurfaceDiagnosticSummaryParams` | 檢查 duplicate faces、free/multi edges、self-intersections |
| `prime.SurfaceSearch(model).get_surface_quality_summary(params)` | `SurfaceQualitySummaryParams`（`SKEWNESS` / `ASPECTRATIO` / `ELEMENTQUALITY`） | 取得表面網格品質統計與失敗面數 |
| `prime.VolumeSearch(model).get_volume_quality_summary(params)` | `VolumeQualitySummaryParams`（另含 `FLUENTASPECTRATIO`） | 取得體積網格品質統計與失敗單元數 |
| `prime.VolumeMeshTool(model).improve_by_auto_node_move(part_id, cell_zonelets, boundary_zonelets, params)` | `AutoNodeMoveParams` | 自動節點微調改善品質 |
| `prime.VolumeMeshTool(model).check_mesh(part_id, params)` | `CheckMeshParams` | 檢查 `has_non_positive_volumes`、`has_non_positive_areas`、`has_invalid_shape`、`has_left_handed_faces` |
| `Part.get_summary(PartSummaryParams(...))` | `print_id`, `print_mesh` | 回傳 `n_tri_faces`、`n_tet_cells`、`n_poly_cells`、`n_cells` |

---

## 5. 限制、已知坑點或與 IronPython/ACT/SpaceClaim 的差異

1. **Client-Server 嚴格一對一版本綁定**：`0.10.x` 只能連 `26.1.0`、`0.11.x` 只能連 `27.1.0`，不可混用跨版 Server。
2. **Docker WSL/NUMA 限制**：Ansys Prime Server 依賴 Intel MPI，而 Intel MPI 需要 **NUMA** 支援。官方**不建議**在缺乏 NUMA 支援的預設 Windows WSL Docker Desktop 中運行 Prime Server Linux 容器，亦**不支援建置 Windows Docker 映像檔**。
3. **重疊面（Overlapping Faces）陷阱**：`AutoMesh.mesh()` 前必須確認有效封閉表面網格；同一個 `Part` 內若有重疊網格面會因重複節點導致失敗。若相鄰體積間需保留不連續重疊面，應放置於**不同 Part**。
4. **ThinVolumeControl 嚴格拓樸限制**（`user_guide/automesh.html`）：
   - 僅能套用於**已生成表面網格**的區域。
   - source 與 target 不可相同；`n_layers > 0`；source 不可作為後續 control 的 target；target 不可相鄰已有 cell 的區域。
5. **CAD 路由、格式轉換與 Beta API 限制**（`user_guide/fileio.html`, `connections.html`, `multizone.html`, `stacker.html`, `01_bracket_scaffold.html`）：
   - `SpaceClaim` 與 `Discovery` CAD reader 路由**僅支援 Windows**；欲保留 **shared topology** 或 **patterned named selections** 必須使用 `Workbench` 路由。
   - **Beta API 標示**：`FileIO.export_lsdyna_keyword_file()`、`Wrapper.patch_flow_regions()`、`MultiZoneControl` 均為 Beta，未來簽名或行為可能變動。
   - **`Connect` 與 `Scaffolder` 限制**：`Connect` 僅支援合理品質的 computational mesh（**不支援極端尺寸差的 STL faceted geometry**）且僅支援**三角形面**；`Scaffolder` **不可跨多個 Part 共享拓樸連接**（須先 `merge_parts`）。
   - **`VolumeSweeper` 限制**：僅適用 **2.5D** 模型，且 `TopoVolume` 在呼叫 `create_base_face()` 前**不可已有已網格化的 `TopoFace`**。
   - **匯出行為差異**：匯出 Fluent `.cas`/`.msh` 會自動移除拓樸並合併未分區 zonelets；匯出 MAPDL `.cdb` 時，若標註（Label）的實體未屬於任何 zone，會觸發 `PrimeRuntimeWarning` 而略過轉為 element component（須另設 `label_export_params`）。
6. **與 Mechanical Mesh / ACT（`Ansys_Mesh_課程心得.docx`）的互補與差異**：
   - **概念對應**：課程中 Mechanical 的 `Element Quality`（0 最差–1 最佳）、`Aspect Ratio`、`Skewness`、`Error Limits`、`Quality Worksheet` 與 PyPrimeMesh 的 `FaceQualityMeasure` / `CellQualityMeasure` 及 `SurfaceSearch` / `VolumeSearch` 直接對應；`Named Selection` 在 Prime 中轉為可重疊的 **Label**（匯出 `.cdb` 時轉回 component）。
   - **前處理流程自動化**：課程指出很多網格問題根源在幾何（小圓角/碎面需透過 Feature Detection、Virtual Topology 簡化），並建議將品質門檻納入代理模型（Surrogate / PINN）資料集篩選；PyPrimeMesh 適合在無 GUI 的 CPython/HPC 批次管線中以 `get_volume_quality_summary()` 自動量化把關。
   - **執行環境差異**：Mechanical/SpaceClaim 內嵌 ACT 腳本受限於 IronPython 2.7 與 GUI session，而 PyPrimeMesh 運行於 CPython 3.12–3.14，透過 gRPC 驅動獨立伺服器並支援平行/分散式網格生成。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 尚未深入的子連結（`[待爬]`）
- 本檔案 Phase 2 列管之 `[待爬]` 核心子連結已於本次續爬全數讀畢。

### 已追蹤連結狀態表

| 層級 | URL | 狀態 | 備註 |
| :--- | :--- | :--- | :--- |
| L0 | `https://prime.docs.pyansys.com/version/stable/` | `[已讀]` | 版本 0.11.1，HTTP 200 |
| L1 | `https://prime.docs.pyansys.com/version/stable/_sources/index.rst.txt` | `[已讀]` | 專案簡介、特性與快速範例 |
| L1 | `https://prime.docs.pyansys.com/version/stable/getting_started/index.html` | `[已讀]` | 相容性表、授權順序、Docker/NUMA 限制 |
| L1 | `https://prime.docs.pyansys.com/version/stable/user_guide/index.html` | `[已讀]` | `launch_prime()` 總覽 |
| L1 | `https://prime.docs.pyansys.com/version/stable/api/index.html` | `[已讀]` | 四大子模組索引 |
| L1 | `https://prime.docs.pyansys.com/version/stable/examples/index.html` | `[已讀]` | 範例清單（含 PyGeometry 匯入與 PCB 等） |
| L2 | `https://prime.docs.pyansys.com/version/stable/user_guide/concepts.html` | `[已讀]` | `Model`/`Part`/`TopoEntities`/`Zonelets`/`Zones`/`Labels` |
| L2 | `https://prime.docs.pyansys.com/version/stable/user_guide/lucid.html` | `[已讀]` | `lucid.Mesh` 高階工作流 |
| L2 | `https://prime.docs.pyansys.com/version/stable/user_guide/fileio.html` | `[已讀]` | 5 大 CAD 路由、參數化更新、PartCreationType、求解器格式表 |
| L2 | `https://prime.docs.pyansys.com/version/stable/user_guide/solver_translation.html` | `[已讀]` | FE2Ansys Abaqus INP → MAPDL CDB / LS-DYNA K 支援關鍵字表 |
| L2 | `https://prime.docs.pyansys.com/version/stable/user_guide/wrapper.html` | `[已讀]` | Surface Wrapping 流程與 `patch_flow_regions` (Beta) |
| L2 | `https://prime.docs.pyansys.com/version/stable/user_guide/surfer.html` | `[已讀]` | `Surfer.mesh_topo_faces` 與 `remesh_face_zonelets` |
| L2 | `https://prime.docs.pyansys.com/version/stable/user_guide/multizone.html` | `[已讀]` | `MultiZoneControl` (Beta) 與 `AutoMeshParams` 整合 |
| L2 | `https://prime.docs.pyansys.com/version/stable/user_guide/stacker.html` | `[已讀]` | `VolumeSweeper` 2.5D 堆疊流程 |
| L2 | `https://prime.docs.pyansys.com/version/stable/user_guide/sizing.html` | `[已讀]` | 6 種 `SizingType` 與 5 種 `SizeFieldType` |
| L2 | `https://prime.docs.pyansys.com/version/stable/user_guide/connections.html` | `[已讀]` | `Connect`（join/intersect/fuse 等）與 `Scaffolder` |
| L2 | `https://prime.docs.pyansys.com/version/stable/user_guide/automesh.html` | `[已讀]` | `AutoMesh`、`PrismControl`、`VolumeControl`、`ThinVolumeControl` |
| L2 | `https://prime.docs.pyansys.com/version/stable/user_guide/mesh_diagnostics.html` | `[已讀]` | `SurfaceSearch`/`VolumeSearch`/`VolumeMeshTool` |
| L2 | `https://prime.docs.pyansys.com/version/stable/examples/gallery_examples/gallery/00_lucid_file_IO.html` | `[已讀]` | FMD→pmdat/cdb/cas 轉換與 Zone/Label 差異驗證 |
| L2 | `https://prime.docs.pyansys.com/version/stable/examples/gallery_examples/gallery/01_bracket_scaffold.html` | `[已讀]` | 中面支架 `Scaffolder` + 四邊形網格 + `.cdb` 匯出警告 |
| L2 | `https://prime.docs.pyansys.com/version/stable/api/_autosummary/ansys.meshing.prime.lucid.html` | `[已讀]` | 子模組索引頁（455 chars） |
| L2 | `https://prime.docs.pyansys.com/version/stable/api/_autosummary/ansys.meshing.prime.Client.html` | `[已讀]` | Client API 頁 |
| L2 | `https://prime.docs.pyansys.com/version/stable/user_guide/launch_prime.html` | `[略過-非核心]` | 已抓檔未細摘 |
| L2 | `https://prime.docs.pyansys.com/version/stable/user_guide/logging.html` | `[略過-非核心]` | 已抓檔 |
| L2 | `https://prime.docs.pyansys.com/version/stable/user_guide/graphics.html` | `[略過-非核心]` | 已抓檔 |
| L2 | `https://prime.docs.pyansys.com/version/stable/user_guide/iga.html` | `[略過-非核心]` | 已抓檔 |
| L2 | `https://prime.docs.pyansys.com/version/stable/user_guide/matchmorph.html` | `[略過-非核心]` | 已抓檔 |
| L2 | `https://prime.docs.pyansys.com/version/stable/user_guide/expressions.html` | `[略過-非核心]` | 已抓檔 |
