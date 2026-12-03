# PyMAPDL 支架靜態分析

官方範例：[Static analysis of a corner bracket](https://mapdl.docs.pyansys.com/version/stable/examples/gallery_examples/00-mapdl-examples/bracket_static.html)。下列是依該範例的操作流程；完整幾何、選取及載荷依官方原始程式，勿套用固定節點或線 ID。未在本機啟動或求解驗證。

前置條件：相容的 `ansys-mapdl-core`、MAPDL 與有效授權。模型修改與求解依各自授權進行，使用新的獨立工作目錄並保留原始模型。官方範例使用 PLANE183 平面應力含厚度模型；單位需自行一致。

1. 使用 `launch_mapdl()` 啟動；`prep7()` 建立支架與兩個孔，布林差集使用 `asba()`。確認幾何及線選取後，以 `mp("EX", 1, 30e6)`、`mp("PRXY", 1, 0.27)` 設材料，`et(1, "PLANE183", kop3=3)` 和 `r(1, 0.5)` 指定元素、平面應力與厚度。原例厚度 0.5，尺寸與材料採相容單位。
2. `esize(0.5)`、`amesh(bracket)` 對布林操作所得的支架面建網格；依官方例的幾何位置選取孔邊，施加約束與沿另一孔邊變化的壓力。施加前檢查實際選取的線與節點，再 `allsel()`；不可假設 ID 跨版本固定。
3. 確認載荷方向、支承、網格及求解許可後：

```python
import numpy as np

mapdl.allsel()
mapdl.slashsolu()
print(mapdl.solve())
mapdl.post1()
mapdl.set(1, 1)
displacements = mapdl.post_processing.nodal_displacement("all")
node_ids, stress = mapdl.result.principal_nodal_stress(0)
assert len(node_ids) == len(stress) and len(node_ids) > 0
assert np.isfinite(displacements).all() and np.isfinite(stress).all()
print("最大 von Mises:", np.max(stress[:, -1]))
print(mapdl.prrsol(lab="FY"))
```

檢查求解紀錄有無錯誤與完成的 load step、結果檔與預期結果集；檢核約束反力與施加載荷的平衡、位移方向、應力單位，並做網格收斂比較。範例明言網格不同可能使結果略有差異，不能據此固定單一最大應力門檻。上述程式假設已完成該範例模型且 `mapdl` 指向所屬 session；僅關閉自己啟動的 session。非線性或其他元素須另查求解設定與驗證基準。
