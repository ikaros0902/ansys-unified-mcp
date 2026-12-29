# ACT XML 回呼函式與事件機制

## 目錄

- 1. 回呼函式概觀
- 2. 介面回呼
- 3. 物件生命週期回呼
- 4. 屬性回呼
- 5. 求解器回呼
- 6. 後處理回呼
- 7. 回呼函式簽章速查表
- 相關連結

---

> 📋 相關：[act_xml_ui_elements.md](act_xml_ui_elements.md) | `mechanical_datamodel_selection.md` | `mechanical_results_processing.md`

本篇深入介紹 ACT 擴充套件 XML 中所有可用的**回呼函式 (Callbacks)**，說明每一個回呼的觸發時機、Python 函式簽章，以及搭配 XML 標籤的完整寫法。

---

## 1. 回呼函式概觀

ACT 透過 `<callbacks>` 標籤將 XML 定義的事件綁定至 IronPython 函式。回呼是 ACT 擴充的核心驅動力——它決定了**何時**、**如何**執行您的自訂邏輯。

### 回呼分類架構

```mermaid
graph TD
    A["ACT Callbacks"] --> B["介面回呼<br>Interface"]
    A --> C["物件生命週期回呼<br>Object Lifecycle"]
    A --> D["屬性回呼<br>Property"]
    A --> E["求解器回呼<br>Solver"]
    A --> F["後處理回呼<br>Post-processing"]

    B --> B1["onclick"]
    C --> C1["oninit"]
    C --> C2["onupdate / OnUpdate"]
    C --> C3["OnAdd / OnRemove"]
    C --> C4["OnGenerateData / OnClearData"]
    C --> C5["IsValid"]
    C --> C6["CanCreate"]
    D --> D1["onvalidate"]
    D --> D2["getvalue / setvalue"]
    D --> D3["isvisible / onshow / onhide"]
    E --> E1["getcommands"]
    E --> E2["getnodalvaluesfordisplay"]
    E --> E3["oncreatejobinput"]
    F --> F1["evaluate"]
```

---

## 2. 介面回呼

### 2.1 `<onclick>` — 按鈕點擊

當使用者點擊 Ribbon 工具列上的按鈕時觸發。

| 項目 | 說明 |
|---|---|
| 所屬 XML 標籤 | `<entry>` → `<callbacks>` |
| 觸發時機 | 使用者點擊工具列按鈕 |
| CallbackType | `ActionCallback` |

```xml
<entry name="MyButton" icon="my_icon">
  <callbacks>
    <onclick>OnButtonClicked</onclick>
  </callbacks>
</entry>
```

```python
def OnButtonClicked(ag):
    """
    Toolbar button click handler.
    ag: the action context object
    """
    # Create a custom feature or open a dialog
    ExtAPI.CreateFeature("MyCustomLoad")
```

---

## 3. 物件生命週期回呼

這些回呼控制自訂物件（載荷、結果等）在 Mechanical 樹狀結構中的行為。

### 3.1 `<oninit>` — 物件初始化

當自訂物件首次被插入 Mechanical 樹狀結構時觸發，用於設定初始屬性值。

```xml
<callbacks>
  <oninit>OnInitLoad</oninit>
</callbacks>
```

```python
def OnInitLoad(load):
    """
    Called once when the custom load object is first created in the tree.
    load: the custom load object
    """
    # Set initial property values
    load.Properties["Magnitude"].Value = 100.0
    load.Properties["UseNonlinear"].Value = False
```

### 3.2 `<onupdate>` — 物件更新

當物件的依賴項目（幾何、網格）發生變更時，或使用者修改屬性時觸發。

```xml
<callbacks>
  <onupdate>OnUpdateLoad</onupdate>
</callbacks>
```

```python
def OnUpdateLoad(load):
    """
    Called when the load's geometry, mesh, or properties change.
    Typically used to recalculate derived values.
    """
    magnitude = load.Properties["Magnitude"].Value
    geometry_ids = load.Properties["Geometry"].Value.Ids
    # Recompute internal data based on updated inputs
```

### 3.3 `<OnAdd>` / `<OnRemove>` — 物件新增/移除

| 回呼 | 觸發時機 | 注意事項 |
|---|---|---|
| `OnAdd` | 物件新增至樹狀結構後 | 可安全操作樹狀結構 |
| `OnRemove` | 物件從樹狀結構移除前 | ⚠️ **禁止**在此回呼中修改 Mechanical 樹狀結構或資料庫（如刪除/建立其他物件），否則會導致崩潰或資料遺失 |

```python
def OnRemoveLoad(load):
    """
    Called before the load is removed from the tree.
    WARNING: Do NOT modify Mechanical's tree or database in this callback.
    Only update/clean internal extension data.
    """
    # Clean up internal data only
    pass
```

### 3.4 `<OnGenerateData>` / `<OnClearData>` — 數據生成/清除

| 回呼 | CallbackType | 觸發時機 |
|---|---|---|
| `OnGenerateData` | `OnDataStateChanged` | 物件數據被生成時 |
| `OnClearData` | `OnDataStateChanged` | 物件數據被清除時 |

### 3.5 `<IsValid>` — 物件有效性檢查

用於判斷物件的配置是否完整合法（例如是否已正確選取幾何）。返回值會影響 Mechanical 樹狀結構中的物件狀態圖示（✓ 或 ✗）。

```xml
<callbacks>
  <IsValid>CheckLoadValidity</IsValid>
</callbacks>
```

```python
def CheckLoadValidity(load):
    """
    Returns True if the load is properly configured.
    Affects the status icon in the Mechanical tree.
    """
    geom = load.Properties["Geometry"].Value
    if geom is None or len(geom.Ids) == 0:
        return False  # No geometry selected - invalid
    return True
```

### 3.6 `<CanCreate>` — 建立許可檢查

在使用者嘗試建立自訂物件前觸發，用於判斷當前環境是否允許建立。

```python
def CanCreateLoad(ag):
    """
    Returns True if the custom load can be created in the current context.
    """
    model = ExtAPI.DataModel.Project.Model
    if len(model.Analyses) == 0:
        return False  # No analysis system - cannot create load
    return True
```

---

## 4. 屬性回呼

控制 Details View 中各屬性欄位的行為與互動。

### 4.1 `<onvalidate>` — 屬性驗證

當屬性值被修改時觸發，用於驗證輸入並觸發連鎖更新。

```xml
<property name="DisplayOption" caption="Display Option" control="select" default="Averaged">
  <attributes options="Averaged,Unaveraged"/>
  <callbacks>
    <onvalidate>ChangeDisplayOption</onvalidate>
  </callbacks>
</property>
```

```python
def ChangeDisplayOption(result, prop):
    """
    Called when the user changes the DisplayOption dropdown.
    Updates the result averaging mode accordingly.
    """
    display_opt = result.Properties["DisplayOption"].Value
    if display_opt == "Unaveraged":
        result.ResultAveraging = ResultAveragingEnum.Unaverage
    elif display_opt == "Averaged":
        result.ResultAveraging = ResultAveragingEnum.Average
```

### 4.2 `<getvalue>` / `<setvalue>` — 動態讀寫攔截

| 回呼 | 用途 | 回傳值 |
|---|---|---|
| `getvalue` | 動態計算屬性的顯示值 | 應回傳計算後的值 |
| `setvalue` | 攔截使用者輸入值，進行轉換或儲存 | 無 |

```python
def GetComputedArea(load, prop):
    """
    Dynamically compute and return the area based on selected geometry.
    """
    geom = load.Properties["Geometry"].Value
    if geom is not None:
        return compute_total_area(geom.Ids)
    return 0.0


def SetMagnitudeWithConversion(load, prop, value):
    """
    Intercept the user's input and apply unit conversion before storing.
    """
    converted = value * 1e6  # Convert MPa to Pa
    prop.InternalValue = converted
```

### 4.3 `<isvisible>` / `<onshow>` / `<onhide>` — 可見性控制

根據其他屬性的狀態，動態顯示或隱藏某些屬性欄位。

```python
def IsNonlinearVisible(load, prop):
    """
    Show the nonlinear options only if the user has enabled nonlinear mode.
    """
    return load.Properties["UseNonlinear"].Value == True
```

---

## 5. 求解器回呼

這些回呼在求解過程中被 Mechanical Solver 調用，用於注入 APDL 指令或提供載荷數值。

### 5.1 `<getcommands>` — 注入求解器指令

透過 `location` 屬性指定指令插入的時機點：

| `location` 值 | 插入時機 |
|---|---|
| `init` | 求解初始化階段 |
| `pre` | 前處理階段（/PREP7），網格寫入後 |
| `preload` | 載荷載入前 |
| `solve` | SOLVE 指令前 |
| `post` | 後處理階段 |

```xml
<callbacks>
  <getcommands location="pre">GetPreCommands_DL</getcommands>
  <getcommands location="solve">GetSolveCommands_DL</getcommands>
</callbacks>
```

```python
def GetPreCommands_DL(load, solver_data, stream):
    """
    Insert APDL commands before standard loads (in /PREP7 context).
    stream: write APDL commands to this stream
    """
    magnitude = load.Properties["Magnitude"].Value
    stream.WriteLine("/PREP7")
    stream.WriteLine("! Custom pressure load definition")
    stream.WriteLine("SFE,ALL,1,PRES,,%f" % magnitude)


def GetSolveCommands_DL(load, solver_data, stream):
    """
    Insert APDL commands just before the SOLVE command.
    """
    stream.WriteLine("! Pre-solve custom commands")
    stream.WriteLine("OUTRES,ALL,ALL")
```

### 5.2 `<getnodalvaluesfordisplay>` — 繪圖顯示值

提供載荷在各節點上的數值，用於 Mechanical 繪圖視窗中的 Contour 著色顯示。

```python
def GetNodalValuesForDisplay_DL(load, node_ids):
    """
    Called each time the graphics are refreshed.
    Returns an array of values, one per node.
    """
    magnitude = load.Properties["Magnitude"].Value
    values = []
    for node_id in node_ids:
        values.append(magnitude)  # Uniform load: same value on all nodes
    return values
```

---

## 6. 後處理回呼

### 6.1 `<evaluate>` — 自訂結果計算

在使用者請求評估自訂結果物件時觸發。這是後處理的核心回呼，需搭配 `ResultCollector` 寫入數值。

```xml
<result name="NormalStress" version="1" caption="Normal Stress"
        unit="Stress" location="elemnode">
  <callbacks>
    <evaluate>EvaluateNormalStress</evaluate>
  </callbacks>
</result>
```

```python
def EvaluateNormalStress(result, step_info, collector):
    """
    Core post-processing callback.
    result: the custom result tree object
    step_info: contains .Set (load step / substep index)
    collector: IResultCollector to write computed values into
    
    See: `mechanical_results_processing.md` for detailed ResultCollector API
    """
    reader = result.Analysis.GetResultsData()
    reader.CurrentResultSet = step_info.Set

    stress_result = reader.GetResult("S")
    stress_result.SelectComponents(["Y"])  # Normal stress in Y direction

    for elem_id in collector.Ids:
        values = stress_result.GetElementValues(elem_id)
        collector.SetValues(elem_id, values)
```

### 6.2 `<OnSendData>` — 數據發送

| 項目 | 說明 |
|---|---|
| CallbackType | `ActionCallback<IUserObject, IExtAPI>` |
| 觸發時機 | 物件數據被發送時 |

---

## 7. 回呼函式簽章速查表

| 回呼名稱 | 所屬層級 | Python 函式參數 |
|---|---|---|
| `onclick` | `<entry>` 按鈕 | `(ag)` |
| `oninit` | 物件 | `(obj)` |
| `onupdate` | 物件/步驟 | `(obj)` 或 `(step)` |
| `OnAdd` | 物件 | `(obj)` |
| `OnRemove` | 物件 | `(obj)` |
| `IsValid` | 物件 | `(obj)` → `bool` |
| `CanCreate` | 物件 | `(ag)` → `bool` |
| `onvalidate` | `<property>` | `(obj, prop)` |
| `getvalue` | `<property>` | `(obj, prop)` → `value` |
| `setvalue` | `<property>` | `(obj, prop, value)` |
| `isvisible` | `<property>` | `(obj, prop)` → `bool` |
| `getcommands` | `<load>` 求解器 | `(obj, solver_data, stream)` |
| `getnodalvaluesfordisplay` | `<load>` 顯示 | `(obj, node_ids)` → `list` |
| `evaluate` | `<result>` 後處理 | `(result, step_info, collector)` |

---

## 相關連結

*   [act_xml_ui_elements.md](act_xml_ui_elements.md) — 介面標籤與屬性控件的 XML 語法
*   `mechanical_datamodel_selection.md` — 在回呼中操作 Mechanical 數據模型
*   `mechanical_results_processing.md` — ResultsReader 與 ResultCollector 的詳細 API
*   `sc_wizard_control.md` — SpaceClaim 嚮導的回呼實作
*   `ACT 參考索引` — 返回專案總覽
