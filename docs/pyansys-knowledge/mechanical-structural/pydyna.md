# PyDYNA

> 官方文件入口：`https://dyna.docs.pyansys.com/version/stable`（本次讀取版本：**0.12.1**）
> 本地參考：`D:\ANSYS_DOC\Documentation\API reference — PyDYNA.html`

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **套件名稱**：`ansys-dyna-core`（模組匯入路徑 `ansys.dyna.core`）
- **核心模組架構**（官方 `0.12.1` 文件）：
  - `ansys.dyna.core.keywords`：建立與編輯 LS-DYNA keyword cards（`Deck` 與 `keyword_classes`）。
  - `ansys.dyna.core.run`：直接啟動本機 LS-DYNA 求解器（不需 client-server library 或 Docker container；亦可透過 Docker 執行）。
  - **已棄用模組警示**：官方首頁明確公告 **`ansys.dyna.core.solvers` 與 `ansys.dyna.core.pre` 已經 deprecated，不再支援**。
- **Python 版本支援**：官方 `getting-started/installation.html` 載明支援 **Python 3.9 至 Python 3.12**（Windows、Linux、macOS），但 `changelog.html` 顯示 **`0.12.0`（2026-05-18）已更新支援至 Python 3.14**（`#1201`），兩頁文件存在版本敘述落差。
- **0.12.x 重大更新摘要**（取自 `changelog.html`）：`0.12.0`（2026-05-18）新增 `run` 用 Docker 映像、`apply_lspp_defaults` 演算法、field variable、更新 Python 至 3.14、移除已棄用套件、`run_dyna` 失敗時改為拋出例外、支援大小寫不敏感參數與修正表達式解析器、`*SECTION` card sets 與 `TITLE` 選項及基礎 IGA keywords。
- **`0.11.0` 及以前歷史版本重大變更摘要**（取自 `changelog.html`，涵蓋 `0.6.0`–`0.11.0`）：
  - `0.11.0`（2026-02-13）：新增 AI agent instructions 入口點（`#1093`）、`*DEFINE_CURVE` 繪圖（`#1097`）、**移除 `solver` 與 `pre` 模組**。
  - `0.10.0`（2026-01-27）：將 `assert` 改為顯式例外處理、新增板厚最佳化範例、啟用 contact card options、強化 facet 萃取回傳 `element_ids`、新增 `CASE` 命令列參數與 DataFrame typehints。
  - `0.9.1`（2025-12-31）：遷移至 `ansys-tools-common`（`#951`）。
  - `0.9.0`（2025-07-15）：`run_dyna` 新增 Windows 執行檔參數（`#801`）、支援 Python 3.13 文件建置（`#814`）、為 auto keywords 產生 Jinja autosummary。
  - `0.8.0`（2025-04-02）：例行依賴與文件更新（pytest 8.3.5、matplotlib 3.10.1）。
  - `0.7.1`（2025-02-25）：`Deck` 新增 `.remove()` 方法（`#682`）、重構 Options API（`#671`）、修正 `Mat 196` 與 `BOUNDARY_PRESCRIBED_MOTION_*_ID`。
  - `0.7.0`（2025-01-10）：launcher 新增指定 Ansys 版本參數（`#632`）、修正 `CONTROL_TIMESTEP` / `CONTROL_TIME_STEP`、`ansys-api-dyna` 升至 `0.4.2`。
  - `0.6.1`（2024-11-22）：重新允許 NumPy 1.x（`#626`）；`0.6.0`（2024-11-20）：導入 changelog actions（`#613`）。
- **求解器授權**：使用 `run` 功能必須具備有效的 **LS-DYNA license**。
- **後處理銜接**：官方 User Guide 建議求解完成後搭配 **DPF**（`ansys-dpf-core`）或 **PyDPF-Post**（`ansys-dpf-post`）存取結果檔。

---

## 2. 核心依賴套件與安裝指令

- **標準安裝（User mode）**：
  ```bash
  python -m pip install -U pip
  python -m pip install ansys-dyna-core
  ```
- **開發模式（Developer mode）**：
  ```bash
  git clone https://github.com/ansys/pydyna
  cd pyDyna
  pip install -e .
  ```
- **離線安裝（Wheelhouse）**：
  ```bash
  unzip ansys-dyna-core-v0.3.dev0-wheelhouse-Linux-3.9.zip -d wheelhouse
  pip install ansys-dyna-core -f wheelhouse --no-index --upgrade --ignore-installed
  ```
- **範例程式中明示之常見依賴**：`pandas`（用於 `kwd.Part().parts = pd.DataFrame(...)`）。

---

## 3. 最小可行程式碼範例 (MWE)

以下擷取自官方 `getting-started/example.html`（Taylor bar impact 前處理建檔範例）：

```python
import pandas as pd
from ansys.dyna.core import Deck, keywords as kwd

deck = Deck()

# 材料與截面
mat_1 = kwd.Mat003(mid=1)
mat_1.ro = 7.85000e-9
mat_1.e = 150000.0
mat_1.pr = 0.34
mat_1.sigy = 390.0
mat_1.etan = 90.0

sec_1 = kwd.SectionSolid(secid=1)
sec_1.elform = 1

part_1 = kwd.Part()
part_1.parts = pd.DataFrame({"pid": [1], "mid": [mat_1.mid], "secid": [sec_1.secid]})

# 初始速度與座標系
cs_1 = kwd.DefineCoordinateSystem(cid=1)
cs_1.xl = 1.0
cs_1.yp = 1.0

init_vel = kwd.InitialVelocityGeneration()
init_vel.id = part_1.parts["pid"][0]
init_vel.styp = 2
init_vel.vy = 300.0e3  # mm/s
init_vel.icid = cs_1.cid

# 終止條件與輸出資料庫
control_term = kwd.ControlTermination(endtim=8.00000e-5, dtmin=0.001)
deck_d3plot = kwd.DatabaseBinaryD3Plot(dt=4.00000e-6)
deck_glstat = kwd.DatabaseGlstat(dt=8.00000e-8, binary=3)

# 加入 Deck 並 include 網格檔
deck.extend([deck_glstat, deck_d3plot, control_term, init_vel, cs_1, part_1, mat_1, sec_1])
deck.append(kwd.Include(filename="taylor_bar_mesh.k"))

# 預覽、寫檔與求解（取自 getting-started/example.html 後半段）
deck.plot()
with open("input.k", "w") as file_handle:
    file_handle.write(deck.write())

from ansys.dyna.core.run import run_dyna
run_dyna("input.k")  # 產生 d3plot 與 lsrun.out.txt

# 搭配 PyDPF-Core 後處理（global kinetic energy）
import ansys.dpf.core as dpf
ds = dpf.DataSources()
ds.set_result_file_path("d3plot", "d3plot")
model = dpf.Model(ds)
gke_op = dpf.operators.result.global_kinetic_energy()
gke_op.inputs.data_sources.connect(ds)
ke_data = gke_op.eval().get_field(0).data
time_data = model.metadata.time_freq_support.time_frequencies.data_as_list
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 模組 / 類別 | 關鍵子模組 / 方法 | 說明 |
| --- | --- | --- |
| `ansys.dyna.core.Deck` | `deck.extend([...])`, `deck.append(kwd_obj)` | 組合並管理整份 LS-DYNA keyword deck |
| `ansys.dyna.core.keywords` | `Mat003`, `SectionSolid`, `Part`, `DefineCoordinateSystem`, `DefineBox`, `SetNodeGeneral`, `RigidwallPlanar`, `InitialVelocityGeneration`, `ControlTermination`, `DatabaseGlstat`, `DatabaseMatsum`, `DatabaseNodout`, `DatabaseElout`, `DatabaseRwforc`, `DatabaseBinaryD3Plot`, `DatabaseHistoryNodeSet`, `Include` | 對應 LS-DYNA 關鍵字卡片（官方 API Reference 與本地 `API reference — PyDYNA.html` 皆列出完整 Auto Keyword classes，涵蓋 Airbag、ALE、Battery、Boundary、Contact、Control、Damping、Database、Define、Element、EM、EOS、Fatigue、ICFD、IGA、Include、Initial、Load、Mat、Mesh、Node、Parameter、Part、Rigid、Rigidwall、Section、Sensor、Set 等） |
| `ansys.dyna.core.lib` | `deck`, `deck_loader`, `deck_plotter`, `card`, `card_set`, `option_card`, `series_card`, `table_card`, `table_card_group`, `text_card`, `field`, `field_schema`, `parameters`, `expression_evaluator`, `encrypted_keyword`, `validation_mixin`, `validators`, `transforms`, `io_utils` | 底層卡片序列化、驗證、參數表達式評估與繪圖基礎設施 |
| `ansys.dyna.core.run` | `run_dyna(input: str | object, **kwargs) -> str`, `HAS_DOCKER`, `MpiOption`, `Precision`, `MemoryUnit` | 本機或 Docker 啟動 LS-DYNA：`input` 可為 `.k` 路徑或 `Deck`；常用 `kwargs`：`mpi_option`（預設 `MpiOption.SMP`）、`precision`（預設 `Precision.DOUBLE`）、`version`、`executable`（僅 Linux）、`ncpu`（預設 `1`）、`memory`（預設 `20`）、`memory_unit`（`MB`/`GB`，預設 `MB`）、`working_directory`、`container`、`container_env`、`stream`（預設 `True`）、`activate_case`、`case_ids` |
| AI Agent 內建指令 | `python -m ansys.dyna.core agent [--env vscode\|cursor\|claude] [--copy\|--pointer\|--print] [--workspace <path>]` | 產生與當前安裝版本對齊之 `.agent/ansys.dyna.core.md`、`deck.md`、`keywords.md`、`patterns.md` 與工具指標（Python 可查 `ansys.dyna.core.AGENT_INSTRUCTIONS`） |

### 代表性官方範例重點（取自 `examples/` 實抓原始碼）
- **Buckling of Beer Can** (`Buckling_Beer_Can/plot_beercan.html`)：隱式非線性挫屈分析，示範 `ControlImplicitAuto`/`Dynamics`/`General`/`Solution`、`ContactAutomaticSingleSurfaceMortar`、`LoadNodePoint`、`DefineCurve` 與 `run_dyna(..., mpi_option=..., memory_unit=...)`。
- **Taylor Bar Impact** (`Taylor_Bar/plot_taylor_bar.html`)：速度參數掃描 + DPF 後處理，組合 `Mat003`、`SectionSolid`、`RigidwallPlanar`、`InitialVelocityGeneration`、`DatabaseGlstat`/`Matsum`/`Nodout`/`Elout`/`Rwforc`，以 `ansys.dpf.core` 讀取結果並用 `matplotlib` 繪製比較圖。
- **Plate Thickness Optimization** (`Optimization/Plate_Thickness_Optimization.html`)：板厚最佳化，搭配 `SectionShell`/`SectionSolid`、`ContactAutomaticSingleSurface`、`BoundarySpcSet`、`ansys.dpf.core.operators` 萃取目標函數進行迭代最佳化。
- **Jupyter Plotting Demo** (`jupyter_plotting_demo.html`)：示範 `ElementSolid`/`Node`/`SectionSolid` 建簡易六面體 deck 後使用 `deck.plot()`（自動偵測）與 `deck.plot(jupyter_backend='static')`（顯式後端）。

---

## 5. 限制、已知坑點或與 IronPython/ACT 的差異

- **舊 API 已棄用**：`ansys.dyna.core.solvers` 與 `ansys.dyna.core.pre` **已明確標註 deprecated 且不再支援**，新專案或腳本遷移時不可依賴這兩個子模組。
- **Python 版本敘述落差**：`installation.html` 仍標示 3.9–3.12，但 `changelog.html` `0.12.0` 已明載支援至 Python 3.14（`#1201`）；實務建置環境請以實際安裝之 wheel 支援範圍為準（目前本機測試環境為 Python 3.15.2，實跑前應確認相容虛擬環境）。
- **本機 `D:\ANSYS_DOC` 交叉比對**：
  - 本地 `D:\ANSYS_DOC\Documentation\API reference — PyDYNA.html` 為離線儲存之 Sphinx API 參考頁，確認收錄同一批 Auto Keyword classes 分類（Airbag 至 Set keywords）。
  - 本地 `LS-DYNA_Users_Guide.md`（L8814）僅在 Mechanical ACT command snippet / `getcommands` 元素情境提到 IronPython，並未涵蓋獨立 CPython `PyDYNA` 工作流。
- **與 Mechanical ACT / IronPython 的差異**：`PyDYNA` 直接以純 Python 物件操作 `.k` keyword deck 與呼叫 `local_solver`，完全脫離 Mechanical UI / IronPython 2.7 的限制，適合高度參數化的衝擊/跌落/挫屈批次分析（如官方範例中的 Taylor bar velocity sweep、Plate thickness optimization）。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 尚未深入的子連結
*本檔原列 2 項 `[待爬]` 已全數實抓並整合至第 1、4 節與下方狀態表（零剩餘 `[待爬]`）。*

### 已追蹤連結狀態表

| 頁面 | URL / 本地路徑 | 狀態 |
| --- | --- | --- |
| 首頁 | `https://dyna.docs.pyansys.com/version/stable/index.html` | `[已讀]` |
| Getting started | `https://dyna.docs.pyansys.com/version/stable/getting-started.html` | `[已讀]` |
| Installation | `https://dyna.docs.pyansys.com/version/stable/getting-started/installation.html` | `[已讀]` |
| Modules | `https://dyna.docs.pyansys.com/version/stable/getting-started/modules.html` | `[已讀]` |
| AI assistant integration | `https://dyna.docs.pyansys.com/version/stable/getting-started/agents.html` | `[已讀]` |
| Keyword and run example | `https://dyna.docs.pyansys.com/version/stable/getting-started/example.html` | `[已讀]` |
| User guide | `https://dyna.docs.pyansys.com/version/stable/user-guide/index.html` | `[已讀]` |
| API reference | `https://dyna.docs.pyansys.com/version/stable/api/index.html` | `[已讀]` |
| `run.local_solver` API | `https://dyna.docs.pyansys.com/version/stable/api/ansys/dyna/core/run/local_solver/index.html` | `[已讀]` |
| `run.options` API | `https://dyna.docs.pyansys.com/version/stable/api/ansys/dyna/core/run/options/index.html` | `[已讀]` |
| Examples 索引 + 代表範例原始碼 | `examples/index.html`（含 Beer Can、Taylor Bar、Optimization、Jupyter Plotting） | `[已讀]` |
| Examples（其他經典範例：`John_Reid_Pendulum`, `John_Reid_Pipe`） | `examples/John_Reid_Pendulum/...`, `examples/John_Reid_Pipe/...` | `[略過-非核心]` |
| Release notes (`0.6.0`–`0.12.1`) | `https://dyna.docs.pyansys.com/version/stable/changelog.html` | `[已讀]`（全歷史版本重大變更已萃取） |
| 本地 PyDYNA API HTML | `D:\ANSYS_DOC\Documentation\API reference — PyDYNA.html` | `[已讀]` |
| Contribute | `contributing.html` | `[略過-非核心]` |
