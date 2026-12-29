# PyACP (`ansys-acp-core`)

> 來源：`https://acp.docs.pyansys.com/version/stable/`

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PyACP（套件名稱 `ansys-acp-core`，模組路徑 `ansys.acp.core`）
- **定位**：透過 Python 介面存取 Ansys Composite PrepPost (ACP) 的連續纖維複合材料結構建模、分析與最佳化功能（經由 gRPC Server 通訊）。
- **適用 ANSYS 版本**：
  - **Ansys Composite PrepPost (ACP) 2024 R2 或以上**。
  - **2025 R1** 為 ACP gRPC Server 首個完整發行版（支援幾乎所有 ACP 功能，並新增 `SolidModel`、`ImportedSolidModel`、`LayupMappingObject`、`FieldDefinition`、`SamplingPoint`、`SectionCut` 等樹狀物件）。
  - **2025 R2** 新增 `SolidModel.interface_layers`、`LookUpTable3D.rosette`、`Model.force_disable_result_extrapolation`、`ModelElementalData.price` 及 solid model 感測器 scoping。
  - **2027 R1** 新增 `HDF5CompositeCAEImport`、`WindingWizard`、`ButtJointSequence` 新屬性與 `MMKMS` (mm, kg, ms) 單位制。
  - **安全建議（Service Pack）**：官方強烈建議使用 `2024 R2 SP5`、`2025 R1 SP4`、`2025 R2 SP3` 或更新版本（預設將 gRPC 限制於本機 `127.0.0.1` 且僅限啟動使用者連線；較舊版本僅支援無加密/無驗證的 `INSECURE` 傳輸模式）。
- **Python 版本相容性**：Python `3.11`、`3.12`、`3.13` 或 `3.14`。

## 2. 核心依賴套件與安裝指令

- **安裝指令**：
  ```bash
  pip install ansys-acp-core[all]
  ```
- **工作流整合相關套件（依官方 Workflow Examples 明載）**：
  - `ansys.mapdl.core`（PyMAPDL 工作流）
  - `ansys.mechanical.core`（PyMechanical shell/solid 工作流，僅限 Windows 遠端 session）
  - `ansys.dpf.composites`（複合材料失效後處理；舊版 `get_composite_post_processing_files` 已移除）
  - `pyvista`（網格與方向場視覺化，透過 `.to_pyvista()` / `get_directions_plotter()`）
- 官方建議於 virtual environment（虛擬環境）中安裝。

## 3. 最小可行程式碼範例 (MWE)

以下範例萃取自官方 Getting Started 頁面：

```python
import pathlib
import tempfile
import ansys.acp.core as pyacp
from ansys.acp.core.extras import ExampleKeys, get_example_file

# 準備範例輸入檔
tempdir = tempfile.TemporaryDirectory()
WORKING_DIR = pathlib.Path(tempdir.name)
plate_cdb_path = get_example_file(ExampleKeys.MINIMAL_PLATE_CDB, WORKING_DIR)

# 啟動背景 ACP gRPC server 並建立連線
acp = pyacp.launch_acp()

# 匯入 CDB 模型（Windows 路徑請使用 raw string r"..." 或雙反斜線）
plate_cdb_model = acp.import_model(
    plate_cdb_path,
    format="ansys:cdb",
    unit_system=pyacp.UnitSystemType.MPA,
)

# 命名材料並建立 Fabric、OSS、ModelingGroup 與 ModelingPly
plate_cdb_model.materials["2"].name = "Carbon Woven"
fabric = plate_cdb_model.create_fabric(name="Carbon Woven 0.2mm", thickness=0.2)
oss = plate_cdb_model.create_oriented_selection_set(
    name="OSS",
    orientation_direction=(-0.0, 1.0, 0.0),
    element_sets=[plate_cdb_model.element_sets["All_Elements"]],
    rosettes=[plate_cdb_model.rosettes["12"]],
)
modeling_group = plate_cdb_model.create_modeling_group(name="Modeling Group 1")
modeling_ply = modeling_group.create_modeling_ply(name="Ply 1", ply_angle=10.0)

fabric.material = plate_cdb_model.materials["Carbon Woven"]
modeling_ply.ply_material = fabric
modeling_ply.oriented_selection_sets = [oss]

# Lay-up 不會自動更新，必須顯式呼叫 update()
plate_cdb_model.update()

# 視覺化
plate_cdb_model.mesh.to_pyvista().plot(show_edges=True)
modeling_ply.elemental_data.thickness.get_pyvista_mesh(mesh=plate_cdb_model.mesh).plot()
plotter = pyacp.get_directions_plotter(
    model=plate_cdb_model, components=[modeling_ply.elemental_data.fiber_direction]
)
plotter.show()
```

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 階段 | 呼叫鏈 | 輸入 / 參數 | 輸出 / 副作用 |
| :--- | :--- | :--- | :--- |
| 啟動 Server | `pyacp.launch_acp(config=None, launch_mode=None, timeout=30.0, auto_transfer_files=True)` | `config`: `DirectLaunchConfig \| DockerComposeLaunchConfig \| ConnectLaunchConfig \| ConnectLocalLaunchConfig \| None`；`launch_mode`: `direct` / `docker_compose` / `connect` | 回傳 `ACPInstance`（不可直接實例化 `ACPInstance`） |
| 檔案/實例管理 | `ACPInstance.import_model(path, *, name, format, unit_system)` | `path`: 本地路徑（如 `.acph5`、`.cdb`、`.dat`、`.h5`）；`format`: `ansys:cdb` / `ansys:dat` / `ansys:h5` | 回傳 `Model` |
| 伺服器生命週期 | `ACPInstance.check(timeout)` / `wait(timeout)` / `start()` / `stop()` / `restart()` / `clear()` | `timeout`: float | 管理 ACP server 與關閉所有模型 |
| 檔案上下傳 | `ACPInstance.upload_file(local_path)` / `download_file(remote_path, ...)` | 本地/遠端路徑 | 傳輸檔案（`auto_transfer_files=True` 時自動處理） |
| 建立複合模型物件 | `Model.create_material(...)` → `create_fabric(...)` → `create_rosette(...)` → `create_oriented_selection_set(...)` → `create_modeling_group(...)` → `create_modeling_ply(...)` | 材料常數 (`ConstantEngineeringConstants`, `ConstantStrainLimits`)、厚度、元素集、rosette、角度 | 建立 ACP Feature Tree 物件 |
| 模型更新與匯出 | `Model.update()` → `Model.save()` / `Model.export_analysis_model()` / `Model.export_shell_composite_definitions()` / `Model.export_materials()` / `Model.export_hdf5_composite_cae()` | 輸出路徑或設定 | 更新 lay-up 計算並輸出 downstream 分析檔 |
| Mechanical 整合輔助 | `ansys.acp.core.mechanical_integration_helpers`：`export_mesh_for_acp(mechanical=..., path=...)`、`import_acp_mesh_from_cdb(mechanical=..., mechanical_unit_system_name=..., cdb_path=..., check_valid_blocked_cdb_file=False)`、`get_mechanical_unit_system_name(model.unit_system)`、`import_acp_composite_definitions(mechanical=..., path=...)` | PyMechanical 實例、單位制名稱、`.cdb` / `.h5` 路徑 | 匯出/匯入網格與複合定義（實驗性；`05-pymechanical-to-cdb-workflow` 改走 MAPDL CDB 可避開整合限制） |
| 樹狀物件複製 | `obj.clone(*, unlink=...)` → `cloned.store(parent=target_parent)` | 目標父節點（如 `ModelingPly` 的 parent 須為 `ModelingGroup`） | 建立未儲存副本並掛載至同模型或其他模型 |
| `ModelingGroup`（24.2+） | `create_modeling_ply(...)` / `create_butt_joint_sequence(...)` / `create_interface_layer(...)`；屬性：`modeling_plies`, `butt_joint_sequences`, `interface_layers`, `elemental_data`, `nodal_data`, `mesh`, `shell_mesh` | `name='ModelingGroup'` | 管理鋪層群組與其子物件 |
| `ModelingPly`（24.2+） | 建構參數：`ply_material`, `oriented_selection_sets`, `ply_angle`, `number_of_layers`, `active`, `global_ply_nr`, `selection_rules`, `draping_type` (`draping_seed_point`, `auto_draping_direction`, `draping_mesh_size`, `draping_thickness_correction`, `draping_angle_1_field`, `draping_angle_2_field`), `thickness_type` (`NOMINAL` / `FROM_GEOMETRY` / `FROM_TABLE`), `taper_edges`；方法：`add_selection_rule()`, `add_taper_edge()`, `clone()`, `delete()`, `store()` | 材料、OSS、角度、鋪覆與厚度欄位 | 定義單一建模鋪層（唯讀子層為 `ProductionPly` → `AnalysisPly`） |
| `SolidModel`（25.1+） | 建構參數：`element_sets`, `extrusion_method` (`analysis_ply_wise` / `SPECIFY_THICKNESS` / `MATERIAL_WISE` / `SANDWICH_WISE` / `USER_DEFINED`), `max_element_thickness`, `ply_group_pointers`, `offset_direction_type` (`SHELL_NORMAL` / `SURFACE_NORMAL`), `skip_elements_without_plies`, `drop_off_material`, `cut_off_material`, `delete_bad_elements`, `warping_limit`, `minimum_volume`, `drop_off_settings`, `export_settings`；方法：`create_cut_off_geometry()`, `create_extrusion_guide()`, `create_snap_to_geometry()`, `export(path, *, format)`, `export_skin(path, *, format)` | 殼層元素集與擠出設定 | 由殼層 lay-up 擠出實體複合模型（`.cdb` / `.h5`） |
| `ImportedSolidModel`（25.1+） | 建構參數：`format` (`'ansys:cdb'`), `unit_system` (`'from_file'`), `external_path`, `delete_bad_elements`, `warping_limit`, `minimum_volume`, `cut_off_material`, `export_settings`；方法：`import_initial_mesh()`, `refresh(path[, format])`, `create_cut_off_geometry()`, `create_layup_mapping_object()`, `export()`, `export_skin()` | 外部實體網格檔與單位制 | 匯入既有實體網格並建立 lay-up mapping |
| 模型檢視工具 | `pyacp.print_model(model, show_lines=True, label_by_id=True)` / `pyacp.extras.feature_tree.print_feature_tree(show_lines=True)` / `pyacp.get_directions_plotter(model=..., mesh=..., components=[...], length_factor=10., culling_factor=10)` | `Model`、可選作用域 `mesh`、方向資料元件；印出模型樹或回傳 PyVista plotter |
| 遞迴複製工具 | `pyacp.recursive_copy(source_objects=[...], parent_mapping={orig_parent: new_parent}, linked_object_handling="keep" \| "discard" \| "copy")` | 回傳 `{source_obj: target_obj}` dict；支援同模型或跨模型複製（跨模型禁 `"keep"`，且兩模型須同單位制） |
| 啟動與傳輸配置 | `ansys-launcher configure ACP [direct\|docker_compose\|connect\|connect_local]`；執行期以 `DirectLaunchConfig` / `DockerComposeLaunchConfig` / `ConnectLaunchConfig` / `ConnectLocalLaunchConfig` 搭配 `transport_mode`（`uds`/`wnua`/`mtls`/`insecure`） | Linux `direct` 預設 `UDS`（`$HOME/.conn`）、Windows `direct` 預設 `WNUA`；`docker_compose`/`connect`/`connect_local` 預設 `mTLS`（`server.key`/`server.crt`/`ca.crt` 或 `client.key`/`client.crt`/`ca.crt`） |
| 檔案管理模式 | `launch_acp(auto_transfer_files=True)`（預設自動上下傳） vs `False`（手動 `acp.upload_file(local_path)` → `PurePosixPath`、`acp.download_file(remote_path, local_path)`） | 本地 `direct` 模式兩者行為相同（只要啟動後未變更 cwd） |
| 幾何與場量視覺化 | `model.mesh.to_pyvista().plot()`、`obj.elemental_data.thickness.get_pyvista_mesh(mesh=...)`、`obj.nodal_data.ply_offset.get_pyvista_glyphs(mesh=..., scaling_factor=..., culling_factor=...)`、`cad_geometry.visualization_mesh.to_pyvista()` | 回傳 PyVista `UnstructuredGrid` / `PolyData` / glyph，可組合於 `pyvista.Plotter()` |

### Feature Tree 核心階層（依官方 `feature_tree.html`）

`Model` 底下可存取與建立之主要節點包含：`HDF5CompositeCAEImport`、`WindingWizard`、`Material`、`Fabric`、`Stackup`、`SubLaminate`、`ElementSet`、`EdgeSet`、`CADGeometry`（唯讀 `CADComponent`）、`VirtualGeometry`、`Rosette`、`LookUpTable1D` / `LookUpTable3D`（含 Column）、8 種 `SelectionRule`（`Parallel` / `Cylindrical` / `Spherical` / `Tube` / `CutOff` / `Geometrical` / `VariableOffset` / `Boolean`）、`OrientedSelectionSet`、`ModelingGroup`（`ModelingPly` → `ProductionPly` → `AnalysisPly`、`InterfaceLayer`、`ButtJointSequence`）、`ImportedModelingGroup`、`SamplingPoint`、`SectionCut`、`SolidModel`（`ExtrusionGuide`、`SnapToGeometry`、`CutOffGeometry`、唯讀 `SolidElementSet` / `AnalysisPly` / `InterfaceLayer`）、`ImportedSolidModel`（`LayupMappingObject`、`CutOffGeometry`）、`Sensor`、`FieldDefinition`。

## 5. 限制、已知坑點或與 IronPython/ACT 的差異

- **無法連線至既有 ACP GUI**：`launch_acp()` 只在背景啟動 ACP gRPC server，不支援直接 attach 到已開啟的 ACP GUI。
- **Field definitions 限制**：目前僅透過 (Py)Mechanical 支援；PyACP → (Py)MAPDL 工作流會忽略 field definitions。
- **材料屬性編輯限制**：
  - Variable material properties 可讀取但**無法編輯**。
  - Thermal expansion coefficients 無法讀取或編輯（但若原本存在於材料定義中，會傳遞至下游分析）。
  - PyACP → PyMAPDL 工作流尚未完整支援 variable materials。
- **PyACP → PyMechanical 工作流為實驗性（Experimental）**：
  - **僅支援 Windows**，且必須使用 **remote（非 embedded）** PyMechanical session。
  - 一次僅支援單一 ACP shell 或 solid model。
  - ACP 中定義的 Named Selections 不會自動轉移至 PyMechanical。
  - `ansys.acp.core.mechanical_integration_helpers` 未來可能在 PyMechanical 直接支援後變更或移除。
- **視覺化與結果限制**：
  - 尚不支援 imported plies 的視覺化與網格資料。
  - 無法視覺化 Section cuts。
  - 無法取得 Sampling point analysis data。
  - 無法取得 Imported solid model mapping statistics。
- **CDB 匯出遺失單位制**：由 Mechanical / MAPDL 匯出 `.cdb` 時單位制資訊會遺失，呼叫 `acp.import_model(..., format="ansys:cdb", unit_system=...)` 時**必須顯式指定 `unit_system`**（如 `MKS`、`MPA`）。
- **PyMAPDL 與 PyMechanical 最大 IRF 差異原因**：`05-pymechanical-to-cdb-workflow` 指出 ACP 匯出 CDB 時會設定 **`ERESX,NO`**，停用積分點至節點的結果外插，因此兩條工作流之最大 IRF 會不同；該 CDB 工作流同時**不受 PyACP→PyMechanical 實驗性整合限制**。
- **Python 互動式主控台縮排陷阱**：`01-optimizing-ply-angles.html` 提醒 Python 3.13 以前的預設互動式主控台不允許縮排程式碼內含空行，貼上範例時須改用 Jupyter / IPython 或直接執行 `.py`。
- **Lay-up 更新不會自動觸發**：必須手動呼叫 `model.update()`，否則 ply thickness 與 fiber direction 等 elemental/nodal data 不會產生。
- **Windows 路徑跳脫陷阱**：必須使用 `r"path\to\file"` 或雙反斜線 `\\`。
- **安全性警示**：`launch_acp()` 的 `direct` 模式可指定執行檔與 stdout/stderr 路徑；`docker_compose` 可指定容器；`upload_file()` / `download_file()` 不驗證內容與路徑，不可直接暴露給未受信任的輸入。
- **與 IronPython/ACT 的差異**：PyACP 運行於外部 CPython `3.11–3.14` 並透過 gRPC 操作 ACP Server；若在 PyACP workflow 中呼叫 `mechanical.run_python_script(...)`，該內嵌字串仍在 Mechanical 的 **IronPython 2.7** 環境中執行（官方 `03-pymechanical-shell-workflow.html` 明確標示此差異）。
- **CDB / DAT 輸入檔與材料鎖定規則**（`create_input_file.html`）：
  - `Model.export_analysis_model()` 僅在輸入檔為 **CDB / DAT** 時可用；若輸入為 Mechanical HDF5 transfer file（`"ansys::h5"`），須改匯出 HDF5 Composite CAE 或 PyMechanical transfer 格式。
  - 若 CDB/DAT 內材料含 `UVID`（Mechanical 匯出之 `.dat` 預設皆含 `UVID`），匯入 PyACP 後會呈現 **locked（不可編輯）**；無 `UVID` 的材料則會在匯入時複製一份供 PyACP 使用，原始材料不變。
  - Mechanical 匯入的模型必含一個名為 `1` 的 dummy material。
- **`recursive_copy()` 跨模型與唯讀子物件規則**（`copy_objects.html`）：
  - `ProductionPly` 與 `AnalysisPly` 為唯讀自動生成物件，不會被複製；複製後須呼叫 `model.update()` 才會重新產生。
  - 跨模型複製時 **不可使用 `linked_object_handling="keep"`**（僅支援 `"discard"` / `"copy"`），且兩模型 `unit_system` 必須一致；欲跳過特定連結物件的複製，可將其（及對應目標物件）放入 `parent_mapping`。
- **檔案傳輸例外**（`file_management.html`）：即使 `auto_transfer_files=True`，`CADGeometry.external_path` 與 `ImportedSolidModel.external_path` 仍指向 **server 端路徑**；改用 `.refresh()` 方法可自動上傳本地檔案。
- **在 ACP GUI 檢視結果**（`view_model_in_acp_gui.html`）：腳本結尾呼叫 `model.save()`，再於 ACP GUI 透過 `File > Open` 開啟或右鍵 `Reload Model`。
- **mTLS 遠端連線必設項**（`launch_configuration.html`）：遠端連線除了 `transport_mode="mtls"` 與憑證（`ANSYS_GRPC_CERTIFICATES` 或 `certs_dir`）外，還須顯式設定 `allow_remote_host=True` 與 `host`。
- **0.4.0 破壞性變更 / 棄用**：
  - 移除 `PuckMaterialType.IGNORED`（請改設 `Material.puck_constants = None`）。
  - `SectionCut.tolerance` → `minimum_segment_length`（0.5.0 起會拋例外）。
  - `Model.import_hdf5_composite_cae()` 已棄用（2027R1+ 改用 `HDF5CompositeCAEImport` tree object）。
  - Beta 時期的 `ACPWorkflow`、`get_composite_post_processing_files` 已移除；`ACP` 更名為 `ACPInstance`。

## 6. 尚未深入的子連結清單（`[待爬]`）與已追蹤連結狀態表

### 已追蹤連結狀態表

| URL | 標籤 | 狀態 |
| :--- | :--- | :--- |
| `https://acp.docs.pyansys.com/version/stable/` | Home (PyACP Index) | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/getting_started.html` | Getting started | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/user_guide/index.html` | User guide | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/api/index.html` | API reference | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/examples/index.html` | Examples | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/user_guide/compatibility.html` | Compatibility | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/user_guide/security_considerations.html` | Security considerations | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/api/_autosummary/ansys.acp.core.launch_acp.html` | API: `launch_acp` | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/api/_autosummary/ansys.acp.core.ACPInstance.html` | API: `ACPInstance` | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/api/_autosummary/ansys.acp.core.Model.html` | API: `Model` | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/examples/modeling_features/020-solid_model.html` | Example: Solid Model | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/examples/workflows/01-pymapdl-workflow.html` | Example: PyMAPDL workflow | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/examples/workflows/03-pymechanical-shell-workflow.html` | Example: PyMechanical shell workflow | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/user_guide/howto/index.html` | How-to guides index | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/user_guide/concepts/feature_tree.html` | Concept: Feature tree | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/examples/workflows/02-advanced-pymapdl-workflow.html` | Example: Advanced PyMAPDL workflow | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/examples/workflows/04-pymechanical-solid-workflow.html` | Example: PyMechanical solid workflow | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/examples/workflows/05-pymechanical-to-cdb-workflow.html` | Example: PyMechanical to CDB shell workflow | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/examples/workflows/06-cdb-to-pymechanical-workflow.html` | Example: CDB to PyMechanical shell workflow | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/examples/use_cases/01-optimizing-ply-angles.html` | Example: Optimizing ply angles | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/api/_autosummary/ansys.acp.core.ModelingGroup.html` | API: `ModelingGroup` | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/api/_autosummary/ansys.acp.core.ModelingPly.html` | API: `ModelingPly` | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/api/_autosummary/ansys.acp.core.SolidModel.html` | API: `SolidModel` | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/api/_autosummary/ansys.acp.core.ImportedSolidModel.html` | API: `ImportedSolidModel` | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/user_guide/howto/create_input_file.html` | Create CDB / Mechanical HDF5 transfer file | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/user_guide/howto/visualize_model.html` | Visualize mesh/directions/solid model | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/user_guide/howto/view_model_in_acp_gui.html` | View model in ACP GUI | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/user_guide/howto/copy_objects.html` | Copy tree objects | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/user_guide/howto/file_management.html` | Auto-transfer vs manual file management | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/user_guide/howto/launch_configuration.html` | Launch mode & gRPC transport mode | `[已讀]` |
| `https://acp.docs.pyansys.com/version/stable/contributing.html` | Contribute | `[略過-非核心]` |
| `https://github.com/ansys/pyacp` | GitHub | `[略過-非核心]` |

### 尚未深入的子連結清單

- （已全部清零，無剩餘 `[待爬]` 項目）
