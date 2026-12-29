# SpaceClaim 實體建模與幾何變換 API

> 📋 相關：[sc_wizard_control.md](sc_wizard_control.md) | `act_xml_callbacks_events.md`

本篇詳細介紹在 SpaceClaim 環境中，透過 IronPython 呼叫 `SpaceClaim.Api` 來建立、變換及操作幾何實體的所有 API 方法與完整寫法。

---

## 1. 命名空間與匯入

SpaceClaim 的建模 API 分佈在以下核心命名空間中，在腳本開頭需正確匯入：

| 命名空間 | 用途說明 |
|---|---|
| `SpaceClaim.Api.V19` | 主建模 API（版本號對應 Ansys 版本） |
| `SpaceClaim.Api.V19.Geometry` | 幾何基元（點、向量、平面、矩陣） |
| `SpaceClaim.Api.V19.Modeler` | 實體建模器（擠出、旋轉、布林） |

```python
# Import core SpaceClaim API namespaces
from SpaceClaim.Api.V19 import *
from SpaceClaim.Api.V19.Geometry import *
from SpaceClaim.Api.V19.Modeler import *
from System.Collections.Generic import List
```

---

## 2. 工作環境上下文取得

在任何建模操作之前，必須先獲取當前活動視窗的上下文（Context）與作用零件（Part）。

*   **`Window.ActiveWindow`**：取得 SpaceClaim 目前的活動視窗物件。
*   **`ActiveContext`**：取得當前視窗的編輯上下文，用於後續建模操作。
*   **`ActivePart` / `ActivePart.Master`**：取得當前操作的零件（Part），`.Master` 用於取得裝配體中的主零件參考。

```python
# Get the active window, context, and part
win = Window.ActiveWindow
context = win.ActiveContext
part = context.ActivePart
master_part = context.ActivePart.Master  # For assembly context
```

---

## 3. 幾何基元建立 API

### 3.1 點與向量

這是所有幾何操作的基礎。

| API 方法 | 說明 | 回傳類型 |
|---|---|---|
| `Point.Create(x, y, z)` | 建立三維空間點 | `Point` |
| `Point.Origin` | 原點 (0,0,0) | `Point` |
| `Vector.Create(x, y, z)` | 建立三維方向向量 | `Vector` |
| `Direction.DirX / DirY / DirZ` | 座標軸方向常數 | `Direction` |
| `PointUV.Create(u, v)` | 建立二維參數化平面座標 | `PointUV` |

```python
# Create a 3D point and vector
p1 = Point.Create(0.01, 0.02, 0.0)       # Unit: meters
v1 = Vector.Create(0.05, 0.0, 0.0)

# UV point for profile center on a plane
uv_origin = PointUV.Create(0, 0)
```

### 3.2 平面 (Plane)

平面決定了草圖繪製的基準面，也是擠出操作的起始面。

| API 方法 | 說明 |
|---|---|
| `Plane.PlaneXY` | 全域 XY 平面 |
| `Plane.PlaneYZ` | 全域 YZ 平面 |
| `Plane.PlaneZX` | 全域 ZX 平面 |
| `Plane.Create(frame)` | 從指定 Frame 建立自訂平面 |
| `Frame.Create(origin, dirX, dirY)` | 建立局部座標系 |

```python
# Use built-in global planes
xy_plane = Plane.PlaneXY
yz_plane = Plane.PlaneYZ

# Create a custom plane at a specific location
origin = Point.Create(0, 0, 0.05)
custom_frame = Frame.Create(origin, Direction.DirX, Direction.DirY)
custom_plane = Plane.Create(custom_frame)
```

---

## 4. 二維輪廓 (Profile) 建立 API

輪廓是擠出（Extrude）與旋轉（Revolve）等建模操作的必要輸入。SpaceClaim 提供多種內建輪廓生成器。

| API 方法 | 參數 | 說明 |
|---|---|---|
| `RectangleProfile(plane, width, height, center, angle)` | 平面, 寬, 高, UV中心, 旋轉角度 | 矩形輪廓 |
| `CircleProfile(plane, center, radius)` | 平面, UV中心, 半徑 | 圓形輪廓 |

```python
# Rectangle profile: width=0.1m, height=0.05m, centered at UV origin
rect_profile = RectangleProfile(Plane.PlaneXY, 0.1, 0.05, PointUV.Create(0, 0), 0)

# Circle profile: radius=0.02m
circle_profile = CircleProfile(Plane.PlaneXY, PointUV.Create(0, 0), 0.02)
```

---

## 5. 實體建模操作 API

### 5.1 擠出 (Extrude)

最常用的實體生成方式，將二維輪廓沿法線方向拉伸成三維實體。

*   **`Body.ExtrudeProfile(profile, depth)`**：將指定輪廓擠出指定深度，回傳 `Body` 物件。
*   **`DesignBody.Create(part, name, body)`**：將底層 `Body` 包裝為可視的設計實體，插入零件樹中。

```python
# Extrude a rectangle into a box (0.1 x 0.05 x 0.03 meters)
profile = RectangleProfile(Plane.PlaneXY, 0.1, 0.05, PointUV.Create(0, 0), 0)
body = Body.ExtrudeProfile(profile, 0.03)  # depth = 0.03m
design_body = DesignBody.Create(part, "MyBox", body)

# Extrude a circle into a cylinder
cyl_profile = CircleProfile(Plane.PlaneXY, PointUV.Create(0, 0), 0.01)
cyl_body = Body.ExtrudeProfile(cyl_profile, 0.05)
cyl_design = DesignBody.Create(part, "MyCylinder", cyl_body)
```

### 5.2 旋轉 (Revolve)

將輪廓繞指定軸旋轉一定角度建立旋轉體。

*   **`Body.RevolveProfile(profile, axis, angle)`**：繞軸旋轉，`angle` 為弧度。

```python
import math

# Revolve a rectangle profile around the Y axis by 360 degrees
profile = RectangleProfile(Plane.PlaneXY, 0.01, 0.03, PointUV.Create(0.02, 0), 0)
axis = Line.Create(Point.Origin, Direction.DirY)
rev_body = Body.RevolveProfile(profile, axis, 2 * math.pi)
DesignBody.Create(part, "RevolvedRing", rev_body)
```

### 5.3 球體建立

SpaceClaim API 中沒有直接的 `CreateSphere` 方法，需透過旋轉半圓輪廓來實現。

```python
# Create a sphere by revolving a semicircle
import math

radius = 0.005  # 5mm
center = Point.Create(0, 0, 0)

# Create a semicircular arc and revolve it 360 degrees
circle_prof = CircleProfile(Plane.PlaneXY, PointUV.Create(0, 0), radius)
sphere_body = Body.RevolveProfile(circle_prof, Line.Create(Point.Origin, Direction.DirX), math.pi)
DesignBody.Create(part, "Sphere", sphere_body)
```

---

## 6. 幾何變換 (Transform) API

建立的設計實體可以透過矩陣變換進行平移、旋轉和縮放操作。這在陣列式建模（如 BGA 錫球陣列）中至關重要。

### 6.1 平移 (Translation)

*   **`Matrix.CreateTranslation(vector)`**：建立平移矩陣。
*   **`DesignBody.Transform(matrix)`**：將變換矩陣套用至設計實體。

```python
# Move a body by (0.05, 0.0, 0.01)
translation = Matrix.CreateTranslation(Vector.Create(0.05, 0.0, 0.01))
design_body.Transform(translation)
```

### 6.2 旋轉 (Rotation)

*   **`Matrix.CreateRotation(origin, direction, angle)`**：建立繞指定軸旋轉的矩陣（角度為弧度）。

```python
import math

# Rotate a body 45 degrees around Z axis at origin
rotation = Matrix.CreateRotation(Point.Origin, Direction.DirZ, math.pi / 4)
design_body.Transform(rotation)
```

### 6.3 組合變換

多個變換矩陣可透過矩陣乘法組合，實現複合操作。

```python
# Combine rotation then translation
rotation = Matrix.CreateRotation(Point.Origin, Direction.DirZ, math.pi / 6)
translation = Matrix.CreateTranslation(Vector.Create(0.1, 0, 0))
combined = translation * rotation  # First rotate, then translate
design_body.Transform(combined)
```

---

## 7. 實戰範例：BGA 錫球陣列建模

以下完整範例展示如何在 SpaceClaim 嚮導回呼中，利用上述 API 批量生成網格狀排列的錫球。

```python
import math
from System.Collections.Generic import List

def GenerateBalls(step):
    """
    Wizard onupdate callback to generate a grid of solder balls.
    Reads parameters from the wizard step properties.
    """
    win = Window.ActiveWindow
    context = win.ActiveContext
    part = context.ActivePart.Master

    # Read wizard step properties
    pitch = step.Properties["SolderBallDetails/Pitch"].Value
    radius = step.Properties["SolderBallDetails/Radius"].Value
    cols = step.Properties["SolderBallDetails/Number of Solder Ball Columns"].Value
    rows = step.Properties["SolderBallDetails/Number of Solder Ball Rows"].Value

    # Calculate starting offset to center the array
    x_offset = -pitch * (cols - 1) / 2.0
    y_offset = -pitch * (rows - 1) / 2.0

    for i in range(cols):
        for j in range(rows):
            x = x_offset + i * pitch
            y = y_offset + j * pitch

            # Create sphere body
            profile = CircleProfile(Plane.PlaneXY, PointUV.Create(0, 0), radius)
            ball_body = Body.ExtrudeProfile(profile, radius * 2)
            ball = DesignBody.Create(part, "Ball_%d_%d" % (i, j), ball_body)

            # Move ball to grid position
            translation = Matrix.CreateTranslation(Vector.Create(x, y, 0))
            ball.Transform(translation)
```

---

## 相關連結

*   [sc_wizard_control.md](sc_wizard_control.md) — 瞭解嚮導中如何定義 `<step>` 與 `<property>` 來驅動上述 API
*   `act_xml_ui_elements.md` — 瞭解 XML 中如何定義介面元素來觸發幾何建模
*   `act_xml_callbacks_events.md` — 瞭解 `onupdate` 等回呼如何連接至 Python 函式
