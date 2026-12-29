# Ansys Workbench ACT 自動化指南


本指南整理了在 Ansys Workbench 專案管理介面中，如何操作專案單元（Tasks/Systems）、建立參數、連接不同分析模組，以及呼叫專案層級 API 的方法。

---

## 1. 專案流程單元 (Tasks) 與專案模型

Workbench 中的專案流程圖由各種 System（如 Static Structural, Modal）和 Cell（如 Geometry, Mesh, Setup, Solution）組成。在 ACT 中，這些元素被抽象化並封裝為 `TaskGroup` 與 `Task`。

### `ITaskGroup` 核心控制方法

*   **`Clean()`**：清除該分析系統內所有 Task 的計算生成數據，重設 Cell 狀態。
*   **`Delete()`**：自 Workbench 專案流程中徹底刪除該分析系統及其相依數據。
*   **`Refresh()`**：從上游資料來源讀取變更，刷新本系統中所有 Task 的輸入，但不執行重計算。
*   **`Update()`**：刷新上游輸入並執行本系統內所有單元的本地計算求解。

### `Task` 資料流與便利 API

Workbench 的專案連接代表資料流。ACT 提供了一套快速存取上游與下游資料的便利 API（Convenience APIs）：

*   **`GetInputDataByType(string InputType)`**：直接獲取上游特定類別的資料引用列表。例如：
    `upstreamMesh = container.GetInputDataByType(InputType="MeshingMesh")`
*   **通用資料傳輸 (`GeneralTransfer`)**：
    每個 Task 均包含一個 `GeneralTransfer` 物件，底下有 `TransferData`（為 `Dictionary<string, object>` 字典格式）。當一個 Task 被建立時，其輸出會預設開放資料傳輸；可在 XML 中將 `enableGenericTransfer` 屬性設為 `False` 來關閉此機制。

*   **單元狀態 (Cell States)**：
    每個 Task（Cell）都有其生命週期狀態，可透過 `Task.State` 屬性查詢。常見狀態包括：
    *   `Uninitialized`：未初始化（如無幾何數據）。
    *   `RefreshRequired`：需要更新輸入數據。
    *   `UpdateRequired`：已修改設定，需要重新計算求解。
    *   `UpToDate`：最新狀態，計算已完成且無變更。

### 遍歷系統與單元狀態 Python 範例：

```python
# 遍歷專案中所有的 CAE 系統、狀態並清空舊有數據
for group in ExtAPI.DataModel.TaskGroups:
    print("分析系統 ID: %s, 系統名稱: %s" % (group.Id, group.Name))
    
    # 清除舊有生成數據（可選）
    # group.Clean()
    
    for task in group.Tasks:
        print("  - 單元單元 (Cell): %s, 當前狀態: %s" % (task.Name, task.State))
```

---

## 2. 連結與重構 (Connections)

在 Workbench 中，可以透過建立連接線（Connection Links）在不同的分析系統之間共享幾何、網格或將求解結果傳遞為下游的初始邊界條件。

*   **建立連接**：
    使用 `Task.CreateConnection(Task targetTask)` 方法，將當前單元的輸出資料連接到目標單元的輸入端。
*   **全域重構 (Reconstruct)**：
    建立或刪除連接線後，必須呼叫全域命令 `Reconstruct()`，以重新構建並刷新 Workbench 專案流程圖的拓撲結構與關聯性。

### 建立專案資料連接 Python 範例：

```python
# 假設我們需要將系統 A 的幾何 (Geometry Task) 連接共享給系統 B 的幾何單元
system_a = ExtAPI.DataModel.TaskGroups[0]
system_b = ExtAPI.DataModel.TaskGroups[1]

geom_task_a = system_a.Tasks["Geometry"]
geom_task_b = system_b.Tasks["Geometry"]

# 1. 建立連接關係
geom_task_a.CreateConnection(geom_task_b)

# 2. 全域重構流程圖以套用變更
Reconstruct()
```

---

## 3. 參數集管理 (Parameters)

在 Workbench 中，參數是用以控制設計點（Design Points）與多物理量優化（DesignXplorer）的核心。

*   **存取全域參數列表**：
    透過 `ExtAPI.DataModel.Parameters` 獲取專案中的輸入與輸出參數物件（`IWBParameter` 接口）。
*   **屬性控制**：
    *   `Name` (唯讀)：獲取參數名稱，例如 `"DS_Thickness"`。
    *   `Expression` (可讀寫)：設定參數表達式，必須包含對應的單位制符號，例如 `"15.0 [mm]"`。
    *   `Value` (唯讀)：獲取經過單位轉換與求值後的雙精度浮點數數值。

---

## 4. 設計點迴圈求解 (Design Points Solver Loop)

設計點（Design Points, 簡稱 DP）代表一系列特定參數組合的模擬點。在優化或參數化掃描中，可以藉由指令自動修改各設計點的參數表達式並進行批次求解。

*   **存取設計點集合**：
    透過 `ExtAPI.DataModel.Parameters.DesignPoints` 取得專案中定義的所有設計點。
*   **設定特定設計點的參數值**：
    `designPoint.SetParameterExpression(IWBParameter parameter, string expression)`
*   **設定結果保留狀態**：
    `designPoint.Retained = True`。若設為 `True`，則該設計點求解完成後的有限元素檔案（如 RST 文件）將被保留在硬碟中，便於後續單獨載入查看。
*   **執行專案更新**：
    全域呼叫 `Update()` 命令，Workbench 將會自動啟動求解器，對所有需要更新的設計點進行批次計算。

### 設計點參數化循環求解 Python 實戰範例：

```python
# 獲取所有參數
parameters = ExtAPI.DataModel.Parameters

# 1. 搜尋名為 "DS_Thickness" 的幾何厚度輸入參數
thick_param = None
for param in parameters:
    if param.Name == "DS_Thickness":
        thick_param = param
        break

if thick_param is not None:
    # 2. 獲取設計點集合
    design_points = ExtAPI.DataModel.Parameters.DesignPoints
    
    # 3. 獲取第二個設計點 "DP1" (DP0 通常為當前基準點)
    if "DP1" in design_points:
        dp1 = design_points["DP1"]
        
        # 4. 修改 DP1 點的厚度參數值為 25.0 [mm]
        dp1.SetParameterExpression(thick_param, "25.0 [mm]")
        
        # 5. 保留求解產生的所有 RST 與工作檔，以便後處理分析
        dp1.Retained = True
        
        print("正在啟動 Workbench 批次求解，求解設計點 DP1...")
        
        # 6. 全域呼叫 Update 進行求解
        Update()
        print("設計點 DP1 求解完成！")
```

---

## 5. 自訂工作流系統 (ACT Custom Systems)

在 `extension.xml` 中，可定義自訂的任務或專案流程組合：

*   **XML 定義自訂 Task 範例**：
    ```xml
    <workflow name="MyCustomWorkflow" version="1">
        <taskgroup name="CustomCAEGroup" caption="自訂 CAE 分析鏈">
            <task name="ImportCAD" caption="匯入 CAD" class="ImportCADTask">
                <property name="ImportSolidBodies" caption="匯入實體" control="boolean" default="true"/>
            </task>
            <task name="CalculateStress" caption="結構應力分析" class="StressTask">
                <!-- 參數定義 -->
            </task>
        </taskgroup>
    </workflow>
    ```
*   **對接的 Python 類別設計**：
    ```python
    class ImportCADTask(object):
        def __init__(self, task):
            self.task = task
            
        def Execute(self):
            # 獲取屬性
            import_bodies = self.task.Properties["ImportSolidBodies"].Value
            if import_bodies:
                # 執行匯入幾何邏輯
                pass
    ```
