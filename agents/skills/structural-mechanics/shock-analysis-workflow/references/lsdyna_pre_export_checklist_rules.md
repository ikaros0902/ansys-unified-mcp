# LS-DYNA 衝擊前處理與匯出前通用檢查規則

本文件定義 ANSYS Mechanical LS-DYNA 顯式方波衝擊（Square Wave Shock）分析的通用前處理順序、單位鎖定、換算公式、ELFORM 預設與 `.k` 匯出前 QA Gate。

> [!NOTE]
> 所有命名、門檻與輸出目錄均為跨專案通用範本；實作時請由參數或設定檔注入路徑與專案規範表，切勿寫死本機絕對路徑或單一專案識別資訊。

---

## 一、單位制記錄與命名相容性（G0）

1. **唯讀記錄現行單位制（不強制切換、不發警告）**
   - G0 僅讀取並記錄目前 Mechanical 工作階段所設定之單位制（`ActiveUnitSystem` / `CurrentUnitSystem`），只要可正常讀取即判 **`PASS`**；僅在單位制缺失或無法讀取時判 `FAIL`。
   - **後續換算注意**：計算淨重與衝擊查表時以 `kg` 為主基準；解析 `b.Mass` 等字串質量欄位時，須對單位執行 `.strip("[]")` 去除方括號（例如 `[kg]`、`[g]`、`[t]`），避免單位解析失敗或 1,000 倍量級誤差。
2. **命名大小寫不限與相容前綴**
   - `Scr_` 與 `scr_` 前綴大小寫不拘，**不針對大小寫混用發出警告或阻斷**；前綴數量僅作資訊性記錄。
   - Contact 配對 Named Selection 同時相容 **`Connect_`** 與 **`Connect `**（空白前綴）兩種寫法，比對時不分大小寫。

---

## 二、通用 G0–G7 稽核順序、交付物與互動停頓契約

嚴禁在材料尚未指派前計算淨重或決定衝擊等級，必須依序推進並落實各 Gate 交付物與使用者確認點：

| Gate | 核心稽核項 | 產出交付物（Report / Artifact / JSON） | 停頓與使用者互動契約（Stop & Ask） |
| :--- | :--- | :--- | :--- |
| **G0** | 唯讀記錄現行 Mechanical 單位制（忽略 `Scr_` / `scr_` 大小寫差異，僅於單位制無法讀取時 `FAIL`） | G0 單位制記錄摘要（`audit.json` `G0`） | 僅在單位制缺失／無法讀取時停頓排查；其餘直接 `PASS` |
| **G1** | **三步驟材料指派**：(1) 先讀取現行模型 Engineering Data 可用材料 → (2) 依幾何命名（不分大小寫關鍵字／token／別名）對照可用材料批次指派 → (3) **僅針對無法確信匹配（未指派或歧義）之零件詢問使用者**；完成後執行密度／質量異常檢查（`empty=0`、無誤留預設 `Structural Steel`、`[kg]` `.strip("[]")`） | Engineering Data 可用材料清單、材料指派統計表、`[Mat] Unassigned_Bodies` NS、`audit.json` `G1` | 僅於存在無法確信匹配（未指派／歧義）之零件，或偵測到異常質量暴衝（`> 1e5 kg` / `>= 1e6 kg`）時停頓請使用者覆核 |
| **G2** | `Connect_` / `Connect ` 接觸配對與淨重計算（排除 `Suppressed` 與 `"fixture" in name.lower()`） | Contact 清單與淨重摘要（kg）、`audit.json` `G2` | 淨重異常或無匹配接觸時停頓確認 |
| **G3** | Remote Point / Joint 完整性（無 Under/Over-defined）與防飛件（零約束）檢查 | Connection 診斷表、零約束飛件清單、`audit.json` `G3` | 偵測到高風險零約束零件（尤其大質量件）時停頓確認固定方式 |
| **G4** | 節點/元素 > 0、強制 `Linear`（禁二階）、CFL 步長與品質指標 | Mesh 統計與 CFL 報告（`lsdyna_mesh_audit_and_cfl_report.py`）、`audit.json` `G4` | 極短邊熔斷或 `N_bad > 0` 需授權局部 Defeature 時停頓確認 |
| **G5** | 薄殼厚度 `> 0`、`ELFORM` 16/13/10/-2 對應完整 | Section / ELFORM 覆蓋表、`audit.json` `G5` | **強制停頓（G5→G6 門禁）**：須依第六節清單與回覆範本取得使用者確認後才進 G6 |
| **G6** | 依淨重查表推導速度、雙載荷並存、6-face 僅 1 Active、L10/L10.5 治具切換 | 載荷參數摘要、`.k` 匯出清單、`audit.json` `G6` | 覆寫既有 `.k` 或修改預設物理參數須由使用者明確授權 |
| **G7** | `.k` 關鍵字完整性、無 `NaN`/`inf`、`*PART` `SECID`/`MID` 均已定義 | `kfile_static_validator.py` 驗證報告（JSON / Exit Code 0） | 任何 `FAIL` 阻斷送算，修畢重驗至 Exit Code 0 |

### G1 與 G4 關鍵實務陷阱（Gotchas）

- **G1 三步驟強制流程（先盤點 Engineering Data）**：(1) 先讀取現行模型 `Model.Materials` / Engineering Data 實際可用材料清單；(2) 以幾何命名對照可用材料（不分大小寫關鍵字／token／別名）盡可能完成批次指派；(3) **僅針對無法確信匹配（未指派或歧義）之零件詢問使用者**，同時保留密度／質量異常暴衝檢查（`[kg]` 須 `.strip("[]")`）。
- **G1 Multibody Sibling Recovery**：多體零件（Multi-Body Part）中若父件或外殼名稱含 `COVER`/`CHASSIS`，子件扣件（`SCREW`/`TPIN`/`STANDOFF`）必須以 **`Body.Id`**（而非 `Part.Id`）各自作用域與比對，嚴禁讓父層外殼關鍵字遮蔽同層兄弟扣件。
- **G4 `GenerateMesh()` 前清障**：執行 `GenerateMesh()` 前必須先清除或修復狀態為 `UnderDefined` 的 `AutomaticMethod`，否則 Mechanical 會中止網格生成或殘留未劃分體。
- **G4 `TimeStepCalc` 單例不可刪除**：`ExtAPI.DataModel.CreateObject("TimeStepCalc", "LSDYNA")` 一旦建立即**無法透過 `DataModel.Remove()` 刪除**；反覆建立會造成樹狀列堆積與狀態污染，必須偵測並重用既有單例物件。
- **G4 Mechanical 2025 R1 指標與顯式長度差異**：Mechanical 2025 R1 暴露 `MeshMetricType.OrthogonalAngle` 而非 `OrthogonalQuality`；顯式 CFL 判讀必須使用 `CharacteristicLengthLSD`（非內建 `CharacteristicLength`，兩者在 Quad/Hex 幾何定義不同）。

---

## 三、通用衝擊換算公式與雙載荷互斥

依專案衝擊規範查表取得 `(G, Vcips)`（可參考 `model_pre_export_audit.py` 的 `calculate_sw_shock_params` 預設 7 段表，或以專案表覆寫）：

```text
Ts = Vcips * 2.54 / 100 / G / 9.80665      # Pulse duration (s)
VelList(t) = G * (-1) * 9806.65 * (Ts - t)  # Velocity history (mm/s)
```

- **方向符號**：目標為 **`+` 向**（正軸向）時，須先將 `G` 乘以 **`-1`** 再代入公式。
- **未定義參數**：rise/fall time、duration tolerance 與 rebound 未指定時，預設 `t1 = 0`（理想階躍起點）。

| 載荷層級 | 命名範本 | 作用域（Scoping） | 規則 |
| :--- | :--- | :--- | :--- |
| `InitialConditions` | `Scr_Initial_vel_<face>` | 受測本體（`Scr_All_Bodies`） | 與分析層 `Velocity` **刻意並存** |
| 分析層 `Velocity` | `Scr_Velocity_<face>` | 治具／邊界（`scr` + `fixture`） | 6 方向僅 **1 個 `Active`**，其餘 **5 個 `Suppressed`** |

---

## 四、通用 ELFORM 預設建議

| 單元類型 | 建議 `ELFORM` | 對應 Named Selection | 備註 |
| :--- | :---: | :--- | :--- |
| Shell（薄殼） | **`16`** | `scr_shell_ex16` | 全積分薄殼預設 |
| Rubber Tetra（橡膠四面體） | **`13`** | `scr_rubber_tetra_ex13` | 彈性體抗體積鎖死預設 |
| Normal Tetra（一般四面體） | **`10`** | `scr_tetra_ex10` | 一般實體四面體預設 |
| Hex（六面體） | **`-2`** | `scr_hex_ex-2` | 現行標準；避免使用舊版 `scr_hex_ex10` |

> [!CAUTION]
> 顯式衝擊模型一律禁止二階元素（`Tri6`、`Quad8`、`Tet10`、`Hex20`）。

### 防飛件檢查（Floating / Unconstrained Body Check）

- **執行時機**：須於 **G2（Contact）與 G3（Connection）皆完成後**執行。
- 當全域 `Body Interaction` 為 `Frictionless`（摩擦係數 0）且無 Shared Topology 時，每個非 `fixture` 的 Active Body 必須至少被 `Bonded Contact`、`Remote Point`、`Joint` 或 `Shared Topology` 其中之一約束。
- 零約束零件若被外殼包覆（`gap = 0 mm`）未必會穿牆飛出，但在 `Frictionless` 下會產生自由剛體位移與碰撞雜訊（`model_pre_export_audit.py` G3 仍判 **`FAIL`** 供覆核，優先確認大質量件如導風罩是否缺固定）。

### 通用 Revolute Joint 辨識規則

1. **機構語意規則**：可動件含 `LEVER` / `LATCH` / `HINGE` / `DOOR` / `HANDLE`，配對承載體 `CARRIER` / `CAGE` / `FRAME` / `BRACKET` 時，優先建 `Revolute Joint` 保留旋轉自由度（避免誤用 `Rigid RemotePoint` 鎖死）。
2. **`FullCircles` ↔ `HalfCircles` 簽章**：參考側位於 `FullCircles` 且具編號 `Scr_RM_grp_*`，移動側僅在 `HalfCircles` 且無編號 `Scr_RM_grp_*` 時，優先評估鉸鏈 `Revolute Joint`。
3. **陣列同軸邊線**：相同轉軸方向、固定另兩軸並沿單軸等距陣列之配對孔邊（如 `2×Circle + 2×BSpline`），可共用主軸方向批量建立 `Revolute Joint`。

---

## 五、通用 Geometry `TreeGroupingFolder` 命名規範

為保持模型樹可讀性並與邊界條件／接觸作用域隔離，幾何零件分類應遵循下列原則：

1. **優先使用 `TreeGroupingFolder`**：幾何分組一律使用 Mechanical `TreeGroupingFolder`，**避免改用 Named Selection**，以免與 `Connect_` / `Connect ` 及 `Scr_` 等求解用 NS 混淆。
2. **統一命名風格與功能分類**：全案統一採用 **`UPPER_SNAKE`** 或 **`PascalCase`**（嚴禁混用），依零件功能歸類至標準類別：
   - 常見分類：`FIXTURE`、`ENCLOSURE`、`MAINBOARD`、`SUBMODULE`、`ADDIN_CARD`、`THERMAL_FAN`、`MEMORY`、`FASTENER`、`UNCLASSIFIED`
   - 若專案有額外子系統，依同一命名風格延伸，切勿寫入單一專案代號或專屬零件名稱。
3. **禁止空資料夾與冪等重整**：
   - 僅建立**實際含有零件**的資料夾，不預建空資料夾。
   - 重新分類或批次重整前，應先對既有資料夾執行 **`Ungroup`**（解除群組），確保重複執行結果一致（冪等性）。

---

## 六、G5 → G6 執行前互動確認清單與回覆範本

進入 **G6（載荷配置與 `.k` 匯出）** 前，必須先向使用者確認下列參數；未覆寫項目一律採預設值：

| 確認項目 | 預設值 | 說明 / 選項 |
| :--- | :--- | :--- |
| **1. 衝擊規範（Spec）** | `Standard Table` | 依淨重查表，或改選 `Custom`（指定 `G`、波形、`Vcips` / `Ts`） |
| **2. 測試層級（Level）** | `L10` | `L10` 保留對向治具；`L10.5` / `L11` 抑制全部治具 |
| **3. 方向與軸向對應** | `ALL_6` | `ALL_6` 或單面；確認 `Top/Bottom/Right/Left/Front/Back` 對應座標軸 |
| **4. 結束時間（Endtime）** | `0.015 s` | 須檢查並確認大於脈衝持續時間 `Ts` |
| **5. `.k` 輸出路徑與覆寫防護** | `<wbpj_dir>/kfiles/<axis>_<Face>/<axis>_<Face>.k` | 先檢查 `.wbpj` 是否已存檔；既有檔預設寫入**時間戳子資料夾**（或明確指定 `OVERWRITE`） |
| **6. Shell NIP** | `Program Controlled` | 預設由求解器控制；可視需求改為 `5` 積分點 |
| **7. 運算與輸出控制** | ACT 預設 | `Double` / `NCPUS=8` / `Memory=64000MB` / `Stress,Strain,PlasticStrain=Yes` / `D3PLOT=70` / `TimeHistory=1000` |

### 求解器物理參數確認（預設維持 Mechanical / LS-DYNA 原生設定）

| 物理參數 | 預設狀態 | 白話用途與顯式建議門檻 |
| :--- | :--- | :--- |
| **Mass Scaling (`DT2MS`)** | 關閉／求解器預設 | 針對極小元素微幅增重以放大時間步長加速求解；新增總質量目標 **`< 2%`** |
| **Damping（阻尼）** | 關閉／求解器預設 | 抑制高頻數值震盪，避免非物理抖動（過高會削弱衝擊峰值） |
| **Hourglass（沙漏控制）** | 求解器預設 | 防止減縮積分元素發生零能量假變形；沙漏能目標 **`< 5%`** 總能量 |
| **`*CONTROL_ENERGY`** | 最終求解前確認開啟 | 強制計算並輸出沙漏能與接觸滑移能，供能量守恆檢查 |
| **自接觸（`AUTOMATIC_SINGLE_SURFACE`）** | 依大變形需求確認 | 零件發生大變形折疊或自碰撞時防止穿透，確認是否啟用 |

### 可複製回覆範本（Copy-Paste Reply Template）

```text
Spec: Standard Table (or Custom: G=__, Waveform=__, Vcips/Ts=__)
Level: L10 (or L10.5 / L11)
Orientations: ALL_6 (or single face) | Axis Mapping: Top=+Z, Bottom=-Z, Right=+X, Left=-X, Front=+Y, Back=-Y
Endtime: 0.015 s
Output Path: default (<wbpj_dir>/kfiles/<axis>_<Face>/<axis>_<Face>.k) | Overwrite: timestamp subfolder (or OVERWRITE)
Shell NIP: Program Controlled (or 5)
Compute/Output: ACT default (Double, NCPUS=8, Memory=64000MB, Stress/Strain/PlasticStrain=Yes, D3PLOT=70, TimeHistory=1000)
Solver Physics: Default (Mass Scaling=off, Damping=off, Hourglass=default, *CONTROL_ENERGY=verify on, Self-Contact=confirm)
```

---

## 七、Skill 端安全護欄（相較舊版 ACT 腳本）

1. **`AddPtT0` 時間軸對齊（根因與就地切片修復）**：舊版補點在時間軸尾端執行 `append(T_end + dt)`、卻在速度軸前端執行 `insert(0, V[0])`，導致整段速度波形向右平移 `+dt` 且尾端截斷。正確修法為**就地切片對齊**：直接確保 `T[0] == 0.0` 並以相同長度切片 `T[:n]` / `V[:n]` 同步寫回，禁止跨端 `append` 與 `insert(0, ...)` 混用。
2. **`try/finally` 狀態復原**：批次切換方向或發生例外時，確保還原治具與載荷的原始 `Suppressed` 狀態。
3. **完整面名比對**：以完整面名（`Top`/`Bottom`/`Right`/`Left`/`Front`/`Back`）精確比對，取代易誤判的 2 字元前綴。
4. **`.wbpj` 存檔退路與 `makedirs`**：偵測專案尚未存檔時啟用路徑退路，匯出前自動建立輸出目錄。
5. **覆寫防護（Overwrite Guard）**：目標 `.k` 已存在時預設改存時間戳子資料夾，未明確指定 `OVERWRITE` 不覆寫原檔。
6. **無寫死過期日且禁用 `exec()`**：不內建硬編碼到期阻斷，並嚴禁使用 `exec()` 動態執行腳本字串。

---

## 八、通用參考腳本索引（唯讀）

| 腳本路徑 | 職責 | 對應門禁 |
| :--- | :--- | :--- |
| `scripts/model_pre_export_audit.py` | 唯讀 G0–G6 稽核（純函式與 PyMechanical gRPC CLI）、預設衝擊換算，相容 `Connect_` / `Connect ` | G0–G6 |
| `scripts/kfile_static_validator.py` | `.k` 檔關鍵字完整性、`NaN`/`inf` 掃描與 `*PART` `SECID`/`MID` 引用靜態驗證（`--kfile` CLI） | G7 |
