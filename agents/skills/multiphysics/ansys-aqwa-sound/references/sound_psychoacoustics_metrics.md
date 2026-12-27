# Ansys Sound 心理聲學指標與訊號處理參考

本手冊說明 Ansys Sound（PyAnsys Sound / `ansys.sound.core`）的聲壓訊號前處理、頻譜計權與主要心理聲學（Psychoacoustics）客觀指標定義與驗證原則。

## 1. 訊號前處理與計權標準

- **參考聲壓**：空氣中聲壓級計算基準為 $p_{\text{ref}} = 20\ \mu\text{Pa}$：

  $$\text{SPL (dB)} = 20 \log_{10}\left(\frac{p_{\text{rms}}}{p_{\text{ref}}}\right)$$

- **採樣率與頻帶**：音頻分析常見 `fs = 44100 Hz` 或 `48000 Hz`；分析頻寬上限須低於奈奎斯特頻率 $f_s / 2$，並搭配適當抗混疊濾波器。
- **頻率計權**：
  - **A 計權（dBA）**：模擬人耳在低至中聲壓級下的靈敏度衰減，常用於家電、車室與工業噪音法規。
  - **C 計權（dBC）**：對低頻衰減較少，常用於峰值衝擊噪音或低頻轟鳴評估。
  - **Z 計權（dBZ）**：平直無計權，用於物理能量比對與診斷。
- **FFT 窗函數**：週期性穩態訊號用 `Hanning` 窗並補償振幅/能量修正係數；瞬態衝擊訊號用 `Uniform`（矩形）窗以免截斷初始峰值。

## 2. 核心心理聲學指標（Psychoacoustics）

| 指標名稱 | 單位 | 標準 / 方法 | 物理與聽覺意義 |
| :--- | :--- | :--- | :--- |
| **Loudness（響度）** | `sone`（或 `phon`） | ISO 532-1 (Zwicker) / ISO 532-2 (Moore-Glasberg) | 人耳感知聲音強弱；響度倍增約對應 +10 dB |
| **Sharpness（尖銳度）** | `acum` | DIN 45692 / Aures | 高頻能量占比；尖銳度高會給人刺耳、金屬感 |
| **Roughness（粗糙度）** | `asper` | Daniel & Weber | `15–300 Hz` 調變頻率（峰值約 `70 Hz`）造成之粗糙顆粒感 |
| **Fluctuation Strength（波動強度）** | `vacil` | Fastl | `< 20 Hz`（峰值約 `4 Hz`）低頻振幅調變造成的起伏感 |
| **Tonality（調性）** | `tu` / `dB` | ECMA-418-2 / Prominence Ratio | 窄帶純音（如齒輪嘯叫、馬達電磁音）相對寬帶背景噪聲的突顯度 |
| **Articulation Index / Speech Intelligibility** | `%` 或 `0–1` | ANSI S3.5 | 背景噪音環境下語音清晰度指標 |

## 3. PyAnsys Sound (`ansys.sound.core`) 典型呼叫流程

```python
from ansys.sound.core.signal_utilities import LoadWav
from ansys.sound.core.psychoacoustics import LoudnessISO532_1_Stationary, Sharpness

# 讀取 WAV 訊號並轉換為 DPF Field
loader = LoadWav(path_to_wav="sample_noise.wav")
loader.process()
signal_field = loader.get_output()

# 計算穩態 Zwicker 響度
loudness = LoudnessISO532_1_Stationary(signal=signal_field)
loudness.process()
print("Loudness (sone):", loudness.get_loudness_sone())

# 計算尖銳度
sharpness = Sharpness(signal=signal_field)
sharpness.process()
print("Sharpness (acum):", sharpness.get_sharpness())
```

> 註：實際類名與方法簽名請依本機安裝的 `ansys-sound-core` 版本核對。

## 4. 聲學測試與分析常見陷阱

- **未校準音檔**：若輸入 `.wav` 僅為 `-1.0 ~ +1.0` 正規化數值而未乘上真實麥克風校準係數（Pa/FS），所得 SPL 與 Sone 不具絕對物理意義，僅能作相對 A/B 比較。
- **穩態 vs 非穩態演算法**：對加速工況（Run-up）、衝擊異音或人聲訊號，必須使用 **Time-Varying Loudness**，不可直接套用 Stationary 演算法。
- **階次分析（Order Tracking）**：旋轉機械（馬達、齒輪箱）應同步錄製轉速脈衝（Tacho），區分轉速相依階次與結構共振帶。
