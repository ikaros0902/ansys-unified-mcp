# PyChemkin (`ansys-chemkin-core`)

> 資料來源：https://chemkin.docs.pyansys.com/version/stable/（套件版本 **`0.3.0`**，release notes 日期 2026-11-04，抓取方式：`curl.exe -sL`）

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

| 項目 | 官方規格 |
| :--- | :--- |
| **套件名稱** | `ansys-chemkin-core`（PyChemkin） |
| **API 文件版本** | `core.__version__ = '0.3.0'` |
| **官方定位** | 提供 Ansys Chemkin 化學反應動力學、物性/反應速率工具與反應器模型的 Pythonic 介面（直接載入原生 Chemkin library，以 Mixture-centric 架構運作）。 |
| **支援 ANSYS Chemkin 版本** | **Ansys Chemkin 2025 R2 及更新版本**（部分 0.3.0 新功能如 `set_auto_ignition_check` 與 Jupyter license check-in 修復需 **Chemkin 2027 R1**）。 |
| **Python 版本** | **Python 3.10 ≤ version < 4.0** |
| **環境變數設定** | 使用 `ANSYSxxx_DIR` 指向安裝的 `ANSYS` 目錄（例：`$env:ANSYS261_DIR = "C:\Program Files\ANSYS Inc\v261\ANSYS"`）；多版本並存時預設選最新，可用 `PYCK_CHEMKIN_VER="261"` 指定版本（設為 `0` 或移除還原預設）。 |

---

## 2. 核心依賴套件與安裝指令

```bash
# PyPI 安裝
python -m pip install ansys-chemkin-core

# 原始碼開發安裝
python -m pip install --upgrade pip
python -m pip install -e .

# 建置與安裝 wheel
python -m pip install build
python -m build
python -m pip install dist\ansys_chemkin_core-*.whl
```

驗證安裝（`import` 時會初始化原生 Chemkin library 並回報版本）：
```python
import ansys.chemkin.core
```

**Linux 額外要求**：啟動 Python 前除了設定 `ANSYSxxx_DIR`，還須 `source` Chemkin `bin` 目錄下的 `chemkin_setup.ksh` 或 `chemkin_setup.csh`。

---

## 3. 最小可行程式碼範例 (MWE)

節錄自官方 [User guide](https://chemkin.docs.pyansys.com/version/stable/user-guide.html)：

```python
import os
import ansys.chemkin.core as chemkin

# 建立 GRI 3.0 chemistry set
mech_dir = os.path.join(chemkin.ansys_dir, "reaction", "data")
mech_file = os.path.join(mech_dir, "grimech30_chem.inp")
therm_file = os.path.join(mech_dir, "grimech30_thermo.dat")
tran_file = os.path.join(mech_dir, "grimech30_transport.dat")

GasMech = chemkin.Chemistry(
    chem=mech_file, therm=therm_file, tran=tran_file, label="GRI 3.0"
)
status = GasMech.preprocess()
if status != 0:
    print(f"Preprocessing error. Code = {status}. Summary: {GasMech.summaryfile}")
    raise SystemExit(status)

# 建立空氣混合物並計算密度
air = chemkin.Mixture(GasMech)
air.pressure = 1.0 * chemkin.P_ATM  # 單位：dynes/cm2 (CGS)
air.temperature = 300.0              # 單位：K
air.X = [("O2", 0.21), ("N2", 0.79)]

print(f"Pressure = {air.pressure / chemkin.P_ATM} [atm]")
print(f"Temperature = {air.temperature} [K]")
air.list_composition(mode="mass")
print(f"Mixture density = {air.RHO} [g/cm3]")
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 四大核心物件 / 模組 | 說明 |
| :--- | :--- |
| `chemkin.Chemistry(chem, therm, tran, label)` → `.preprocess()` | 管理反應機構、熱力學與傳輸資料集合；回傳 `0` 代表成功，失敗可查 `summaryfile`。 |
| `chemkin.Mixture(GasMech)` | 氣體混合物物件，可設定 `pressure`, `temperature`, `X`（莫耳分率），讀取 `RHO`（密度）、呼叫 `list_composition(mode="mass")`。 |
| `Stream` (`inlet` 模組) | 具質量流率（mass flow rate）屬性的混合物物件。 |
| 反應器子套件（Reactor Models） | `batchreactors`、`stirreactors`（含 `0.3.0` 新增 `TransientPSR`）、`flowreactors`、`premixedflames`、`diffusionflames`、`engines`、`shock`、`hybridreactornetwork`。 |
| 輔助與後處理模組 | `chemkin_solution_utility`（含 XML 結果檔匯入）、`chemkin_wrapper`（Chemkin-CFD-API）、`particles`（氣溶膠 Gamma/lognormal）、`realgaseos`、`surface` / `surface_chemistry`、`constants`。 |
| 內建說明函式 | `ansys.chemkin.core.help()`、`keywordhints()`、`phrasehints()`。 |

---

## 5. 限制、已知坑點或與 IronPython/ACT/GUI 腳本的差異

1. **CGS 單位制坑點**：官方範例顯示 `air.pressure` 使用 **`dynes/cm2`**（須乘 `chemkin.P_ATM`），密度 `air.RHO` 為 **`g/cm3`**，與一般 CFD/PyFluent 預設 SI 單位（Pa、kg/m³）不同，串接時務必換算。
2. **`import` 即初始化原生庫與授權**：`import ansys.chemkin.core` 會立即載入本機原生 Chemkin 函式庫；若 `ANSYSxxx_DIR` 錯誤或無有效授權，在 import 階段即會失敗。
3. **Jupyter License Check-in 問題**：在 `0.3.0` changelog 中修復了在 Jupyter Notebook 執行範例後的授權釋放問題，但官方明註該修復需 **Chemkin 2027 R1**。
4. **Linux Shell 前置腳本**：必須先 `source chemkin_setup.ksh` 或 `chemkin_setup.csh`，否則原生動態庫可能無法載入。
5. **非遠端 gRPC 服務**：採直接載入本機 `chemkin.win64` 等原生模組，與 PyFluent / PyCFX 的 client-server gRPC 架構不同。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 已追蹤連結狀態表

| 狀態 | URL | 備註 |
| :---: | :--- | :--- |
| `[已讀]` | `https://chemkin.docs.pyansys.com/version/stable/` | 首頁總覽 |
| `[已讀]` | `https://chemkin.docs.pyansys.com/version/stable/getting-started.html` | 前置條件、2025 R2+、Python 3.10+、`ANSYSxxx_DIR`、`PYCK_CHEMKIN_VER` |
| `[已讀]` | `https://chemkin.docs.pyansys.com/version/stable/user-guide.html` | 四大核心物件與完整 MWE 範例 |
| `[已讀]` | `https://chemkin.docs.pyansys.com/version/stable/api/index.html` | API reference 總覽 |
| `[已讀]` | `https://chemkin.docs.pyansys.com/version/stable/api/ansys/chemkin/core/index.html` | 完整子套件與模組清單、`__version__ = '0.3.0'` |
| `[已讀]` | `https://chemkin.docs.pyansys.com/version/stable/examples/index.html` | Examples 目錄（已抓檔） |
| `[已讀]` | `https://chemkin.docs.pyansys.com/version/stable/artifacts.html` | Artifacts 頁（已抓檔） |
| `[已讀]` | `https://chemkin.docs.pyansys.com/version/stable/changelog.html` | `0.3.0` (2026-11-04) 發行紀錄 |
| `[略過-非核心]` | `https://chemkin.docs.pyansys.com/version/stable/contributing.html` | 貢獻指南 |
| `[略過-非核心]` | `https://chemkin.docs.pyansys.com/version/stable/_sources/index.rst.txt` | RST 原始檔 |

### 尚未深入的子連結清單（`[待爬]`）
- 無（本專案 L1/L2 核心文件與 API 索引已全數讀齊）。
