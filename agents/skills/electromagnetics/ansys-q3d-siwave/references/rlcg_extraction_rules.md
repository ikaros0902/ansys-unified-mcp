# Q3D Extractor RLCG 寄生參數萃取規則 (RLCG Extraction Rules)

本手冊涵蓋 ANSYS Q3D Extractor 準靜態（Quasi-Static）寄生參數萃取之適用頻率邊界、Source/Sink 定義、Reduce Matrix 技巧與 CG/AC-RL/DC-RL 網格準則。

## 1. 準靜態假設與頻率上限

Q3D 採用準靜態電磁求解（忽略位移電流與輻射耦合），僅適用於結構電氣尺寸遠小於波長之互連結構：

$$L_{\max} < \frac{\lambda_g}{10} = \frac{c}{10 f \sqrt{\varepsilon_{r,\text{eff}}}}$$

- 例如在 FR4（$\varepsilon_r \approx 4.4$）中，於 `1 GHz` 時 $\lambda_g \approx 143\ \text{mm}$，建議單段結構長度 `< 14 mm`。
- 若結構長度接近或超過 $\lambda_g / 10$，必須改用全波求解器（HFSS）或將模型分段串接。

## 2. Net、Source 與 Sink 指定規則

1. **Capacitance (`CG`)**：僅需定義 Net（自動依導電體連通性辨識），至少保留一個 Reference Ground 導體（未指定為訊號 Net 或明確標示為 Ground）。
2. **Inductance / Resistance (`DC RL` / `AC RL`)**：每個導電路徑必須成對指定 **Source** 與 **Sink**，否則無法定義電流迴路與局部電感矩陣。
3. **Return Path 明確化**：若要取得迴路電感（Loop Inductance），透過 `Reduce Matrix -> Join In Series / Join In Parallel` 或指定 Return Path 消去參考地節點。

```python
from ansys.aedt.core import Q3d

q3d = Q3d(new_desktop=True)
q3d.modeler.model_units = "um"
# Identify conducting nets automatically
q3d.auto_identify_nets()
# Create setup targeting capacitance, DC RL, and AC RL
setup = q3d.create_setup(name="Q3D_Setup")
setup.props["AdaptiveFreq"] = "1GHz"
setup.props["Cap"]["MaxPass"] = 10
setup.props["Cap"]["PerError"] = 1.0
setup.props["DC"]["Cond"]["MaxPass"] = 10
setup.props["DC"]["Cond"]["PerError"] = 1.0
setup.props["AC"]["MaxPass"] = 10
setup.props["AC"]["PerError"] = 1.0
setup.update()
```

## 3. DC / AC 趨膚效應與網格設定

- **趨膚深度**：銅在 `1 GHz` 時 $\delta \approx 2.09\ \mu\text{m}$；在 `100 MHz` 時 $\delta \approx 6.6\ \mu\text{m}$。
- **AC RL 求解**：Q3D 預設假設電流集中於導體表面（Good Conductor Approximation），當導體厚度 $t \gg 2\delta$ 時精度高。
- **Transition Region（$t \approx \delta$）**：若銅厚與趨膚深度相當（例如低頻 PCB 或薄金屬層），勾選 `Use Transition` 或在 `DC RL` 結合 `AC RL` 頻率掃描插值。

## 4. 關鍵輸出檢核

- **矩陣對稱性與正定性**：檢查 `L`、`C`、`R` 矩陣是否對稱且主對角線元素為正，並無異常負電感（可能由 Source/Sink 方向反置造成）。
- **特性阻抗估算**：對均勻傳輸線，交叉核對 $Z_0 \approx \sqrt{L / C}$ 與解析微帶線公式差異（預設容差 $\le 5\%$）。
- **Touchstone / SPICE 匯出**：匯出寬頻等價電路模型前確認 DC 與最高頻點掃描平滑無突變。
