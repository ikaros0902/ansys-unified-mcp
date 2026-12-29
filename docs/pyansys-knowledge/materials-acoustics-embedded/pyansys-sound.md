# PyAnsys Sound (`ansys-sound-core`)

> 官方文件：`https://sound.docs.pyansys.com/version/stable/`

---

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PyAnsys Sound（套件名稱：`ansys-sound-core`）
- **定位**：Ansys Sound Analysis and Specification (SAS) 的物件導向 Python 介面，底層驅動 **DPF Server** 與 **DPF Sound plugin**，將 DPF Sound operators 封裝為易用的聲音與振動分析／後處理類別。
- **Python 版本需求**：**Python 3.10 或更新版本**。
- **DPF Server / ANSYS 版本相容性矩陣**（`getting_started.html`）：

| DPF Server 版本 | 對應 ANSYS 版本 | `ansys-sound-core` 版本 |
| :--- | :--- | :--- |
| `8.0` | Ansys 2024 R2 pre0 | `0.1.0` 及以上 |
| `10.0` | Ansys 2025 R2 pre0 | `0.2.0` 及以上 |
| `11.0` | Ansys 2026 R1 pre0 | `0.3.0` 及以上 |
| `12.0` | Ansys 2027 R1 pre0 | `0.4.0` 及以上 |

> 預設會啟動本機已安裝的最新版本 Ansys DPF Server；亦支援 Docker 容器化部署（DPF Server + DPF Sound plugin）。

---

## 2. 核心依賴套件與安裝指令

### 前置需求
- **Python 3.10+**
- **Ansys DPF Server + DPF Sound plugin（2024 R2 或更新版本）** 及有效授權（隨 Ansys Automated Installer 安裝 SAS 取得，或從 DPF Pre-Release 下載 `ansys_dpf_sound_win_v<version>.zip`）。

### 安裝指令（官方 PyPI）
```bash
# 最新版
pip install ansys-sound-core

# 指定對應 ANSYS 2024 R2 的版本
pip install ansys-sound-core==0.1.0
```

### 遠端連線環境變數與 Docker 自建容器（`docker_containerization.html`）
- 設定 `ANSRV_DPF_SOUND_PORT` 環境變數時，`connect_to_or_start_server()` 會嘗試連線遠端 DPF Server（例如 Docker 容器）；也可直接傳入 `port=6780`。
- 自建容器（官方 `Dockerfile.windows` 預設對應 **Windows 11 host** 與 **2025.2.pre0**）：解壓 DPF Server 與 DPF Sound plugin 並合併其 `ansys` 資料夾後執行：
```bash
# 建置映像檔
docker build --file Dockerfile.windows . --tag dpf_sound_image -m 2GB --no-cache

# 啟動容器（將內部 50052 映射至主機埠 6780）
docker run -d -e "ANSYS_DPF_ACCEPT_LA=Y" -e "ANSYSLMD_LICENSE_FILE=1055@<license_server_url>" -p 6780:50052 --name dpf_sound_container dpf_sound_image
```

---

## 3. 最小可行程式碼範例 (MWE)

### 啟動/驗證 DPF Sound 連線並載入 WAV 訊號（`getting_started.html`、`user_guide.html`）
```python
from ansys.sound.core.server_helpers import (
    connect_to_or_start_server,
    validate_dpf_sound_connection,
)
from ansys.sound.core.signal_utilities import LoadWav

# 1. 連線至遠端或啟動本機 DPF Server（可選 port=6780）
server, license_context = connect_to_or_start_server()

# 2. 驗證 DPF Sound plugin 連線正常
validate_dpf_sound_connection()

# 3. 載入 WAV 訊號（所有類別皆遵循 process() -> get_output()/plot() 模式）
wav_loader = LoadWav(r"C:\path\to\my\wav\file.wav")
wav_loader.process()

# 取得 DPF Field 物件或 NumPy array
signal = wav_loader.get_output()
signal_np = wav_loader.get_output_as_nparray()

# 繪圖檢視
wav_loader.plot()
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

### 通用生命週期方法（幾乎所有 PyAnsys Sound 類別共用）
| 方法 | 作用 |
| :--- | :--- |
| `.process()` | 執行運算。**每次變更輸入參數後都必須重新明確呼叫** |
| `.get_output()` | 以 DPF 物件（如 `Field` 或 `FieldsContainer`）取得結果 |
| `.get_output_as_nparray()` | 以 NumPy array 取得結果 |
| `.plot()` | 繪製對應類型的輸出圖表 |

### 主要子套件與核心類別清單（`api/index.html`）
| 子套件 | 核心類別 / 函式 | 功能說明 |
| :--- | :--- | :--- |
| `server_helpers` | `connect_to_or_start_server`, `validate_dpf_sound_connection`, `get_sound_version` | 伺服器啟動/連線、驗證與版本查詢 |
| `signal_utilities` | `LoadWav`, `WriteWav`, `CreateSignalField`, `CropSignal`, `Resample`, `SumSignals`, `ApplyGain`, `ZeroPad` | WAV 讀寫與時域訊號基礎編輯 |
| `signal_processing` | `Filter` | 時域濾波 |
| `spectral_processing` | `PowerSpectralDensity` | 頻域分析（PSD） |
| `spectrogram_processing` | `Stft`, `Istft` | 短時傅立葉變換與反變換 |
| `order_analysis` | `OrderLevels`, `RpmOrderRepresentation`, `IsolateOrders` | 旋轉機械階次分析（搭配 RPM profile） |
| `standard_levels` | `OverallLevel([signal, scale, ...])`, `OverallLevelFromPSD([psd, scale, ...])`, `LevelOverTime([signal, scale, ...])`, `OneThirdOctaveLevelsFromSignal([signal, ...])`, `OneThirdOctaveLevelsFromPSD([psd, ...])`, `OctaveLevelsFromSignal([signal, ...])`, `OctaveLevelsFromPSD([psd, ...])` | 標準聲級與 1/3 倍頻程／倍頻程計算（可由時域訊號或 PSD 輸入） |
| `sound_power` | `SoundPowerLevelISO3744` | ISO 3744 聲功率位準 |
| `sound_composer` | `SoundComposer`, `Track`, `SourceSpectrum`, `SourceBroadbandNoise`, `SourceBroadbandNoiseTwoParameters`, `SourceHarmonics`, `SourceHarmonicsTwoParameters`, `SourceAudio`, `SourceControlSpectrum`, `SourceControlTime`, `SpectrumSynthesisMethods` | 多軌音源混合與聲音合成 |
| `psychoacoustics` | `LoudnessISO532_1_Stationary`, `LoudnessISO532_1_TimeVarying`, `LoudnessISO532_2`, `LoudnessANSI_S3_4`, `SpectralCentroid`, `Sharpness`, `SharpnessOverTime`, `SharpnessDIN45692`, `SharpnessDIN45692OverTime`, `Roughness`, `RoughnessECMA418_2`, `FluctuationStrength`, `ProminenceRatio`, `ProminenceRatioForOrdersOverTime`, `ToneToNoiseRatio`, `ToneToNoiseRatioForOrdersOverTime`, `TonalityDIN45681`, `TonalityISOTS20065`, `TonalityECMA418_2`, `TonalityISO1996_2`, `TonalityISO1996_2_OverTime`, `TonalityAures` | 心理聲學指標（響度、尖銳度、粗糙度、波動度、突出比、音調性等） |
| `xtract` | `Xtract([input_signal, parameters_denoiser, ...])`, `XtractDenoiser([input_signal, input_parameters])`, `XtractDenoiserParameters([noise_psd])`, `XtractTonal([input_signal, input_parameters])`, `XtractTonalParameters([regularity, ...])`, `XtractTransient([input_signal, input_parameters])`, `XtractTransientParameters([lower_threshold, ...])` | 基於 3 種演算法將時域訊號分離為 **4 成分**：noise、tones、transients 與 remaining（參數可自動或手動設定） |

---

## 5. 限制、已知坑點或與 IronPython/ACT/GUI 腳本的差異

1. **並非所有 Ansys SAS 功能都已納入 PyAnsys Sound**：官方明確指出功能仍在各版本持續新增中。
2. **必須明確呼叫 `.process()`**：變更任何物件屬性/輸入參數後不會自動重算，漏叫 `.process()` 會取到舊結果或無結果。
3. **文件小瑕疵提醒**：官方 `user_guide.html` 的範例中 `LoadWav(r"C:\path\to\my\wav\file.wav)` 少寫了結尾雙引號，且回傳值寫法為 `my_server = connect_to_or_start_server()`，而 `getting_started.html` 解包為 `server, license_context = connect_to_or_start_server()`（使用時建議以實際套件簽名為準）。
4. **必須具備有效 DPF Sound plugin 與授權**：僅 `pip install ansys-sound-core` 無法執行運算，須搭配本機或 Docker 的 DPF Server + DPF Sound plugin（2024 R2+）。
5. **與 IronPython/ACT 差異**：PyAnsys Sound 為外部 CPython gRPC/DPF 用戶端，不支援跑在 ANSYS ACT 的 IronPython 2.7 內。
6. **VPN 導致 Docker 容器無法連線**：官方明確提醒，使用 VPN 時因位址重導向（address redirections），即使 Docker image 建置與容器啟動皆成功，仍極高機率無法連線至容器內的 DPF Sound 服務。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

| 狀態 | 連結 | 說明 |
| :--- | :--- | :--- |
| `[已讀]` | `https://sound.docs.pyansys.com/version/stable/index.html` | 首頁與核心功能清單 |
| `[已讀]` | `https://sound.docs.pyansys.com/version/stable/getting_started.html` | 安裝、前置需求、DPF 相容矩陣 |
| `[已讀]` | `https://sound.docs.pyansys.com/version/stable/user_guide.html` | `connect_to_or_start_server` 與 4 大通用方法 |
| `[已讀]` | `https://sound.docs.pyansys.com/version/stable/api/index.html` | 全模組 API 索引 |
| `[已讀]` | `https://sound.docs.pyansys.com/version/stable/api/signal_utilities.html` | Signal utilities 類別簽名摘要 |
| `[已讀]` | `https://sound.docs.pyansys.com/version/stable/api/psychoacoustics.html` | 22 個心理聲學指標類別 |
| `[已讀]` | `https://sound.docs.pyansys.com/version/stable/api/order_analysis.html` | Order analysis 3 類別 |
| `[已讀]` | `https://sound.docs.pyansys.com/version/stable/api/sound_composer.html` | Sound composer 11 類別 |
| `[已讀]` | `https://sound.docs.pyansys.com/version/stable/docker_containerization.html` | 自建 Ansys Sound Docker 容器步驟 |
| `[已讀]` | `https://sound.docs.pyansys.com/version/stable/api/standard_levels.html` | Standard levels 類別摘要索引 |
| `[已讀]` | `https://sound.docs.pyansys.com/version/stable/api/xtract.html` | Xtract 參數類別摘要索引 |
| `[略過-非核心]` | `https://sound.docs.pyansys.com/version/stable/contribute.html` | 貢獻指南 |
| `[略過-非核心]` | `https://sound.docs.pyansys.com/version/stable/examples/index.html` | 應用範例集 |
