# ANSYS SCADE 安全關鍵軟體與 ISO 26262 / DO-178C 規範參考

本手冊說明 ANSYS SCADE Suite 與 Scade One 在安全關鍵嵌入式控制軟體開發中的 V-Model 流程、功能安全標準合規要求、靜態檢查與合格化程式碼產生準則。

## 1. 功能安全認證標準對照

| 標準 | 產業領域 | 最高關鍵等級 | SCADE 核心合規能力 |
| :--- | :--- | :--- | :--- |
| **ISO 26262** | 車用電子 / 自動駕駛 | ASIL D | 需求雙向追溯、合格化 C 程式碼產生器、MC/DC 覆蓋率 |
| **DO-178C / DO-330** | 航太飛控 / 航電 | DAL A | 同步資料流確定性（Determinism）、形式化驗證、TQL-1 工具合格化 |
| **IEC 61508** | 工業自動化 | SIL 3 / 4 | 無動態記憶體配置、邊界明確之有限狀態機 |
| **EN 50128** | 軌道交通號誌 | SIL 4 | MISRA-C:2012 合規、靜態型別與死碼消除 |

## 2. SCADE 同步語言與設計原則

- **確定性執行（Deterministic Execution）**：Scade One（Swan）與 SCADE Suite（Lustre）採用同步反應模型，相同輸入序列在任何硬體週期皆保證輸出一致且無競態條件（Race Condition）。
- **禁止浮點未定義行為**：除零、溢位、NaN 與陣列越界必須於模型層加入防護條件或透過 Design Verifier 證明不可達。
- **無動態記憶體與無遞迴**：產生之 C99 程式碼禁止使用 `malloc/free` 與未有界遞迴，確保 WCET（Worst-Case Execution Time）可靜態分析。
- **位元欄位與低階操作封裝**：硬體暫存器位元操作（Bitfield Mask / Clear / Set）應集中封裝於獨立、經單元測試驗證之 Operator，避免散落於控制邏輯。

## 3. PyAnsys Scade One (`ansys.scadeone.core`) 載入骨架

```python
from ansys.scadeone.core import ScadeOne

app = ScadeOne()
project = app.load_project("controller.sproj")
model = project.model
for module in model.modules:
    print("Module:", module.name)
```

> 註：實際類名與方法簽名請依本機安裝的 `ansys-scadeone-core` 版本為準。

## 4. V-Model 驗證與認證檢核清單

1. **需求覆蓋**：每一條系統安全需求皆須雙向連結至對應 SCADE Operator 與測試案例。
2. **結構覆蓋率**：依目標等級（如 DAL A / ASIL D）達成 `100%` Statement、Decision 與 **MC/DC** 覆蓋率。
3. **禁止手改生成碼**：任何審查發現之缺陷均必須修正模型後重新觸發合格化產生器，不可直接修改 `.c/.h` 產物。
4. **SiL / HiL 回歸**：產出 C 程式碼後，須與模型模擬結果進行背對背（Back-to-Back）比對，確認數值偏差在允許容差內。
