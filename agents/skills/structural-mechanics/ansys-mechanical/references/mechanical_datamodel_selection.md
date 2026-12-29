# Mechanical 數據模型走訪與幾何選取 API

> 📋 相關：[mechanical_results_processing.md](mechanical_results_processing.md) | `act_xml_callbacks_events.md`

本篇詳細介紹 Ansys Mechanical 環境中，透過 `ExtAPI` 走訪專案數據模型樹狀結構、存取幾何物件、操作選取集以及查詢網格節點/單元資訊的所有 API 方法。

---

## 1. ExtAPI — 全域唯一入口

`ExtAPI` 是 Mechanical ACT 腳本中的全域根物件，所有操作都從這裡展開。

| 屬性 / 方法 | 回傳類型 | 說明 |
|---|---|---|
| `ExtAPI.DataModel` | `IDataModel` | 數據模型根入口 |
| `ExtAPI.DataModel.Project` | `IProject` | 當前專案物件 |
| `ExtAPI.DataModel.Project.Model` | `IModel` | 主模型物件（包含所有分析設定） |
| `ExtAPI.SelectionManager` | `ISelectionManager` | 幾何選取管理器 |
| `ExtAPI.CreateFeature(name)` | — | 建立自訂特徵物件 |
| `ExtAPI.DataModel.Tree` | `ITree` | 樹狀結構操作介面 |

```python
# Access the global API entry points
project = ExtAPI.DataModel.Project
model = project.Model
```

---

## 2. 模型樹狀結構走訪

`Model` 物件是 Mechanical 所有子系統的根節點。

### 2.1 主要子節點一覽

| 屬性 | 回傳類型 | 說明 |
|---|---|---|
| `model.Geometry` | `IGeometry` | 幾何根節點（所有匯入的 CAD） |
| `model.Mesh` | `IMesh` | 網格根節點 |
| `model.Analyses` | `IList<IAnalysis>` | 分析系統列表 |
| `model.Connections` | `IConnections` | 連接關係節點（接觸、螺栓等） |
| `model.NamedSelections` | `INamedSelections` | 命名選取集 |
| `model.Materials` | `IMaterials` | 材料庫 |

```python
# Traverse the major branches of the model tree
geometry = model.Geometry
mesh = model.Mesh
analyses = model.Analyses
connections = model.Connections

# Print analysis count
print("Number of analysis systems: %d" % len(analyses))
```

### 2.2 分析系統內部走訪

每個 `Analysis` 物件包含載荷設定、邊界條件與求解結果。

```python
# Access the first analysis system
analysis = model.Analyses[0]

# Solver settings
solver = analysis.Solver
print("Solver type: %s" % solver.Name)

# Solution and its children (results)
solution = analysis.Solution
for child in solution.Children:
    print("Result object: %s (%s)" % (child.Name, child.GetType().Name))
```

---

## 3. 幾何物件存取 API

### 3.1 遍歷零件與實體

`model.Geometry` 下包含所有匯入的幾何實體。

| 方法 / 屬性 | 回傳類型 | 說明 |
|---|---|---|
| `Geometry.GetBodies()` | `IList<IBody>` | 獲取所有實體（Body） |
| `body.GetFaces()` | `IList<IFace>` | 獲取實體的所有表面 |
| `body.GetEdges()` | `IList<IEdge>` | 獲取所有邊 |
| `body.GetVertices()` | `IList<IVertex>` | 獲取所有頂點 |
| `body.Name` | `string` | 實體名稱 |

```python
# Iterate over all bodies and their faces
bodies = model.Geometry.GetBodies()
for body in bodies:
    faces = body.GetFaces()
    edges = body.GetEdges()
    vertices = body.GetVertices()
    print("Body: %s | Faces: %d | Edges: %d | Vertices: %d" % (
        body.Name, len(faces), len(edges), len(vertices)
    ))
```

### 3.2 幾何實體屬性

| 屬性 | 說明 |
|---|---|
| `face.Area` | 面的面積 |
| `edge.Length` | 邊的長度 |
| `face.FaceType` | 面類型（Planar, Cylindrical 等） |
| `body.Volume` | 實體體積 |

---

## 4. 選取管理器 (SelectionManager)

用於取得使用者在 Mechanical 繪圖視窗中互動選取的幾何物件。

| 屬性 / 方法 | 說明 |
|---|---|
| `ExtAPI.SelectionManager.CurrentSelection` | 當前選取的物件集合 |
| `CurrentSelection.Ids` | 所有選取實體的 Entity ID 列表 |
| `CurrentSelection.Count` | 選取物件數量 |

```python
# Get user's current selection in the graphics window
selection_manager = ExtAPI.SelectionManager
current_sel = selection_manager.CurrentSelection

# Print selected entity IDs
for entity_id in current_sel.Ids:
    print("Selected entity ID: %d" % entity_id)
```

---

## 5. 樹狀結構操作 (Tree)

| 屬性 / 方法 | 說明 |
|---|---|
| `ExtAPI.DataModel.Tree.FirstActiveObject` | 樹中當前被選取的第一個物件 |
| `ExtAPI.DataModel.Tree.ActiveObjects` | 所有被選取的物件列表 |
| `obj.Children` | 子節點列表 |
| `obj.Parent` | 父節點 |
| `obj.Name` | 物件名稱 |

```python
# Get the currently selected object in the Mechanical tree
active_obj = ExtAPI.DataModel.Tree.FirstActiveObject
print("Active object: %s" % active_obj.Name)

# Iterate through its children
for child in active_obj.Children:
    print("  Child: %s" % child.Name)
```

### 依名稱搜尋物件

```python
# Find all objects by name pattern
def find_objects_by_name(root, name_pattern):
    """
    Recursively search the tree for objects matching the given name.
    """
    results = []
    for child in root.Children:
        if name_pattern in child.Name:
            results.append(child)
        results.extend(find_objects_by_name(child, name_pattern))
    return results

# Find all "Fixed Support" objects
fixed_supports = find_objects_by_name(model, "Fixed Support")
```

---

## 6. 網格數據查詢 (IMeshData)

在施加空間變動載荷或提取有限元素座標時，需要讀取底層網格資料。

### 6.1 取得網格數據

| 方法 | 說明 |
|---|---|
| `model.Mesh.MeshData` | 獲取網格數據物件 |
| `ExtAPI.DataModel.MeshDataByName("Global")` | 透過名稱取得網格 |

### 6.2 節點操作

| 屬性 / 方法 | 回傳類型 | 說明 |
|---|---|---|
| `meshData.NodeCount` | `int` | 總節點數 |
| `meshData.NodeIds` | `int[]` | 所有節點 ID 陣列 |
| `meshData.GetNodeById(id)` | `INode` | 根據 ID 取得單一節點 |
| `node.X / node.Y / node.Z` | `double` | 節點座標 |

```python
# Read mesh data
mesh_data = model.Mesh.MeshData
print("Total nodes: %d" % mesh_data.NodeCount)
print("Total elements: %d" % mesh_data.ElementCount)

# Get coordinates of a specific node
node = mesh_data.GetNodeById(125)
print("Node 125 coordinates: (%.4f, %.4f, %.4f)" % (node.X, node.Y, node.Z))

# Batch read all node IDs
all_node_ids = mesh_data.NodeIds
```

### 6.3 單元操作

| 屬性 / 方法 | 回傳類型 | 說明 |
|---|---|---|
| `meshData.ElementCount` | `int` | 總單元數 |
| `meshData.ElementIds` | `int[]` | 所有單元 ID 陣列 |
| `meshData.GetElementById(id)` | `IElement` | 根據 ID 取得單一單元 |
| `element.NodeIds` | `int[]` | 單元包含的節點 ID |
| `element.Type` | `ElementType` | 單元類型（Hex8, Tet4 等） |

```python
# Get element information
element = mesh_data.GetElementById(50)
node_ids = element.NodeIds
elem_type = element.Type
print("Element 50: Type=%s, Nodes=%s" % (elem_type, list(node_ids)))
```

---

## 7. 自訂載荷回呼中的整合應用

以下範例展示如何在載荷的 `onupdate` 回呼中，結合 DataModel、SelectionManager 與 MeshData。

```python
def OnUpdateCustomLoad(load):
    """
    Called when the custom load's geometry or properties change.
    Combines DataModel, Selection, and MeshData APIs.
    """
    # 1. Read user-defined properties
    magnitude = load.Properties["Magnitude"].Value
    geometry = load.Properties["Geometry"].Value

    if geometry is None:
        return

    # 2. Get the entity IDs from the scoping
    entity_ids = geometry.Ids
    print("Load applied to %d geometric entities" % len(entity_ids))

    # 3. Access mesh data for node-level operations
    model = ExtAPI.DataModel.Project.Model
    mesh_data = model.Mesh.MeshData

    # 4. For each face entity, get associated mesh nodes
    for eid in entity_ids:
        # Entity-to-node mapping is handled internally by the solver
        pass

    # 5. Write solver commands using getcommands callback
    # See: `act_xml_callbacks_events.md` for solver callback details
```

---

## 相關連結

*   [mechanical_results_processing.md](mechanical_results_processing.md) — 後處理 API（ResultsReader / ResultCollector）
*   `act_xml_callbacks_events.md` — 回呼函式定義與觸發機制
*   `act_xml_ui_elements.md` — 在 XML 中定義 `<load>` 與 `<property>`
*   `sc_solid_modeling.md` — SpaceClaim 中的幾何操作 API（對比參考）
*   `ACT 參考索引` — 返回專案總覽
