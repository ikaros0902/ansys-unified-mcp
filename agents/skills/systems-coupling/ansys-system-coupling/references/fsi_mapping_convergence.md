# System Coupling 流固耦合 (FSI) 映射與收斂參考

本手冊說明 ANSYS System Coupling 在雙向流固耦合（FSI）分析中的資料映射演算法、欠鬆弛與 Aitken 動態加速，以及高附加質量（Added-Mass）不穩定問題的診斷與緩解方式。

## 1. 耦合介面資料映射演算法

| 傳遞物理量 | 物理性質 | 建議映射演算法 | 原因 |
| :--- | :--- | :--- | :--- |
| **Force（力）** | 廣延量（Extensive） | **Conservative (Bucket Surface)** | 確保跨不同網格密度之總合力和總力矩守恆 |
| **Incremental Displacement（位移增量）** | 強度量（Intensive） | **Profile-Preserving (Shape Function)** | 維持邊界平滑變形，避免動網格扭曲 |

## 2. 隱式固定點耦合與 Aitken 加速

- **弱耦合 vs 強耦合**：每個時間步只交換一次稱為顯式弱耦合（僅適用極輕微變形）；必須在每個時間步內反覆執行耦合迭代（Coupling Iterations）直到介面殘差 `< 1e-2`（嚴格案 `< 1e-3`）才屬隱式強耦合。
- **固定欠鬆弛（Under-Relaxation）**：

  $$x^{k+1} = (1 - \omega) x^k + \omega \tilde{x}^{k+1}$$

  當出現振盪發散時，將 $\omega$ 調降至 `0.2–0.5`。
- **Aitken 動態鬆弛**：自動依據前兩步殘差變化率更新最佳 $\omega^k$，大幅縮減強耦合 FSI 迭代次數並抑制附加質量不穩定。

## 3. PySystemCoupling (`ansys.systemcoupling.core`) 設定骨架

```python
import ansys.systemcoupling.core as pysyc

syc = pysyc.launch()
setup = syc.setup

fluid = setup.coupling_participant.create(name="FLUENT")
solid = setup.coupling_participant.create(name="MAPDL")

fsi = setup.coupling_interface.create(
    name="FSI",
    side_one_participant="FLUENT",
    side_one_regions=["fsi_wall"],
    side_two_participant="MAPDL",
    side_two_regions=["FSIN_1"],
)

fsi.data_transfer.create(
    name="FORCE",
    target_side="Two",
    source_variable="force",
    target_variable="FORC",
)
fsi.data_transfer.create(
    name="DISP",
    target_side="One",
    source_variable="INCD",
    target_variable="displacement",
)
```

> 註：實際 API 命名請依本機安裝之 `ansys-systemcoupling-core` 版本為準。

## 4. 動網格與收斂驗收清單

- **動網格品質**：Fluent 側需確認變形後最小正交品質（Orthogonal Quality）`> 0.1`、最大歪斜度（Skewness）`< 0.9`，必要時啟用 Smoothing + Remeshing。
- **交界面映射覆蓋率**：檢視 `.scl` 記錄檔，確認雙向 Mapped Area Ratio `>= 99%`，無大面積未配對網格。
- **物理守恆**：核對 Fluid 側總受力與 Solid 側介面總反力之向量誤差 `< 1%`。
