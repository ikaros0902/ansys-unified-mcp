# ACT XML 介面元素與屬性控件參考

> 📋 相關：[act_xml_callbacks_events.md](act_xml_callbacks_events.md) | `sc_wizard_control.md`

本篇全面介紹 ACT 擴充套件 XML 中，用於定義**使用者介面（GUI）**的所有標籤與屬性，包括工具列、功能區、嚮導步驟及 Details View 的屬性控件。

---

## 1. 根節點 `<extension>`

每一個 ACT 擴充套件的 XML 檔案必須以 `<extension>` 作為根節點。

| 屬性 | 類型 | 說明 |
|---|---|---|
| `version` | 整數 | 擴充套件版本號 |
| `name` | 字串 | 擴充套件唯一識別名稱 |

### 根節點下的全域子標籤

| 子標籤 | 說明 |
|---|---|
| `<guid>` | 全域唯一識別碼（含 `shortid` 屬性） |
| `<script>` | 指定 IronPython 腳本路徑（`src` 屬性） |
| `<interface>` | 介面定義區塊 |
| `<wizard>` | 嚮導定義區塊 |
| `<simdata>` | 模擬數據定義（載荷、結果、求解器） |

```xml
<extension version="1" name="MyExtension">
  <guid shortid="MyExt">a1b2c3d4-e5f6-...</guid>

  <script src="main.py" />
  <script src="helpers.py" />

  <interface context="Mechanical">
    <!-- GUI definitions -->
  </interface>

  <simdata context="Mechanical">
    <!-- Custom loads, results, solvers -->
  </simdata>
</extension>
```

---

## 2. 介面定義 `<interface>`

`<interface>` 標籤用於定義特定應用程式環境中的 GUI 元素。透過 `context` 屬性指定目標產品。

| `context` 值 | 目標應用程式 |
|---|---|
| `Mechanical` | Ansys Mechanical |
| `SpaceClaim` | SpaceClaim Direct Modeler |
| `Workbench` | Ansys Workbench |
| `Project` | 專案級別（跨產品） |

### 2.1 圖片資源 `<images>`

指定擴充套件中按鈕圖示的資料夾路徑。

```xml
<interface context="Mechanical">
  <images>images</images>
  <!-- ... -->
</interface>
```

---

## 3. 工具列與功能區

### 3.1 工具列 `<toolbar>`

定義一組按鈕，顯示在應用程式的 Ribbon 功能區中。

| 屬性 | 說明 |
|---|---|
| `name` | 工具列內部名稱 |
| `caption` | 顯示在 Ribbon 上的文字標題 |

### 3.2 工具列按鈕 `<entry>`

每一個 `<entry>` 代表工具列中的一個按鈕。

| 屬性 | 說明 |
|---|---|
| `name` | 按鈕內部名稱 |
| `icon` | 圖示檔名（位於 `<images>` 指定的資料夾內） |

```xml
<toolbar name="MyToolbar" caption="My Custom Tools">
  <entry name="CreateLoad" icon="load_icon">
    <callbacks>
      <onclick>OnCreateLoad</onclick>
    </callbacks>
  </entry>
  <entry name="ShowResult" icon="result_icon">
    <callbacks>
      <onclick>OnShowResult</onclick>
    </callbacks>
  </entry>
</toolbar>
```

---

## 4. 屬性定義 `<property>`

`<property>` 標籤定義出現在 Mechanical Details View 或嚮導步驟面板中的可編輯欄位。

### 4.1 基礎屬性

| 屬性 | 類型 | 說明 |
|---|---|---|
| `name` | 字串 | 屬性唯一名稱（程式碼中存取時使用） |
| `caption` | 字串 | 顯示在面板上的標題 |
| `control` | 字串 | 控件類型（見下方詳表） |
| `default` | 字串 | 預設值 |
| `unit` | 字串 | 物理量單位類別（如 `Length`, `Force`） |
| `visible` | 布林 | 是否預設可見 |
| `readonly` | 布林 | 是否為唯讀 |

### 4.2 控件類型完整對照表

| `control` 值 | 控件外觀 | 使用場景 | `default` 格式 |
|---|---|---|---|
| `float` | 浮點數輸入框 | 數值參數（力、長度等） | `"1.5 [mm]"` |
| `double` | 雙精度數輸入框 | 高精度數值 | `"0.001"` |
| `integer` | 整數輸入框 | 計數、索引 | `"10"` |
| `string` | 文字輸入框 | 名稱、路徑 | `"default_name"` |
| `boolean` | 勾選框 | 開關切換 | `"true"` 或 `"false"` |
| `select` | 下拉選單 | 有限選項 | `"option1"` |
| `scoping` | 幾何選取器 | 選取面/邊/節點 | 無 |
| `expression` | 表達式輸入框 | 可輸入函數公式 | `"0"` |
| `file` | 檔案選擇對話框 | 選擇外部檔案 | 無 |
| `path` | 路徑選擇器 | 選擇資料夾路徑 | 無 |

### 4.3 使用範例

```xml
<!-- Float with unit -->
<property name="Magnitude" caption="Force Magnitude"
          control="float" unit="Force" default="100 [N]"/>

<!-- Integer -->
<property name="Count" caption="Number of Elements"
          control="integer" default="8"/>

<!-- Select dropdown -->
<property name="StressType" caption="Stress Component"
          control="select" default="VonMises">
  <attributes options="VonMises,MaxPrincipal,MinPrincipal,Normal_X,Normal_Y"/>
</property>

<!-- Scoping (geometry selection) -->
<property name="Geometry" caption="Applied Geometry"
          control="scoping">
  <attributes selection_filter="face" />
</property>

<!-- Boolean toggle -->
<property name="UseNonlinear" caption="Enable Nonlinear"
          control="boolean" default="false"/>

<!-- Expression -->
<property name="LoadFunction" caption="Load Expression"
          control="expression" default="0"/>
```

---

## 5. 屬性群組 `<propertygroup>`

將多個 `<property>` 組織成可展開/收合的區段。

| 屬性 | 說明 |
|---|---|
| `name` | 群組名稱 |
| `caption` | 顯示標題 |
| `display` | 顯示模式：`caption`（僅標題）或 `property`（作為屬性行） |

```xml
<propertygroup name="AdvancedOptions" caption="Advanced Options" display="caption">
  <property name="Tolerance" caption="Convergence Tolerance"
            control="float" default="1e-6"/>
  <property name="MaxIterations" caption="Max Iterations"
            control="integer" default="100"/>
</propertygroup>
```

---

## 6. 嚮導 `<wizard>` 與步驟 `<step>`

嚮導是 ACT 中的多步驟引導面板。每個 `<step>` 定義一個頁面，內含屬性與回呼。

| `<wizard>` 屬性 | 說明 |
|---|---|
| `name` | 嚮導內部名稱 |
| `version` | 版本號 |
| `context` | 目標產品（`SpaceClaim`, `Mechanical`） |

| `<step>` 屬性 | 說明 |
|---|---|
| `name` | 步驟名稱 |
| `caption` | 步驟標題 |
| `version` | 步驟版本 |

```xml
<wizard name="BridgeWizard" version="1" context="SpaceClaim">
  <description>Creates a parametric bridge model</description>

  <step name="Deck" caption="Bridge Deck" version="1">
    <callbacks>
      <onupdate>UpdateDeckSC</onupdate>
    </callbacks>
    <property name="Length" caption="Deck Length" unit="Length"
              control="float" default="10 [m]"/>
    <property name="Width" caption="Deck Width" unit="Length"
              control="float" default="3 [m]"/>
    <property name="Beams" caption="Number of Beams"
              control="integer" default="5"/>
  </step>
</wizard>
```

---

## 7. 模擬數據 `<simdata>` 內的 XML 標籤

`<simdata>` 用於定義**自訂載荷 (Load)**、**自訂結果 (Result)** 以及**求解器指令 (Solver)**。

### 7.1 自訂載荷 `<load>`

```xml
<simdata context="Mechanical">
  <load name="CustomPressure" version="1" caption="Custom Pressure"
        icon="pressure_icon" class="loads"
        suppression="true" isaliased="true" unit="Pressure">
    <callbacks>
      <getnodalvaluesfordisplay>GetNodalValuesForDisplay_DL</getnodalvaluesfordisplay>
      <getcommands location="pre">GetPreCommands_DL</getcommands>
      <getcommands location="solve">GetSolveCommands_DL</getcommands>
    </callbacks>
    <property name="Geometry" caption="Geometry" control="scoping">
      <attributes selection_filter="face"/>
    </property>
    <property name="Magnitude" caption="Magnitude" control="float"
              unit="Pressure" default="1 [MPa]"/>
  </load>
</simdata>
```

### 7.2 自訂結果 `<result>`

```xml
<simdata context="Mechanical">
  <result name="NormalStress" version="1" caption="Normal Stress (Custom)"
          icon="stress_icon" unit="Stress" location="elemnode">
    <callbacks>
      <evaluate>EvaluateNormalStress</evaluate>
    </callbacks>
    <property name="DisplayOption" caption="Display Option"
              control="select" default="Averaged">
      <attributes options="Averaged,Unaveraged"/>
      <callbacks>
        <onvalidate>ChangeDisplayOption</onvalidate>
      </callbacks>
    </property>
  </result>
</simdata>
```

---

## 相關連結

*   [act_xml_callbacks_events.md](act_xml_callbacks_events.md) — 所有回呼函式（`onclick`, `onupdate`, `evaluate` 等）的完整定義
*   `sc_wizard_control.md` — SpaceClaim 嚮導的實作細節
*   `mechanical_datamodel_selection.md` — Mechanical 中如何在回呼中操作 DataModel
*   `mechanical_results_processing.md` — 自訂結果的後處理 API
*   `ACT 參考索引` — 返回專案總覽
