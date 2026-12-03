# PyAEDT HFSS 波導與頻率掃描

官方來源：[Optimetrics setup](https://examples.aedt.docs.pyansys.com/version/dev/examples/aedt_general/optimetrics.html)。需 PyAEDT、相容 AEDT 安裝與授權；上游 dev 範例為 AEDT 2026.1，其他版本先檢查 API。使用新專案，模型修改和求解分別依授權；以下未在本機執行。

```python
from pathlib import Path
from tempfile import mkdtemp
from ansys.aedt.core import Hfss
from ansys.aedt.core.generic.constants import Axis

project_dir = Path(mkdtemp(prefix="hfss_waveguide_"))
project_path = project_dir / "waveguide.aedt"
print("專案路徑:", project_path)
hfss = Hfss(project=str(project_path), version="2026.1", new_desktop=True, solution_type="Modal")
try:
    hfss["w1"] = "1mm"
    hfss["w2"] = "100mm"
    wg, p1, p2 = hfss.modeler.create_waveguide(
        [0, 0, 0], Axis.Y, "WG17", wg_thickness="w1",
        wg_length="w2", create_sheets_on_openings=True
    )
    hfss.wave_port(p1, integration_line=hfss.axis_directions.ZPos, name="1")
    hfss.wave_port(p2, integration_line=hfss.axis_directions.ZPos, name="2")
    setup = hfss.create_setup()
    sweep = hfss.create_linear_step_sweep(
        setup=setup.name, unit="GHz", start_frequency=1, stop_frequency=5,
        step_size=0.1, name="Sweep1", save_fields=True
    )
    hfss.save_project()
finally:
    hfss.release_desktop()
```

本段建立模型和掃頻設定，不會求解；關閉自己啟動的 session 前保留專案。檢查幾何、端口方向與模式、適應頻率和掃頻是否適合波導及目標頻段，並確認設定成功。求解經授權後，官方相關範例以 `hfss.analyze()` 求解；以 [FSS 範例](https://examples.aedt.docs.pyansys.com/version/dev/examples/high_frequency/antenna/fss_unitcell.html) 為例設定 `setup.props["Frequency"]` 與 `MaximumPasses`。確認 adaptive pass 與 delta S、端口有效性、頻率範圍和 S 參數，再做網格及掃頻收斂；只收到成功回傳不代表物理驗證通過。
