# 幾何 Scoping、網格尺寸控制與單位系統 (scoping_and_mesh.md)

本手冊說明如何使用 PyMechanical / Mechanical ACT API 設定單位系統、建立 `SelectionInfo` 與 Named Selection 幾何 Scoping，以及指派 Body Sizing 與 MultiZone Mesh Method。

---

## 1. 設定單位系統 (Unit System)

在建立幾何控制或尺寸前，先確認作用中單位制：

```python
from Ansys.Mechanical.DataModel.Enums import MechanicalUnitSystem

# 建議依模型尺度選用 StandardMKS 或 Metric (mm, kg, N, s)
ExtAPI.Application.ActiveUnitSystem = MechanicalUnitSystem.StandardMKS
```

---

## 2. 幾何 Scoping：Body ID 與 Named Selection

### 2.1 以 `SelectionInfo` 指定實體 ID

```python
from Ansys.ACT.Interfaces.Common import SelectionTypeEnum

sel = ExtAPI.SelectionManager.CreateSelectionInfo(SelectionTypeEnum.GeometryEntities)
sel.Ids = [body_id]  # 必須為非空整數 ID 清單
```

從 `GeoData` 列舉未抑制實體並取得 ID：

```python
geo_data = ExtAPI.DataModel.GeoData
solid_ids = []
for assembly in geo_data.Assemblies:
    for part in assembly.Parts:
        for body in part.Bodies:
            if not body.Suppressed and str(body.BodyType) == "GeoBodySolid":
                solid_ids.append(body.Id)
```

### 2.2 以 Named Selection 進行 Scoping

```python
ns_matches = ExtAPI.DataModel.GetObjectsByName("NS_CRITICAL_BODIES")
if not ns_matches:
    raise ValueError("Named Selection not found: NS_CRITICAL_BODIES")
target_ns = ns_matches[0]
```

---

## 3. 網格尺寸控制與劃分方法

使用 `Quantity` 指定帶單位的網格尺寸，並在 `Transaction` 內批次建立控制項：

```python
from Ansys.Core.Units import Quantity
from Ansys.Mechanical.DataModel.Enums import MethodType

mesher = DataModel.Project.Model.Mesh

# 1. Body Sizing
sizing = mesher.AddSizing()
sizing.Name = "Body Sizing (2.0 mm)"
sizing.Location = target_ns  # 或 sel (SelectionInfo)
sizing.ElementSize = Quantity("2.0 [mm]")

# 2. MultiZone Method
method = mesher.AddAutomaticMethod()
method.Name = "Solid MultiZone Method"
method.Location = sel
method.Method = MethodType.MultiZone

# 3. 生成網格並檢核統計
mesher.GenerateMesh()
print("Elements:", mesher.Elements, "Nodes:", mesher.Nodes)
```
