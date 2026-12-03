# PyMechanical 官方案例操作模式

以下是按官方範例改寫的流程片段；目標版本、授權、輸入、單位與選取範圍都要先核對。片段未在本專案的 Mechanical 實際執行；求解需任務授權。

## 遠端：靜態結構模型與結果

[官方靜態結構案例](https://examples.mechanical.docs.pyansys.com/examples/00_basic/example_01_simple_structural_solve.html) 使用 Mechanical 2025 R2，先上傳 AGDB 到伺服器專案目錄，再匯入並保留 named selections 和座標系。遠端路徑與本機路徑不同；使用 Python `repr` 傳遞路徑可避免跳脫錯誤。以下會啟動新 Mechanical 並修改其模型，不會求解。先將路徑、兩個群組名稱、元素大小及力改成已核對的模型與工況。匯入後列印群組並檢查唯一性及非空；應在執行前確認所選實體、材料、邊界和單位的工程意義。

```python
from pathlib import Path
from ansys.mechanical.core import launch_mechanical

geometry = Path(r"C:/work/example_01_geometry.agdb")
fixed_name = "FixedFaces"
load_name = "LoadFaces"
if not geometry.is_file():
    raise FileNotFoundError(geometry)
mechanical = launch_mechanical(batch=True, cleanup_on_exit=False)
try:
    remote_dir = mechanical.project_directory
    mechanical.upload(file_name=str(geometry), file_location_destination=remote_dir)
    mechanical.run_python_script("import os")
    mechanical.run_python_script(
        "part_file_path = os.path.join(%r, %r)" % (remote_dir, geometry.name)
    )
    setup_script = """
imp = Model.GeometryImportGroup.AddGeometryImport()
prefs = Ansys.ACT.Mechanical.Utilities.GeometryImportPreferences()
prefs.ProcessNamedSelections = True
prefs.ProcessCoordinateSystems = True
fmt = Ansys.Mechanical.DataModel.Enums.GeometryImportPreference.Format.Automatic
imp.Import(part_file_path, fmt, prefs)
ExtAPI.Application.ActiveUnitSystem = MechanicalUnitSystem.StandardMKS
selections = list(Model.NamedSelections.Children)
print([(item.Name, len(item.Location.Ids)) for item in selections])
def find_selection(name):
    matches = [item for item in selections if item.Name == name]
    if len(matches) != 1 or len(matches[0].Location.Ids) == 0:
        raise ValueError("Named selection must be unique and nonempty: " + name)
    return matches[0]
fixed_ns = find_selection(FIXED_NAME)
load_ns = find_selection(LOAD_NAME)
analysis = Model.AddStaticStructuralAnalysis()
Model.Mesh.ElementSize = Quantity("0.5 [m]")
Model.Mesh.GenerateMesh()
fixed = analysis.AddFixedSupport()
fixed.Location = fixed_ns
force = analysis.AddRemoteForce()
force.Location = load_ns
force.DefineBy = LoadDefineBy.Components
force.XComponent.Output.DiscreteValues = [Quantity("1e10 [N]")]
total = analysis.Solution.AddTotalDeformation()
reaction = analysis.Solution.AddForceReaction()
reaction.BoundaryConditionSelection = fixed
"""
    mechanical.run_python_script("FIXED_NAME = %r" % fixed_name)
    mechanical.run_python_script("LOAD_NAME = %r" % load_name)
    print(mechanical.run_python_script(setup_script))
finally:
    mechanical.exit()
```

此例在 session 結束前建立模型但未儲存；需要保留時應在退出前另存到新路徑並檢查輸出。
官方案例是建立 remote point 再將 force 綁到該 point，且含無摩擦支承、溫度條件、方向變形。複製完整物理問題時請依來源建立，勿將上述簡化片段當作同一算例。如獲授權求解，需在同一 session 退出前執行 `analysis.Solution.Solve(True)`，再讀取 `total.Maximum`、反力及 `solve.out`；比對收斂、單位、反力平衡和網格收斂。官方顯示方向變形最大值約 0.10480766 m，只能作同輸入同設定的參考。

## 嵌入：穩態熱匯入與選取

[官方長桿穩態熱案例](https://mechanical.docs.pyansys.com/version/stable/examples/gallery_examples/01_basic/steady_state_thermal_analysis.html) 使用 `App(globals=globals())`、`LONGBAR.x_t` 和 Mechanical 2026 R1。嵌入模式在同一 Python 程序內使用模型物件；不要把這段當成遠端 script 呼叫。

```python
from ansys.mechanical.core import App

app = App(globals=globals())
app.helpers.import_geometry(r"C:/work/LONGBAR.x_t", process_named_selections=True)
model = app.Model
model.AddSteadyStateThermalAnalysis()
app.ExtAPI.Application.ActiveUnitSystem = MechanicalUnitSystem.StandardMKS
thermal = model.Analyses[0]
ns = model.AddNamedSelection()
ns.Name = "Face1"
ns.ScopingMethod = GeometryDefineByType.Worksheet
criterion = Ansys.ACT.Automation.Mechanical.NamedSelectionCriterion()
criterion.Active = True
criterion.Action = SelectionActionType.Add
criterion.EntityType = SelectionType.GeoFace
criterion.Criterion = SelectionCriterionType.LocationZ
criterion.Operator = SelectionOperatorType.Equal
criterion.Value = Quantity("20 [m]")
ns.GenerationCriteria.Add(criterion)
ns.Generate()
```

在工作副本上確認生成的面數與位置，再依原案例配置材料、熱載荷、網格和溫度／熱流結果；`20 m` 是範例幾何位置。求解前檢查熱單位、熱邊界與能量平衡。兩種模式及版本差異參見[官方模式說明](https://mechanical.docs.pyansys.com/version/stable/getting_started/choose_your_mode.html)。
