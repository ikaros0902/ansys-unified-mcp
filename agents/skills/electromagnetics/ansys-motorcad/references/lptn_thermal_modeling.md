# Motor-CAD LPTN 等效熱路建模指南 (LPTN Thermal Modeling)

本手冊涵蓋 ANSYS Motor-CAD Thermal 模組的集總參數熱網路（Lumped Parameter Thermal Network, LPTN）節點拓撲、關鍵熱阻介面、冷卻系統類型與瞬態溫升校核。

## 1. LPTN 與 3D CFD/FEA 定位差異

| 維度 | Motor-CAD LPTN | 3D CFD / Thermal FEA (Fluent / Icepak) |
|---|---|---|
| 求解速度 | 毫秒至數秒（適合全駕駛循環瞬態評估） | 數十分鐘至數小時（單一或少數工況） |
| 幾何建模 | 參數化模板（槽型、繞組、機殼、冷卻道） | 任意複雜 CAD 與局部熱點 |
| 關鍵優勢 | 快速熱阻靈敏度分析、冷卻方案選型 | 局部對流係數 $h$ 與流道壓降精確計算 |

## 2. 關鍵熱阻與熱接觸參數

在 LPTN 模型中，繞組熱點溫度（Hot-spot）對以下介面最為敏感：

1. **槽絕緣與浸漆填充率（Slot Fill & Impregnation）**：氣隙微孔導熱係數僅 `0.026 W/(m·K)`，遠低於環氧樹脂（`0.2–1.2 W/(m·K)`）。浸漆良率參數 `ImpregnationGoodness` 須依製程實測校準。
2. **定子鐵芯-機殼接觸熱阻（Stator-Housing Interface Gap）**：過盈配合典型等效空氣間隙 `0.01–0.05 mm`；機殼壓鑄或滑配間隙可達 `0.05–0.15 mm`。
3. **矽鋼片軸向與徑向導熱異向性**：徑向約 `25–30 W/(m·K)`，軸向受層間絕緣漆影響僅 `1–5 W/(m·K)`。
4. **端部繞組（End-Winding）對流係數**：若為封閉機殼自然冷卻，端部空氣對流常為主要瓶頸；油冷噴淋（Oil Spray）需透過 CFD 或實驗曲線標定 $h_{\text{EW}}$。

```python
from ansys.motorcad.core import MotorCAD

mcad = MotorCAD(open_new_instance=True)
try:
    mcad.set_variable("HousingType", 1)  # Housing with water jacket
    mcad.set_variable("WJ_Fluid_Inlet_Temp", 65.0)
    mcad.set_variable("WJ_Fluid_Flow_Rate", 8.0)  # L/min
    mcad.set_variable("Slot_Liner_Thickness", 0.25)  # mm
    mcad.set_variable("Stator_Lam_Housing_Gap", 0.02)  # mm
    mcad.do_thermal_calculation()
    t_winding_max = mcad.get_variable("T_[Winding_Max]")
    t_magnet = mcad.get_variable("T_[Magnet]")
    print(f"Max winding: {t_winding_max:.1f} C, Magnet: {t_magnet:.1f} C")
finally:
    mcad.quit()
```

## 3. 冷卻方式與溫升門檻

| 絕緣等級 / 部件 | 連續容許最高溫度 | 風險說明 |
|---|---|---|
| Class F 絕緣漆包線 | `155 degC` | 長期超溫加速絕緣老化（每升 `10 degC` 壽命減半） |
| Class H 絕緣漆包線 | `180 degC` | 需扣除熱點裕度（通常目標 `<= 160 degC`） |
| 釹鐵硼磁鋼（NdFeB-SH / UH / EH） | `150 / 180 / 200 degC` | 超溫並疊加弱磁反向場將引發不可逆去磁 |

## 4. 雙向電磁-熱耦合收斂流程

1. 於預估初始溫度（如繞組 `100 degC`、磁鋼 `80 degC`）計算電磁損耗。
2. 將損耗匯入 Thermal LPTN 求解穩態/瞬態溫升。
3. 將新溫度回傳 EMag 更新銅電阻與磁鋼剩磁 $B_r(T)$。
4. 重複迭代直到前後兩輪繞組最高溫度變化 `< 1.0 degC`。
