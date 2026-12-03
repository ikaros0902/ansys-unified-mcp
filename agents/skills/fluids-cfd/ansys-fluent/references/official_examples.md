# PyFluent 混合彎管：讀取與設定查詢

官方依據：[Solver settings objects](https://fluent.docs.pyansys.com/version/stable/user_guide/solver_settings/solver_settings_contents.html)、[Mixing elbow resilient example](https://fluent.docs.pyansys.com/version/stable/examples/00-fluent/mixing_elbow_resilient.html)。本段依官方 API 調整；未在本機啟動或求解驗證。

前置條件：安裝相容版本的 `ansys-fluent-core`、Fluent 與有效授權；官方範例下載需網路。啟動求解器、修改模型與執行迭代分別依使用者授權；使用隔離工作目錄，勿覆寫原始 case。

```python
from ansys.fluent.core import Solver, examples
from ansys.fluent.core.solver import Viscous, VelocityInlet

mesh_path = examples.download_file("mixing_elbow.msh.h5", "pyfluent/mixing_elbow")
solver = Solver.from_install()
try:
    solver.settings.file.read(file_type="case", file_name=mesh_path)
    viscous = Viscous(settings_source=solver)
    cold = VelocityInlet(settings_source=solver, name="cold-inlet")
    print("模型是否可用:", viscous.is_active())
    print("黏性模型選項:", viscous.model.allowed_values())
    print("入口紊流強度範圍:", cold.turb_intensity.min(), cold.turb_intensity.max())
finally:
    solver.exit()
```

此流程只讀入網格並查詢狀態，不會建立完整物理設定或證明收斂。繼續設定時，先查 `is_active()`、`allowed_values()` 與邊界名稱，再依模型及版本設值；經授權後官方範例以 `pyfluent.solver.Initialization(settings_source=solver).hybrid_initialize()` 初始化，再用 `pyfluent.solver.RunCalculation(settings_source=solver).iterate(iter_count=100)` 迭代。檢查實際殘差、關鍵量及各邊界質量流量平衡，與案例適用容差和網格獨立性一起評估；迭代次數或殘差本身不等於收斂。保存 case/data 至新路徑，確認檔案可重新讀取。遠端服務需確保服務端能存取輸入路徑，API 可隨 Fluent/PyFluent 版本改變。
