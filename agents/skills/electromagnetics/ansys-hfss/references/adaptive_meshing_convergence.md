# HFSS 適應性網格與收斂準則 (Adaptive Meshing & Convergence)

本手冊涵蓋 ANSYS HFSS 適應性網格剖分（Adaptive Meshing）、求解頻率選擇、$\Delta S$ 判定、$\lambda$-refinement 與頻率掃描收斂策略。

## 1. 求解頻率選擇 (Solution Frequency)

| 應用場景 | 建議 Solution Frequency | 理由 |
|---|---|---|
| 窄頻天線（如微帶貼片） | 共振中心頻率 $f_0$ | 確保共振點處網格密度最高 |
| 寬頻結構 / 濾波器 | 最高關注頻率 $f_{\max}$ | 高頻波長較短，向下涵蓋低頻精度 |
| 多頻段天線 | 最高頻段中心頻率，或使用 Multi-Frequency Setup | 避免低頻網格過度稀疏導致高頻失真 |
| 時域 / 高速互連 | $f_{\text{knee}} \approx 0.35 / t_r$ 至 $0.5 / t_r$ | 對應訊號上升時間主要能量頻寬 |

## 2. 適應性收斂參數 (`Delta S` 與 `MaximumPasses`)

- **Max Delta S**：預設 `0.02` 適用一般設計探索；高精度天線陣列、低損耗濾波器或 S-parameter 串接模型建議 `0.005–0.01`。
- **Minimum Converged Passes**：設為 `2`（避免單次 Pass 偶然小於門檻造成假收斂）。
- **Maximum Refinement Per Pass**：預設 `30%`；大型封裝或陣列可降至 `20%` 以避免記憶體突增。
- **Basis Order**：預設 `First` 或 `Mixed Order`；曲面或平滑場分佈建議 `Second Order` 或 `Mixed Order`。

```python
from ansys.aedt.core import Hfss

hfss = Hfss(solution_type="Modal", new_desktop=True)
setup = hfss.create_setup(name="HFSS_Setup")
setup.props["Frequency"] = "2.4GHz"
setup.props["MaxDeltaS"] = 0.01
setup.props["MaximumPasses"] = 18
setup.props["MinimumConvergedPasses"] = 2
setup.props["PercentRefinement"] = 25
setup.props["BasisOrder"] = 1  # Mixed Order in AEDT: -1
setup.update()
```

## 3. Lambda Refinement 與局部網格加密

- **介質內波長**：$\lambda_g = c / (f \sqrt{\varepsilon_r})$。
- **一般 `MaxLength` 規則**：$\le \lambda_g / 10$（輻射場與高損耗介質可設 $\lambda_g / 12$ 至 $\lambda_g / 20$）。
- **導體厚度與趨膚效應**：高頻銅箔趨膚深度 $\delta = \sqrt{2 / (\omega \mu \sigma)}$。在 `2.4 GHz` 銅的 $\delta \approx 1.33\ \mu\text{m}$；若要解析導體損耗，使用 `Solve Inside` 搭配分層網格或改用 `Surface Roughness`（Huray / Hammerstad）邊界近似。

## 4. 頻率掃描類型比較

| Sweep Type | 適用條件 | 記憶體 / 速度 | 場保存建議 |
|---|---|---|---|
| **Fast** | 窄頻至中頻寬（通常 < 10:1）、無強色散 | 中 / 快 | 避免全頻點 `save_fields=True` |
| **Interpolating** | 寬頻、多諧振或高 Q 濾波器 | 低 / 依頻點適應 | 僅需精確 S 參數時首選 |
| **Discrete** | 需特定頻點遠場輻射場型或精確損耗 | 高 / 慢 | 可僅對關鍵頻點存場 |

## 5. 收斂後驗證清單

1. 確認 Adaptive Pass 紀錄表已連續 2 次達到 `Max Delta S` 且未觸及 `MaximumPasses` 上限。
2. 檢查 S 參數被動性（Passivity: $|S| \le 1$）與因果性（Causality），若用於通道模擬需檢查 DC 外插。
3. 確認 `Mesh Statistics` 無極端高長寬比（Aspect Ratio > 100）四面體，特別是薄介質層與氣隙區域。
4. 與至少一組更細 `MaxDeltaS`（例如減半）比較關鍵指標（$f_0$, $|S_{11}|$, Peak Gain），誤差應 $\le 1\%$ 至 $\le 5\%$。
