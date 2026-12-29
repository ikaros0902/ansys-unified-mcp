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
