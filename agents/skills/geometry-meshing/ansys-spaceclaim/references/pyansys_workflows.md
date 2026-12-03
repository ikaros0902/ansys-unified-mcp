# PyAnsys Geometry 官方案例操作模式

執行前確認服務、版本、授權、單位與資料路徑；`launch_modeler()` 啟動新服務，連線到使用者現有 SpaceClaim 時不得以建立新 design 取代讀取既有設計。下列示範未在此環境執行。

## 草圖拉伸與輸出

[官方 Geometry designer 範例](https://geometry.docs.pyansys.com/version/stable/user_guide/designer.html) 用圓形草圖拉伸實體並匯出；以下顯式使用毫米，輸出到專用工作目錄：

```python
from pathlib import Path
from pint import Quantity
from ansys.geometry.core import launch_modeler
from ansys.geometry.core.math import Point2D
from ansys.geometry.core.misc import UNITS
from ansys.geometry.core.sketch import Sketch

out = Path(r"C:/work/geometry_output")
out.mkdir(parents=True, exist_ok=True)
modeler = launch_modeler()
try:
    sketch = Sketch()
    sketch.circle(Point2D([10, 10], UNITS.mm), Quantity(10, UNITS.mm))
    design = modeler.create_design("CylinderExample")
    body = design.extrude_sketch("Cylinder", sketch, Quantity(10, UNITS.mm))
    print(body.name, body.is_surface)
    print(design.export_to_scdocx(out))
finally:
    modeler.close()
```

核對輸出不存在或允許覆寫，再執行；用 body 類型、數量、尺寸和匯入結果核對，圖形顯示不等於幾何有效性。模型變更後重新取用 `design` 的屬性，避免保存過期的 body 清單。

## STEP 組件轉 PMDB，保留選取群組

[官方兩車組件案例](https://geometry.docs.pyansys.com/version/stable/examples/04_applied/04_mechanical_named_selections.html) 的 STEP 含 12 個巢狀 body，同名 body 並非同一實例。使用事先取得的 STEP 工作副本：

```python
from pathlib import Path
from ansys.geometry.core import launch_modeler

source = Path(r"C:/work/twoCars.stp")
out = Path(r"C:/work/pmdb_output")
if not source.is_file():
    raise FileNotFoundError(source)
out.mkdir(parents=True, exist_ok=True)
modeler = launch_modeler()
try:
    design = modeler.open_file(source)
    design.tree_print()
    bodies = design.get_all_bodies()
    if not bodies:
        raise ValueError("No bodies found")
    for index, body in enumerate(bodies, 1):
        design.create_named_selection(f"Part_{index}", bodies=[body])
    design.create_named_selection("All_Parts", bodies=bodies)
    for selection in design.named_selections:
        print(selection.name, len(selection.bodies))
    print(design.export_to_pmdb(out))
finally:
    modeler.close()
```

`Part_1` 等只是案例序號，不能作穩定的工程身分。實際任務應依組件路徑和幾何檢查賦予意義；匯入 Mechanical 時用 `app.helpers.import_geometry(path, process_named_selections=True)`，再比較群組名稱、涵蓋 body 和單位。官方案例的 12 body 與 13 群組僅適用其輸入。API 隨版本變動，例如 [PMDB 篩選選項案例](https://geometry.docs.pyansys.com/version/stable/examples/04_applied/05_pmdb_export_options.html) 要依目標版本與 body 類型確認，不能假定所有服務支援所有格式。
