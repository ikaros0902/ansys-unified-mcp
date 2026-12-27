# System Coupling 共軛熱傳 (CHT) 介面傳遞與熱平衡參考

本手冊說明 ANSYS System Coupling 在雙向共軛熱傳（CHT）耦合中的變數配對組合、熱通量守恆原則、穩態/暫態加速策略，以及對應 `systems_solve_coupling_cht` 工具之物理驗證公式。

## 1. CHT 介面變數傳遞組合

在流固熱交界面上，常見且穩定的雙向配對模式為：

- **模式 A（推薦：高穩定度）**：Fluid 端傳遞**對流熱傳係數 + 參考溫度（HTC + Near-Wall / Bulk Temperature）**給 Solid，Solid 端回傳**壁面溫度（Temperature）**給 Fluid。
- **模式 B（保守熱流）**：Fluid 端傳遞**熱流率（Heat Rate，Conservative 映射）**給 Solid，Solid 端回傳**壁面溫度（Temperature，Profile-Preserving 映射）**給 Fluid。

> 禁止兩端同時以 Dirichlet（溫度 ↔ 溫度）或同時以 Neumann（熱流 ↔ 熱流）配對，否則無法滿足熱邊界條件連續性。

## 2. 一維雙層熱阻基準驗證

對厚度 $L_s$、熱導率 $k_s$ 之固體平板與對流係數 $h$、主流溫度 $T_{\text{bulk}}$、外壁冷端溫度 $T_{\text{cold}}$ 之系統，解析介面溫度與熱通量為：

$$q'' = \frac{T_{\text{bulk}} - T_{\text{cold}}}{\frac{1}{h} + \frac{L_s}{k_s}}, \qquad T_{\text{if}} = T_{\text{cold}} + q'' \frac{L_s}{k_s}$$

此式為 `systems_solve_coupling_cht` 工具之客觀驗收基準，數值耦合結果與解析解之誤差應 `< 1%`。

## 3. 穩定性與畢奧數（Biot Number）檢核

- 定義固體熱阻對流熱阻比：

  $$\text{Bi} = \frac{h L_s}{k_s}$$

- 當 $\text{Bi} \gg 1$（高對流或低導熱固體，如隔熱塗層）時，純固定點熱流–溫度交換易出現振盪，應優先使用 **HTC + T_ref** 模式或啟用 **Aitken 動態鬆弛加速**。
- 當使用穩態求解器進行 CHT 耦合時，可將 Fluid 每次耦合迭代之內迭代數設為 `5–20` 步，不必等單邊完全收斂才交換資料。

## 4. `ansys-unified-mcp` CHT 快速驗證

```python
systems_check_connection()
systems_solve_coupling_cht(
    t_bulk_k=500.0,
    h_conv_w_m2k=250.0,
    l_solid_m=0.02,
    k_solid_w_mk=20.0,
    t_cold_k=300.0,
    use_aitken=True,
)
```

## 5. 驗收標準

- **熱守恆誤差**：Fluid 側離開交界面之總熱流率與 Solid 側吸收之總熱流率誤差 `< 0.5%`。
- **殘差收斂**：Temperature 與 Heat Rate 的 RMS Change 均低於 `1e-2`（嚴格設計 `< 1e-3`）。
- **參考溫度一致**：確認兩端均使用 Kelvin (`K`) 或 Celsius (`C`) 同一溫標且無偏移錯誤。
