# 新增 ANSYS ACT 外掛效益追蹤與打包發布標準作業程序 (SOP)
# Standard Operating Procedure: ACT Usage Tracker Integration & WBEX Packaging

> **規範遵循**：本 SOP 遵循 **ISO 24495-1**（易讀性與清晰架構）、**ASD-STE100**（受控技術英語操作步驟）與 **BDD**（行為驅動驗收條件）。  
> **適用對象**：所有開發 ANSYS Mechanical、SpaceClaim (SCDM)、Workbench 擴充外掛 (ACT) 或 LS-PrePost 自動化腳本的工程師。

---

## 1. 目的與核心效益 (Purpose & Benefits)

為了客觀統計各項 ACT 工具為團隊節省的手動工時、評估自動化 ROI 並呈現於多週期管理報表（月報/季報/年報），所有正式發布的 ACT 外掛必須整合通用量測模組 `act_usage_tracker.py`。

### 核心解耦架構優勢
- **舊外掛零更新**：每個 ACT 是獨立沙盒，新增工具**絕對不需要**重新打包或更新其他現有 ACT。
- **免維護接入**：新開發者**僅需加入 2 行代碼**即可完成接入。
- **內建防呆保護**：自動防止工程師待機未關視窗、點擊空跑灌水與解譯器編碼崩潰。

---

## 2. 開發四大強制底線 (Critical Safeguards)

在編寫 ACT 腳本時，必須嚴格遵守以下四項底線規則：

| 規範項目 | 違規錯誤寫法 (DO NOT DO) | 正確標準寫法 (MUST DO) | 原因與影響 |
|---|---|---|---|
| **1. 計時器位置** | 寫在模組最外層（`import` 頂層） | 寫在點擊執行的入口函式**第一行**（如 `onupdateStep(step):`） | 避免外掛在 Mechanical 載入數小時後才被點擊，導致記錄數千秒暴衝值。 |
| **2. 視窗阻塞防護** | 在 `MessageBox.Show()` 之後才呼叫結算 | 在 `MessageBox.Show()` **之前**完成結算與記錄 | 避免工程師未關閉提示視窗跑去開會或用餐，導致待機時間灌入日誌。 |
| **3. 空跑防灌水** | 物件數為 0 或前置失敗時依然記錄 | 檢查 `count <= 0` 則直接 `return` 或傳入真實數量 | 避免工程師未選取幾何空點按鈕，卻虛胖灌入幾千秒節省時間。 |
| **4. 腳本編碼強制** | 在 ACT 內嵌腳本中使用繁中註解或字串 | 全腳本註解、變數、log **100% 嚴格純 ASCII 英文** | 防止 ANSYS 內嵌 IronPython 2.7 解譯器發生字元編碼崩潰。 |

---

## 3. 標準操作程序 (Step-by-Step SOP — Plain Language / STE100)

```mermaid
flowchart TD
    S1["步驟 1: 取得 act_usage_tracker.py 模組"] --> S2["步驟 2: 在 ACT 入口與結尾加入 2 行代碼"]
    S2 --> S3["步驟 3: 本地執行並驗證 CSV 寫入"]
    S3 --> S4["步驟 4: 打包為 .wbex 擴充外掛"]
    S4 --> S5["步驟 5: (選用) 向管理員登記專屬 Ratio"]
```

### 步驟 1：取得通用量測模組檔案
- 從共享網路資料夾取得最新版模組：  
  `<shared_tracker_dir>/act_usage_tracker.py`
- 將其複製到您要開發的 ACT 目錄中（與您的主 `.py` 腳本同資料夾）。

---

### 步驟 2：在腳本中接入追蹤代碼 (僅需 2 行)

#### 寫法 A：現代化物件導向方式（強烈推薦）
適合新開發的 ACT 腳本，具備自動防呆與計時封裝：

```python
# -*- coding: utf-8 -*-
# Example ACT Script using act_usage_tracker
import act_usage_tracker
import clr
clr.AddReference("System.Windows.Forms")
import System.Windows.Forms as WinForms

def onupdateStep(step):
    # -------------------------------------------------------------
    # Line 1: Start tracking inside callback (NEVER at import level)
    # -------------------------------------------------------------
    tracker = act_usage_tracker.start("MECH_Your_Tool_Name", version="1.0")

    # ... Your main CAE automation logic ...
    # Example: Collect modified bodies or created joints
    processed_count = len(step.Properties["Geometry"].Value.Ids)

    # -------------------------------------------------------------
    # Line 2: Finish and log BEFORE showing any dialog
    # -------------------------------------------------------------
    tracker.finish(count=processed_count)

    # Inform user after log is written
    WinForms.MessageBox.Show("Automation completed successfully!")
```

#### 寫法 B：傳統函式呼叫方式
適合改造既有既有包含 `log_usage` 的舊腳本：

```python
import act_usage_tracker
import time as _act_time

def onupdateStep(step):
    _start_time = _act_time.time()

    # ... Your main CAE automation logic ...
    processed_count = len(target_entities)

    # Finish and log before dialog
    try:
        _elapsed = max(_act_time.time() - _start_time, 0.1)
        act_usage_tracker.log_usage(
            act_name="MECH_Your_Tool_Name",
            act_version="1.0",
            elapsed_sec=_elapsed,
            count=processed_count
        )
    except Exception:
        pass

    WinForms.MessageBox.Show("Completed!")
```

---

### 步驟 3：本地執行與功能驗證
1. 在 ANSYS Mechanical 或 SpaceClaim 中執行一次您的 ACT 外掛。
2. 開啟網路共享資料夾：  
   `<shared_tracker_dir>\`
3. 打開當月份的 CSV 日誌（例如 `usage_2026_11.csv`），捲動至最底部，確認產生了一行 9 欄標準資料：
   ```csv
   2026-11-11 10:30:15,<employee_id>,<hostname>,MECH_Your_Tool_Name,1.0,3.2,45.0,41.8,3
   ```
   - 欄位確認：時間戳記、工號、主機名、工具名稱、版本、執行秒數、手動折算秒數、節省秒數、處理數量。

---

### 步驟 4：打包為 `.wbex` 擴充外掛
1. 確認您的外掛根目錄包含：
   - `YourExtensionName.xml`（擴充定義 XML）
   - `YourExtensionName/`（外掛內容資料夾，內含您的主 `.py` 與 `act_usage_tracker.py`）
2. 在 ANSYS Workbench 中打開 **Extensions -> Extension Development Studio** 或使用 `Binary Extension Builder`。
3. 將其封裝輸出為 `YourExtensionName.wbex`。
4. 將 `.wbex` 發送給團隊同仁安裝即可。**其他所有同仁電腦上的舊版 ACT 均完全不需要重新安裝或更新！**

---

### 步驟 5：(選用) 設定專屬效益比率（支援代碼自帶，0 管理介入）

系統支援三層靈活優先權機制，開發者**完全不需要找管理者**即可自訂專屬效益：

#### 方案 A：代碼內自訂（最推薦！真正 100% 零管理負擔）
開發者在自己的 ACT 腳本初始化時，直接傳入自訂的手動基準時間與 Ratio：
```python
# 開發者自帶基準：單件手動 60 秒、Ratio=15、單位 bodies
tracker = act_usage_tracker.start(
    "MECH_PCB_Stiffener", 
    t_man_1=60.0, 
    ratio=15.0, 
    unit="bodies"
)
```
- **優勢**：模組直接優先採用代碼中的數值結算並寫入共享 CSV，**完全無需通知管理者 <maintainer>，0 手介入即可發布！**

#### 方案 B：中央字典統一註冊（選用）
若希望將該工具的基準工時固定為企業全域標準，可向自動化小組負責人（<maintainer>）回報以下 3 個參數，管理者會在後台報表字典加上一行：
1. **標準工具名稱**：如 `MECH_PCB_Stiffener`
2. **計量維度**：局部物件計量（如 `bodies`、`joints`）或 整機固定（`run`）
3. **單件手動基準時間**：例如人工處理 1 個物件需 60 秒（Ratio=15）

#### 方案 C：自動安全 Fallback 保底
- 若開發者未在代碼自訂，也未向中央登記，系統自動以標準安全預設值（單次手動 30 分鐘、自動 30 秒、Ratio=60）記錄效益，**程式絕不當機，日誌照常安全寫入**。

---

## 4. 行為驅動驗收標準 (BDD Acceptance Criteria)

### Scenario 1: 正常物件計量執行 (Normal Execution with Count)
- **Given** 工程師在 Mechanical 選取了 12 個零件並啟動 `MECH_AutoMesh`。
- **When** 外掛成功完成特徵網格劃分並在彈窗前呼叫 `tracker.finish(count=12)`。
- **Then** 日誌成功寫入當月 CSV，記錄 `Count=12`，動態手動秒數計算為 $12 \times 10\text{s} = 120\text{s}$，節省秒數正確結算。

### Scenario 2: 空跑與零物件攔截 (Zero Selection Interception)
- **Given** 工程師未選取任何物件誤點按鈕，幾何選取清單為空（`count=0`）。
- **When** 程式呼叫 `tracker.finish(count=0)`。
- **Then** 追蹤模組自動攔截並略過寫入，日誌中**不產生**無效紀錄，防止數據虛胖。

### Scenario 3: 網路離線或權限中斷容錯 (Network Offline Graceful Degradation)
- **Given** 工程師在外出筆電或無法存取 `<shared_file_server>` 共享資料夾的離線環境執行 ACT。
- **When** 外掛執行完畢並呼叫 `tracker.finish(count=5)`。
- **Then** 模組內部例外被靜默安全捕獲，**外掛主流程正常結束且彈窗提示**，絕對不會中斷工程師的 CAE 分析工作。

---

## 5. 常見問題與排障 (FAQ & Troubleshooting)

**Q1: 如果我的工具完全沒有「數量」概念，是整機跑一次（例如整機落摔、整機干涉檢查），該怎麼傳參數？**  
> **A**: 呼叫 `tracker.finish(count=1)` 即可。系統會自動以整機單次基準計算效益。

**Q2: 為什麼我手動測試時，CSV 裡的 saved_sec 顯示為 0？**  
> **A**: 請檢查傳入的 `count` 是否為 0 或小於等於 0。模組具有防空跑防呆，`count <= 0` 會判定為無效執行而略過。

**Q3: 如果兩位工程師在同一秒執行並寫入 CSV，會不會檔案鎖定衝突 (File Lock)？**  
> **A**: 不會。模組內部使用 .NET 原生 `FileStream` 配置 `FileShare.ReadWrite` 共享讀寫模式，Windows 網路檔案系統會自動排隊寫入，避免檔案損壞或寫入失敗。

**Q4: 未來新增 ACT，以前發給別人的舊 `.wbex` 真的都不用動嗎？**  
> **A**: 真的完全不用動！每個 `.wbex` 獨立運作只記錄自己的日誌，真正負責匯總所有工具資料的是後台的報表生成器，兩者完全解耦。
