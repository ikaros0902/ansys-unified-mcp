# Mechanical 雙軌材料指派與散熱器螺栓預載工作流

本文件整理兩套 Mechanical ACT 自動化設計模式：**BOM／關鍵字雙軌材料指派（含未指定部件隔離）** 與 **散熱器螺栓預載流程（含 `compiled="true"` embedded-source 模式）**。

---

## 一、雙軌材料指派架構（BOM + Keyword Fallback）

適用於大型裝配體需要批次指派 Engineering Data 材料，並確保沒有遺漏任何未匹配幾何體的場景。

### 1. 高速批次 BOM 載入原則
- **單次 COM 讀取**：透過 Excel Interop `sheet.UsedRange.Value2` 一次將整張工作表讀入記憶體，避免逐格讀取造成嚴重的 COM 往返延遲。
- **`.NET` 陣列邊界安全**：`Value2` 在 IronPython 中為 1-based 二維 `.NET Array`，必須透過 `raw_vals.GetLowerBound(0/1)`、`GetUpperBound(0/1)` 與 `raw_vals.GetValue(r, c)` 存取，禁止直接使用 `raw_vals[r][c]` 0-based 索引。
- **資源釋放**：在 `finally` 區塊中明確關閉 `wb.Close(False)` 與 `excel_app.Quit()`，避免背景殘留 `EXCEL.EXE`。

### 2. 名稱正規化與雙軌匹配優先序
1. **名稱清洗（`clean_name_string`）**：
   - 使用 `unicode(...)` 轉為 ASCII（避免中文語系編碼例外）。
   - 移除元件路徑前綴（`Component\BodyName`）、`Midsurface` 前綴、型態括號（`(Solid)`/`(Sheet)`）、副檔名（`.prt`/`.asm`/`.sldprt`）與實例編號（`:1`/`-1`）。
2. **Track 1（BOM 精準匹配）**：
   - 同時對照圖號（DWG/File Name）與料號（Part Number），命中後正規化材料名稱並比對專案內現有 Engineering Data 材料庫。
3. **Track 2（關鍵字規則 Fallback）**：
   - 當 BOM 未提供或該件未命中時，以零件名稱／描述關鍵字（例如連接器、插槽、支架、鈑金等）結合 fuzzy/token matcher 對應到最合適的材料家族。
   - 若僅剩預設的 `Structural Steel` 且不符合特定不鏽鋼關鍵字，視為「未真正指派」並交由隔離機制處理。

### 3. 未指定部件隔離與 Part-Safe 分組
為防止人員漏看預設材料件，也避免對 Multi-Body Part 內不同 Body 分組引發 Mechanical 內部錯誤，建議同時輸出兩類結構：
- **Named Selection 隔離**（無階層衝突）：
  - `[Mat] <MaterialName>`：各已指派材料群組。
  - `[Mat] Unassigned_Bodies`：所有未成功匹配或維持預設材料的 Body，方便人工複查與補指派。
- **Part-Safe Tree Grouping**：
  - 單一材料 Part 整體移入對應 `[Mat] <MaterialName>` 資料夾。
  - 全部未指定材料的 Part 移入 `[Mat] Unassigned`。
  - 含多種材料的 Multi-Body Part 統一放入 `[Mat] Multi-Material Assemblies`，**禁止拆開同一個 Multi-Body Part 的子 Body 到不同資料夾**。

---

## 二、散熱器螺栓預載工作流（Bolt Preload & Embedded-Source 模式）

### 1. 標準工作流步驟
1. **參數介面**：從 ACT Wizard 讀取並統一換算單位（例如 mm 轉 m）：
   - `SpringPairDistance`、`BeamPairDistance`、`BeamRadius`、`SpringStiffness`
   - `BoltPreloadForce`（預緊力）與 `BoltPreloadInitializationTime`（初始化時間步）
   - `SPC_DOFX..DOFZ`、`SPC_DOFRX..DOFRZ`（六自由度約束開關）
2. **子腳本鏈結順序**：
   - 原生螺栓建構與 Spring/Beam Named Selection 建立
   - 螺栓底面 Named Selection 與材料指派
   - Spring / Beam 元素建立
   - SPC 約束與 Beam Pretension（Bolt Preload）載荷建立
3. **獨立命名空間執行**：每個子腳本在獨立的 `namespace` dict 中執行，避免多個模組之間的同名輔助函式相互覆蓋。

### 2. `compiled="true"` 與 Embedded-Source 編譯相容模式
當 ACT 擴充套件以 `compiled="true"` 封裝為 `.wbex` 後，執行環境磁碟上不再存在獨立 `.py` 檔，傳統 `execfile()` 與 `__file__` 探測將會失敗。

推薦解法（**Embedded-Source Pattern**）：
1. 以建置腳本（離線 CPython）將所有獨立子腳本的純 ASCII 原始碼打包為單一 Python 模組（如 `embedded_sources.py`）：
   ```python
   # Generated module (do not edit manually)
   EMBEDDED_SOURCES = {
       "workflow_main.py": "...ascii source...",
       "step_selection.py": "...ascii source...",
   }
   ```
2. XML `<script>` 順序中將 `embedded_sources.py` 排在主 callback 之前，且全數維持 `compiled="true"`。
3. Callback 執行時優先檢查 `EMBEDDED_SOURCES`，若存在即改用 `exec(compile(src, script_path, "exec"), namespace, namespace)` 在隔離 `namespace` 中執行；僅在未編譯開發副本上才 fallback 至 `execfile()`。
4. 建置驗證流程中加入 `--check` 旗標比對產出模組是否與原始子腳本同步，過期時回傳 Exit Code 1 阻斷發佈。

---

## 三、無 BOM 幾何命名規則修正（v2）

### 0. 先盤點現行 Engineering Data（Discover Engineering Data First — 強制前置流程）

執行無 BOM 材料指派時，**嚴禁**在未檢視專案材料庫的情況下直接詢問使用者或猜測不存在的材料名稱，必須依下列三步驟執行：

1. **先讀取現行模型 Engineering Data 可用材料**：透過即時 session 讀取 `Model.Materials`（及 Engineering Data 清單），盤點專案內實際可用的所有材料名稱與密度等物性。
2. **以幾何命名對照可用材料批次指派**：將各 Active Body 名稱（套用下方規則 1–5 之不分大小寫關鍵字、token 與別名比對）對應至步驟 1 實際存在的 Engineering Data 材料，盡可能完成高信心度批次指派。
3. **僅針對未匹配或歧義零件詢問使用者**：只有在幾何命名無法確信對應任何現有材料（未指派、或同時命中多個候選材料）時，才整理清單（含 Body 名稱、幾何型態與候選材料）向使用者確認；並於指派完成後執行規則 6 之密度／質量異常門禁（含 `[kg]` `.strip("[]")` 單位解析）。

當大型裝配體缺乏 BOM 表、僅能依賴 CAD 幾何命名進行材料推斷時，舊版規則容易發生外殼遮蔽扣件、壓鑄詞漏匹配、衝擊治具誤判為鋼材與薄殼支架誤判為 PCB 等系統性誤差。以下 6 條跨專案通用規則為實務比對後沉澱之修正基準：

1. **`body_name` 優先於 `parent_name`，扣件優先於外殼**
   - 嚴格先掃描清理後之 `body_name`；僅當 `body_name` 為無語意通用名稱（如 `Solid`、`Surface`、`Midsurface1` 或純數字）時，才回退掃描 `parent_name`。
   - 扣件關鍵字（`TPIN`、`T-PIN`、`SCREW`、`STANDOFF`、`RIVET`、`NUT`、`HDW`）優先順序必須高於外殼與結構件（`TOP-COVER`、`CHASSIS`、`CAGE`），避免如外殼子件命名下之扣件（`<cover>-tpin\Solid`）被誤歸類為鈑金 `SGCC`。

2. **P1 補齊壓鑄連寫詞**
   - `DIECAST`、`DIE CAST` 須與 `DIE-CASTING`、`DIE_CASTING` 同等歸類為鋅壓鑄合金 **`Die Casting - ZA8, Zinc Alloy`**。
   - 壓鑄關鍵字列為 P1 直接材料層，優先於 P3 的 `RAIL`、`HOUSING` 等結構功能詞（避免如 `<rail>_DIECAST` 被誤判為塑膠）。

3. **Shock `fixture` 預設材質**
   - 無 BOM 且名稱含 `fixture` 但無明確金屬／鋁字樣時，依 Unpackaged Square Wave Shock 規範優先指派 **`Wood, Oak`**。
   - 嚴禁將未標示金屬之治具預設為 `SGCC`，以免產生百公斤級以上之異常鋼塊並嚴重扭曲總重與衝擊反應。僅在名稱明確包含 `METAL`、`STEEL`、`SGCC`、`AL` 等字樣時才歸類對應金屬材料。

4. **Surface（薄殼中面）語意優先**
   - 補齊支架縮寫：`BRK`、`BRKT`、`BRACKET`、`BKT`、`BP`。
   - `CPU` 搭配 `BRKT` / `BP` / `BRK` 時優先歸類 **`Stainless Steel - 301 1/2H`**；一般薄殼 `BRK` / `BKT` 歸類 **`SGCC`** 或不鏽鋼，必須先於 `CARD`、`LP`、`FHHL` 等 PCB 關鍵字判斷，避免誤判為 `FR-4`。
   - 若幾何型態為 `Surface` 且 `body_name` 為通用 `Midsurface*` / `Surface`，同時 `parent_name` 不含明確 `PCB`、`FR4`、`PCBA`、`MYLAR`、`FOAM` 字樣，預設歸類為 **`SGCC`**。

5. **連接器前綴 `^J\d+` 修正**
   - `^J\d+`（Jack / Header / Socket）以及 `-SHA`、`CONN`、`SOCKET`、`HEADER` 一律歸類為連接器塑膠（**`SABIC Cycoloy C6200 PC+ABS`** / `LCP`）。
   - 嚴禁將 `J` 前綴併入 `R/C/L/U/Q/D` SMT 電阻電容正則而誤判為 `FR-4` PCB。

6. **密度異常與 `[kg]` 方括號單位門禁**
   - 解析 `b.Mass` 等字串質量欄位時，須對單位執行 `.strip("[]")` 去殼並支援 `[kg]`、`[g]`、`[t]` 換算，解析失敗時安全回傳 `0.0`。
   - 完成材料指派後必須執行質量／密度異常門禁，檢查單一部件超重或單一材料總重是否出現 $10^6\text{ kg}$ 以上量級暴衝。
   - 專案專屬之等效配重材料（例如依重量客製命名之佔位材質）須與通用推斷規則隔離，嚴禁寫入共用規則或套用至其他零件。
