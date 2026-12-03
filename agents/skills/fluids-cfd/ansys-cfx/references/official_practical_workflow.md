# PyCFX 靜態混合器操作

官方來源：[Static mixer](https://cfx.docs.pyansys.com/version/stable/examples/01-introductory-example-static-mixer.html)。需 `ansys-cfx-core`、相容 CFX 安裝及授權；網格由官方 download manager 取得。啟動、模型修改與求解分別依授權，使用新工作目錄。此處依官方文件撰寫，未在本機執行。

```python
import ansys.cfx.core as pycfx
from ansys.tools.common.example_download import download_manager

mesh = download_manager.download_file("StaticMixerMesh.gtm", "pycfx/static_mixer", destination=".")
pypre = pycfx.PreProcessing.from_install()
try:
    pypre.file.new_case()
    pypre.file.import_mesh(file_name=mesh)
    domain = pypre.setup.flow["Flow Analysis 1"].domain["Default Domain"]
    domain.fluid_definition["Fluid 1"].material = "Water"
    domain.domain_models.reference_pressure.reference_pressure = "1 [atm]"
    domain.fluid_models.heat_transfer_model.option = "Thermal Energy"
    domain.fluid_models.turbulence_model.option = "k epsilon"
    domain.boundary.create("in1")
    inlet = domain.boundary["in1"]
    inlet.boundary_type = "INLET"
    inlet.location = "in1"
    inlet.boundary_conditions.mass_and_momentum.option = "Normal Speed"
    inlet.boundary_conditions.mass_and_momentum.normal_speed = "2 [m s^-1]"
    inlet.boundary_conditions.heat_transfer.static_temperature = "315 [K]"
    domain.boundary["in2"] = inlet.get_state()
    domain.boundary["in2"].location = "in2"
    domain.boundary["in2"].boundary_conditions.heat_transfer.static_temperature = "285 [K]"
    domain.boundary.create("out")
    outlet = domain.boundary["out"]
    outlet.boundary_type = "OUTLET"
    outlet.location = "out"
    outlet.boundary_conditions.mass_and_momentum.option = "Average Static Pressure"
    outlet.boundary_conditions.mass_and_momentum.relative_pressure = "0 [Pa]"
    control = pypre.setup.flow["Flow Analysis 1"].solver_control
    control.advection_scheme.option = "Upwind"
    control.convergence_control.timescale_control = "Physical Timescale"
    control.convergence_control.physical_timescale = "2 [s]"
    print(pypre.setup.get_physics_messages(severity="All"))
    pypre.file.write_solver_input_file(file_name="static_mixer.def")
finally:
    pypre.exit()
```

上面設定 advection 為 Upwind、物理時間尺度 2 s，產出輸入並列出訊息，需先檢視並處理物理錯誤及確認區域/網格後才求解。經求解授權後，`pycfx.Solver.from_install(solver_input_file_name="static_mixer.def")` 建 session，再 `solution.start_run()`、`solution.wait_for_run()`、`solution.get_results_file_name()`，最後退出 session。用 `PostProcessing.from_install(results_file_name=results_file)` 載入並以 `results.data_reader.case.get_object_names()` 核對非空，再檢查質量與能量平衡、殘差、監測量及網格敏感性。此 API 範例僅支援本機 solver 執行；不得以文件中的固定殘差值單獨判斷收斂。
