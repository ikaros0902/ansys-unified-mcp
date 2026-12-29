# Ansys Discovery / SpaceClaim API Reference (Part 2/3: Simulation Setup, Results & Best Practices)

> Source reference: `https://github.com/ahmet-hoca-official/discovery-api-reference` (community reference, verify against local installed API version).

涵蓋 Discovery Live Physics 模擬設定、結果匯出與工程最佳實踐。其餘章節見 [Part 1](discovery_api_ref_part1.md) 與 [Part 3](discovery_api_ref_part3.md)。

## 目錄

- Simulation Setup (Discovery Live Physics)
- Results Export
- Best Practices

---
## Simulation Setup (Discovery Live Physics)

### Study Management

```python
# Create or get simulation study
study = Study.GetActive()  # Get existing study
if study is None:
    study = Study.Create()  # Create new study

# Study properties:
study.Name = "Structural Analysis 1"
study.MeshDensity = 2  # 1=fine, 2=medium, 3=coarse
```

### Material Assignment

```python
# Assign material from Discovery library
MaterialHelper.AssignMaterial(selection, material_name)

# Parameters:
#   selection: Selection - Bodies to assign material
#   material_name: string - Name from Discovery material library

# Available materials (common):
# - "Structural Steel"
# - "Aluminum Alloy"
# - "Stainless Steel"
# - "Titanium Alloy"
# - "Concrete"
# - "Custom..." (user-defined)

# Example:
all_bodies = GetRootPart().GetBodies()
for body in all_bodies:
    body_sel = Selection.Create(body)
    MaterialHelper.AssignMaterial(body_sel, "Structural Steel")
```

**Material Database Notes:**
- Discovery uses its own material library
- Material names are version-dependent
- Custom materials can be defined in Discovery UI first
- Our config.py materials map to Discovery names:
  - S235JR, S355JR → "Structural Steel"
  - Al6061-T6, Al5083 → "Aluminum Alloy"

### Boundary Conditions

#### Fixed Support

```python
FixedSupport.Create(study, face_selection) -> FixedSupport

# Parameters:
#   study: Study - Active simulation study
#   face_selection: Selection - Faces to fix (all DOF constrained)

# Returns:
#   FixedSupport object

# Example: Fix the bottom face
study = Study.GetActive()
bottom_faces = []

for body in GetRootPart().GetBodies():
    for face in body.Faces:
        bbox = face.Shape.GetBoundingBox()
        if bbox.Center.Z < 0.001:  # Z ≈ 0 (bottom)
            bottom_faces.append(face)

if bottom_faces:
    fixed_sel = Selection.Create(bottom_faces)
    bc_fixed = FixedSupport.Create(study, fixed_sel)
    bc_fixed.Name = "Fixed_Base"
```

#### Force Load

```python
ForceLoad.Create(study, face_selection) -> ForceLoad

# Parameters:
#   study: Study
#   face_selection: Selection - Faces to apply force

# Force properties:
force_load = ForceLoad.Create(study, face_sel)
force_load.Magnitude = 2000.0  # [N]
force_load.Direction = Direction.DirY  # or -Direction.DirY for negative
force_load.Name = "Applied_Force_Y"

# Direction options:
# - Direction.DirX, DirY, DirZ
# - -Direction.DirX (negative)
# - Direction.Create(x, y, z) (custom)
# - Normal to face (automatic, default)
```

#### Pressure Load

```python
PressureLoad.Create(study, face_selection) -> PressureLoad

pressure = PressureLoad.Create(study, face_sel)
pressure.Magnitude = 100000.0  # [Pa] (100 kPa)
pressure.Name = "Hydrostatic_Pressure"
```

#### Displacement BC

```python
DisplacementBC.Create(study, face_selection) -> DisplacementBC

disp = DisplacementBC.Create(study, face_sel)
disp.X = 0.0    # [m] Constrain X
disp.Y = None   # Free in Y
disp.Z = 0.0    # Constrain Z
disp.Name = "Partial_Constraint"
```

### Mesh Control

```python
# Global mesh density
study.MeshDensity = 2  # 1=fine, 2=medium, 3=coarse

# Local mesh refinement (advanced)
# Note: Discovery Live Physics uses automatic meshing
# For detailed mesh control, use Discovery AIM or Mechanical
```

### Solve

```python
# Run simulation
study.Solve()

# Check solution status:
if study.IsSolved:
    print("Solution converged")
else:
    print("Solution failed or not converged")
```

---

## Results Export

### Result Types

```python
# Available result types:
ResultType.VonMisesStress      # Equivalent stress [Pa]
ResultType.TotalDisplacement   # Total deformation [m]
ResultType.StressX, StressY, StressZ  # Normal stresses
ResultType.StrainX, StrainY, StrainZ  # Normal strains
ResultType.SafetyFactor        # Safety factor
ResultType.Temperature         # Thermal results
```

### Get Results

```python
study = Study.GetActive()

# Get stress results
stress_result = study.GetResult(ResultType.VonMisesStress)

# Result properties:
max_stress = stress_result.Maximum     # [Pa]
min_stress = stress_result.Minimum     # [Pa]
average = stress_result.Average        # [Pa]

# Node-based results:
for node in stress_result.Nodes:
    node_id = node.Id
    position = node.Position  # Point(x, y, z)
    value = node.Value        # Result value at node

    # Access coordinates:
    x = position.X
    y = position.Y
    z = position.Z

    print(f"Node {node_id}: ({x}, {y}, {z}) = {value} Pa")

# Displacement results
disp_result = study.GetResult(ResultType.TotalDisplacement)

for node in disp_result.Nodes:
    total_disp = node.Value      # Total displacement [m]
    disp_vector = node.Vector    # Vector(ux, uy, uz)

    ux = disp_vector.X
    uy = disp_vector.Y
    uz = disp_vector.Z
```

### Export to CSV

```python
import System.IO as IO

results_dir = r"<output_dir>/results"
IO.Directory.CreateDirectory(results_dir)

study = Study.GetActive()

# Export stress data
stress_result = study.GetResult(ResultType.VonMisesStress)
stress_path = IO.Path.Combine(results_dir, 'stress_vonmises.csv')

with open(stress_path, 'w') as f:
    f.write('node_id,x,y,z,vonmises_pa\n')
    for node in stress_result.Nodes:
        pos = node.Position
        val = node.Value
        f.write(f'{node.Id},{pos.X},{pos.Y},{pos.Z},{val}\n')

# Export displacement data
disp_result = study.GetResult(ResultType.TotalDisplacement)
disp_path = IO.Path.Combine(results_dir, 'displacement.csv')

with open(disp_path, 'w') as f:
    f.write('node_id,x,y,z,ux,uy,uz,total\n')
    for node in disp_result.Nodes:
        pos = node.Position
        vec = node.Vector
        tot = node.Value
        f.write(f'{node.Id},{pos.X},{pos.Y},{pos.Z},{vec.X},{vec.Y},{vec.Z},{tot}\n')

# Export summary
summary_path = IO.Path.Combine(results_dir, 'summary.csv')

with open(summary_path, 'w') as f:
    f.write('metric,value\n')
    f.write(f'max_vonmises_pa,{stress_result.Maximum}\n')
    f.write(f'min_vonmises_pa,{stress_result.Minimum}\n')
    f.write(f'max_displacement_m,{disp_result.Maximum}\n')

    # Total mass
    total_mass = 0
    for body in GetRootPart().GetBodies():
        total_mass += body.Mass
    f.write(f'total_mass_kg,{total_mass}\n')

print(f"Results exported to {results_dir}")
```

---

## Best Practices

### 1. Unit System

**CRITICAL:** Discovery/SpaceClaim uses **SI units internally**:

| Quantity | Unit | Conversion |
|----------|------|------------|
| Length | meter (m) | 1mm = 0.001m |
| Force | newton (N) | - |
| Pressure/Stress | pascal (Pa) | 1 MPa = 1e6 Pa |
| Mass | kilogram (kg) | - |
| Angle | radian (rad) | 1° = π/180 rad |

```python
# CORRECT:
width_m = 0.100  # 100mm
force_n = 2000   # 2000N
stress_pa = 355e6  # 355 MPa

# WRONG:
width = 100  # This would be 100 meters!
```

### 2. Error Handling

```python
try:
    # Potentially failing operation
    result = Combine.Execute(sel1, sel2, CombineMode.Unite)

    if not result.Success:
        print("Combine operation failed")
except Exception as e:
    print(f"Error: {e}")
    # Fallback or recovery
```

### 3. Body Reference Updates

```python
# WRONG: Body reference may become invalid after Combine
body1 = GetRootPart().GetBodies()[0]
body2 = GetRootPart().GetBodies()[1]
Combine.Execute(Selection.Create(body1), Selection.Create(body2), CombineMode.Unite)
# body1 and body2 references may now be stale!

# CORRECT: Re-fetch bodies after Combine
all_bodies = GetRootPart().GetBodies()
Combine.Execute(Selection.Create(all_bodies[0]), Selection.Create(all_bodies[1]), CombineMode.Unite)
all_bodies = GetRootPart().GetBodies()  # Refresh
if len(all_bodies) > 0:
    target = all_bodies[0]
```

### 4. Face/Edge Selection

```python
# Select faces by geometric criteria
def find_bottom_faces(tolerance=0.001):
    """Find faces at Z=0 (bottom of model)"""
    bottom_faces = []
    for body in GetRootPart().GetBodies():
        for face in body.Faces:
            bbox = face.Shape.GetBoundingBox()
            if abs(bbox.Center.Z) < tolerance:
                bottom_faces.append(face)
    return bottom_faces

# Select faces by normal direction
def find_faces_with_normal(direction, tolerance=0.1):
    """Find faces with given normal direction"""
    matching_faces = []
    for body in GetRootPart().GetBodies():
        for face in body.Faces:
            # Face normal (may not be well-defined for all face types)
            try:
                normal = face.Shape.Geometry.GetNormal(Point2D.Origin)
                dot_product = Vector.Dot(normal, direction)
                if dot_product > (1.0 - tolerance):
                    matching_faces.append(face)
            except:
                pass
    return matching_faces
```

### 5. Cleanup

```python
# Delete all existing bodies before creating new geometry
bodies = GetRootPart().GetBodies()
for b in bodies:
    Selection.Create(b).Delete()

# Delete temporary bodies after Boolean operations
# (automatically done by Combine for tool body)
```

---
