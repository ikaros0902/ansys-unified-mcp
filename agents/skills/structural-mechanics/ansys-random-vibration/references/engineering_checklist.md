# 隨機振動 PSD 與 Miles 方程工程檢核清單

## 1. 模態分析前提（Random Vibration 上游）

- **有效質量參與率**：確認目標激勵方向（X/Y/Z）的累積有效質量參與率達標（一般建議 $\ge 80\%$ 至 $90\%$）。
- **預應力考量**：含螺栓預緊、旋轉離心力或自重影響之結構，須先執行 Static Structural 並連結預應力 Modal。
- **阻尼設定**：明確設定常數阻尼比 $\zeta$ 或品質因子 $Q = \frac{1}{2\zeta}$；金屬結構常見參考範圍 $\zeta \approx 0.01$–$0.05$（需依測試數據確認）。

## 2. PSD 單位換算與 Miles 方程適用界線

| 換算項目 | 關係式 | 備註 |
| :--- | :--- | :--- |
| 加速度 PSD | $1\ \text{g}^2/\text{Hz} = (9.80665)^2\ (\text{m/s}^2)^2/\text{Hz} \approx 96.17$ | 匯入 Mechanical 前務必核對單位 |
| 品質因子 | $Q = 1 / (2\zeta)$ | $\zeta=0.05$ 對應 $Q=10$ |
| Miles 方程 | $G_{\text{rms}} = \sqrt{\frac{\pi}{2} f_n Q \cdot \text{PSD}(f_n)}$ | 單位：`fn` (Hz), `PSD` (`g^2/Hz`) |

**適用限制**：
- 假設單自由度（SDOF）或模態頻率分離良好。
- 假設輸入 PSD 在共振頻寬 $\Delta f = f_n / Q$ 附近近似平坦（白噪聲）。
- 若存在多個密集耦合模態或窄帶共振峰，必須以完整 Mechanical Random Vibration 求解取代 Miles 估算。

## 3. 統計結果判讀與自動化注意事項

- **Steinberg 三帶法疲勞估算**：
  - $1\sigma$（68.3% 時間佔比）
  - $2\sigma$（27.1% 時間佔比）
  - $3\sigma$（4.33% 時間佔比）
- **MCP 工具路由**：目前無獨立 PSD 專用工具；先用 `mechanical_setup_and_solve_modal` 與 `mechanical_get_modal_frequencies` 取得模態，再透過 `mechanical_run_script` 注入 ACT 腳本建立 PSD 激勵（註解一律全英文 ASCII）。
