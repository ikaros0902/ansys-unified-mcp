# PyEDB (`pyedb`)

> 來源文件：[`https://edb.docs.pyansys.com/version/stable/`](https://edb.docs.pyansys.com/version/stable/)（文件版本：**0.90.0**）

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PyEDB（PyPI 套件：`pyedb`；模組：`pyedb`、`pyedb.grpc.edb`）。
- **授權**：MIT License（需合法授權之本機或遠端 Ansys Electronics Desktop）。
- **架構定位**：高階 Python PCB / 佈局自動化介面，封裝底層的 Ansys EDB 引擎（透過 `gRPC` 或選用的 `.NET` / `pythonnet` 後端）。
- **Ansys 版本與後端相容性（首頁 Note 與 `grpc_api/index.html`）**：
  - **預設後端**：在 PyEDB 0.90.0 中，首頁 Note 明載**未指定旗標時預設選擇 gRPC 後端**。
  - **gRPC 相容門檻**：首頁 Note 明載 **PyEDB gRPC 支援需要 Ansys release 2026.1 或更新版本**（若在 2025.2 或更低版本指定 gRPC，會報錯指出該後端不支援此版本）。
  - **Fast Mode**：**Service Pack 2026.1.2** 引入 gRPC "fast mode"，繞過網路傳輸、完全於記憶體中處理以大幅提速。
  - **.NET 後端（選用）**：基本 `pip install pyedb` 不再內附 DotNet 依賴；若要使用 `grpc=False`，必須額外安裝 `pip install pyedb[dotnet]`。

> **文件內部矛盾提醒（依原文忠實記錄）**：首頁（0.90.0 Note）明載「**預設選擇 gRPC 後端**」且「需要 **2026.1+**」；但 `grpc_api/index.html` 子頁仍保留舊段落寫道「預設值 `grpc=False`（DotNet）且 2025.2 beta 相容 gRPC」。實作與部署時應以**明確傳入 `grpc=True/False`** 並搭配實際安裝版本驗證為準。

## 2. 核心依賴套件與安裝指令

```bash
# 基本安裝（僅含 gRPC 基底套件，不含 DotNet）
pip install pyedb

# 若需升級對應的底層 gRPC client
pip install --upgrade ansys-edb-core

# 若需使用舊版 .NET (pythonnet) 後端 (grpc=False)
pip install pyedb[dotnet]

# 從 GitHub 安裝開發版
pip install git+https://github.com/ansys/pyedb
```

## 3. 最小可行程式碼範例 (MWE)

### 驗證安裝與開啟/建立 EDB

```python
from pyedb import Edb

# 使用 gRPC（顯式指定版本）
edb = Edb(edbpath="my_board.aedb", version="2026.1", grpc=True)
# 或顯式匯入 gRPC 類別
from pyedb.grpc.edb import Edb as GrpcEdb
```

### 建立材料、疊層與共面波導 (CPW) 傳輸線

```python
from pyedb import Edb
from pyedb.libraries.rf_libraries.base_functions import CPW

edb = Edb(version="2026.1")

edb.materials.add_conductor_material(name="gold", conductivity=4.1e7)
edb.materials.add_dielectric_material(
    name="silicon", permittivity=11.9, dielectric_loss_tangent=0.01
)
edb.materials.add_dielectric_material(
    name="air", permittivity=1, dielectric_loss_tangent=0
)

edb.stackup.add_layer(
    layer_name="METAL_BOT", material="gold", thickness="4um",
    layer_type="signal", fillMaterial="air",
)
edb.stackup.add_layer(
    layer_name="substrate", base_layer="METAL_BOT", material="silicon",
    thickness="100um", layer_type="dielectric",
)
edb.stackup.add_layer(
    layer_name="METAL_TOP", base_layer="substrate", material="gold",
    thickness="4um", layer_type="signal", fillMaterial="SiO2",
)

cpw = CPW(
    edb_cell=edb, width=10e-6, gap=5e-6, layer="METAL_TOP",
    ground_net="GND", ground_layer="METAL_BOT", length=1e-3,
)
cpw.substrate.er = edb.materials["silicon"].permittivity
cpw.substrate.h = 100e-6
cpw.create()

edb.save()
edb.close()
```

### 常見 CLI 指令（支援 `pyedb` 或 `pyaedt edb`，皆支援 `--json`）

```bash
pyedb --json version
pyedb create --path my_board.aedb --version 2026.1
pyedb save --path my_board.aedb --output my_board_copy.aedb
pyedb exec my_script.py --path my_board.aedb
pyedb export ipc2581 --path my_board.aedb --output board.xml
pyedb export hfss --path my_board.aedb --output out_dir
pyedb config export --path my_board.aedb --output config.json
pyedb config apply --path my_board.aedb --config config.json
```

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

- **入口類別**：`pyedb.Edb`（或 `pyedb.grpc.edb.Edb`）
  - `Edb(edbpath=..., version="2026.1", edbversion=..., grpc=True|False)`
  - `save()`、`close()`
- **材料與疊層**：
  - `edb.materials.add_conductor_material(name, conductivity)`
  - `edb.materials.add_dielectric_material(name, permittivity, dielectric_loss_tangent)`
  - `edb.stackup.add_layer(layer_name, material, thickness, layer_type, base_layer=..., fillMaterial=...)`
- **Net 與 Component 操作（`common_tasks.html`）**：
  - `net = edb.nets["DDR0_DQ0"]` → `net.name = "DDR0_DQ0_NEW"`
  - `list(edb.nets.netlist.keys())` → 取得所有網路名稱
  - `comp = edb.components["R1"]` → `comp.location` / `comp.location = [0.01, 0.02]`
- **SIwave DC IR 模擬設定與激勵源**：
  - `setup = edb.create_siwave_dc_setup("my_dc_analysis")`
  - `vrm = edb.components.Others["J1"]` → `pos = vrm.pins["1"]`, `neg = vrm.pins["2"]`
  - `edb.excitation_manager.create_voltage_source(terminal=pos, ref_terminal=neg, magnitude=3.3, phase=0)`
- **進階內建 RF 元件庫**：`pyedb.libraries.rf_libraries.base_functions.CPW`
- **公用 gRPC API 模組**：
  - `pyedb.grpc.edb.Edb`：主入口類別，支援 `import_layout_file("my_board.brd")`、`cutout(signal_list=[...], reference_list=[...])`、`export_hfss("output_dir")`，並涵蓋 IPC2581 / HFSS / Q3D 匯出與 HFSS / SIwave / RaptorX 模擬設定。
  - `pyedb.grpc.database`：包含 12 個子套件（`definition`、`geometry`、`hierarchy`、`inner`、`layers`、`layout`、`net`、`ports`、`primitive`、`simulation_setup`、`terminal`、`utility`）與 13 個子模組（`components`、`definitions`、`design_options`、`general`、`hfss`、`layout_validation`、`modeler`、`nets`、`padstacks`、`simulation_setups`、`source_excitations`、`stackup`、`variables`）。
- **聲明式設定系統（`configuration/index.html`）**：支援以 JSON / TOML 完整描述 stackup、material、component、padstack、port/excitation 與 HFSS/SIwave solver setup，並附物件導向 builder API（提供 session-aware `get()` 與 `save_to_json` / `to_json`）。細粒度幾何編輯、複雜電氣規則 net-class、動態演算法佈局修改或深層物件修復則建議改用 PyEDB Python API 直接操作（可於同一 session 混用）。

## 5. 限制、已知坑點或與 IronPython/COM/ACT 的差異

- **與 `PyEDB-Core` / `ansys-edb-core` 的名稱混淆風險**：
  - `Getting started` 頁特別警告：不要混淆 **PyEDB**（高階 API，`pyedb`）與 **ansys-edb-core** / **PyEDB-Core**（底層 gRPC client）。相關說明亦請參見同目錄 [`pyedb-core.md`](./pyedb-core.md)。
- **在 `Hfss3dLayout` 內啟動為唯讀**：`grpc_api/index.html` 明載若在 `HfssdLayout` 內啟動 EDB，EDB 僅提供 **read-only mode**。
- **DotNet 依賴拆分為選用**：直接 `pip install pyedb` 後若呼叫 `grpc=False`，將報錯「**DLL failed to initialize**」，必須改裝 `pip install pyedb[dotnet]`。
- **Linux 部署建議**：.NET 透過 `pythonnet` 載入 CLR 且強制要求同機安裝 AEDT；Linux 部署長期強烈建議走 gRPC 後端。
- **文件版本過渡殘留**：如第 1 節所述，`0.90.0` 文件中存在「預設 gRPC vs 預設 DotNet」、「`version` vs `edbversion` 參數名」與「`2026.1+` vs `2025.2 beta`」的新舊文字並存現象。

## 6. 尚未深入的子連結清單（`[待爬]`）與已追蹤連結狀態表

| 狀態 | URL | 說明 |
| --- | --- | --- |
| `[已讀]` | `https://edb.docs.pyansys.com/version/stable/index.html` | 首頁（0.90.0、gRPC 預設與 fast mode、dotnet 選用） |
| `[已讀]` | `https://edb.docs.pyansys.com/version/stable/getting_started/index.html` | 架構元件堆疊與 .NET interop 說明 |
| `[已讀]` | `https://edb.docs.pyansys.com/version/stable/getting_started/installation.html` | 安裝指令與驗證範例 |
| `[已讀]` | `https://edb.docs.pyansys.com/version/stable/getting_started/backend_compatibility_migration.html` | 後端相容與遷移政策 |
| `[已讀]` | `https://edb.docs.pyansys.com/version/stable/getting_started/cli.html` | `pyedb` / `pyaedt edb` CLI 指令 |
| `[已讀]` | `https://edb.docs.pyansys.com/version/stable/user_guide/index.html` | User Guide 總覽 |
| `[已讀]` | `https://edb.docs.pyansys.com/version/stable/user_guide/intro.html` | 建立材料/疊層/CPW 範例 |
| `[已讀]` | `https://edb.docs.pyansys.com/version/stable/user_guide/common_tasks.html` | Nets / Components / SIwave DC setup |
| `[已讀]` | `https://edb.docs.pyansys.com/version/stable/grpc_api/index.html` | gRPC API 入口與說明 |
| `[已讀]` | `https://edb.docs.pyansys.com/version/stable/configuration/index.html` | JSON/TOML 聲明式設定檔與物件導向 builder API |
| `[已讀]` | `https://edb.docs.pyansys.com/version/stable/autoapi/pyedb/grpc/edb/index.html` | `pyedb.grpc.edb.Edb` 類別摘要與 cutout/import/export 範例 |
| `[已讀]` | `https://edb.docs.pyansys.com/version/stable/autoapi/pyedb/grpc/database/index.html` | `database` 12 個子套件與 13 個子模組清單 |
| `[略過-非核心]` | `https://edb.docs.pyansys.com/version/stable/getting_started/contribution_guide.html` | 貢獻指南 |
