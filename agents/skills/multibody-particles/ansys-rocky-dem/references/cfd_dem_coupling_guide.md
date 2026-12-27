# Fluent–Rocky CFD-DEM 雙向耦合與求解器同步參考

本手冊說明 ANSYS Rocky DEM 與 ANSYS Fluent 之間的單向/雙向 CFD-DEM 耦合架構、曳力模型選擇、網格尺度比例限制與時間步長同步準則。

## 1. 耦合模式選擇

| 耦合模式 | 資料傳遞方向 | 適用固相體積分率 | 典型應用 |
| :--- | :--- | :--- | :--- |
| **1-Way Constant / Transient** | Fluent -> Rocky（流體曳力） | 極稀相（$\alpha_s < 1\%$） | 粉塵沉降、微粒捕集初步評估 |
| **2-Way Unresolved (Fluent–Rocky)** | 雙向（曳力 + 體積分率 / 動量源項） | 稀相至密相（$\alpha_s \le 0.6$） | 流化床、氣力輸送、旋風分離器、噴霧乾燥 |
| **2-Way Resolved (IB / Overset)** | 流體網格直接解析顆粒表面 | 大顆粒少量系統 | 閥門內大顆粒運動、非球形沉降機制研究 |

## 2. Unresolved CFD-DEM 網格尺度鐵律

- **網格尺寸下限**：為確保體積分率（Void Fraction）計算穩定與動量源項平滑，CFD 單一網格特徵尺寸應滿足：

  $$\Delta x_{\text{CFD}} \ge 3 \cdot d_{p,\text{max}}$$

- **非球形等體積直徑**：多面體或纖維顆粒應檢視等體積球徑 $d_{eq}$ 與最大投影尺寸，避免單顆粒完全填滿 CFD 網格導致發散。
- **平滑化（Smoothing / Diffusion）**：當局部必須細網格（如邊界層）時，在 Rocky–Fluent 耦合設定中啟用動量與體積分率擴散平滑（Gaussian / Diffusion Filtering）。

## 3. 常見曳力與升力模型

- **Gidaspow**：結合 Wen-Yu（稀相）與 Ergun（密相），廣泛用於鼓泡與循環流化床。
- **Di Felice**：平滑連續函數，適合寬範圍孔隙率（$\epsilon = 0.35–1.0$）且計算穩定。
- **Schiller-Naumann**：適用單顆粒或極稀相低雷諾數流場。
- **Saffman / Magnus 升力**：高剪切壁面流或高速旋轉顆粒（如旋風分離器）應額外評估升力項。
- **非球形曳力修正**：多面體與纖維顆粒必須啟用考慮球形度（Sphericity $\phi$）的曳力模型（如 Haider-Levenspiel 或 Hölzer-Sommerfeld）。

## 4. 時間步長同步原則

- **CFD 步長與 DEM 步長比例**：流體暫態步長 $\Delta t_{\text{CFD}}$ 通常為 DEM 步長 $\Delta t_{\text{DEM}}$ 的整數倍（常見 `10–100` 倍），即每個 CFD 步內 Rocky 執行 `N` 個 DEM 子步（Sub-stepping）。
- **Courant 數控管**：確保流體側 `CFL < 1`（隱式壓力基可放寬至 `1–5` 但須確認時間精度），且顆粒在單一 CFD 步內移動距離不超過 `0.5 * Delta_x_CFD`。

## 5. 耦合收斂與驗收清單

- **雙向質量平衡**：比對 Fluent 域內氣相進出質量差與 Rocky 域內固相注入/流出差，誤差均應 `< 0.5%`。
- **壓降與床層高度**：流化床案例須監控壓降（$\Delta P$）是否穩定於理論懸浮壓降 $\frac{M_{\text{bed}} \cdot g}{A_{\text{bed}}}$ 附近。
- **記憶體與平行化**：Rocky DEM 優先啟用 NVIDIA GPU / Multi-GPU，Fluent 端以 MPI CPU 執行，兩者透過本機共用記憶體或 TCP socket 同步，避免網路頻寬瓶頸。
