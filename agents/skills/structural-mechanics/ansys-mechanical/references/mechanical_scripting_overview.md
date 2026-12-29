# Mechanical ACT 腳本開發指南（索引）


本頁是 Ansys Mechanical ACT 腳本的**內容索引（MOC）**，彙整所有與 Mechanical 環境相關的 API 功能模組。

---

## 📂 功能模組導覽

### [數據模型走訪與幾何選取](mechanical_datamodel_selection.md)
*   `ExtAPI` 全域入口與主要屬性
*   模型樹狀結構走訪（`Geometry`, `Mesh`, `Analyses`, `Connections`）
*   分析系統內部走訪（`Solver`, `Solution`, `Children`）
*   幾何物件存取（`GetBodies()`, `GetFaces()`, `GetEdges()`）
*   選取管理器（`SelectionManager.CurrentSelection`）
*   樹狀結構操作與依名稱搜尋
*   網格數據查詢（`IMeshData` — 節點座標、單元連接性）
*   自訂載荷回呼中的整合應用範例

### [結果讀取與後處理](mechanical_results_processing.md)
*   `ResultsReader`（`IResultReader`）— 二進位結果檔讀取器
*   結果名稱對照表（`U`, `S`, `EPEL`, `F`, `TEMP`）
*   殼元素位置設定（`ShellPosition`）
*   節點/單元值批量讀取（`GetNodeValues`, `GetElementValues`）
*   結果分量選取（`SelectComponents`）
*   `ResultCollector`（`IResultCollector`）— 自訂結果著色寫入
*   逐一 vs 批量寫入效能比較
*   效能最佳實踐速查表

---

## 🔗 跨模組關聯

*   `act_xml_ui_elements.md` — 定義 `<load>` 與 `<result>` 的 XML 語法
*   `act_xml_callbacks_events.md` — `evaluate` / `getcommands` 回呼定義
*   `sc_geometry_guide.md` — SpaceClaim 腳本索引（對比參考）
