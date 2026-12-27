# Maxwell 鐵損計算與損耗分離 (Iron Loss Calculation)

本手冊涵蓋 ANSYS Maxwell 中矽鋼片鐵損（Core Loss）的 Bertotti 三項式模型、材料損耗係數萃取、2D/3D 瞬態與渦流場鐵損計算設定。

## 1. Bertotti 鐵損三項式模型

ANSYS Maxwell 採用修正版 Steinmetz / Bertotti 體積鐵損密度公式（單位：$\text{W/m}^3$）：

$$P_v = k_h f B_m^2 + k_c f^2 B_m^2 + k_e f^{1.5} B_m^{1.5}$$

- **$k_h$**：磁滯損耗係數（Hysteresis coefficient），隨磁通密度峰值與頻率線性相關。
- **$k_c$**：經典渦流損耗係數（Classical eddy current coefficient），與疊片厚度 $d$ 及電導率 $\sigma$ 有關：
  $$k_c = \frac{\pi^2 \sigma d^2}{6}$$
- **$k_e$**：異常損耗係數（Excess / anomalous loss coefficient），由鐵芯疊片實驗 Epstein 測試曲線擬合取得。

## 2. 損耗係數資料輸入與單位核對

| 參數 | Maxwell API 屬性 | 常見陷阱 |
|---|---|---|
| 疊片厚度 | `Stacking Factor`（如 `0.95–0.97`） | 未設定會導致等效截面積偏大、鐵損低估 |
| 鐵損曲線單位 | `W/kg` 或 `W/m^3` | 混用重量密度與體積密度將產生數量級誤差（約 7650x） |
| 頻率範圍 | `BP Curve` 頻率點（50 Hz 至 2 kHz） | 高頻 PWM 諧波區若缺高頻曲線，外插會嚴重失真 |
| 磁化方向 | `Lamination` 垂直/平行 | 需正確指定疊片法向量（如 Z 軸） |

```python
from ansys.aedt.core import Maxwell2d

m2d = Maxwell2d(solution_type="Transient", new_desktop=True)
# Set core loss objects for stator and rotor laminations
m2d.set_core_losses(
    assignment=["Stator", "Rotor"],
    core_loss_on_field=True,
)
# Configure harmonic / time-domain core loss model
stator_mat = m2d.materials["M19_29G"]
stator_mat.set_bp_curve_coreloss(
    point_list=[[50, 0.5, 0.45], [50, 1.0, 1.65], [400, 1.0, 18.2]],
    coreloss_unit="w_per_kg",
    mass_density=7650,
    thickness="0.35mm",
    kdc=0.0,
)
```

## 3. 瞬態鐵損計算注意事項

1. **忽略初期暫態**：馬達瞬態求解前 1 個電氣週期常含直流偏置與啟動衝擊；鐵損應設定 `CoreLossTime` 從進入穩態的電氣週期起算（例如第 2 週期）。
2. **時間步長解析高次諧波**：若需捕捉開關頻率或齒槽諧波引起之鐵損，每個電氣週期至少取 `60–120` 步；若考慮 PWM 載波，需針對載波週期進一步加密。
3. **2D 與 3D 差異**：2D 預設無端部漏磁與軸向磁通損耗，高速電機或軸向磁通電機應透過 3D 模型校準修正係數。

## 4. 磁鋼渦流損耗與銅損區分

- **永磁體渦流損耗**：須在磁鋼材料指派真實電導率並勾選 `Set Eddy Effects`（2D Transient 中設定 `total_current=0` 模擬分段絕緣磁鋼）。
- **繞組直流銅損**：$P_{\text{Cu,DC}} = 3 I_{\text{rms}}^2 R_{\text{ph}}(T)$，注意隨繞組溫度 $T$ 修正銅電阻率 $\rho(T) = \rho_{20}[1 + \alpha(T - 20)]$。
- **交變銅損（鄰近/趨膚效應）**：僅當線圈設為 `Solid` 導體並啟用 Eddy Effect 時才會直接計算，若設為 `Stranded` 則僅計入 DC 銅損。
