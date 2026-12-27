# Motor-CAD 效率地圖生成指南 (Efficiency Map Generation)

本手冊涵蓋 ANSYS Motor-CAD（EMag / Lab 模組）產生永磁同步馬達（PMSM）轉矩-轉速（Torque-Speed）效率地圖、MTPA/弱磁控制策略與駕駛循環（Duty Cycle）能量損失評估。

## 1. 效率地圖關鍵輸入參數

| 參數 | 單位 | 說明 |
|---|---|---|
| `DCBusVoltage` | `V` | 直流母線電壓，決定電壓圓半徑 $V_{\max} = V_{\text{dc}} / \sqrt{3}$（SVPWM） |
| `MaxCurrent` | `A_rms` | 逆變器最大相電流峰值/有效值，決定電流圓半徑 |
| `MaxSpeed` | `rpm` | 最高工作轉速，用於弱磁（Flux Weakening）包絡線計算 |
| `SpeedStep` / `CurrentStep` | `rpm` / `A` | 效率網格解析度；初掃建議 20–30 步，終版 40–60 步 |
| `WindingTemperature` | `degC` | 繞組參考溫度（通常 `80–120 degC`），直接影響銅損 |
| `MagnetTemperature` | `degC` | 磁鋼參考溫度（通常 `80–120 degC`），影響剩磁 $B_r$ 與去磁風險 |

## 2. PyMotorCAD Lab 效率地圖呼叫流程

```python
from ansys.motorcad.core import MotorCAD

mcad = MotorCAD(open_new_instance=True)
try:
    mcad.set_variable("DCBusVoltage", 400.0)
    mcad.set_variable("PeakCurrent", 300.0)
    mcad.set_variable("MaxModelCurrent_RMS_Lab", 212.1)
    mcad.set_variable("SpeedMax_Lab", 16000)
    mcad.set_variable("StatorTemp_Lab", 100.0)
    mcad.set_variable("MagnetTemp_Lab", 80.0)
    mcad.set_variable("CalcType_Lab", 1)  # Efficiency map
    mcad.do_magnetic_calculation()
    mcad.calculate_lab_efficiency_map()
finally:
    mcad.quit()
```

## 3. MTPA 與弱磁區間物理檢核

- **恆轉矩區（Base Speed 以下）**：沿 MTPA（Maximum Torque Per Ampere）曲線運行；表貼式 PMSM（SPMSM）近似 $I_d = 0$，內置式 PMSM（IPMSM）利用磁阻轉矩取 $I_d < 0$。
- **弱磁恆功率區（Base Speed 以上）**：當端電壓達到 $V_{\max}$ 上限時，注入負 d 軸去磁電流 $I_d < 0$ 維持電壓平衡：
  $$(\omega_e L_d I_d + \omega_e \psi_f)^2 + (\omega_e L_q I_q)^2 \le V_{\max}^2$$
- **高效率區間**：車用牽引電機通常檢核 `> 90%` 與 `> 95%` 效率等高線面積比例，並對比 WLTC / EPA / NEDC 駕駛循環加權綜合效率。

## 4. 損耗組成與校準

- **電磁效率**：$\eta = \frac{P_{\text{mech}}}{P_{\text{mech}} + P_{\text{Cu}} + P_{\text{Fe}} + P_{\text{PM}} + P_{\text{mech\_loss}}}$。
- **機械摩擦與風阻損耗（Windage & Friction）**：在高速（> 10,000 rpm）佔比顯著，不可省略。
- **與 Maxwell 交叉驗證**：於基速點、最高效率點與最高轉速弱磁點，匯出至 ANSYS Maxwell 2D/3D 驗證飽和效應與磁鋼渦流損耗，兩者差異應 $\le 5\%$。
