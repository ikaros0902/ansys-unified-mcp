# CFX 渦輪機械與旋轉機械最佳實踐 (Turbomachinery Best Practices)

本手冊涵蓋 ANSYS CFX 針對壓縮機、渦輪、風扇與離心泵之旋轉座標系設定、動靜交界面選擇、$y^+$ 邊界層網格準則與效能曲線收斂判定。

## 1. 動靜交界面 (Rotor-Stator Interface) 比較

| 交界面類型 | 物理假設 | 適用場景 | 計算成本 |
|---|---|---|---|
| **Frozen Rotor** | 固定相對角位置、不進行周向平均 | 初步設計、多工況快速掃描、強非對稱蝸殼 | 低（穩態） |
| **Stage (Mixing Plane)** | 交界面周向平均，保留軸向/徑向分佈 | 多級壓縮機/渦輪效率特性曲線（標準首選） | 中（穩態） |
| **Transient Rotor-Stator** | 滑動網格（Sliding Mesh）即時相對旋轉 | 葉片通過頻率（BPF）脈動、空化、氣動噪聲 | 高（瞬態） |

## 2. 湍流模型與邊界層 $y^+$ 準則

- **Shear Stress Transport (SST)**：渦輪機械預設首選，兼顧壁面逆壓梯度分離（$k$-$\omega$）與主流區自由流穩定性（$k$-$\varepsilon$）。
- **Transition SST ($\gamma$-$Re_\theta$)**：適用於低雷諾數層流-湍流轉捩顯著之小型風扇、渦輪葉柵。
- **壁面網格**：
  - 使用 SST 搭配 Automatic Wall Function 時，一般可接受 $y^+ < 30$；若需精確捕捉葉片表面摩擦阻力、失速分離或換熱係數，建議首層網格 $y^+ \approx 1$（膨脹比 $\le 1.2$，至少 `12–15` 層棱柱層）。

## 3. 求解控制與時間尺度 (Timescale) 設定

1. **Advection Scheme**：初步啟動可用 `Upwind` 穩定流場，正式效能數據**必須**切換至 `High Resolution`。
2. **Physical Timescale**：
   - 旋轉機械建議設為轉子旋轉時間尺度：$T_{\text{phys}} \approx \frac{1}{\omega}\text{ 至 }\frac{0.1}{\omega}$（其中 $\omega$ 為角速度 $\text{rad/s}$）。
   - 若為高馬赫數壓縮機，建議搭配 `Auto Timescale` 並設 `Timescale Factor = 0.5–1.0`。
3. **Double Precision**：高壓比壓縮機、微小葉頂間隙（Tip Clearance）或細長邊界層網格，建議啟用 `-double`。

## 4. 多重收斂驗收標準（禁止單看殘差）

- **RMS Residuals**：動量、連續性與能量殘差目標 $\le 10^{-4}$（高精度效率評估建議 $\le 10^{-5}$）。
- **域內守恆誤差（Imbalance）**：質量、動量與能量全域收支不平衡率（Imbalance）必須 `< 1%`（優選 `< 0.5%`）。
- **關鍵物理監測量（Monitor Points）**：總壓比、等熵效率、軸轉矩與進出口質量流率連續 `50–100` 步內波動 `< 0.1%` 至 `0.2%`。
