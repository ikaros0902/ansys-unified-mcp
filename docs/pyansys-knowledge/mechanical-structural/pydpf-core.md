# PyDPF - Core

> 官方文件入口：`https://dpf.docs.pyansys.com/version/stable`（本次讀取版本：**0.16.3**）

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **套件名稱**：`ansys-dpf-core`（模組匯入路徑 `ansys.dpf.core`）
- **定位**：Ansys Data Processing Framework (DPF) 的低階、物理場無關（physics-agnostic）Python 用戶端，透過 **gRPC** 或 **in-process** 與 DPF Server 通訊，以 `Field`、`FieldsContainer`、`Operator` 與 `Model` 處理大規模模擬資料前後處理。
- **作業系統支援**：Windows 10 與 Rocky Linux 8 以上（CentOS 7 須使用 DPF 2024 R2 / 8.2 以上）。
- **DPF Server 與支援之求解器檔案格式**（取自 `introduction.html`）：

| Solver | 支援檔案格式 | 最低 DPF Server / Ansys 版本 |
| --- | --- | --- |
| MAPDL | `.rst`, `.mode`, `.rth`, `.rfrq`, `.rdsp` | DPF 1.0+（Ansys 2021 R1） |
| MAPDL (PSD/PRS) | `.psd`, `.prs` | DPF 10.0+（Ansys 2025 R2 pre0） |
| LS-DYNA | `.d3plot`, `.binout` | DPF 4.0+（Ansys 2022 R2） |
| Fluent | CFF restart `.cas/dat.h5`, `.flprj` | DPF 7.0+（Ansys 2024 R1 pre0） |
| CFX | CFF `.cas/dat.cff`, `.res`, `.flprj` | DPF 7.0+（Ansys 2024 R1 pre0） |

- **PyDPF-Core ↔ Ansys 版本相容摘要**（取自 `getting_started/compatibility.html`）：
  - **Ansys 2024 R1 及以後**：`ansys-dpf-core >= 0.10.1`（`0.16.x` 官方保證支援 2026 R1、2025 R1/R2、2024 R1/R2）。
  - **Ansys 2022 R2 – 2023 R2**：`ansys-dpf-core` `0.10` – `0.15`（安裝時建議釘版 `ansys-dpf-core<0.16.0`）。
  - **Ansys 2022 R1**：`ansys-dpf-core<0.10.0`（0.3–0.9）。
  - **Ansys 2021 R2**：`ansys-grpc-dpf<0.4.0; ansys-dpf-core<0.10.0`。
  - **Ansys 2021 R1**：`ansys-grpc-dpf<0.3.0; ansys-dpf-core<0.3.0`。
- **Python 支援 policy**：本輪已讀頁面未直接列出單一固定 Python 上限；依安裝指南需搭配 `pip` 與對應平台/Python 版本之 wheelhouse。

---

## 2. 核心依賴套件與安裝指令

- **核心依賴套件**（取自 `getting_started/dependencies.html`）：`ansys-tools-common`、`google-api-python-client`、`grpcio`、`importlib-metadata`、`numpy`、`packaging`、`protobuf`、`psutil`、`setuptools`、`tqdm`；選用繪圖依賴為 `matplotlib` 與 `pyvista`（`ansys-dpf-core<0.10.0` 另依賴獨立套件 `ansys-dpf-gate`、`ansys-grpc-dpf`、`ansys-dpf-gatebin`）。
- **標準安裝（Ansys 2024 R1+）**：
  ```bash
  pip install ansys-dpf-core
  ```
- **含繪圖依賴（PyVista / VTK）**：
  ```bash
  pip install ansys-dpf-core[graphics]
  ```
  *（註：`[plotting]` 仍暫時可用，但官方警告即將棄用，應改用 `[graphics]`。）*
- **舊版 Ansys 釘版安裝**：
  - 2022 R2 – 2023 R2：`pip install "ansys-dpf-core<0.16.0"`
  - 2022 R1：`pip install "ansys-dpf-core<0.10.0"`
- **離線安裝（Wheelhouse）**：
  ```bash
  pip install --no-index --find-links=. ansys-dpf-core
  ```
  *（註：PyDPF-Core wheelhouse **不含**選用繪圖依賴，離線繪圖須另行下載 PyVista 與 matplotlib wheels。）*

---

## 3. 最小可行程式碼範例 (MWE)

```python
from ansys.dpf.core import Model
from ansys.dpf.core import examples

# 開啟 MAPDL 結果檔（或 DPF 支援的其他求解器格式）
model = Model(examples.find_simple_bar())
print(model)

# 擷取位移 X 分量並以網格繪圖（需安裝 [graphics]）
disp = model.results.displacement().X()
model.metadata.meshed_region.plot(disp.outputs.fields_container())
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 呼叫鏈 | Input | Output / 行為 |
| --- | --- | --- |
| `ansys.dpf.core.Model(data_sources)` | 結果檔路徑字串或 `DataSources` | 建立 `Model` 實例，封裝結果 metadata、mesh 與結果運算子 |
| `Model.results` → `displacement()` → `X()` | 可選 scoping / time_scoping（鏈式 operator） | 回傳位移 X 分量 operator |
| `Operator.outputs.fields_container()` | 無 | 執行 operator 並回傳 `FieldsContainer` |
| `Model.metadata.meshed_region.plot(fields_container)` | `FieldsContainer` | 透過 VTK / PyVista 渲染結果雲圖 |
| `dpf.start_local_server(ansys_path=...)` | 可選 Ansys/DPF 路徑 | 顯式啟動本機 DPF Server（亦支援 `Ans.Dpf.Grpc.bat` / `.sh` 獨立啟動） |
| `server.apply_context(dpf.AvailableServerContexts.premium)` | `premium` / `entry` | 切換伺服器授權情境（`Entry` 不進行任何 license checkout，`Premium` 允許） |
| `operator.specification.properties` | — | 查詢 operator 的 `license` 屬性（如 `any_dpf_supported_increments` 或 `None`） |

### DPF Server 偵測優先順序、獨立部署與 mTLS 安全（取自 `dpf_server.html`, `licensing.html`）
- **自動偵測順序**：(1) 環境變數 `ANSYS_DPF_PATH` → (2) 目前 Python 環境已安裝的獨立 DPF Server（最新版） → (3) Ansys Unified Install 內建 DPF Server → (4) `AWP_ROOTXXX` 環境變數（最新版）。
- **獨立 DPF Server**（6.0 / 2023 R2 起提供）：解壓縮後執行 `pip install -e .`，並**必須**設定 `ANSYS_DPF_ACCEPT_LA=Y`（接受 DPF Preview License Agreement）與 `ANSYSLMD_LICENSE_FILE=1055@<host>`（或本機 license 檔路徑）。Docker build 範例：`docker build . -t dpf-core:v2025.1.pre0 --build-arg DPF_VERSION=251`。
- **mTLS 安全預設變更**：自 **Ansys 2026 R1（DPF 2026.1.0 / kernel 11.0）與 PyDPF-Core 0.15.0**（以及 2025 R2 SP03、2025 R1 SP04、2024 R2 SP05）起，遠端 gRPC 預設啟用 mTLS；須在 client/server 雙端設定 `ANSYS_GRPC_CERTIFICATES`，或雙端設定 `DPF_DEFAULT_GRPC_MODE=insecure` 退回不加密模式。
- **授權檢查機制**：僅 pure source operators（無資料轉換）完全不檢查授權；只要涉及位置轉換（如 nodal ↔ elemental averaging），即使不 checkout 特定 increment 也須可連通 license server。常見 `any_dpf_supported_increments` 優先回退清單首幾項：`preppost`、`meba`、`mech_2`、`mech_1`、`ansys`、`dynapp`、`dyna` 等。
- **Operators 查詢入口**：
  - 新版 `https://developer.ansys.com/docs/dpf/operators-search`（實抓 4.38 MB React SPA，內含 950 處 `operators` 索引字串，需瀏覽器執行 JS 檢索；實抓亦見 `/docs/dpf/dpf-mechanical/api/Ans.DataProcessing/operators/...` 等 API 路徑，如 `delegate_to_operator`、`operator_changelog`）。
  - 舊版 `operator_reference_load.html` 僅為動態載入殼頁（`"Loading operators."`），靜態 HTML 不含清單；離線查詢應直接以 Python 檢查已安裝之 `ansys.dpf.core.operators`。

### 教學與範例代表性項目（取自 `tutorials/index.html`、`examples/index.html` 與實抓範例）
- **Tutorials 主題（14 類）**：Beginner（`DPF data structures`、`Processing data basics`）與 Common topics（`Import Data`、`Meshes`、`Process data with operators and workflows`、`Export data`、`Plot`、`Animate`、`Mathematics`、`Custom Operators and Plugins`、`Post-process distributed files`、`DPF server`、`Licensing`、`Mapping`）。
- **Examples 分類（16 類）**：Basic、Transient、Modal、Harmonic、Advanced（含 `ASME Sec VIII Div 2`、疲勞循環計算、incremental evaluation、server context licensing）、File IO（HDF5）、Plotting（`DpfPlotter`）、Distributed post、Python operator plugins、Averaging、Mesh operations、Cyclic symmetry、Fluids、Streamlines、LS-DYNA、CFX、Matrix operations。
- **LS-DYNA `d3plot` 單位坑點**（實抓 `examples/14-lsdyna/00-lsdyna_operators.html`，需 **DPF 6.1+**）：`d3plot` 本身**不含單位資訊**；若經 Mechanical 求解會產出 `file.actunits`，須以 `ds.add_file_path(actunits_path, "actunits")` 附加至 `DataSources` 才能正確取得網格與結果單位（如 `NMM: mm, ton, N, s`）。
- **基本範例重點**（實抓 `examples/00-basic/00-basic_example.html`）：`dpf.Model(examples.find_simple_bar())` 會自動於背景啟動 server，透過 `model.metadata.result_info` 與 `model.metadata.meshed_region` 檢查可用結果與網格規模；連線既有伺服器改用 `ansys.dpf.core.connect_to_server()`。

核心概念實體（取自 `user_guide/index.html`）：
- `DPF model`
- `Fields containers and fields`（physics-agnostic 數學量容器）
- `Operators`（可串接成可重用資料處理工作流）

---

## 5. 限制、已知坑點或與 IronPython/ACT 的差異

- **0.10 重大破壞性變更（Breaking Change）**：自 `ansys-dpf-core 0.10` 起，`ansys-dpf-gate`、`ansys-dpf-gatebin` 與 `ansys-grpc-dpf` 已整併入 `ansys-dpf-core` 內部模組，不再作為獨立依賴套件；因此官方放棄對 **Ansys 2022 R2 以前版本**的支援。
- **`[plotting]` 即將棄用**：安裝繪圖功能應統一改用 `ansys-dpf-core[graphics]`。
- **離線 Wheelhouse 陷阱**：不包含 PyVista / matplotlib。
- **與 Mechanical ACT 後處理的差異（對照本地 `Ansys_Scripting_in_Mechanical_Guide.md`）**：
  - Mechanical ACT 後處理 API 不支援 `/FCOMP` 壓縮結果檔、不支援 mesh node merge、不支援 `ShellPosition`、不支援外部求解器之 `ElemNodal` scoping 或 `Solution Combination`。
  - PyDPF-Core 透過獨立 DPF Server 直接讀寫 `.rst` / `.d3plot` / `.h5` 等檔案，可在純 CPython / 無 GUI 環境串接 operator pipeline，亦可作為 `PyDPF-Post` 與 `PyDPF-Composites` 的底層引擎。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 尚未深入的子連結
*本檔原列 3 項 `[待爬]` 已全數實抓核實並整合至第 4 節與下方狀態表（零剩餘 `[待爬]`）。*

### 已追蹤連結狀態表

| 頁面 | URL | 狀態 |
| --- | --- | --- |
| 首頁 | `https://dpf.docs.pyansys.com/version/stable/index.html` | `[已讀]` |
| Introduction | `https://dpf.docs.pyansys.com/version/stable/introduction.html` | `[已讀]` |
| Getting started | `https://dpf.docs.pyansys.com/version/stable/getting_started/index.html` | `[已讀]` |
| Installation | `https://dpf.docs.pyansys.com/version/stable/getting_started/install.html` | `[已讀]` |
| Compatibility | `https://dpf.docs.pyansys.com/version/stable/getting_started/compatibility.html` | `[已讀]` |
| DPF Server | `https://dpf.docs.pyansys.com/version/stable/getting_started/dpf_server.html` | `[已讀]` |
| Dependencies | `https://dpf.docs.pyansys.com/version/stable/getting_started/dependencies.html` | `[已讀]` |
| Licensing | `https://dpf.docs.pyansys.com/version/stable/getting_started/licensing.html` | `[已讀]` |
| Operator reference 入口 | `https://dpf.docs.pyansys.com/version/stable/operator_reference.html` | `[已讀]` |
| 新版 DPF Operators Search | `https://developer.ansys.com/docs/dpf/operators-search` | `[已讀]`（React SPA 4.38MB，需 JS 檢索） |
| Legacy Operators 清單 | `https://dpf.docs.pyansys.com/version/stable/operator_reference_load.html` | `[略過-非核心]`（JS 動態載入殼頁，無靜態清單） |
| Tutorials 索引（14 類） | `https://dpf.docs.pyansys.com/version/stable/tutorials/index.html` | `[已讀]` |
| Examples 索引（16 類）+ 代表範例（Basic / LS-DYNA） | `examples/index.html`, `00-basic_example.html`, `00-lsdyna_operators.html` | `[已讀]` |
| User guide | `https://dpf.docs.pyansys.com/version/stable/user_guide/index.html` | `[已讀]` |
| API reference | `https://dpf.docs.pyansys.com/version/stable/api/index.html` | `[已讀]` |
| Contribute | `contribute/index.html` | `[略過-非核心]` |
