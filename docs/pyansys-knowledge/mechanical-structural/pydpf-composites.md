# PyDPF - Composites

> 官方文件入口：`https://composites.dpf.docs.pyansys.com/version/stable`

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **套件名稱**：`ansys-dpf-composites`（模組匯入路徑 `ansys.dpf.composites`）
- **定位**：建立在 Ansys DPF 與 DPF Composites plugin 之上的複合材料結構後處理套件，支援短纖（short fiber）與疊層複合材料（layered shell / solid elements）、均質元素（homogeneous elements）及自訂破壞準則。
- **適用 ANSYS 版本與官方相容表**（取自 `intro.html` Compatibility 區段）：

| DPF Server 版本（Ansys 版本） | `ansys-dpf-composites` 版本 |
| --- | --- |
| 2027.1（Ansys 2027 R1） | `0.3.0` 及以上 |
| 7.0 – 11.0（Ansys 2024 R1 pre0 – 2026 R1） | `0.3.0` 及以上 |
| 6.1 / 6.2（Ansys 2023 R2 pre1 / 2023 R2） | `0.2.0` 與 `0.3` |
| 6.0（Ansys 2023 R2 pre0） | 不支援（未內含 composites plugin） |
| 5.0（Ansys 2023 R1） | `0.1.0` |

  *（註：`intro.html` 安裝範例文字同時出現 `0.1.0` 與指令 `==0.3.0` 之描述落差，實際對應請以上表為準。）*
- **最小輸入需求**：
  - 必要：MAPDL 求解結果檔（`.rst`）與 Engineering Data 產生的材料檔（MATML）。
  - 選用：ACP lay-up definition 檔（進階操作必要）。
- **Assembly（多複合材料定義檔）行為差異**：
  - **DPF Server 7.0（Ansys 2024 R1）以上**：可如單一 ACP 模型一樣直接後處理完整 assembly。
  - **DPF Server 7.0 之前**：會產生獨立的 meshes 與 lay-up operators（由 `CompositeInfo` 包裝），相關函數必須傳入正確的 `composite_definition_label`。

---

## 2. 核心依賴套件與安裝指令

- **標準安裝**：
  ```bash
  pip install ansys-dpf-composites
  ```
- **含官方範例選用依賴**：
  ```bash
  pip install ansys-dpf-composites[examples]
  ```
- **指定版本安裝範例**：
  ```bash
  pip install ansys-dpf-composites==0.3.0
  ```

---

## 3. 最小可行程式碼範例 (MWE)

以下擷取自官方 `examples/gallery_examples/001_failure_operator_example.html`（組合破壞準則評估）：

```python
from ansys.dpf.composites.composite_model import CompositeModel, CompositeScope
from ansys.dpf.composites.constants import FailureOutput
from ansys.dpf.composites.example_helper import get_continuous_fiber_example_files
from ansys.dpf.composites.failure_criteria import (
    CombinedFailureCriterion,
    CoreFailureCriterion,
    MaxStrainCriterion,
    MaxStressCriterion,
    VonMisesCriterion,
)
from ansys.dpf.composites.server_helpers import connect_to_or_start_server

# 1. 連線或啟動 DPF server
server = connect_to_or_start_server()
composite_files_on_server = get_continuous_fiber_example_files(server, "shell")

# 2. 建立組合破壞準則
combined_fc = CombinedFailureCriterion(
    name="failure of all materials",
    failure_criteria=[
        MaxStrainCriterion(),
        MaxStressCriterion(),
        CoreFailureCriterion(),
        VonMisesCriterion(vme=True, vms=False),
    ],
)

# 3. 初始化 CompositeModel 並評估全模型破壞指標
composite_model = CompositeModel(composite_files_on_server, server)
output_all_elements = composite_model.evaluate_failure_criteria(
    combined_criterion=combined_fc,
)
irf_field = output_all_elements.get_field({"failure_label": FailureOutput.FAILURE_VALUE})
irf_field.plot()
```

*若為本機 Workbench 專案，使用 `ansys.dpf.composites.data_sources.get_composite_files_from_workbench_result_folder(folder)` 取代範例下載 helper。*

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 呼叫鏈 | Input | Output / 行為 |
| --- | --- | --- |
| `connect_to_or_start_server()` | 可選 server 連線設定 | 回傳 DPF `BaseServer` 實例 |
| `get_composite_files_from_workbench_result_folder(folder)` | Mechanical Solution 的 `Open Solver Files Directory` 路徑 | 回傳 `ContinuousFiberCompositesFiles` |
| `CompositeModel(composite_files, server, default_unit_system=None)` | `ContinuousFiberCompositesFiles`, `BaseServer`, 可選單位系統（純 MAPDL 結果檔無單位時使用） | 初始化多個 provider 與 lay-up 資訊並回傳 `CompositeModel` |
| `CompositeModel.evaluate_failure_criteria(combined_criterion=..., composite_scope=...)` | `CombinedFailureCriterion`, 可選 `CompositeScope` | 回傳包含 `FAILURE_VALUE` 與 failure mode 的 `FieldsContainer` |
| `CompositeModel.get_sampling_point(combined_criterion=..., element_id=...)` | 位置/元素資訊 | 回傳 `SamplingPoint`，支援 `get_result_plots(strain_components=[], core_scale_factor=..., spots=[Spot.BOTTOM, Spot.TOP], show_failure_modes=True)`、`get_polar_plot(["E1", "G12"])`、`add_results_to_plot(...)`、`add_ply_sequence_to_plot(...)`；可改設 `sampling_point.element_id` 切換元素 |
| `CompositeModel.add_interlaminar_normal_stresses(...)` | stress `FieldsContainer` | 於應力場加入層間正應力 |
| `CompositeModel.composite_definition_labels()` / `get_all_layered_element_ids_for_composite_definition_label(...)` | `composite_definition_label` | 用於 DPF < 7.0 的多 ACP assembly 查詢 |
| 輕量 Lay-up API (`layup_info`) | `add_layup_info_to_mesh`、`get_element_info_provider`、`ElementInfoProvider`（MAPDL）/ `ElementInfoProviderLSDyna`（LS-DYNA）、`LayupPropertiesProvider`、`get_dpf_material_id_by_analyis_ply_map`、`get_constant_property_dict` | 大型模型可繞過 `CompositeModel` 直接建立所需 provider；注意**僅支援常數材料性質** |
| 夾層結構破壞準則 | `FaceSheetWrinklingCriterion(*, homogeneous_core_coeff=0.5, honeycomb_core_coeff=0.33, wf=1.0)`、`ShearCrimpingCriterion(*, kc=1.0, kf=0.0, wf=1.0)` | 提供 `to_dict()` / `to_json()` 及 `active` 屬性（註：官方文件 `FaceSheetWrinklingCriterion` 簽名預設 `wf=1.0`，但說明文字寫 `0.5`） |
| LS-DYNA 結果前處理 Operators | `Operator("composite::ls_dyna_keyword_parser")`、`Operator("composite::ls_dyna_preparing_results")`、`Operator("lsdyna::d3plot::history_var")` | 搭配 `get_ply_wise_data(..., spot_reduction_strategy=SpotReductionStrategy.MAX, requested_location=dpf.locations.elemental)` 做逐層應力與歷史變數篩選 |

### `layup_info` 核心 `_autosummary` 簽名（實抓官方 API 頁）
- `add_layup_info_to_mesh(data_sources, material_operators, mesh, unit_system=None, composite_definition_label=None, rst_stream_provider=None) -> Operator`（`rst_stream_provider` 需 **DPF 8.0 / 2024 R2+**）。
- `get_element_info_provider(mesh, stream_provider_or_data_source, material_provider=None, no_bounds_checks=False, solver_type=SolverType.MAPDL) -> ElementInfoProvider`（支援 MAPDL 與 LSDyna）。
- `ElementInfoProvider(mesh, layer_indices, element_types_mapdl, element_types_dpf, keyopt_8_values, keyopt_3_values, material_ids, solver_material_ids=None, no_bounds_checks=False)`：注意**不完整支援分散式 RST 檔**；方法 `.get_element_info(element_id)`。
- `ElementInfoProviderLSDyna(mesh, layer_indices, element_types_dpf, material_ids, solver_material_ids, no_bounds_checks=False)`：LS-DYNA 專用版本。
- `LayupPropertiesProvider(layup_provider, mesh)`：提供 `.get_analysis_plies(...)`、`.get_element_laminate_offset(...)`、`.get_layer_angles(...)`、`.get_layer_shear_angles(...)`、`.get_layer_thicknesses(...)`。
- `get_dpf_material_id_by_analyis_ply_map(mesh, data_source_or_streams_provider) -> dict[str, int64]`：官方提示計算成本高，**務必快取結果**。
- `get_constant_property_dict(material_properties, materials_provider, data_source_or_streams_provider, mesh) -> dict[int64, dict[MaterialProperty, float]]`：僅支援常數性質（可變性質取預設值），禁止於迴圈內呼叫。

### 官方範例 `005` / `006` / `018` 重點
- **範例 005（`005_get_layup_properties_example.html`）**：示範 `composite_model.get_property_for_all_layers(LayerProperty.THICKNESSES | ANGLES | SHEAR_ANGLES, element_id)`、`get_element_laminate_offset(element_id)` 與 `get_analysis_plies(element_id)` 繪製疊層截面。
- **範例 006（`006_filter_composite_data_example.html`）**：
  - **伺服器端篩選（推薦）**：`stress_operator.inputs.bool_rotate_to_global(False)` 轉材料座標系，再於 **DPF 8.0+** 呼叫 `get_ply_wise_data(field=..., ply_name=..., mesh=..., component=Sym3x3TensorComponent.TENSOR11, spot_reduction_strategy=SpotReductionStrategy.MAX | TOP, requested_location=dpf.locations.elemental | nodal)`。
  - **用戶端篩選**：用 `get_selected_indices(element_info, layers=..., nodes=..., spots=[Spot.TOP])` 或 `get_selected_indices_by_dpf_material_ids(element_info, [mat_id])` 配合 `with result_field.as_local_field():` 寫入 `value.tolist()`（注意：DPF `append` 不支援 numpy slice）。
- **範例 018（`018_get_strain_energy_example.html`）**：針對 4-node 疊層殼元素計算總體與逐層應變能 $U = \frac{1}{2} V \sigma \epsilon$，採用 MAPDL Simpson 積分權重（`Spot.MIDDLE` 為 `2/3`，`TOP`/`BOTTOM` 為 `1/6`）；並提醒 **`dpf.operators.geo.elements_volume` 對 layered shell 回傳面積而非體積**，須再乘以層厚 `thicknesses[layer_index]`。

---

## 5. 限制、已知坑點或與 IronPython/ACT 的差異

### 官方 PyDPF - Composites 文件明載限制
- **求解器支援範圍**：**僅 Mechanical APDL 完整支援**。**LS-DYNA 僅部分支援**，且以下三大功能**不支援 LS-DYNA**：
  - `CompositeModel.evaluate_failure_criteria()`（組合破壞準則）
  - `CompositeModel.get_sampling_point()`（Sampling point）
  - `CompositeModel.add_interlaminar_normal_stresses()`（層間正應力計算）
- **LS-DYNA 複合材料後處理額外步驟**（取自範例 `016_lsdyna_bird_strike.html`）：
  1. 前處理須由 WB LS-DYNA 輸出，啟用 `Output Integration Points Results for All ACP Plies` 或手動將 `*DATABASE_EXTENT_BINARY` 的 `MAXINT` 設為最大層數。
  2. 初始化 `ContinuousFiberCompositesFiles` 須設定 `solver_type="LSDYNA"` 與 `solver_input_file`（如 `input.k`）；僅傳入第一個 `d3plot` 檔即可（讀取器會自動抓後續檔案）。
  3. 結果（應力、應變、`history_var`）須先經 `composite::ls_dyna_keyword_parser` 取出 `maxint` 再經 `composite::ls_dyna_preparing_results` 移除多餘積分點後，才能與 lay-up 模型對齊並逐層篩選。
- **`dpf_material_id` 與材料性質限制**（取自 `api/layup_info.html`、範例 `004`）：
  - `dpf_material_id` 由結果檔產生，**可能與求解器原始 material id 不同**；目前**不支援以材料名稱查詢**，須透過 `ElementInfo` 或 `get_dpf_material_id_by_analyis_ply_map()` 取得。
  - 目前**僅支援常數材料性質**（可變性質會回傳預設值）；`get_constant_property_dict()` 建立較慢，務必置於迴圈外執行。
- **循環對稱模型（Cyclic Symmetry）**：未實作展開模型後處理，僅考量第一扇區（first sector）。
- **ACP 依賴**：部分 operators 必須是 ACP 前處理模型且提供對應 lay-up definition 檔才能使用。
- **大型模型效能**：初始化 `CompositeModel` 會自動建立大量 providers，大型模型下可能較慢；官方建議改直接建立需要的 `Lay-up information` 類別。
- **純 MAPDL 單位**：純 MAPDL 結果檔可能未記錄單位系統，需於建構 `CompositeModel` 時傳入 `default_unit_system`。

### 本地 `D:\ANSYS_DOC` 交叉證據（`Ansys_Mechanical_Users_Guide.md`, L74850–L74869）
- Mechanical 內建的複合材料後處理與 `PyDPF - Composites` **共用同一套後處理引擎**（相同破壞準則與功能），但官方在 Mechanical 手冊中建議在以下情境改用 PyDPF Composites：
  1. 純 Python、無 GUI 的腳本化後處理。
  2. 客製化後處理（例如實作自訂破壞準則）。
  3. 非 Mechanical 前處理之模型後處理（例如直接來自 MAPDL 的 `.rst` 檔）。
- **物理假設警示（FPF）**：此套後處理僅計算 **First Ply Failure (FPF)**（假設第一層失效即整體層板失效），**不估算殘餘強度、後續失效或應力重分配**；因此不適用於衝擊、漸進損傷（progressive damage）或顯式分析等超過 FPF 範圍的求解。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 尚未深入的子連結
*本檔原列 2 項 `[待爬]` 已全數實抓並整合至第 4 節與下方狀態表（零剩餘 `[待爬]`）。*

### 已追蹤連結狀態表

| 頁面 | URL | 狀態 |
| --- | --- | --- |
| 首頁 | `https://composites.dpf.docs.pyansys.com/version/stable/index.html` | `[已讀]` |
| Getting started + Compatibility (`intro.html`) | `https://composites.dpf.docs.pyansys.com/version/stable/intro.html` | `[已讀]`（含完整相容表） |
| API reference | `https://composites.dpf.docs.pyansys.com/version/stable/api/index.html` | `[已讀]` |
| `CompositeModel` API | `https://composites.dpf.docs.pyansys.com/version/stable/api/_autosummary/ansys.dpf.composites.composite_model.CompositeModel.html` | `[已讀]` |
| Lay-up information API + 核心 `_autosummary` 簽名 | `https://composites.dpf.docs.pyansys.com/version/stable/api/layup_info.html`（含 7 個核心類別/函式簽名頁） | `[已讀]` |
| `FaceSheetWrinklingCriterion` API | `https://composites.dpf.docs.pyansys.com/version/stable/api/_autosummary/ansys.dpf.composites.failure_criteria.FaceSheetWrinklingCriterion.html` | `[已讀]` |
| `ShearCrimpingCriterion` API | `https://composites.dpf.docs.pyansys.com/version/stable/api/_autosummary/ansys.dpf.composites.failure_criteria.ShearCrimpingCriterion.html` | `[已讀]` |
| 範例 001（Failure operator） | `https://composites.dpf.docs.pyansys.com/version/stable/examples/gallery_examples/001_failure_operator_example.html` | `[已讀]` |
| 範例 002（SamplingPoint） | `https://composites.dpf.docs.pyansys.com/version/stable/examples/gallery_examples/002_sampling_point_example.html` | `[已讀]` |
| 範例 004（自訂破壞準則與材料性質） | `https://composites.dpf.docs.pyansys.com/version/stable/examples/gallery_examples/004_get_material_properties_example.html` | `[已讀]` |
| 範例 005（Lay-up properties） | `https://composites.dpf.docs.pyansys.com/version/stable/examples/gallery_examples/005_get_layup_properties_example.html` | `[已讀]` |
| 範例 006（Filter composite data） | `https://composites.dpf.docs.pyansys.com/version/stable/examples/gallery_examples/006_filter_composite_data_example.html` | `[已讀]` |
| 範例 016（LS-DYNA Bird Strike） | `https://composites.dpf.docs.pyansys.com/version/stable/examples/gallery_examples/016_lsdyna_bird_strike.html` | `[已讀]` |
| 範例 018（Ply-wise strain energy） | `https://composites.dpf.docs.pyansys.com/version/stable/examples/gallery_examples/018_get_strain_energy_example.html` | `[已讀]` |
| Contribute | `contribute.html` | `[略過-非核心]` |
