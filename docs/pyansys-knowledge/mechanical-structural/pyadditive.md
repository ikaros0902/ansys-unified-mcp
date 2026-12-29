# PyAdditive (`ansys-additive-core`)

> 來源：`https://additive.docs.pyansys.com/version/stable/`（文件標示版本：`0.21.0`）

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PyAdditive（套件名稱 `ansys-additive-core`，模組路徑 `ansys.additive.core`）
- **定位**：Ansys Additive server 的 Python 用戶端函式庫；Additive server 包含於 Ansys unified installation 的 Structures 套件 Additive 選項中。
- **授權要求**：官方明確警告模擬功能需要 **Additive Suite** license。
- **適用 ANSYS 版本相容表**（依官方 Getting Started 文件明載）：

| PyAdditive Version | Ansys Release Version |
| :--- | :--- |
| `0.20.x` | `2025 R2` |
| `0.19.x` | `2025 R1` |
| `0.18.x` | `2024 R2` |
| `0.17.x` | `2024 R1` |

  > 註：穩定版文件標題顯示 `0.21.0`，但相容表僅列至 `0.20.x → 2025 R2`；未對 `0.21.0` 對應之 Ansys 版本進行推測。
- **Python 版本相容性**：官方 Getting Started 頁面未明列支援的 Python 版本範圍（離線安裝範例提及 Linux with Python 3.12）。

## 2. 核心依賴套件與安裝指令

- **Public PyPI**：
  ```bash
  python -m pip install ansys-additive-core
  ```
- **GitHub（指定 tag `v0.21.0`）**：
  ```bash
  python -m pip install git+https://github.com/ansys/pyadditive.git@v0.21.0
  ```
- **Ansys 私有 PyPI（需 PAT）**：
  ```bash
  export PIP_EXTRA_INDEX_URL="https://${PYANSYS_PYPI_PRIVATE_PAT}@pkgs.dev.azure.com/pyansys/_packaging/pyansys/pypi/simple/"
  python -m pip install ansys-additive-core
  ```
- **離線安裝（wheelhouse）**：
  ```bash
  unzip ansys-additive-core-v0.1.0-wheelhouse-Linux-3.12.zip wheelhouse
  pip install ansys-additive-core -f wheelhouse --no-index --upgrade --ignore-installed
  ```
- **底層通訊**：透過 gRPC 與 Additive server 溝通；預設埠號 `DEFAULT_ADDITIVE_SERVICE_PORT = 50052`，預設 `transport_mode=TransportMode.UDS`（Unix Domain Socket，預設 `~/.conn/additive.sock`），亦支援 `'insecure'` 與 `'mtls'`（憑證目錄搜尋 `ANSYS_GRPC_CERTIFICATES` 或 `./certs`），且 `allow_remote_host=False` 預設阻擋遠端連線。

## 3. 最小可行程式碼範例 (MWE)

官方 Getting Started 文件提供連線初始化範例，搭配已讀之 `Additive.html` 完整參數簽名：

### 啟動本機 Additive server 連線（含併發與版本指定）

```python
import ansys.additive.core as pyadditive

# 預設本機連線（TransportMode.UDS）
additive = pyadditive.Additive()

# 指定同時模擬數（每個模擬需獨立 license）與產品版本（如 2024 R1 -> "241"）
additive = pyadditive.Additive(nsims_per_server=2, product_version="241")
```

### 連線至遠端 Additive server

```python
import ansys.additive.core as pyadditive

additive = pyadditive.Additive(host="additiveserver.mydomain.com", port=12345)
```

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

依據已讀取的 `Additive.html` 與各子模組頁：

### `Additive` 客戶端完整介面

- **建構子**：`Additive(channel=None, host=None, port=50052, nsims_per_server=1, product_version=DEFAULT_PRODUCT_VERSION, log_level='', log_file='', enable_beta_features=False, linux_install_path=None, transport_mode=TransportMode.UDS, certs_dir=None, uds_dir=None, uds_id=None, allow_remote_host=False)`
- **屬性 / 常數**：`DEFAULT_ADDITIVE_SERVICE_PORT = 50052`、`enable_beta_features: bool`、`connected: bool`、`uds_file: Path | None`
- **核心方法**：
  - `about() -> str`、`list_server_settings() -> dict[str, str]`、`apply_server_settings(settings) -> list[str]`（支援 `NumConcurrentSims`）、`download_server_logs(log_dir) -> str`
  - `simulate(inputs, progress_handler=None)`（支援 `SingleBeadInput` / `PorosityInput` / `MicrostructureInput` / `ThermalHistoryInput` / `Microstructure3DInput` 或 list）→ 回傳對應 `*Summary`、`SimulationError` 或 list
  - `simulate_async(inputs, progress_handler=None) -> SimulationTaskManager`（非同步回傳 `google.longrunning.Operation` 管理物件）
  - `simulate_study(study, simulation_ids=None, types=None, priority=None, iteration=None)` / `simulate_study_async(...) -> SimulationTaskManager`
  - `materials_list() -> list[str]`、`material(name) -> AdditiveMaterial`、`remove_material(name)`
  - `load_material(parameters_file, thermal_lookup_file, characteristic_width_lookup_file)`（靜態方法：僅載入當前 session，**不寫入 library**）
  - `add_material(parameters_file, thermal_lookup_file, characteristic_width_lookup_file) -> AdditiveMaterial | None`（寫入 server library）
  - `tune_material(input, out_dir=USER_DATA_PATH, progress_handler=None)` / `tune_material_async(input, out_dir=USER_DATA_PATH) -> SimulationTask`

| 模組 / 子套件 | 主要類別 / 列舉 / 常數 | 官方文件說明 |
| :--- | :--- | :--- |
| `ansys.additive.core.additive` | `Additive` | Additive service 客戶端介面（完整方法見上） |
| `ansys.additive.core.server_connection` | `TransportMode` (`UDS`, `insecure`, `mtls`) | Server connection definition and utilities |
| `ansys.additive.core.simulation` | `SimulationInputBase`, `SimulationSummaryBase`, `SimulationType`, `SimulationStatus` | 模擬輸入與摘要基底類別、類型與狀態列舉 |
| `ansys.additive.core.single_bead` | `SingleBeadInput`, `MeltPoolColumnNames`, `MeltPool`, `SingleBeadSummary` | 單道熔池模擬（Single Bead）輸入與熔池尺寸結果容器 |
| `ansys.additive.core.porosity` | `PorosityInput`, `PorositySummary` | 孔隙率模擬輸入與結果摘要容器 |
| `ansys.additive.core.microstructure` | `MicrostructureInput`, `CircleEquivalenceColumnNames`, `MicrostructureSummary`, `Microstructure2DResult` | 2D 微結構模擬輸入與摘要容器 |
| `ansys.additive.core.microstructure_3d` | `Microstructure3DInput`, `Microstructure3DSummary` | 3D 微結構模擬輸入與摘要容器 |
| `ansys.additive.core.thermal_history` | `Range`, `CoaxialAverageSensorInputs`, `ThermalHistoryInput`, `ThermalHistorySummary` | 熱歷程模擬輸入與摘要容器 |
| `ansys.additive.core.material` | `MaterialConstants`, `CharacteristicWidthDataPoint`, `ThermalPropertiesDataPoint`, `AdditiveMaterial`, `RESERVED_MATERIAL_NAMES` | 材料參數容器；保留名稱：`['17-4PH', '316L', 'Al357', 'AlSi10Mg', 'CoCr', 'IN625', 'IN718', 'Ti64']` |
| `ansys.additive.core.machine` | `MachineConstants`, `AdditiveMachine` | 機台參數容器 |
| `ansys.additive.core.geometry_file` | （未深入） | 零件幾何檔容器 |
| `ansys.additive.core.parametric_study` | 子模組：`constants`, `parametric_study` (`ParametricStudy`, `@save_on_return`), `parametric_study_progress_handler`, `parametric_utils` | 參數化研究資料儲存與工具方法 |
| `ansys.additive.core.simulation_task` / `simulation_task_manager` | `SimulationTask`, `SimulationTaskManager` | 模擬任務容器與管理器 |
| `ansys.additive.core.simulation_requests` | （未深入） | gRPC simulation requests 建構方法 |
| `ansys.additive.core.download` / `conversions` / `progress_handler` / `exceptions` / `simulation_error` | （未深入） | 檔案下載、單位換算、進度回報與例外處理 |

### 核心輸入 / 結果類別詳細欄位（SI 單位制，除非另有註明）

- **`PorosityInput` / `PorositySummary`**：
  - 參數：`size_x`, `size_y`, `size_z`（預設 `DEFAULT_SAMPLE_SIZE = 0.003` m，範圍 `0.001–0.01` m）、`machine: AdditiveMachine`、`material: AdditiveMaterial`。
  - 結果：`PorositySummary.input`、`PorositySummary.relative_density: float`（模擬樣本相對於完全實體之密度比）。
- **`MicrostructureInput` / `Microstructure2DResult`**：
  - 位置與尺寸：`sample_min_x/y/z`（預設 `0`，範圍 `0–10` m）、`sample_size_x/y/z`（預設 `0.0015` m，範圍 `0.001–0.01` m）、`sensor_dimension`（預設 `0.0005` m，範圍 `0.0001–0.001` m）。
  - 尺寸邊距限制：`sample_size_x/y` 須大於 `sensor_dimension + MIN_XY_SIZE_CUSHION (0.0005 m)`；另定義 `MIN_Z_SIZE_CUSHION = 0.001 m`。
  - 熱參數（可選手動覆寫）：`use_provided_thermal_parameters: bool = False`、`cooling_rate`（預設 `1e6` K/s，範圍 `1e5–1e7`）、`thermal_gradient`（預設 `1e7` K/m，範圍 `1e5–1e8`）、`melt_pool_width`（預設 `1.5e-4` m，範圍 `7.5e-5–8e-4`）、`melt_pool_depth`（預設 `1e-4` m，範圍 `1.5e-5–8e-4`）、`random_seed: int = 0`（0 表示未提供）。
  - 2D 結果：`Microstructure2DResult.xy_average_grain_size` / `xz_average_grain_size` / `yz_average_grain_size`（單位 **µm**）。
- **`ThermalHistoryInput` / `ThermalHistorySummary`**：
  - 參數：`machine`、`material`、`geometry: StlFile | BuildFile`、`coax_ave_sensor_inputs: CoaxialAverageSensorInputs`。
  - 結果：`ThermalHistorySummary.input`、`ThermalHistorySummary.coax_ave_output_folder: str`（每層沉積對應一個 VTK 檔，記錄掃描路徑熱歷程）。
- **`AdditiveMachine`**（**例外單位**：角度為 degrees，`heater_temperature` 為 °C）：
  - `laser_power`（50–700 W）、`scan_speed`（0.35–2.5 m/s）、`heater_temperature`（20–500 °C）、`layer_thickness`（1e-5–1e-4 m，即 10–100 µm）、`beam_diameter`（D4σ，2e-5–1.4e-4 m，即 20–140 µm）、`starting_layer_angle`（0–180°）、`layer_rotation_angle`（0–180°）、`hatch_spacing`（6e-5–2e-4 m，即 0.06–0.2 mm）、`slicing_stripe_width`（0.001–0.1 m，即 1–100 mm）、`heat_source_model`（`"gaussian"` / `"ring"`）、`ring_mode_index`（int）、`defocus`（m）。
- **`AdditiveMaterial`**（主要分類，共 41 個 keyword-only 欄位）：
  - 基本/熱機：`name`, `description`, `solid_density_at_room_temperature` (kg/m³), `solid_specific_heat_at_room_temperature` (J/kg/K), `solid_thermal_conductivity_at_room_temperature` (W/m/K), `elastic_modulus` (Pa), `material_yield_strength` (Pa), `poisson_ratio`, `hardening_factor`, `thermal_expansion_coefficient` (1/K), `solidus_temperature` / `liquidus_temperature` / `vaporization_temperature` (K), `powder_packing_density`, `purging_gas_convection_coefficient`, `support_yield_strength_ratio`。
  - 吸收與穿深：`absorptivity_minimum/maximum`, `absorptivity_powder_coefficient_a/b`, `absorptivity_solid_coefficient_a/b`, `penetration_depth_minimum/maximum`, `penetration_depth_powder_coefficient_a/b`, `penetration_depth_solid_coefficient_a/b`。
  - 應變與熱源/成核：`anisotropic_strain_coefficient_parallel/perpendicular/z`, `strain_scaling_factor`, `cooling_rate_sim_coeff_a/b`, `absorption_in_conduction_mode`, `fresnal_absorption_coefficient`（官方拼字為 `fresnal`）, `laser_distribution_parameter`, `laser_shape_parameter`, `nucleation_constant_bulk` (1/m²/K²), `nucleation_constant_interface` (1/m/K²)。
  - 查表序列：`characteristic_width_data: list[CharacteristicWidthDataPoint]`, `thermal_properties_data: list[ThermalPropertiesDataPoint]`。

## 5. 限制、已知坑點或與 IronPython/ACT 的差異

- **硬性授權限制**：必須持有 **Additive Suite** license 才可執行模擬；且 `nsims_per_server` 指定的每個同時模擬皆須簽出獨立 license，授權不足會導致模擬失敗。
- **非同步研究更新責任**：呼叫 `simulate_study_async()` 後，呼叫端須自行透過 `SimulationTaskManager.summaries()` 與 `ParametricStudy.update()` 回寫結果。
- **`product_version` 格式與適用範圍**：格式為 `"YYR"`（如 `2024 R1` → `"241"`），僅適用於 PyPIM 雲端環境與 localhost。
- **發行版本策略**：Additive server 僅隨 Ansys unified installation 釋出；兩次大版本之間，PyAdditive 以 beta 版 `X.Y.0bZ` 釋出，避免 PyPI 使用者誤裝與既有 server 不相容的版本。
- **文件結構簡潔（缺 User Guide / 獨立 Examples 頁）**：穩定版站點首頁僅提供 `Getting started` 與 `API reference` 入口，沒有獨立的 `User guide` 或 `Examples` 頁面（Getting Started 提到範例腳本位於 repo 的 `examples` 資料夾）。
- **與 IronPython/ACT 的差異**：PyAdditive 為外部 CPython gRPC client，與 Mechanical 內嵌 IronPython 2.7 / ACT 無直接相容性；適合在外部自動化腳本或 JupyterLab 中編排積層製造模擬，再將結果與結構分析流程串接。
- **VS Code 除錯坑點**：官方文件指出若要在 unit tests 中斷點除錯，需暫時註解 `pyproject.toml` 中的 `addopts` 行（pytest coverage flags 會阻止中斷點觸發）。

## 6. 尚未深入的子連結清單（`[待爬]`）與已追蹤連結狀態表

### 已追蹤連結狀態表

| URL | 標籤 | 狀態 |
| :--- | :--- | :--- |
| `https://additive.docs.pyansys.com/version/stable/` | Home (PyAdditive 0.21.0) | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/getting-started/index.html` | Getting started | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/index.html` | API reference | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/index.html` | `ansys.additive.core` | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/additive/index.html` | `additive` module | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/simulation/index.html` | `simulation` module | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/single_bead/index.html` | `single_bead` module | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/additive/Additive.html` | `Additive` class | `[已讀]`（經 Windows `curl.exe -sL` Schannel 重試 HTTP 200 成功） |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/porosity/index.html` | `porosity` module | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/microstructure/index.html` | `microstructure` module | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/microstructure_3d/index.html` | `microstructure_3d` module | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/thermal_history/index.html` | `thermal_history` module | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/material/index.html` | `material` module | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/machine/index.html` | `machine` module | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/parametric_study/index.html` | `parametric_study` package | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/simulation_task_manager/index.html` | `simulation_task_manager` module | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/porosity/PorosityInput.html` | `PorosityInput` class | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/porosity/PorositySummary.html` | `PorositySummary` class | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/microstructure/MicrostructureInput.html` | `MicrostructureInput` class | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/microstructure/Microstructure2DResult.html` | `Microstructure2DResult` class | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/thermal_history/ThermalHistoryInput.html` | `ThermalHistoryInput` class | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/thermal_history/ThermalHistorySummary.html` | `ThermalHistorySummary` class | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/material/AdditiveMaterial.html` | `AdditiveMaterial` class | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/machine/AdditiveMachine.html` | `AdditiveMachine` class | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/api/ansys/additive/core/parametric_study/parametric_study/index.html` | `parametric_study.py` module | `[已讀]` |
| `https://additive.docs.pyansys.com/version/stable/contributing.html` | Contribute | `[略過-非核心]` |
| `https://github.com/ansys/pyadditive` | GitHub | `[略過-非核心]` |
| `https://github.com/ansys/pyadditive/discussions` | Support | `[略過-非核心]` |

### 尚未深入的子連結清單

- （已全部清零，無剩餘 `[待爬]` 項目）
