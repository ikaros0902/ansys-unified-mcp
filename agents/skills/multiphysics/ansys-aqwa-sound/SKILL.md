---
name: ansys-aqwa-sound
description: Run marine hydrodynamics in AQWA and psychoacoustic analysis in Ansys Sound. Use for wave loads, RAO, mooring, loudness, and sharpness. Requires AQWA or PySound.
---

# ansys-aqwa-sound：海洋水動力 (AQWA) 與心理聲學 (Ansys Sound)

本技能分別支援兩大領域：**ANSYS AQWA** 浮體繞射/輻射與系泊水動力分析，以及 **Ansys Sound** 時頻聲壓訊號與心理聲學品質指標（響度、尖銳度、粗糙度、調性）評估。

## 核心工作流

### 軌道 A：ANSYS AQWA 水動力分析
1. 建立浮體幾何網格，核對水線面、吃水深（Draft）、重心（CG）與排水體積。
2. 執行靜水力平衡檢核，確認穩心高度（GM > 0）與浮力–重力誤差。
3. 求解頻域繞射/輻射問題，取得附加質量（Added Mass）、輻射阻尼與幅值響應算子（RAO）。
4. 加入二階波漂移力、環境風流載荷與系泊纜繩，執行時域耦合分析與自由衰減驗證。

### 軌道 B：Ansys Sound 心理聲學評估
1. 導入聲壓時域訊號（`.wav` 或模擬採樣序列），確認採樣率（`fs`）與校準參考聲壓（`20 uPa`）。
2. 執行 A/C 計權濾波、FFT / 1/3 倍頻程頻譜與階次追蹤（Order Tracking）。
3. 計算心理聲學指標（ISO 532-1 Zwicker 響度、尖銳度、粗糙度、波動強度、突顯率）。

## 參考手冊與腳本導讀

| 主題與用途 | 對應檔案 |
| :--- | :--- |
| AQWA 繞射/輻射理論、附加質量、RAO、系泊纜繩與時域垂盪阻尼衰減 | [aqwa_diffraction_radiation.md](references/aqwa_diffraction_radiation.md) |
| Ansys Sound / PySound 心理聲學指標（Loudness/Sharpness/Roughness）與濾波規範 | [sound_psychoacoustics_metrics.md](references/sound_psychoacoustics_metrics.md) |
| 聲壓訊號 RMS / SPL dB / Peak / Crest Factor 預檢 CLI（支援實檔 WAV 與 `--dry-run`） | [acoustic_signal_metrics.py](scripts/acoustic_signal_metrics.py) |

## 真實 MCP 工具對應 (`ansys-unified-mcp`)

| MCP 工具名稱 | 功能說明 |
| :--- | :--- |
| `aqwa_check_connection` | 檢查本機 ANSYS AQWA 水動力求解器可用性 |
| `aqwa_solve_heave_oscillation` | 求解浮體垂盪自由衰減、水動力附加質量與自然週期 |

> Ansys Sound 目前無獨立 `sound_*` MCP 工具，請透過 `ansys.sound.core`（PyAnsys Sound）或本技能腳本進行基礎聲壓指標計算。

## 關鍵禁止事項 (Critical Don'ts)

- 嚴禁在 AQWA 求解前忽略水線面網格法向量方向（必須朝向流體外部）與穩心高度 `GM` 正值檢核。
- 嚴禁將未經聲壓校準（未對齊 `p_ref = 20 uPa`）的正規化音檔振幅直接宣稱為真實 dB(A) 或 Sone 值。
- 嚴禁在 AQWA 頻域分析中對靠近結構自然頻率之無阻尼共振峰值直接當作最終極限載荷，必須補加黏性阻尼修正。
- 嚴禁混用不同採樣率或截斷窗函數（Hanning vs Uniform）比較兩組聲學 FFT 頻譜能量。
