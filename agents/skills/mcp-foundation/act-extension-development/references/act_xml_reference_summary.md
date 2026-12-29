# ACT XML 擴充定義參考（索引）

本頁是 ACT XML 擴充套件定義的**內容索引（MOC）**，彙整所有與 XML 配置結構相關的 API 功能模組。

---

## 📂 功能模組導覽

### [介面元素與屬性控件](act_xml_ui_elements.md)
*   根節點 `<extension>` 屬性與全域子標籤
*   介面定義 `<interface>` 與 `context` 設定
*   工具列 `<toolbar>` 與按鈕 `<entry>` 配置
*   屬性定義 `<property>` — 所有 `control` 控件類型完整對照
*   屬性群組 `<propertygroup>` 顯示模式
*   嚮導 `<wizard>` 與步驟 `<step>` XML 結構
*   模擬數據 `<simdata>` — 自訂載荷 `<load>` 與結果 `<result>` 定義

### [回呼函式與事件機制](act_xml_callbacks_events.md)
*   回呼分類架構（介面 / 生命週期 / 屬性 / 求解器 / 後處理）
*   `onclick` — 按鈕點擊事件
*   `oninit` / `onupdate` / `OnAdd` / `OnRemove` — 物件生命週期
*   `IsValid` / `CanCreate` — 有效性與建立許可
*   `onvalidate` / `getvalue` / `setvalue` / `isvisible` — 屬性控制
*   `getcommands` — APDL 指令注入（含 `location` 時機設定）
*   `getnodalvaluesfordisplay` — 繪圖著色值回傳
*   `evaluate` — 自訂結果計算核心回呼
*   回呼函式簽章速查表

---

## 🔗 跨模組關聯

*   `sc_wizard_control.md` — SpaceClaim 嚮導 XML 的實作範例
*   `mechanical_datamodel_selection.md` — 在回呼中操作 Mechanical 數據模型
*   `mechanical_results_processing.md` — `evaluate` 回呼搭配 ResultCollector
