# PyAEDT Maxwell 2D 靜電場

官方來源：[Electrostatic analysis](https://examples.aedt.docs.pyansys.com/version/dev/examples/low_frequency/general/electrostatic.html)。需 PyAEDT、相容 AEDT 與授權；官方 dev 範例用 2026.1。模型修改與求解分別依授權，使用新專案；以下未在本機執行。

建立 `Maxwell2d(project=..., version="2026.1", design="Design1", solution_type="Electrostatic", new_desktop=True)`，設 `modeler.model_units = "mm"`。官方透過 `materials.import_materials_from_excel()` 讀入材料，以 `modeler.create_rectangle()`、`create_circle()` 建 Ground 和 Electrode，`create_region(pad_value=[20, 100, 20, 100])` 建空氣域，再檢查材料與幾何。建立後，以下是可執行的設定片段，`m2d`、`rect`、`circle` 為已存在物件：

```python
m2d.assign_voltage(assignment=rect.id, amplitude=0, name="Ground")
m2d.assign_voltage(assignment=circle.id, amplitude=50e6, name="50kV")
m2d.mesh.assign_surface_mesh_manual(assignment=["Ground"], surface_deviation=0.001)
setup_name = "MySetupAuto"
setup = m2d.create_setup(name=setup_name)
setup.props["PercentError"] = 0.5
setup.update()
print(m2d.validate_simple())
```

依 [assign_voltage 官方 API](https://aedt.docs.pyansys.com/version/stable/API/_autosummary/ansys.aedt.core.maxwell.Maxwell2d.assign_voltage.html)，數值振幅單位為 mV；原例的 `50e6` mV 即 50 kV。仍應檢查 AEDT 內顯示的值與單位，依需求調整。檢查驗證訊息、區域大小及邊界條件；經求解授權後以 `m2d.analyze_setup(name=setup_name, use_auto_settings=False, cores=4)` 執行。官方以 `post.create_fieldplot_line_traces()` 在 Ground、Electrode、Region 繪製場線；檢查求解收斂、電場單位與方向，並做區域大小及網格敏感性比較。靜電結果不可直接視為磁靜態或瞬態模型驗證。
