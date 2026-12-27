# 官方 CFX 與 TurboGrid 範例指南 (Official Verified Examples)

> [!NOTE]
> 本參考手冊彙整 ANSYS CFX 與 PyTurboGrid 官方公開範例連結、核心執行步驟與客觀驗收標準。
> 所有網格與輸入檔案一律透過官方 download manager 或本機授權範例庫取得。

## 範例 1：PyCFX 靜態混合器 (Static Mixer)

- **官方文檔來源**：[PyCFX Static Mixer Example](https://cfx.docs.pyansys.com/version/stable/examples/01-introductory-example-static-mixer.html)
- **開源倉庫與授權**：`ansys/pycfx`（授權：`MIT`）
- **幾何與輸入資源**：`StaticMixerMesh.gtm`（由 `download_manager.download_file("StaticMixerMesh.gtm", "pycfx/static_mixer")` 取得）

### 核心實施步驟

1. 啟動 `pycfx.PreProcessing.from_install()` 並建立新 case，匯入 `StaticMixerMesh.gtm`。
2. 指派流體材料 `Water`、參考壓力 `1 [atm]`、`Thermal Energy` 與 `k epsilon` 湍流模型。
3. 建立兩個不同溫度的速度入口（`315 [K]` 與 `285 [K]`，法向速度 `2 [m s^-1]`）與 `0 [Pa]` 平均靜壓出口。
4. 設定 `Advection Scheme`、`Physical Timescale = 2 [s]`，檢查 `get_physics_messages(severity="All")` 無錯誤後輸出 `static_mixer.def`。
5. 以 `pycfx.Solver.from_install()` 求解並透過 `PostProcessing` 讀取結果檔。

### 客觀驗收條件 (Verification Condition)

- 質量與能量不平衡率（Imbalance）均 `< 1%`。
- 出口混合平均溫度介於 `285 K` 與 `315 K` 之間且符合熱平衡估算（誤差 `<= 1%`）。

## 範例 2：PyTurboGrid 多葉排網格生成 (Multi Blade Row Meshing)

- **官方文檔來源**：[PyTurboGrid Documentation & Examples](https://turbogrid.docs.pyansys.com/version/stable/examples/index.html)
- **開源倉庫與授權**：`ansys/pyturbogrid`（授權：`MIT`）
- **幾何與輸入資源**：依官方範例使用 `.inf` / 葉型曲線檔案（`download_file` 動態取得）

### 核心實施步驟

1. 啟動 PyTurboGrid 工作階段並讀取轉子/靜子葉型幾何與子午面輪廓（Hub / Shroud）。
2. 為各葉排定義 ATM Optimized 拓撲與目標邊界層首層高度（對應 $y^+ \approx 1\text{–}30$）。
3. 生成結構化六面體葉道網格並匯出 `.gtm` 或 `.cgns` 供 CFX-Pre 匯入。
4. 於 CFX-Pre 中建立旋轉域與靜止域並設定 Stage / Frozen Rotor 交界面。

### 客觀驗收條件 (Verification Condition)

- 網格品質檢核無負體積元素（Minimum Orthogonality Angle `> 20 deg`、最大長寬比可控）。
- 葉排間交界面網格面積覆蓋率完整，無未匹配面（Unmapped Interface Warning）。

## 範例 3：PyCFX 與本機工作流銜接說明

- 詳細的本機 PyCFX API 操作片段與限制，見 [官方實作流程](official_practical_workflow.md)。

## 取得紀錄與版本控管說明

1. **官方下載原則**：輸入檔案一律優先透過官方 `download_file()` API 或快取取得，禁止將大型二進位網格硬編碼納入技能庫。
2. **雜湊校驗**：下載之資源檔案應以 `SHA-256` 驗證完整性。
3. **授權分離**：範例程式碼依 MIT / Apache-2.0 授權參考；CFX / TurboGrid 求解需本機合法商業授權，無授權環境自動使用 `--dry-run` 驗證 CLI 與 CCL 配置。
