# SpaceClaim 嚮導開發與生命週期控制

> 📋 相關：[sc_solid_modeling.md](sc_solid_modeling.md) | `act_xml_ui_elements.md` | `act_xml_callbacks_events.md`

本篇說明如何在 ACT 擴充套件中，建立 SpaceClaim 的 Target Product Wizard（目標產品嚮導），涵蓋 XML 定義結構、步驟屬性面板、回呼函式生命週期以及與建模 API 的整合方式。

---

## 1. 嚮導 (Wizard) 概念

SpaceClaim 中的 ACT 嚮導是一種**多步驟引導式介面**，讓使用者透過精靈面板逐步輸入參數，在每一步的 `onupdate` 回呼中執行 IronPython 腳本來建立或修改幾何。

> ⚠️ **重要**：SpaceClaim 目前**不支援自訂 Feature（特徵）**的建立，但完整支援 Target Product Wizard。

### 核心概念對照

| 概念 | XML 標籤 | 說明 |
|---|---|---|
| 嚮導定義 | `<wizard>` | 定義整個嚮導，需指定 `context="SpaceClaim"` |
| 步驟 | `<step>` | 嚮導的每一頁面/階段 |
| 屬性群組 | `<propertygroup>` | 步驟內的屬性分組，顯示為可展開的區段 |
| 單一屬性 | `<property>` | 使用者輸入欄位（浮點數、整數、選擇等） |
| 回呼 | `<callbacks>` | 連結 IronPython 函式的生命週期鉤子 |

---

## 2. XML 嚮導定義結構

### 2.1 完整的嚮導 XML 範例

以下是一個雙步驟嚮導的完整 XML 定義，第一步建立基板（Die），第二步生成錫球陣列。

```xml
<extension version="1" name="SC_BGA_Extension">
  <guid shortid="SC_BGA">b1c2d3e4-...</guid>

  <script src="main.py" />

  <interface context="SpaceClaim">
    <images>images</images>
    <toolbar name="SC_BGA_Extension" caption="SC_BGA Extension">
      <entry name="SC_BGA_Package" icon="icepak_package">
        <callbacks>
          <onclick>createMyFeature</onclick>
        </callbacks>
      </entry>
    </toolbar>
  </interface>

  <wizard name="BGAWizard" version="1" context="SpaceClaim">
    <description>BGA Wizard</description>

    <!-- Step 1: Die substrate -->
    <step name="Die" caption="Die" version="1">
      <callbacks>
        <onupdate>GenerateDie</onupdate>
      </callbacks>
      <property name="Thickness" caption="Height" unit="Length"
                control="float" default="0.3[mm]"/>
      <property name="Width" caption="Width" unit="Length"
                control="float" default="5 [mm]"/>
    </step>

    <!-- Step 2: Solder balls -->
    <step name="SolderBall" caption="Solder ball" version="1">
      <callbacks>
        <onupdate>GenerateBalls</onupdate>
      </callbacks>
      <property name="Face" caption="Face" control="scoping">
        <attributes selection_filter="face"/>
      </property>
      <propertygroup name="SolderBallDetails" caption="Solder Ball Details"
                     display="caption">
        <propertygroup display="property" name="BallsPrimitive"
                       caption="Balls primitive" control="select"
                       default="sphere">
          <attributes options="sphere,cylinder,cone,cube,gear"/>
        </propertygroup>
        <property name="Pitch" caption="Pitch" unit="Length"
                  control="float" default="0.8 [mm]"/>
        <property name="Radius" caption="Radius" unit="Length"
                  control="float" default="0.35 [mm]"/>
        <property name="Number of Solder Ball Columns"
                  caption="No of Solder Ball Columns"
                  control="integer" default="16"/>
        <property name="Number of Solder Ball Rows"
                  caption="No of Solder Ball Rows"
                  control="integer" default="16"/>
      </propertygroup>
    </step>
  </wizard>
</extension>
```

---

## 3. 嚮導屬性控件類型

在 `<step>` 內的 `<property>` 標籤透過 `control` 屬性指定使用者輸入的控件類型。

| `control` 值 | 說明 | `default` 範例 |
|---|---|---|
| `float` | 浮點數輸入框（可附帶單位） | `"0.8 [mm]"` |
| `integer` | 整數輸入框 | `"16"` |
| `string` | 文字輸入框 | `"MyName"` |
| `boolean` | 勾選框 | `"true"` |
| `select` | 下拉選單（需在 `<attributes>` 定義 `options`） | `"sphere"` |
| `scoping` | 幾何選取器（面/邊/頂點，需設定 `selection_filter`） | 無 |
| `file` | 檔案選擇器 | 無 |

### 幾何選取過濾器 (`selection_filter`)

搭配 `control="scoping"` 使用，限制使用者只能選取特定類型的幾何：

| `selection_filter` 值 | 限制選取 |
|---|---|
| `face` | 僅允許選取面 |
| `edge` | 僅允許選取邊 |
| `vertex` | 僅允許選取頂點 |
| `body` | 僅允許選取實體 |

---

## 4. 回呼函式生命週期

### 4.1 嚮導步驟回呼

| 回呼標籤 | 觸發時機 | Python 函式簽章 |
|---|---|---|
| `<onupdate>` | 使用者修改任何屬性值、或前進至此步驟時 | `def FuncName(step):` |
| `<oninit>` | 嚮導初始化時觸發 | `def FuncName(step):` |
| `<onreset>` | 使用者點擊「重設」時觸發 | `def FuncName(step):` |

### 4.2 屬性層級回呼

| 回呼標籤 | 觸發時機 | Python 函式簽章 |
|---|---|---|
| `<onvalidate>` | 屬性值變更時進行驗證 | `def FuncName(step, prop):` |
| `<getvalue>` | 動態計算屬性的顯示值 | `def FuncName(step, prop):` |
| `<setvalue>` | 攔截屬性值設定 | `def FuncName(step, prop, value):` |
| `<isvisible>` | 控制屬性是否可見 | `def FuncName(step, prop):` |

> ⚠️ **注意**：SpaceClaim 的繪圖視窗在回呼完全執行完畢之前**不會即時更新**。這是刻意設計的行為，可確保圖形穩定性與效能。

---

## 5. 在回呼中讀取嚮導屬性值

嚮導的 `step` 物件提供 `Properties` 字典，可透過屬性名稱路徑讀取使用者設定值。

```python
def GenerateDie(step):
    """
    Called when the user modifies Die properties or advances to this step.
    """
    # Read properties from the current step
    thickness = step.Properties["Thickness"].Value
    width = step.Properties["Width"].Value

    win = Window.ActiveWindow
    context = win.ActiveContext
    part = context.ActivePart

    # Use values to create geometry
    profile = RectangleProfile(Plane.PlaneXY, width, width, PointUV.Create(0, 0), 0)
    body = Body.ExtrudeProfile(profile, thickness)
    DesignBody.Create(part, "Die", body)


def GenerateBalls(step):
    """
    Called when the user modifies Solder Ball properties.
    Reads nested propertygroup values using slash-separated paths.
    """
    # Access nested property values using path syntax
    pitch = step.Properties["SolderBallDetails/Pitch"].Value
    radius = step.Properties["SolderBallDetails/Radius"].Value
    cols = step.Properties["SolderBallDetails/Number of Solder Ball Columns"].Value
    rows = step.Properties["SolderBallDetails/Number of Solder Ball Rows"].Value
    shape = step.Properties["SolderBallDetails/BallsPrimitive"].Value  # "sphere"

    # Get selected face for placement reference
    selected_face = step.Properties["Face"].Value

    # Build solder ball array using the solid modeling API
    # See: [sc_solid_modeling.md](sc_solid_modeling.md) for detailed geometry creation
    win = Window.ActiveWindow
    part = win.ActiveContext.ActivePart.Master

    for i in range(cols):
        for j in range(rows):
            x = i * pitch
            y = j * pitch
            createSphere(x, y, 0, radius)  # Defined in helper function
```

---

## 6. 工具列按鈕觸發嚮導

在 `<interface>` 中定義 `<toolbar>` 的 `<entry>` 按鈕，透過 `onclick` 回呼來啟動嚮導。

```xml
<toolbar name="SC_BGA_Extension" caption="SC_BGA Extension">
  <entry name="SC_BGA_Package" icon="icepak_package">
    <callbacks>
      <onclick>createMyFeature</onclick>
    </callbacks>
  </entry>
</toolbar>
```

對應的 Python 函式：

```python
def createMyFeature(ag):
    """
    Toolbar button onclick callback.
    Launches the wizard by creating the extension feature.
    """
    ExtAPI.CreateFeature("MyFeature1")
```

---

## 7. 完整嚮導開發工作流

```mermaid
flowchart TD
    A["定義 XML<br>extension.xml"] --> B["建立 &lt;wizard&gt;<br>context=SpaceClaim"]
    B --> C["定義 &lt;step&gt; 步驟<br>設定 &lt;property&gt;"]
    C --> D["綁定 &lt;callbacks&gt;<br>onupdate / oninit"]
    D --> E["撰寫 IronPython<br>main.py"]
    E --> F["讀取 step.Properties<br>呼叫建模 API"]
    F --> G["載入擴充套件<br>Extension Manager"]
    G --> H["啟動 Wizard<br>Wizards Launcher"]
```

---

## 相關連結

*   [sc_solid_modeling.md](sc_solid_modeling.md) — 實體建模 API 的詳細方法與參數
*   `act_xml_ui_elements.md` — XML 介面標籤的完整語法（`<toolbar>`, `<wizard>`, `<step>`）
*   `act_xml_callbacks_events.md` — 所有回呼函式的定義與觸發機制
*   `ACT 參考索引` — 返回專案總覽
