# FENSAP-ICE 飛行結冰物理設定指南 (Icing Physics Setup)

本手冊涵蓋 ANSYS FENSAP-ICE 三大模組（FENSAP 流場、DROP3D 水滴撞擊、ICE3D 結冰累積）之大氣結冰參數（LWC, MVD, SAT）、霧凇/明冰判別與多步結冰（Multi-shot）更新策略。

## 1. 核心大氣結冰輸入參數

| 參數 | 符號 / 單位 | 典型範圍（FAA Appendix C） | 物理影響 |
|---|---|---|---|
| **液態水含量** | `LWC` ($\text{g/m}^3$) | `0.1–3.0` | 決定單位體積水滴質量與結冰速率 |
| **水滴中位體積直徑** | `MVD` ($\mu\text{m}$) | `15–40`（SLD 可達 `> 100`） | 影響慣性與收集效率（$\beta$）及撞擊極限 |
| **靜溫** | `T_static` ($\text{K}$ 或 $^\circ\text{C}$) | `-30` 至 `0 degC` | 決定霧凇（Rime）或明冰（Glaze）型態 |
| **自由流速度** | `V_inf` ($\text{m/s}$) | `50–250` | 影響氣動加熱與水滴撞擊能量 |
| **曝光時間** | `t_exp` ($\text{s}$) | `60–2700` | 決定總結冰累積厚度 |

## 2. 霧凇 (Rime Ice) 與明冰 (Glaze Ice) 判別

- **霧凇（Rime Ice）**：低靜溫（通常 `< -15 degC`）或低 LWC 下，過冷水滴撞擊翼面後**立即凍結**，形成流線型不透明白冰。
- **明冰（Glaze / Clear Ice）**：接近冰點（`-10` 至 `0 degC`）或高 LWC 下，潛熱釋放不及，未凍結水膜沿表面向後流動（Runback Water）並形成雙角狀（Horn）冰形，氣動升阻比惡化最劇烈。

## 3. FENSAP → DROP3D → ICE3D 標準工作流

1. **FENSAP（流場求解）**：求解翼型或進氣道周圍可壓縮空氣流場（建議 Spalart-Allmaras 或 $k$-$\omega$ SST 湍流模型，壁面 $y^+ \approx 1$ 以精確預測對流換熱係數 $h_c$）。
2. **DROP3D（水滴軌跡與收集效率）**：採歐拉法（Eulerian Droplet Formulation）求解水滴速度場與局部收集效率 $\beta$（Collection Efficiency），確定上下表面撞擊極限（Impingement Limits）。
3. **ICE3D（Messinger 熱質平衡與冰形）**：結合壁面剪切力、對流換熱與 runback 水膜模型，輸出冰形成長與表面粗度（Beads/Sandgrain Roughness）。
4. **Auto-Remeshing (Multi-shot)**：當結冰厚度明顯改變幾何外型時，將總曝光時間拆分為多個步長（例如每步 `30–60 s`），逐步更新冰形並重新劃分網格求解流場。

## 4. 網格與數值收斂準則

- **邊界層首層高度**：須滿足 $y^+ \le 1$（特別是駐點與翼型前緣），否則對流換熱係數失真將直接導致明冰角形錯誤。
- **駐點局部加密**：翼型前緣 chord 的 `0%–10%` 區間需細密分佈表面網格以解析水滴撞擊峰值與冰角曲率。
- **無條件驗收**：確認 FENSAP 氣動係數（$C_L$, $C_D$）、DROP3D 水滴質量守恆以及 ICE3D 冰厚單調連續無非物理尖刺。
