# Polyflow 非牛頓與黏彈性流體模型 (Viscoelastic Models)

本手冊涵蓋 ANSYS Polyflow 在高分子擠出（Extrusion）、模頭脹大（Die Swell）與吹塑成型（Blow Molding）中常見的廣義牛頓流體（GNF）、黏彈性本構方程、Weissenberg 數收斂與自由表面網格重劃。

## 1. 廣義牛頓流體 (GNF) 黏度模型

| 模型 | 核心方程形式 | 適用高分子場景 |
|---|---|---|
| **Power Law (冪律)** | $\eta(\dot{\gamma}) = K \dot{\gamma}^{n-1}$ | 中高剪切率區間簡易擠出評估（低剪切易發散） |
| **Bird-Carreau** | $\eta = \eta_\infty + (\eta_0 - \eta_\infty)[1 + (\lambda \dot{\gamma})^2]^{(n-1)/2}$ | 全剪切率範圍（含零剪切平台 $\eta_0$），最常用 |
| **Cross** | $\eta = \eta_\infty + \frac{\eta_0 - \eta_\infty}{1 + (\lambda \dot{\gamma})^m}$ | 剪切稀化明顯且轉折平緩之熱塑性熔體 |

## 2. 黏彈性本構模型 (Differential Viscoelastic)

當模頭出口存在明顯法向應力差（Normal Stress Difference）與記憶效應（如 Die Swell 顯著超過牛頓流體 `~13%` 時），須使用黏彈性模型：

- **PTT (Phan-Thien-Tanner)**：適合高分子擠出與吹塑，含伸長黏度限幅參數 $\varepsilon$（防止高伸長率下應力無窮大）與滑移參數 $\xi$。
- **Giesekus**：含非均向阻力參數 $\alpha$，適合濃高分子溶液與熔體剪切/伸長流場。
- **Oldroyd-B**：僅作為理論基準（預測常數剪切黏度與無界伸長黏度），實務高 `We` 數易發散。

## 3. Weissenberg 數與演化收斂策略 (Evolution)

定義無因次 Weissenberg 數：$Wi = \lambda \dot{\gamma}$。當 $Wi > 1$ 時直接求解極易發散，**必須**採用 **Evolution（參數演化漸進法）**：

1. 先以低鬆弛時間 $\lambda \to 0$（近似純黏性牛頓/GNF 流場）收斂建立穩定初場。
2. 逐步透過 `Evolution` 參數將 $s$ 從 `0` 推進至 `1`，線性或指數放大鬆弛時間 $\lambda(s)$。
3. 搭配 **EVSS (Elastic-Viscous Split Stress)** 或 **Log-Conformation** 穩定格式抑制高 $Wi$ 數應力數值震盪。

## 4. 自由表面與模頭擠出脹大 (Die Swell)

- **Free Surface 邊界**：在模頭出口自由流股表面設定 `Free Surface` 與法向力平衡條件，由求解器同步更新網格節點位置。
- **網格自適應重劃（Optimesh / Method of Spines）**：吹塑或型坯（Parison）大變形階段需設定移動網格保護與重劃門檻，防止網格反轉（Negative Jacobian）。
- **關鍵驗收指標**：
  - 脹大比（Swell Ratio）$= D_{\text{extrudate}} / D_{\text{die}}$ 隨網格加密收斂（誤差 `<= 2%`）。
  - 殘差（Relative Error）低於 `1e-4` 且無出口壓力震盪。
