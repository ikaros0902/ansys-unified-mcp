# Maxwell 馬達瞬態場設定指南 (Motor Transient Setup)

本手冊涵蓋 ANSYS Maxwell 2D/3D 旋轉電機（PMSM / BLDC / IM）的週期對稱建模、運動邊界（Band）、激勵繞組與瞬態時間步長設定。

## 1. 幾何對稱與週期性邊界

為大幅縮減計算量，優先採用槽極數最大公因數（GCD）建立分數模型：

- 例如 `48 slot / 8 pole` PMSM：最小單元為 `1/8` 模型（6 槽 1 極，機械角度 $45^\circ$）。
- **Master / Slave（Independent / Dependent）邊界**：必須於氣隙、定子與轉子切邊成對設定；奇數極數選 `Reverse Direction`（偶對稱用 `Same Direction`）。
- **Model Depth**：2D 模型必須設定真實鐵芯有效疊長（Stack Length），否則電磁轉矩與反電動勢將以預設 `1 m` 深度計算。

## 2. 運動域與 Band 設定

1. **Band Object**：必須包覆所有運動部件（轉子鐵芯、磁鋼、轉軸、轉子氣隙層），且外邊界應位於定轉子氣隙徑向正中央。
2. **氣隙多層網格**：建議於氣隙劃分至少 `3–4` 層環形網格，確保轉矩計算（Maxwell Stress Tensor）穩定且減小齒槽轉矩雜訊。
3. **Motion Setup 類型**：
   - `Constant Speed`：適用反電動勢（Back-EMF）、額定點負載轉矩與鐵損計算。
   - `Transient Mechanical`（考量轉動慣量與負載轉矩）：適用啟動過程與轉速暫態響應。

```python
from ansys.aedt.core import Maxwell2d

m2d = Maxwell2d(solution_type="Transient", new_desktop=True)
m2d.assign_rotate_motion(
    assignment="Band",
    coordinate_system="Global",
    axis="Z",
    positive_movement=True,
    start_position="0deg",
    angular_velocity="3000rpm",
)
setup = m2d.create_setup(name="Motor_Transient")
setup.props["StopTime"] = "0.02s"  # 1 electrical cycle at 3000 rpm, 4 pole pairs -> 200 Hz -> 5 ms
setup.props["TimeStep"] = "0.0001s"  # 50 steps per electrical cycle
setup.props["OutputPerObjectCoreLoss"] = True
setup.update()
```

## 3. 時間步長與終止時間計算

- 電氣頻率：$f_e = \frac{p \cdot N}{60}$，其中 $p$ 為極對數，$N$ 為轉速（RPM）。
- 電氣週期：$T_e = 1 / f_e$。
- **建議時間步長**：$\Delta t = T_e / N_{\text{step}}$，其中一般負載轉矩取 $N_{\text{step}} = 50\text{–}90$，齒槽轉矩（Cogging Torque）建議 $N_{\text{step}} = 120\text{–}180$，或使每步轉角 $\le 0.5^\circ$ 機械角。
- **終止時間**：至少模擬 `2` 個電氣週期，取第 `2` 週期評估穩態轉矩平均值、轉矩漣波（Torque Ripple）與 THD。

## 4. 激勵設定與驗收指標

- **空載反電動勢（No-Load Back-EMF）**：繞組電流設為 `0 A`，檢查三相線電壓/相電壓幅值、相位差 $120^\circ$ 與諧波含量。
- **負載 d-q 軸電流激勵**：輸入 $I_d = -I_m \sin\beta$、$I_q = I_m \cos\beta$（確認初始轉子 d 軸與 A 相軸線對齊角度 `Initial Position`）。
- **轉矩漣波定義**：
  $$\text{Torque Ripple (\%)} = \frac{T_{\max} - T_{\min}}{T_{\text{avg}}} \times 100\%$$
- **收斂核對**：確認每個時間步的 `Nonlinear Residual` 收斂（預設 `< 0.005`），並比對 `1/2` 時間步長下平均轉矩變化 $\le 2\%$。
