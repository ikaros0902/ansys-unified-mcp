# PyTwin (`pytwin`)

> **官方文件**：<https://twin.docs.pyansys.com/version/stable/>（文件版本 `0.13.1`）

---

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

| 項目 | 官方明載內容 |
| --- | --- |
| 專案 / 套件名稱 | PyTwin（PyPI 套件：`pytwin`） |
| 官方文件版本 | `0.13.1` |
| 適用 ANSYS 版本 | 支援由 Ansys Twin Builder / Ansys TwinAI 產出之 `2023 R1` 及以上版本的 `.twin` 檔案 |
| 授權需求 | • `2023 R1` 產出之 TWIN：需 Ansys License Manager 具備 `twin_builder_deployer`<br>• `2023 R1 SP1+` 產出之 TWIN：若匯出為 `'licensed'` 需 `twin_runtime`；若匯出為 `'unlicensed'` 則**無需授權**<br>• 環境變數：`ANSYSLMD_LICENSE_FILE={PORT_NUMBER}@{SERVER_NAME}` |
| Python 版本相容性 | Python `3.10` – `3.14` |
| 作業系統支援 | Windows、Linux（Windows 需 **Microsoft Visual C++ 2022 Redistributable (x64) v14.36+**） |
| 底層架構 | 透過 ctypes/SDK 載入 `TwinRuntimeSDK.dll`（Windows）或 `libTwinRuntimeSDK.so`（Linux）執行 `.twin` / FMU / ROM |

---

## 2. 核心依賴套件與安裝指令

- **標準安裝（PyPI）**：
  ```bash
  pip install pytwin
  ```
- **含 TBROM 3D 場結果評估與視覺化相依套件**：
  ```bash
  pip install pytwin[graphics]
  ```
- **開發者模式安裝**：
  ```bash
  git clone https://github.com/ansys/pytwin.git
  cd pytwin
  pip install pip -U
  pip install -e .
  ```
- **關聯工具**：若需以 Python 建立 Twin Builder 模型並匯出 `.twin`，可搭配 **PyAEDT**。
- **系統依賴提醒**：模型內含的 Modelica / FMU / 第三方子模型可能各有獨立執行期依賴（例如 Ubuntu 20.04 交叉編譯的 Modelica 模型依賴 `libgfortran5`）。

---

## 3. 最小可行程式碼範例 (MWE)

### 3.1 高階 API：`TwinModel` 逐步評估

```python
from pytwin import TwinModel

twin_model = TwinModel(model_filepath="path_to_your_twin_model.twin")
twin_model.initialize_evaluation(
    parameters={"param1": 1.0, "param2": 2.0},
    inputs={"input1": 1.0, "input2": 2.0},
)

outputs = {
    "Time": [twin_model.evaluation_time],
    "output1": [twin_model.outputs["output1"]],
    "output2": [twin_model.outputs["output2"]],
}

for inp in ({"input1": 10.0, "input2": 20.0}, {"input1": 20.0, "input2": 30.0}):
    twin_model.evaluate_step_by_step(step_size=0.1, inputs=inp)
    outputs["Time"].append(twin_model.evaluation_time)
    outputs["output1"].append(twin_model.outputs["output1"])
    outputs["output2"].append(twin_model.outputs["output2"])

twin_model.close()
```

### 3.2 低階 SDK：`TwinRuntime`

```python
from pytwin import TwinRuntime

twin_runtime = TwinRuntime("model.twin")
twin_runtime.twin_instantiate()
twin_runtime.twin_initialize()
twin_runtime.twin_simulate(0.001)
twin_runtime.twin_close()
```

### 3.3 應力/應變張量後處理

```python
import numpy as np
from pytwin import stress_strain_component

strain_vectors = np.array([[-2.1e-4, 0.0, 5.0e-5, 0.0, 0.0, 1.5e-6]])
E_vonMises = stress_strain_component(strain_vectors, "E", "EQV", effective_pr=0.3)
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 呼叫鏈 | Input（主要參數） | Output / 行為 |
| --- | --- | --- |
| `TwinModel(model_filepath)` | `.twin` 檔案路徑 | 驗證並載入 Twin 模型（高階評估 API） |
| `TwinModel.initialize_evaluation(parameters, inputs)` | 參數 dict、初始輸入 dict | 初始化模型狀態與起始時間 |
| `TwinModel.evaluate_step_by_step(step_size, inputs)` | 步長 `step_size`、當前輸入 dict | 推進時間至 `t + step_size`，更新 `outputs` / `evaluation_time` |
| `TwinModel.evaluate_batch(inputs_df, ...)` | 含歷史輸入的 DataFrame | 批次評估整個時間序列 |
| `TwinModel.save_state()` / `load_state(model_id, evaluation_time)` | `model_id`, `evaluation_time` | 儲存/載入中斷點狀態 |
| `TwinModel.get_tbrom_output_field(rom_name)` / `get_tbrom_output_field_on_mesh(...)` | `rom_name`、目標網格 | 回傳 PyVista `DataSet`（點雲或投影至網格） |
| `TwinModel.generate_snapshot(rom_name, ...)` / `generate_snapshot_batch(...)` | `rom_name` | 產出場快照（記憶體或磁碟） |
| `TwinModel.print_model_info([max_var_to_print])` | 選填上限 | 列印版本、變數數量與名稱清單 |
| `TwinModel.close()` | 無 | 清理並釋放資源 |
| `TwinRuntime(model_path, log_path=None, twin_runtime_library_path=None, log_level=..., load_model=True)` | `.twin` 路徑與日誌/DLL 設定 | 低階 Twin Runtime SDK 包裝物件 |
| `TwinRuntime.twin_instantiate()` → `twin_initialize()` → `twin_simulate(step)` → `twin_close()` | 步長 | 完整底層生命週期控制 |
| `TwinRuntime.twin_get_input_names()` / `twin_get_output_names()` / `twin_get_param_names()` / `full_model_properties_info_df()` | 無 | 取得模型變數中繼資料與 DataFrame |
| `modify_pytwin_working_dir(new_path, erase=True)` | `new_path: str`（絕對路徑）、`erase: bool = True` | 變更全域工作目錄；**預設 `erase=True` 會清空既有非空目錄**，且自訂目錄結束時不會自動刪除 |
| `modify_pytwin_logging(new_option=PYTWIN_LOGGING_OPT_FILE, new_level=PYTWIN_LOG_INFO)` | `PyTwinLogOption`（`PYTWIN_LOGGING_OPT_FILE` / `CONSOLE` / `NOLOGGING`）、`PyTwinLogLevel`（`DEBUG` / `INFO` / `WARNING` / `ERROR` / `CRITICAL`） | 變更全域日誌輸出與等級（搭配 `get_pytwin_log_file()` 取得 log 檔路徑） |

---

## 5. 限制、已知坑點或與 IronPython/ACT 的差異

1. **Linux `libstdc++.so.6` 載入順序坑點**：PyTwin 在 Linux 會於 import 時預先載入內建的 `libstdc++.so.6`。官方強烈要求**必須在 `numpy` 等原生套件之前優先 `import pytwin`**（尤其在 Rocky Linux 8.10 等系統）；若已被其他套件載入不相容版本，需在啟動 Python 前設定 `LD_PRELOAD=/absolute/path/to/pytwin/twin_runtime/libstdc++.so.6`。
2. **Windows VC++ 執行期需求**：當前版本要求 **Microsoft Visual C++ 2022 Redistributable (x64) v14.36+**。
3. **TBROM 3D 場視覺化需額外安裝**：僅 `pip install pytwin` 不包含 PyVista 等圖形依賴，操作 TBROM 3D 場須改裝 `pip install pytwin[graphics]`。
4. **日誌與暫存預設行為**：預設啟用 `INFO` 日誌，輸出檔產生於 `%temp%/pytwin`（結束時自動清理）；若呼叫 `modify_pytwin_working_dir()` 則目錄**不會自動刪除**，且預設 `erase=True` 會抹除既有非空目錄，建議視需求傳入 `erase=False`。
5. **官方進階工作流與部署坑點**：
   - `00-TBROM_Twin_creation_evaluation.html`：結合 PyAEDT `TwinBuilder`（需 `2025R1+`）呼叫 `rom_manager.GetStaticROMBuilder().Build()` → `CompileAsTwin()` → `ExportTwinModel()`。
   - `01-twin_examples/00-coupledClutches.html`：支援 `initialize_evaluation(json_config_filepath=...)` 載入初始設定並比對 step-by-step 與 batch mode。
   - `02-tbrom_examples/01-TBROM_dataTransfer_pyMAPDL.html`：示範 `snapshot_to_array` 將 Thermal TBROM 溫度場映射至 PyMAPDL FEA 網格求解應力。
   - `02-tbrom_examples/06-TBROM_FEA_static_structural_optimization.html`：示範 `TwinModel` + `ansys.dpf.core` + `pyvista` + `scipy.optimize.minimize` 進行最佳化與反問題。
   - `03-deployment_examples/00-DEPLOY_HX_GUI_app_no_execute.html`：PySide6 + `pyvistaqt.QtInteractor` 互動 GUI 參考實作；內文註記 `vtk >= 9.5.0` 時 `merge()` 的網格合併順序會改變。
6. **與 IronPython/ACT 的差異**：PyTwin 專注於部署與評估已編譯的 `.twin` / ROM 模型（低延遲、可離線/免授權部署 `'unlicensed'` 模型），運行於外部 CPython `3.10–3.14`，完全不依賴 Workbench GUI 或 IronPython 2.7。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 尚未深入的子連結（`[待爬]`）
- 本批原列 `[待爬]` 項目均已完成首輪深挖並移至下方狀態表。

### 已追蹤連結狀態表

| URL | 層級 | 狀態 | 備註 |
| --- | --- | --- | --- |
| `https://twin.docs.pyansys.com/version/stable/` | L0 | `[已讀]` | 專案首頁，確認文件版號 `0.13.1` |
| `https://twin.docs.pyansys.com/version/stable/getting_started/index.html` | L1 | `[已讀]` | 授權、Linux C++ runtime、VC++ 2022、安裝指令 |
| `https://twin.docs.pyansys.com/version/stable/user_guide/index.html` | L1 | `[已讀]` | 全域目錄與日誌設定 |
| `https://twin.docs.pyansys.com/version/stable/api/index.html` | L1 | `[已讀]` | API 索引 |
| `https://twin.docs.pyansys.com/version/stable/api/sdk/index.html` | L1 | `[已讀]` | TwinRuntime SDK 索引 |
| `https://twin.docs.pyansys.com/version/stable/api/evaluate/index.html` | L1 | `[已讀]` | TwinModel Evaluate 索引 |
| `https://twin.docs.pyansys.com/version/stable/examples/index.html` | L1 | `[已讀]` | 範例清單 |
| `https://twin.docs.pyansys.com/version/stable/api/evaluate/_autosummary/pytwin.TwinModel.html` | L2 | `[已讀]` | `TwinModel` 完整方法與屬性 |
| `https://twin.docs.pyansys.com/version/stable/api/sdk/_autosummary/pytwin.TwinRuntime.html` | L2 | `[已讀]` | `TwinRuntime` 完整方法 |
| `https://twin.docs.pyansys.com/version/stable/api/postprocessing/index.html` | L2 | `[已讀]` | `stress_strain_component` |
| `https://twin.docs.pyansys.com/version/stable/api/logging/index.html` | L2 | `[已讀]` | Global settings / logging 索引 |
| `https://twin.docs.pyansys.com/version/stable/api/logging/_autosummary/pytwin.PyTwinLogLevel.html` | L3 | `[已讀]` | `PyTwinLogLevel` enum 定義 |
| `https://twin.docs.pyansys.com/version/stable/api/logging/_autosummary/pytwin.PyTwinLogOption.html` | L3 | `[已讀]` | `PyTwinLogOption` enum 定義 |
| `https://twin.docs.pyansys.com/version/stable/api/logging/_autosummary/pytwin.modify_pytwin_logging.html` | L3 | `[已讀]` | 完整參數簽名與範例 |
| `https://twin.docs.pyansys.com/version/stable/api/logging/_autosummary/pytwin.modify_pytwin_working_dir.html` | L3 | `[已讀]` | `erase=True` 預設行為警告 |
| `https://twin.docs.pyansys.com/version/stable/examples/01-twin_examples/00-coupledClutches.html` | L2 | `[已讀]` | `json_config_filepath` 與 step-by-step vs batch |
| `https://twin.docs.pyansys.com/version/stable/examples/00-twin_creation/00-TBROM_Twin_creation_evaluation.html` | L2 | `[已讀]` | PyAEDT 2025R1+ 建立與匯出 Static ROM Twin |
| `https://twin.docs.pyansys.com/version/stable/examples/02-tbrom_examples/01-TBROM_dataTransfer_pyMAPDL.html` | L2 | `[已讀]` | `snapshot_to_array` + PyMAPDL 傳遞 |
| `https://twin.docs.pyansys.com/version/stable/examples/02-tbrom_examples/06-TBROM_FEA_static_structural_optimization.html` | L2 | `[已讀]` | 3D field ROM + DPF + PyVista + scipy 最佳化 |
| `https://twin.docs.pyansys.com/version/stable/examples/03-deployment_examples/00-DEPLOY_HX_GUI_app_no_execute.html` | L2 | `[已讀]` | PySide6 + pyvistaqt GUI（含 vtk >= 9.5.0 注意） |
| `https://twin.docs.pyansys.com/version/stable/contributing.html` | L1 | `[略過-非核心]` | 貢獻指南 |
| `https://twin.docs.pyansys.com/version/stable/genindex.html` | L1 | `[略過-非核心]` | Sphinx 索引頁 |
| `https://twin.docs.pyansys.com/version/stable/_sources/index.rst.txt` | L1 | `[略過-非核心]` | 原始 RST |
