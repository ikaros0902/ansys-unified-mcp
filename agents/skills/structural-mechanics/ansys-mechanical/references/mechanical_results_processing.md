# Mechanical 結果讀取與後處理 API

> 📋 相關：[mechanical_datamodel_selection.md](mechanical_datamodel_selection.md) | `act_xml_callbacks_events.md`

本篇深入介紹 Ansys Mechanical ACT 中，讀取 FEA 求解結果（`ResultsReader`）以及寫入自訂結果著色（`ResultCollector`）的完整 API 方法與效能最佳化實踐。

---

## 1. ResultsReader 概觀

`ResultsReader`（實作介面 `IResultReader`）是 Mechanical 提供的底層結果檔案讀取器，能直接解析求解器產生的二進位結果檔（如 `.rst`, `.rth`），在 IronPython 腳本中批量提取位移、應力、應變等物理量。

### 取得 Reader 實例

```python
# Get the ResultsReader from the first analysis
analysis = ExtAPI.DataModel.Project.Model.Analyses[0]
reader = analysis.GetResultsData()
```

> ⚠️ **關鍵提醒**：使用完畢後**必須**呼叫 `reader.Dispose()` 釋放檔案鎖定，否則 `.rst` 檔案會被 Ansys 進程持續佔用！

---

## 2. IResultReader 介面 — 屬性與方法

| 屬性 / 方法 | 類型 | 說明 |
|---|---|---|
| `CurrentResultSet` | `int` (讀寫) | 設定或取得當前作用的結果集索引（載荷步/子步） |
| `GetResult(name)` | `IResult` | 根據結果名稱取得結果物件 |
| `CreateMeshData()` | `IMeshData` | 從結果檔建立對應的網格數據 |
| `ShellPosition` | `ShellPosition` | 設定殼元素的讀取位置 |
| `Dispose()` | — | **必須呼叫**，釋放結果檔鎖定 |

### 2.1 結果名稱對照表

| 結果名稱     | 物理量                   | 單位類型        |
| -------- | --------------------- | ----------- |
| `"U"`    | 位移 (Displacement)     | Length      |
| `"S"`    | 應力 (Stress)           | Pressure    |
| `"EPEL"` | 彈性應變 (Elastic Strain) | —           |
| `"EPTO"` | 總應變 (Total Strain)    | —           |
| `"F"`    | 反力 (Reaction Force)   | Force       |
| `"TEMP"` | 溫度 (Temperature)      | Temperature |

### 2.2 殼元素位置設定

對於殼元素（Shell），需指定讀取應力/應變的位置。

| `ShellPosition` 值 | 說明 |
|---|---|
| `StressStyle.Top` | 殼頂面 |
| `StressStyle.Bottom` | 殼底面 |
| `StressStyle.TopAndBottom` | 頂底兩面 |
| `StressStyle.Membrane` | 薄膜（平均） |
| `StressStyle.Bending` | 彎曲 |

```python
# Set shell position before reading shell results
reader.ShellPosition = StressStyle.Top
```

---

## 3. IResult 介面 — 節點/單元值讀取

由 `reader.GetResult()` 回傳的 `IResult` 物件提供批量讀取方法。

| 方法 | 參數 | 說明 |
|---|---|---|
| `GetNodeValues(nodeIds)` | `int[]` 節點 ID 陣列 | 批量取得節點值，回傳一維 `double[]`，向量按 `[X1,Y1,Z1, X2,Y2,Z2, ...]` 展開 |
| `GetElementValues(elemId)` | 單一 `int` 單元 ID | 取得單一單元的值 |
| `GetElementValues(elemIds, corners)` | `int[]` + `bool` | 批量取得單元值；`True` 包含角點插值 |
| `SelectComponents(components)` | `string[]` 分量名 | 選取特定結果分量（如 `["X"]`, `["Y"]`, `["Z"]`） |

### 3.1 節點值讀取範例

```python
reader = analysis.GetResultsData()

try:
    reader.CurrentResultSet = 1  # Load step 1

    # Get displacement result
    disp_result = reader.GetResult("U")

    # Batch read displacement for specific nodes
    target_nodes = [101, 102, 103]
    disp_values = disp_result.GetNodeValues(target_nodes)

    # Values are flattened: [UX_101, UY_101, UZ_101, UX_102, UY_102, UZ_102, ...]
    for i in range(len(target_nodes)):
        ux = disp_values[i * 3 + 0]
        uy = disp_values[i * 3 + 1]
        uz = disp_values[i * 3 + 2]
        print("Node %d: UX=%.6f, UY=%.6f, UZ=%.6f" % (target_nodes[i], ux, uy, uz))

finally:
    reader.Dispose()  # Always release the file lock!
```

### 3.2 單元值讀取範例

```python
reader = analysis.GetResultsData()

try:
    reader.CurrentResultSet = 1

    # Get stress result
    stress_result = reader.GetResult("S")

    # Read element stress with corner node interpolation
    target_elements = [50, 51]
    stress_values = stress_result.GetElementValues(target_elements, True)

    # Values layout depends on element type and number of corner nodes
    print("Stress values count: %d" % len(stress_values))

finally:
    reader.Dispose()
```

### 3.3 選取特定應力分量

```python
reader = analysis.GetResultsData()

try:
    reader.CurrentResultSet = 1
    stress_result = reader.GetResult("S")

    # Select only the Y-component of stress
    stress_result.SelectComponents(["Y"])

    # Now GetElementValues only returns the Y-component
    for elem_id in [10, 20, 30]:
        values = stress_result.GetElementValues(elem_id)
        print("Element %d SY values: %s" % (elem_id, list(values)))

finally:
    reader.Dispose()
```

---

## 4. 使用 CreateMeshData 建立網格對照

對於退化元素或需要正確處理單元拓撲的情況，應使用 `CreateMeshData` 方法。

```python
def EvaluateContact(result, step_info, collector):
    """
    Example showing CreateMeshData usage for proper element handling.
    """
    ExtAPI.ActResultReaderUsingMeshDataFromRst = True
    reader = result.Analysis.GetResultsData()
    mesh = reader.CreateMeshData()
    # Use mesh for element topology-aware operations
```

---

## 5. ResultCollector — 寫入自訂結果

`ResultCollector`（實作介面 `IResultCollector`）用於在自訂結果的 `<evaluate>` 回呼中，將計算好的數值寫入 Mechanical，供 Contour 著色與數值查詢顯示。

### 5.1 IResultCollector 介面

| 屬性 / 方法 | 類型 | 說明 |
|---|---|---|
| `Ids` | `IEnumerable<int>` (唯讀) | 需要計算的所有節點/單元 ID |
| `SetValues(id, values)` | — | 為單一 ID 設定計算值 |
| `SetAllIds(ids, lengths)` | — | 批量設定所有 ID 與每個 ID 的值數量 |
| `SetAllValues(values, lengths)` | — | 批量寫入所有數值（**高效能首選**） |

### 5.2 逐一寫入方式（簡單但較慢）

```python
def EvaluateResult(result, step_info, collector):
    """
    Simple per-element evaluation using SetValues.
    """
    reader = result.Analysis.GetResultsData()
    reader.CurrentResultSet = step_info.Set

    stress = reader.GetResult("S")
    stress.SelectComponents(["Y"])

    conv_factor = 1e-6  # Pa to MPa conversion

    for elem_id in collector.Ids:
        elem_vals = stress.GetElementValues(elem_id)
        values = []
        for value in elem_vals:
            values.append(value * conv_factor)
        collector.SetValues(elem_id, values)
```

### 5.3 批量寫入方式（高效能，推薦用於大型模型）

使用 `SetAllIds` + `SetAllValues` 可以避免 Python 迴圈的效能瓶頸，**大幅提升** Contour 渲染速度。

```python
def EvaluateResultBatch(result, step_info, collector):
    """
    High-performance batch evaluation using SetAllIds + SetAllValues.
    Recommended for models with 100k+ elements.
    """
    reader = result.Analysis.GetResultsData()
    reader.CurrentResultSet = step_info.Set

    stress = reader.GetResult("S")

    # Collect all IDs
    all_ids = list(collector.Ids)

    # Batch compute
    all_values = []
    lengths = []

    for node_id in all_ids:
        val = compute_safety_factor(node_id)  # Custom calculation
        all_values.append(val)
        lengths.append(1)  # 1 scalar value per node

    # Write all values at once - much faster than looping SetValues!
    collector.SetAllIds(all_ids, lengths)
    collector.SetAllValues(all_values, lengths)


def compute_safety_factor(node_id):
    """
    Example custom calculation: safety factor.
    Replace with actual engineering logic.
    """
    import random
    return 1.2 + random.random() * 0.8
```

---

## 6. 完整的自訂結果開發流程

```mermaid
flowchart TD
    A["XML 定義<br>&lt;result&gt; 標籤"] --> B["定義 &lt;evaluate&gt;<br>回呼函式"]
    B --> C["Python 函式<br>接收 result, stepInfo, collector"]
    C --> D["reader = result.Analysis<br>.GetResultsData()"]
    D --> E["reader.GetResult('S')<br>取得物理量"]
    E --> F{"大量數據？"}
    F -->|是| G["SetAllIds + SetAllValues<br>批量寫入"]
    F -->|否| H["for id: SetValues<br>逐一寫入"]
    G --> I["Contour 渲染顯示"]
    H --> I
```

---

## 7. 效能最佳實踐

| 實踐 | 說明 |
|---|---|
| ✅ 使用 `SetAllValues` | 避免 Python 層的 for 迴圈瓶頸，一次性寫入所有數值 |
| ✅ 使用 `SelectComponents` | 只讀取需要的應力分量，減少記憶體消耗 |
| ✅ 批量 `GetNodeValues` | 一次傳入所有節點 ID，避免逐一呼叫 |
| ✅ 呼叫 `Dispose()` | 釋放 `.rst` 檔案鎖定，防止後續操作失敗 |
| ❌ 在迴圈中逐一 `GetNodeById` | 極度低效，應改用批量方法 |
| ❌ 忽略 `CurrentResultSet` | 會讀取錯誤的載荷步結果 |

---

## 相關連結

*   [mechanical_datamodel_selection.md](mechanical_datamodel_selection.md) — 數據模型走訪與網格查詢 API
*   `act_xml_callbacks_events.md` — `<evaluate>` 回呼的 XML 定義
*   `act_xml_ui_elements.md` — 自訂結果 `<result>` 的 XML 結構
*   `ACT 參考索引` — 返回專案總覽
