# Ansys Discovery / SpaceClaim API Reference (Part 1/3: Overview & Geometry Modeling)

> Source reference: `https://github.com/ahmet-hoca-official/discovery-api-reference` (community reference, verify against local installed API version).

涵蓋核心匯入結構、版本相容性、幾何基元（`Point` / `Direction` / `Frame` / `Vector`）、基礎幾何建立、選取系統、布林運算與邊特徵操作。其餘章節見 [Part 2](discovery_api_ref_part2.md) 與 [Part 3](discovery_api_ref_part3.md)。

## 目錄

- API Overview
- Core Namespaces
- Geometry Creation
- Selection System
- Boolean Operations
- Edge Operations

---
## API Overview

### Import Structure

```python
# Standard IronPython script header
import math
import System
from SpaceClaim.Api.V24 import *

# Namespace hierarchy:
# SpaceClaim.Api.V24
#   ├── Point
#   ├── Direction
#   ├── Frame
#   ├── Vector
#   ├── Plane
#   ├── BlockBody
#   ├── CylinderBody
#   ├── Selection
#   ├── Combine
#   ├── ConstantRoundEdges
#   ├── Study (Discovery simulation)
#   ├── FixedSupport
#   ├── ForceLoad
#   └── MaterialHelper
```

### Version Compatibility

| Ansys Version | API Version | SpaceClaim API | Notes |
|---------------|-------------|----------------|-------|
| 2025 R2 | v252 | V252 | Latest - BlockBody deprecated |
| 2025 R1 | v251 | V251 | - |
| 2024 R2 | v242 | V24 | **Our target version** |
| 2024 R1 | v241 | V24 | - |
| 2023 R2 | v232 | V23 | - |
| 2023 R1 | v231 | V23 | - |

**IMPORTANT NOTES:**
- API version (`V24`) is separate from product version (`v242`)
- **This documentation targets Discovery 2024 R2 (V24 API)**
- V252 (2025 R2) has API changes - `BlockBody` class deprecated
- Always check your Discovery installation version before using scripts
- For V252, use alternative geometry creation methods (see below)

---

## Core Namespaces

### 1. Geometry Primitives

#### Point

```python
# Create a 3D point
Point.Create(x, y, z) -> Point

# Parameters:
#   x, y, z: float (meters in SI units)

# Example:
origin = Point.Create(0.0, 0.0, 0.0)
point1 = Point.Create(0.1, 0.05, 0.02)  # 100mm, 50mm, 20mm
```

**Properties:**
- `X`, `Y`, `Z`: Coordinate values
- `Vector`: Position as Vector object

#### Direction

```python
# Create a direction vector
Direction.Create(x, y, z) -> Direction

# Standard directions:
Direction.DirX  # (1, 0, 0)
Direction.DirY  # (0, 1, 0)
Direction.DirZ  # (0, 0, 1)

# Custom direction:
dir_custom = Direction.Create(1, 1, 0)  # 45° in XY plane
```

**Methods:**
- `Reverse()`: Opposite direction
- `Normalize()`: Unit vector

#### Frame

```python
# Create a coordinate frame (local coordinate system)
Frame.Create(origin, dir_x, dir_y) -> Frame

# Parameters:
#   origin: Point - Frame origin
#   dir_x: Direction - X-axis direction
#   dir_y: Direction - Y-axis direction
#   (Z-axis computed automatically via cross product)

# Example:
origin = Point.Create(0, 0, 0)
frame_xy = Frame.Create(origin, Direction.DirX, Direction.DirY)

# Rotated frame (45° around Z)
dir_x_rot = Direction.Create(math.cos(math.radians(45)),
                              math.sin(math.radians(45)), 0)
dir_y_rot = Direction.Create(-math.sin(math.radians(45)),
                               math.cos(math.radians(45)), 0)
frame_rot = Frame.Create(origin, dir_x_rot, dir_y_rot)
```

#### Vector

```python
# Create a vector
Vector.Create(x, y, z) -> Vector

# Operations:
v1 = Vector.Create(1, 0, 0)
v2 = Vector.Create(0, 1, 0)

# Magnitude:
length = v1.Magnitude  # -> 1.0

# Dot product:
dot = Vector.Dot(v1, v2)  # -> 0.0

# Cross product:
cross = Vector.Cross(v1, v2)  # -> Vector(0, 0, 1)
```

---

## Geometry Creation

### BlockBody (Box/Rectangular Prism)

```python
BlockBody.Create(frame, width, length, height) -> DesignBody

# Parameters:
#   frame: Frame - Coordinate system (width along X, length along Y, height along Z)
#   width: float - Dimension along frame X-axis [m]
#   length: float - Dimension along frame Y-axis [m]
#   height: float - Dimension along frame Z-axis [m]

# Returns:
#   DesignBody - Created solid body

# Example: Create a 100x50x3mm plate
origin = Point.Create(0, 0, 0)
frame = Frame.Create(origin, Direction.DirX, Direction.DirY)
plate = BlockBody.Create(frame, 0.1, 0.05, 0.003)
```

**Important Notes:**
- Dimensions are in METERS (SI units)
- Frame defines orientation and position
- Body is centered at frame origin
- Always store result if you need to reference it later

### CylinderBody

```python
CylinderBody.Create(origin, direction, radius, height) -> DesignBody

# Parameters:
#   origin: Point - Center of base circle
#   direction: Direction - Cylinder axis direction
#   radius: float - Cylinder radius [m]
#   height: float - Cylinder height [m]

# Example: Vertical cylinder (bolt hole)
origin = Point.Create(0.05, 0.05, 0)
cylinder = CylinderBody.Create(
    origin,
    Direction.DirZ,  # Vertical
    0.004,           # 8mm diameter (4mm radius)
    0.010            # 10mm height
)
```

### SphereBody

```python
SphereBody.Create(origin, radius) -> DesignBody

# Parameters:
#   origin: Point - Sphere center
#   radius: float - Sphere radius [m]
```

### Advanced: Sketch + Extrude

```python
# Create a sketch plane
plane = Plane.Create(Frame.Create(origin, Direction.DirX, Direction.DirY))
ViewHelper.SetSketchPlane(plane)

# Create sketch geometry (lines, arcs, circles)
p1 = Point2D.Create(0, 0)
p2 = Point2D.Create(0.1, 0)
p3 = Point2D.Create(0.1, 0.05)
p4 = Point2D.Create(0, 0.05)

SketchLine.Create(p1, p2)
SketchLine.Create(p2, p3)
SketchLine.Create(p3, p4)
SketchLine.Create(p4, p1)

# Extrude the sketch
mode = InteractionMode.Solid
result = Pull.Execute(
    Selection.CreateByNames('Sketch'),
    0.003,  # Extrusion distance [m]
    PullOptions()
)
```

---

## Selection System

### Selection.Create()

```python
# Selection is fundamental to SpaceClaim API
# Used for: picking objects, applying operations, filtering

# Select a single body:
body = GetRootPart().GetBodies()[0]
sel = Selection.Create(body)

# Select multiple bodies:
bodies = GetRootPart().GetBodies()
sel = Selection.Create(bodies)

# Select faces:
face = body.Faces[0]
sel = Selection.Create(face)

# Select edges:
edges = [e for e in body.Edges if _is_sharp(e)]
sel = Selection.Create(edges)

# Select by name:
sel = Selection.CreateByNames('Body1')
```

### GetRootPart()

```python
# Access the root part (document container)
root = GetRootPart()

# Get all bodies in document:
all_bodies = root.GetBodies()

# Get all parts:
all_parts = root.GetDescendants[IPart]()

# Filter by type:
for body in all_bodies:
    if body.Shape:
        print(f"Body: {body.Name}, Volume: {body.Shape.Volume}")
```

### Body Properties

```python
body = GetRootPart().GetBodies()[0]

# Geometry properties:
volume = body.Shape.Volume          # [m³]
mass = body.Mass                    # [kg] (if material assigned)
bbox = body.Shape.GetBoundingBox()  # BoundingBox object

# Bounding box:
min_point = bbox.MinCorner  # Point
max_point = bbox.MaxCorner  # Point
center = bbox.Center        # Point
size = bbox.Size            # Vector (width, length, height)

# Faces, edges, vertices:
faces = body.Faces          # ICollection<Face>
edges = body.Edges          # ICollection<Edge>
vertices = body.Vertices    # ICollection<Vertex>

# Material:
if body.Material:
    mat_name = body.Material.Name
```

---

## Boolean Operations

### Combine.Execute() - Boolean Union, Subtract, Intersect

```python
Combine.Execute(target_selection, tool_selection, mode) -> CommandResult

# Parameters:
#   target_selection: Selection - Primary body
#   tool_selection: Selection - Secondary body
#   mode: CombineMode
#     - CombineMode.Unite (Union, A ∪ B)
#     - CombineMode.Subtract (Difference, A - B)
#     - CombineMode.Intersect (Intersection, A ∩ B)

# Example 1: Union (merge two bodies)
body1 = GetRootPart().GetBodies()[0]
body2 = GetRootPart().GetBodies()[1]

result = Combine.Execute(
    Selection.Create(body1),
    Selection.Create(body2),
    CombineMode.Unite
)

# Example 2: Subtract (cutout hole)
main_body = GetRootPart().GetBodies()[0]
hole_cylinder = GetRootPart().GetBodies()[1]  # Created earlier

result = Combine.Execute(
    Selection.Create(main_body),
    Selection.Create(hole_cylinder),
    CombineMode.Subtract
)

# Example 3: Multiple unions (loop)
all_bodies = GetRootPart().GetBodies()
if len(all_bodies) > 1:
    target = all_bodies[0]
    for tool_body in all_bodies[1:]:
        Combine.Execute(
            Selection.Create(target),
            Selection.Create(tool_body),
            CombineMode.Unite
        )
        # Update target (may have changed after union)
        all_bodies = GetRootPart().GetBodies()
        if len(all_bodies) > 0:
            target = all_bodies[0]
```

**Important Notes:**
- Target body is modified in-place
- Tool body is consumed (deleted after operation)
- Always update body references after Combine
- Check if operation succeeded: `result.Success`

---

## Edge Operations

### ConstantRoundEdges.Execute() - Fillet/Round

```python
ConstantRoundEdges.Execute(selection, radius, options, is_rolling_ball) -> CommandResult

# Parameters:
#   selection: Selection - Edges to fillet
#   radius: float - Fillet radius [m]
#   options: RoundEdgesOptions (or None)
#   is_rolling_ball: bool - Use rolling ball algorithm

# Example: Fillet all sharp edges
body = GetRootPart().GetBodies()[0]
sharp_edges = []

for edge in body.Edges:
    # Check if edge is sharp (angle > threshold)
    # Note: Proper implementation requires face normal analysis
    sharp_edges.append(edge)

if sharp_edges:
    result = ConstantRoundEdges.Execute(
        Selection.Create(sharp_edges),
        0.002,  # 2mm radius
        None,
        False
    )
```

### ConstantChamferEdges.Execute() - Chamfer

```python
ConstantChamferEdges.Execute(selection, distance, options) -> CommandResult

# Parameters:
#   selection: Selection - Edges to chamfer
#   distance: float - Chamfer distance [m]
#   options: ChamferEdgesOptions (or None)

# Example:
edge_sel = Selection.Create(body.Edges[0])
ConstantChamferEdges.Execute(edge_sel, 0.001, None)  # 1mm chamfer
```

---
