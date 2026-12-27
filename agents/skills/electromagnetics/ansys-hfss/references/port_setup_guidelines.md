# HFSS 激勵端口與邊界設定指南 (Port & Boundary Setup Guidelines)

本手冊涵蓋 ANSYS HFSS 中 Wave Port、Lumped Port、Integration Line、輻射邊界（Radiation / PML）與對稱邊界（Symmetry）的正確配置方法。

## 1. Wave Port 與 Lumped Port 選擇準則

| 比較項目 | Wave Port | Lumped Port |
|---|---|---|
| **幾何位置** | 必須位於求解域外表面（或搭配 PEC Back Cap） | 可位於求解域內部，貼附兩導體之間 |
| **場計算方式** | 先求解 2D 本徵模式場（Eigenmode），精度高 | 假設均勻電場激勵與固定參考阻抗 |
| **去嵌入 (De-embedding)** | 支援精確相位與損耗去嵌入 | 不支援模式場去嵌入 |
| **適用結構** | 波導、微帶線/CPW 邊界饋入、同軸接頭 | 封裝內部焊球、天線饋電間隙、SMD 元件埠 |

## 2. 微帶線 Wave Port 尺寸準則

為避免截斷邊緣場或激發高階寄生波導模式，微帶線（線寬 $W$、基板厚度 $h$）之 Wave Port 建議尺寸：

- **高度**：$H_{\text{port}} \ge 6h$ 至 $10h$。
- **寬度**：$W_{\text{port}} \ge 10W$（若 $W < h$ 則取 $W_{\text{port}} \ge 5h$），且左右對稱延伸。
- **底部**：必須完整接觸參考地層（Ground Plane）。
- **Mode Count**：單端微帶線預設 `1`；差分對（Differential Pair）設為 `2`（奇模/偶模）並指派 Differential Pair 設定。

## 3. Integration Line 與參考阻抗

- 每個 Wave Port 若有明顯主模極化方向（如微帶、同軸、矩形波導），必須指定 **Integration Line** 由低電位參考地指向高電位訊號導體，以確保相位一致與模式不反轉。
- 若計算多埠 S 參數並與電路工具串接，確認 `Renormalize All Modes` 目標阻抗（通常 `50 ohm`），避免混淆 `Zpi`、`Zpv` 與 `Zvi`。

```python
from ansys.aedt.core import Hfss

hfss = Hfss(solution_type="Modal", new_desktop=True)
# Wave port with explicit integration line
hfss.wave_port(
    assignment="port_sheet_1",
    integration_line=hfss.axis_directions.ZPos,
    modes=1,
    renormalize=True,
    impedance=50,
    name="P1",
)
# Lumped port for internal feed gap
hfss.lumped_port(
    assignment="feed_gap_sheet",
    integration_line=hfss.axis_directions.ZPos,
    impedance=50,
    name="LP1",
)
```

## 4. 輻射吸收邊界比較

| 邊界類型 | 最小距離要求 | 適用場景 |
|---|---|---|
| **Radiation Boundary (ABC)** | $\ge \lambda_0 / 4$（以最低關注頻率計） | 一般天線輻射場型、成本低 |
| **PML (Perfectly Matched Layer)** | $\ge \lambda_0 / 10$ 至 $\lambda_0 / 8$ | 高增益/大掃角陣列、RCS、低副瓣天線 |
| **FE-BI (Finite Element Boundary Integral)** | 可緊貼天線結構（$\approx \lambda_0 / 20$） | 電大尺寸天線平台、多天線隔離度 |

## 5. 常見端口錯誤排查

1. **Port sits on interior face without PEC cap**：將 Wave Port 移至 Region 邊界，或於背面加入有限厚度 PEC 蓋板。
2. **Spurious waveguide mode**：縮小過度寬大的 Wave Port 寬度或高度，並執行 `Port Only` 求解檢查 `Gamma` 與 `Zo`。
3. **Lumped Port phase anomaly**：檢查 Integration Line 方向是否一致，並確認埠片寬度遠小於 $\lambda_g / 10$。
4. **Incorrect Radiation Box**：使用 `create_open_region(frequency="2.4GHz", boundary="Radiation")` 讓 AEDT 依最低頻率自動配置 $\lambda/4$ 氣域。
