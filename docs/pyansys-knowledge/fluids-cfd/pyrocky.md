# PyRocky (`ansys-rocky-core`)

> 資料來源：https://rocky.docs.pyansys.com/version/stable/（抓取方式：`curl.exe -sL`）

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

| 項目 | 官方規格 |
| :--- | :--- |
| **套件名稱** | `ansys-rocky-core`（PyRocky） |
| **官方定位** | 離散元素法（DEM）軟體 Ansys Rocky（與 FreeFlow）的 Python 客戶端函式庫，透過薄層遠端代理呼叫 Rocky PrePost Scripting API。 |
| **支援 ANSYS Rocky 版本** | 最低支援 **Ansys Rocky 2024 R2**。 |
| **連線模式** | 支援 headless 啟動（預設）、UI 模式啟動（`headless=False`）、連接既有 `--pyrocky` 視窗，或容器啟動（`launch_container`）。 |
| **Python / OS** | 官方 Getting Started 未列固定 Python 上限版本表，支援 pip 與 conda-forge 安裝；範例涵蓋 Windows 執行檔路徑。 |

---

## 2. 核心依賴套件與安裝指令

```bash
# PyPI 安裝
python -m pip install ansys-rocky-core

# 或 conda-forge
conda install conda-forge::ansys-rocky-core
```

若要連接既有執行中的 Rocky，需以 `--pyrocky` 旗標啟動：
```powershell
"C:\Program Files\Ansys Inc\v242\Rocky\bin\Rocky.exe" --pyrocky
```

---

## 3. 最小可行程式碼範例 (MWE)

改編自官方範例 [minimal.html](https://rocky.docs.pyansys.com/version/stable/examples/basic_examples/minimal.html)：

```python
import os.path
import tempfile
import ansys.rocky.core as pyrocky

project_dir = tempfile.mkdtemp(prefix="pyrocky_")

# 啟動 headless Rocky 並建立專案
rocky = pyrocky.launch_rocky()
project = rocky.api.CreateProject()

# 建立粒子與圓形入口
study = project.GetStudy()
particle = study.CreateParticle()
circular_surface = study.CreateCircularSurface()
study.CreateParticleInlet(entry_point=circular_surface, particle=particle)

# 設定計算域範圍
domain = study.GetDomainSettings()
domain.DisableUseBoundaryLimits()
domain.SetCoordinateLimitsMaxValues((10, 1, 10))

# 設定求解時間、存檔並執行模擬
solver = study.GetSolver()
solver.SetSimulationDuration(2)  # 2 秒
project.SaveProject(os.path.join(project_dir, "rocky-testing.rocky"))
study.StartSimulation()

# 後處理：取得粒子數量時間序列曲線（回傳 numpy array）
times, particles_count = study.GetParticles().GetNumpyCurve("Particles Count")
for time, count in zip(times, particles_count):
    print(f"Time: {time}s, Count: {count}")

rocky.close()
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 模組 / 呼叫鏈 | 說明 / 異常 |
| :--- | :--- |
| `ansys.rocky.core.launch_rocky(headless=True)` | 啟動 Rocky 並回傳 `RockyClient`。 |
| `ansys.rocky.core.launch_freeflow(...)` / `launch_container(...)` | 啟動 FreeFlow 或容器版本。 |
| `ansys.rocky.core.connect(...)` | 連線既有 Rocky / FreeFlow 執行個體（註：`connect_to_rocky()` 已標記 **deprecated**）。 |
| `rocky.api.CreateProject()` → `project.GetStudy()` | 取得 `RAProject` 與 `RAStudy` 代理物件（核心子模組位於 `ansys.rocky.app`，如 `ra_study`, `ra_particle`, `ra_fluent_coupling`, `ra_cfd_coupling`, `ra_sph_settings`, `ra_mpi_settings`, `ra_export_toolkit`）。 |
| `study.GetSolver()` → `solver.SetSimulationDuration(sec)` → `study.StartSimulation()` | 設定並執行 DEM 模擬。 |
| `study.GetParticles().GetNumpyCurve(name)` | 取得模擬曲線結果（`(times, values)`）。 |
| `rocky.close()` | 關閉 Rocky 工作階段。 |
| 例外類別 | `ApiClientError`、`ApiServerError`、`LaunchError`。 |

---

## 5. 限制、已知坑點或與 IronPython/ACT/GUI 腳本的差異

1. **與 Rocky 內建 Python Shell 的已知差異**：
   - `RAStudy.GetTimeSet()`：在 PyRocky 中回傳 `numpy.array`（單位秒），而非原本的 `TimeSet` 物件。
   - `KAElementItem.GetCurve()`：**PyRocky 不支援**，必須改用 `GetNumpyCurve()`。
2. **UI 模式（`headless=False`）凍結坑點**：PyRocky **無法處理確認或錯誤對話框**。例如呼叫 `CloseProject()` 會彈出確認視窗，導致 PyRocky 卡死直到人工點擊 OK/Cancel。建議自動化流程一律採用 `headless=True`。
3. **棄用函式**：`connect_to_rocky()` 已在 `ansys.rocky.core` 文件中標示為 deprecated，新程式應改用 `connect()`。
4. **文件筆誤提示**：User guide 範例有一行多出右括號 `api.SaveProject("my-project.rocky"))`，實際呼叫請修正為單括號。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 已追蹤連結狀態表

| 狀態 | URL | 備註 |
| :---: | :--- | :--- |
| `[已讀]` | `https://rocky.docs.pyansys.com/version/stable/` | 首頁總覽 |
| `[已讀]` | `https://rocky.docs.pyansys.com/version/stable/getting_started/index.html` | 安裝指令、啟動與連線方式、2024 R2+ |
| `[已讀]` | `https://rocky.docs.pyansys.com/version/stable/user_guide/index.html` | PrePost Scripting 差異與 UI 凍結已知問題 |
| `[已讀]` | `https://rocky.docs.pyansys.com/version/stable/api/index.html` | API reference 總覽 |
| `[已讀]` | `https://rocky.docs.pyansys.com/version/stable/api/ansys/rocky/core/index.html` | `ansys.rocky.core` 子模組、例外與函式 |
| `[已讀]` | `https://rocky.docs.pyansys.com/version/stable/api/ansys/rocky/app/index.html` | `ansys.rocky.app` 完整 `ra_*` 子模組清單 |
| `[已讀]` | `https://rocky.docs.pyansys.com/version/stable/examples/index.html` | Examples 目錄 |
| `[已讀]` | `https://rocky.docs.pyansys.com/version/stable/examples/basic_examples/minimal.html` | 完整 MWE 範例 |
| `[已讀]` | `https://rocky.docs.pyansys.com/version/stable/examples/basic_examples/start_simulation_async.html` | 非同步啟動範例（已抓檔） |
| `[略過-非核心]` | `https://rocky.docs.pyansys.com/version/stable/contributing.html` | 貢獻指南 |
| `[略過-非核心]` | `https://rocky.docs.pyansys.com/version/stable/_sources/index.rst.txt` | RST 原始檔 |

### 尚未深入的子連結清單（`[待爬]`）
- `[待爬]` `https://rocky.docs.pyansys.com/version/stable/examples/basic_examples/particle_wall_interaction.html`（壁面碰撞範例）
- `[待爬]` `https://rocky.docs.pyansys.com/version/stable/examples/basic_examples/particle_wall_interaction_with_motion.html`（移動壁面範例）
