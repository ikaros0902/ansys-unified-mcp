# SpaceClaim ACT 幾何腳本指南（索引）


本頁是 SpaceClaim ACT 幾何腳本的**內容索引（MOC）**，彙整所有與 SpaceClaim 相關的 API 功能模組。

---

## 📂 功能模組導覽

### [實體建模與幾何變換](sc_solid_modeling.md)
*   命名空間與匯入（`SpaceClaim.Api.V19`）
*   工作環境上下文取得（`Window.ActiveWindow`, `ActiveContext`）
*   幾何基元建立（`Point`, `Vector`, `Plane`, `Frame`）
*   二維輪廓 API（`RectangleProfile`, `CircleProfile`）
*   實體操作（`Body.ExtrudeProfile`, `Body.RevolveProfile`）
*   幾何變換（`Matrix.CreateTranslation`, `Matrix.CreateRotation`）
*   實戰範例：BGA 錫球陣列批量建模

### [嚮導開發與生命週期控制](sc_wizard_control.md)
*   嚮導概念與 XML `<wizard>` 定義結構
*   步驟（`<step>`）與屬性控件類型（`float`, `integer`, `select`, `scoping`）
*   幾何選取過濾器（`selection_filter`）
*   回呼函式生命週期（`onupdate`, `oninit`, `onreset`）
*   在回呼中讀取嚮導屬性值（`step.Properties[...]`）
*   完整嚮導開發工作流程

---

## 🔗 跨模組關聯

*   `act_xml_ui_elements.md` — 定義介面與嚮導的 XML 標籤語法
*   `act_xml_callbacks_events.md` — 回呼函式的完整定義
*   `mechanical_scripting_overview.md` — Mechanical 腳本索引（對比參考）
