# SIwave 電源完整性與直流壓降分析 (PI & DC IR Drop)

本手冊涵蓋 ANSYS SIwave 針對多層 PCB 與 IC 封裝的 ECAD 匯入前處理、直流壓降（DC IR Drop）、電流密度、Via 過孔熱點與電源分配網路（PDN）阻抗分析。

## 1. ECAD 匯入前檢核清單

SIwave 支援匯入 `ODB++`（`.tgz`/資料夾）、`IPC-2581`（`.xml`/`.cvg`）、`Cadence Allegro`（`.brd`）與 `EDB`（`.aedb`）：

1. **疊層厚度與介電常數（Stackup Dk/Df）**：核對銅厚單位（`oz` 轉 `um`：`1 oz ≈ 35 um`）、芯板與 PP 片介電係數 `Dk` 及損耗角正切 `Df`。
2. **Net 完整性與分類**：明確標記 `Power Nets`（如 `VDD_CORE`, `3V3`, `1V8`）與 `Ground Nets`（`GND`, `AGND`, `DGND`）。
3. **導電材料電導率**：確認銅電導率是否已依工作溫度（如 `85 degC`）修正，避免室溫 `5.8e7 S/m` 低估 IR Drop（`85 degC` 銅電導率約降至 `4.6e7 S/m`）。

## 2. DC IR Drop 求解設定

- **VRM (Voltage Regulator Module)**：在供電端指定直流電壓源（如 `1.0 V`），並明確綁定正端 Power Net 與負端 Ground Net。
- **Current Sink (IC Load)**：在負載元件（CPU/SoC/DDR）指定消耗電流（`A`），可依電源腳位均分或自功耗檔案匯入。
- **Sense Pin / Remote Sense**：若 VRM 具備遠端感測補償，確認感測點位置避免壓降誤判。

```python
from ansys.aedt.core import Edb

# Inspect stackup and net classes via PyEDB before SIwave DC IR solve
edb = Edb(edbpath="board_sample.aedb", edbversion="2025.2")
try:
    print("Layers:", list(edb.stackup.layers.keys()))
    print("Power nets:", list(edb.nets.power_nets.keys())[:10])
    print("Signal nets:", len(edb.nets.signal_nets))
finally:
    edb.close_edb()
```

## 3. 關鍵驗收指標與判準

| 指標 | 一般工程門檻 | 超標處置建議 |
|---|---|---|
| **IR Drop 百分比** | $\le 2\%\text{–}5\%$ of $V_{\text{DD}}$ | 加寬電源銅皮、增加電源層數或縮短 VRM 距離 |
| **平面電流密度** | $\le 30\text{–}50\ \text{A/mm}^2$（依銅厚與溫升） | 消除銅箔頸縮（Neck-down）與切槽 |
| **Via 過孔電流** | 通常單顆 8 mil 過孔 $\le 0.5\text{–}1.0\ \text{A}$ | 並聯增加 Power/Ground Stitching Vias |
| **PDN 目標阻抗** | $Z_{\text{target}} = \frac{V_{\text{DD}} \cdot \text{Ripple\%}}{I_{\text{transient}}}$ | 優化去耦電容（Decap）容值與擺放位置 |

## 4. 與 Q3D 及 Icepak 協同

- **DC IR + Icepak 電熱耦合**：當焦耳熱（Joule Heating）顯著時，將 SIwave 電流密度分佈匯入 Icepak 求解 PCB 溫升，再回傳溫度修正銅電阻率直至收斂（溫差 `< 1 degC`）。
- **SIwave 與 Q3D 分工**：整板多層 PDN/IR Drop 與寬頻 S 參數用 **SIwave**；局部 3D 結構（焊球、連接器、鍵合線）精確 RLCG 矩陣用 **Q3D Extractor**。
