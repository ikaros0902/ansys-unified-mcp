# Ansys Discovery / SpaceClaim API Reference (Part 3/3: Patterns, Troubleshooting & Migration)

> Source reference: `https://github.com/ahmet-hoca-official/discovery-api-reference` (community reference, verify against local installed API version).

涵蓋常見幾何/模擬模式、錯誤排查、裝配體與進階主題、版本遷移指南與快速參考卡。其餘章節見 [Part 1](discovery_api_ref_part1.md) 與 [Part 2](discovery_api_ref_part2.md)。

## 目錄

- Common Patterns
- Troubleshooting
- Advanced Topics
- Version Migration Guide
- Quick Reference Card
- References
- Appendix: Material Properties Reference

---
## Common Patterns

### Pattern 1: Create L-Bracket

```python
# Base plate (horizontal, XY plane)
origin_base = Point.Create(0, 0, 0)
frame_base = Frame.Create(origin_base, Direction.DirX, Direction.DirY)
base = BlockBody.Create(frame_base, 0.1, 0.08, 0.003)  # 100x80x3mm

# Vertical plate (XZ plane)
origin_vert = Point.Create(0, 0, 0)
frame_vert = Frame.Create(origin_vert, Direction.DirX, Direction.DirZ)
vertical = BlockBody.Create(frame_vert, 0.1, 0.06, 0.003)  # 100x60x3mm

# Union
all_bodies = GetRootPart().GetBodies()
Combine.Execute(
    Selection.Create(all_bodies[0]),
    Selection.Create(all_bodies[1]),
    CombineMode.Unite
)

# Fillet internal edges
body = GetRootPart().GetBodies()[0]
inner_edges = [e for e in body.Edges]  # Filter sharp edges in practice
ConstantRoundEdges.Execute(
    Selection.Create(inner_edges),
    0.005,  # 5mm fillet
    None, False
)
```

### Pattern 2: Create Bolt Hole Pattern

```python
# Hole positions (in meters)
hole_positions = [
    (0.02, 0.02, 0),
    (0.08, 0.02, 0),
    (0.02, 0.06, 0),
    (0.08, 0.06, 0),
]

# Create holes
for (x, y, z) in hole_positions:
    origin = Point.Create(x, y, z)
    hole = CylinderBody.Create(
        origin,
        Direction.DirZ,
        0.0042,  # M8 clearance hole (8.4mm diameter)
        0.010    # Through thickness
    )

# Subtract holes from main body
main_body = GetRootPart().GetBodies()[0]
for hole in GetRootPart().GetBodies()[1:]:
    Combine.Execute(
        Selection.Create(main_body),
        Selection.Create(hole),
        CombineMode.Subtract
    )
    main_body = GetRootPart().GetBodies()[0]  # Update reference
```

### Pattern 3: Triangular Gusset (Sketch+Extrude)

```python
# Define sketch plane (YZ plane at x=0)
origin = Point.Create(0, 0, 0)
plane = Plane.Create(Frame.Create(origin, Direction.DirY, Direction.DirZ))
ViewHelper.SetSketchPlane(plane)

# Triangle vertices (2D in sketch plane)
p0 = Point2D.Create(0, 0)
p1 = Point2D.Create(0.08, 0)  # 80mm base
p2 = Point2D.Create(0, 0.06)  # 60mm height

# Create sketch lines
SketchLine.Create(p0, p1)
SketchLine.Create(p1, p2)
SketchLine.Create(p2, p0)

# Extrude (create solid)
mode = InteractionMode.Solid
result = Pull.Execute(
    Selection.CreateByNames('Sketch'),
    0.003,  # 3mm thickness
    PullOptions()
)

# Exit sketch mode
ViewHelper.SetViewMode(ViewMode.Solid)
```

### Pattern 4: Full Simulation Workflow

```python
# 1. Material assignment
all_bodies = GetRootPart().GetBodies()
for body in all_bodies:
    MaterialHelper.AssignMaterial(Selection.Create(body), "Structural Steel")

# 2. Create study
study = Study.Create()
study.Name = "Bracket Stress Analysis"
study.MeshDensity = 2

# 3. Fixed support (bottom faces)
fixed_faces = []
for body in all_bodies:
    for face in body.Faces:
        if face.Shape.GetBoundingBox().Center.Z < 0.001:
            fixed_faces.append(face)

if fixed_faces:
    bc_fixed = FixedSupport.Create(study, Selection.Create(fixed_faces))
    bc_fixed.Name = "Fixed_Base"

# 4. Force load (top face)
load_faces = []
for body in all_bodies:
    for face in body.Faces:
        if face.Shape.GetBoundingBox().Center.Z > 0.05:
            load_faces.append(face)

if load_faces:
    force = ForceLoad.Create(study, Selection.Create(load_faces[0]))
    force.Magnitude = 2000.0
    force.Direction = -Direction.DirZ  # Downward
    force.Name = "Applied_Load"

# 5. Solve
study.Solve()

# 6. Export results (see Results Export section)
```

---

## Troubleshooting

### Issue 1: "Name 'XXX' is not defined"

**Cause:** Missing import or incorrect API version

**Solution:**
```python
# Check import:
from SpaceClaim.Api.V24 import *

# Verify API version matches Discovery installation
# Discovery 2024 R2 → V24
# Discovery 2023 R2 → V23
```

### Issue 2: Combine operation creates unexpected geometry

**Cause:** Overlapping or non-manifold geometry

**Solution:**
- Ensure bodies actually intersect (for Unite)
- Check body validity: `body.Shape.IsValid`
- Use `CombineMode.Unite` for merge, not `Intersect`

### Issue 3: Material not found

**Cause:** Material name doesn't exist in Discovery library

**Solution:**
```python
# List available materials (manually in Discovery):
# Tools → Materials → Material Library

# Common safe names:
# - "Structural Steel"
# - "Aluminum Alloy"
# - "Concrete"

# Or create custom material in Discovery first
```

### Issue 4: Simulation doesn't solve

**Causes:**
- No boundary conditions defined
- Over-constrained model
- No material assigned
- Geometry errors

**Debug steps:**
```python
study = Study.GetActive()

# Check if BCs exist:
fixed_supports = study.GetBoundaryConditions(BCType.FixedSupport)
print(f"Fixed supports: {len(fixed_supports)}")

# Check material:
for body in GetRootPart().GetBodies():
    if body.Material is None:
        print(f"Body {body.Name} has no material!")

# Check geometry:
if not body.Shape.IsValid:
    print("Invalid geometry detected")
```

### Issue 5: Results export fails

**Cause:** Study not solved or results not available

**Solution:**
```python
study = Study.GetActive()

if not study.IsSolved:
    print("Study not solved yet. Running solve...")
    study.Solve()

# Check result availability:
try:
    stress_result = study.GetResult(ResultType.VonMisesStress)
    if stress_result is None:
        print("Stress results not available")
except:
    print("Failed to retrieve results")
```

---

## Advanced Topics

### Working with Assemblies

```python
# Get all parts in assembly:
root = GetRootPart()
parts = root.GetDescendants[IPart]()

for part in parts:
    print(f"Part: {part.Name}")
    bodies = part.GetBodies()
    print(f"  Bodies: {len(bodies)}")
```

### Programmatic Named Selections

```python
# Create named selection for later use
faces_to_name = []  # Fill with face objects
named_sel = NamedSelection.Create(Selection.Create(faces_to_name), root)
named_sel.Name = "LoadFaces"

# Use later:
sel = Selection.CreateByNames("LoadFaces")
```

### Custom Coordinate Systems

```python
# Create datum plane
datum_origin = Point.Create(0.05, 0.05, 0)
datum_frame = Frame.Create(datum_origin, Direction.DirX, Direction.DirZ)
datum = DatumPlane.Create(root, "ReferencePlane", datum_frame)

# Use for sketching:
ViewHelper.SetSketchPlane(datum.Plane)
```

---

## Version Migration Guide

### From V23 to V24

Most API calls remain unchanged. Key differences:

```python
# V23:
from SpaceClaim.Api.V23 import *

# V24:
from SpaceClaim.Api.V24 import *

# Material assignment (same):
MaterialHelper.AssignMaterial(sel, material_name)

# Geometry creation (same):
BlockBody.Create(frame, w, l, h)
```

### From V24 to V252 (2025 R2)

**BREAKING CHANGES:**

```python
# V24 (2024 R2):
from SpaceClaim.Api.V24 import *
box = BlockBody.Create(frame, width, length, height)  # DEPRECATED in V252!

# V252 (2025 R2):
from SpaceClaim.Api.V252 import *
# BlockBody class removed - use alternative methods:

# Method 1: Sketch + Extrude
plane = Plane.Create(frame)
ViewHelper.SetSketchPlane(plane)
# Draw rectangle...
result = Pull.Execute(sketch_sel, height, PullOptions())

# Method 2: Import geometry from libraries
# (Check V252 documentation for updated geometry creation API)

# Method 3: Use Design → Sketch → Pull workflow
# (More steps but compatible with V252)
```

**Workaround for Legacy Scripts:**
If you have V24 scripts and need to run on V252 Discovery, manually create geometry in UI first, then apply simulations.

**Recommendation:**
- **For Discovery 2024 R2:** Use V24 API (as documented here)
- **For Discovery 2025 R2:** Migrate to V252 API (requires script updates)
- Always test scripts on target Discovery version before production use

---

## Quick Reference Card

```python
# ════════════════════════════════════════════════════════════
#  DISCOVERY API QUICK REFERENCE
# ════════════════════════════════════════════════════════════

# Import
from SpaceClaim.Api.V24 import *

# Geometry
p = Point.Create(x, y, z)
d = Direction.Create(x, y, z) | Direction.DirX/DirY/DirZ
f = Frame.Create(origin, dir_x, dir_y)
box = BlockBody.Create(frame, w, l, h)
cyl = CylinderBody.Create(origin, direction, radius, height)

# Selection
sel = Selection.Create(object_or_list)
bodies = GetRootPart().GetBodies()

# Boolean
Combine.Execute(sel_target, sel_tool, CombineMode.Unite|Subtract|Intersect)

# Fillet/Chamfer
ConstantRoundEdges.Execute(edge_sel, radius, None, False)

# Simulation
study = Study.Create() | Study.GetActive()
MaterialHelper.AssignMaterial(body_sel, "Structural Steel")
bc = FixedSupport.Create(study, face_sel)
force = ForceLoad.Create(study, face_sel)
force.Magnitude = value_N
study.Solve()

# Results
result = study.GetResult(ResultType.VonMisesStress|TotalDisplacement)
max_val = result.Maximum
for node in result.Nodes:
    pos = node.Position  # Point(x,y,z)
    val = node.Value

# Units: ALWAYS METERS
# 1mm = 0.001m, 1MPa = 1e6 Pa
```

---

## References

1. **Official Documentation:**
   - Ansys Discovery User Guide (Chapter: Scripting)
   - SpaceClaim API Class Library (CHM file)
   - Discovery Scripting Examples (install directory)

2. **Online Resources:**
   - Ansys Learning Hub
   - SpaceClaim Scripting Forum
   - Discovery Community

3. **Example Scripts:**
   - `%INSTALLATION%\SpaceClaim\Examples\Scripts\`
   - Discovery Help → Scripting → Examples

---

**Document Version:** 1.0
**Last Updated:** 2024-03-22
**Maintained by:** Bracket Design Agent Project

---

## Appendix: Material Properties Reference

| Material Name (Discovery) | E [GPa] | ν | ρ [kg/m³] | σ_y [MPa] |
|---------------------------|---------|---|-----------|-----------|
| Structural Steel | 200 | 0.30 | 7850 | 250 |
| Stainless Steel | 193 | 0.31 | 7750 | 207 |
| Aluminum Alloy | 71 | 0.33 | 2770 | 280 |
| Titanium Alloy | 96 | 0.36 | 4620 | 880 |
| Concrete | 30 | 0.18 | 2300 | 30 (comp) |
| Copper Alloy | 110 | 0.34 | 8300 | 280 |

**Note:** These are default Discovery values. Custom materials can be defined with specific properties.

---

*End of Document*
