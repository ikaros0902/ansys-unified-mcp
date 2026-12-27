# ANSYS AQWA 海洋水動力繞射/輻射與系泊參考

本手冊說明 ANSYS AQWA 頻域繞射/輻射分析、附加質量與輻射阻尼矩陣、幅值響應算子（RAO）、系泊纜繩設定，以及 `aqwa_solve_heave_oscillation` 工具對應之垂盪自由衰減模型。

## 1. 靜水力平衡與網格前置檢查

- **法向量方向**：所有濕表面（Wetted Surface）殼元素的法向量必須一致朝向**流體域（外部）**。
- **水線分割**：模型須在平靜水面（`z = 0`）處切齊；水下網格用於繞射/輻射勢流計算，水上幾何僅用於視覺化與風載荷投影。
- **網格尺寸準則**：單一繞射面板邊長應小於最短關注波波長的 $1/6$–$1/8$：

  $$\Delta x \le \frac{\lambda_{\min}}{6} = \frac{g T_{\min}^2}{12 \pi}$$

- **平衡條件**：確認浮力 $\rho g \nabla = m g$、浮心（CB）與重心（CG）位於同一垂線，且縱/橫穩心高度 `GM_L, GM_T > 0`。

## 2. 頻域繞射/輻射核心物理量

- **6-DOF 運動方程式**：

  $$(\mathbf{M} + \mathbf{A}(\omega))\ddot{\mathbf{x}} + \mathbf{B}(\omega)\dot{\mathbf{x}} + \mathbf{C}\mathbf{x} = \mathbf{F}_{\text{wave}}(\omega)$$

  - $\mathbf{M}$：結構質量與慣性矩陣
  - $\mathbf{A}(\omega)$：隨波頻變化的**附加質量（Added Mass）**矩陣
  - $\mathbf{B}(\omega)$：隨波頻變化的**輻射阻尼（Radiation Damping）**矩陣（實務常需補加線性/二次黏性阻尼）
  - $\mathbf{C}$：靜水力恢復剛度矩陣
- **RAO（Response Amplitude Operator）**：單位波幅激勵下浮體 6 自由度運動響應之複數傳遞函數。
- **不規則頻率（Irregular Frequencies）**：當水線內部封閉區域出現數值偽共振時，須啟用 Irregular Frequency Removal 蓋板網格。

## 3. 系泊系統與時域耦合（AQWA-DRIFT / NAUT）

- **系泊類型**：
  - **Catenary（懸鏈線）**：靠錨鍊自重提供水平恢復力，適用中深水浮式平台。
  - **Taut / Semi-Taut（張緊式）**：靠纜繩軸向彈性提供恢復力，適用深水與浮式風機。
- **二階波漂移力（Mean / Slow-Drift）**：使用 Newman 近似或完整 QTF（Quadratic Transfer Function）捕捉低頻共振漂移運動。

## 4. `ansys-unified-mcp` 垂盪自由衰減驗證

```python
aqwa_check_connection()
aqwa_solve_heave_oscillation(
    length_m=20.0,
    beam_m=10.0,
    draft_m=2.0,
    added_mass_ratio=0.8,
    damping_ratio=0.05,
    initial_displacement_m=1.0,
    simulation_time_s=20.0,
)
```

垂盪自然週期近似檢核：

$$T_n = 2\pi \sqrt{\frac{m + a_{33}}{\rho g A_{\text{wp}}}} = 2\pi \sqrt{\frac{T (1 + a_{33}/m)}{g}}$$

## 5. 驗收標準

- 靜水力排水量與理論浮體質量誤差 `< 0.5%`。
- 高頻與低頻極限下的附加質量與輻射阻尼曲線平滑且符合漸近行為（高頻下輻射阻尼趨近於 `0`）。
- 自由衰減對數衰減率與設定阻尼比 `zeta` 吻合。
