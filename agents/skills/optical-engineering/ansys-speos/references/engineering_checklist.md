# Ansys Speos 工程實戰檢核表

本文件涵蓋 PySpeos 服務啟動、傳輸模式安全、光度學平方反比律邊界條件與照明模擬收斂準則。

## 1. PySpeos 服務連線與安全

- **啟動路徑**：`launch_local_speos_rpc_server()`（本機）、`launch_speos()` / `launch_remote_speos()`（PIM，需 `pypim.is_configured()`）、既有服務 `Speos(channel=...)`（範例預設 `localhost:50098`）。
- **傳輸模式一致性**：`--transport_tls`（mTLS）、`--transport_uds`、`--transport_wnua`（僅 Windows `localhost`）、`--transport_insecure` 兩端須完全匹配。
- **Launcher 安全性**：勿將外部不可信路徑或 `AWP_ROOT` 直接傳給 `launch_local_speos_rpc_server()`，應在程式內固定可信執行檔路徑。
- **版本界線**：`version='251'` 僅為 2025 R1 範例，須依目標環境實際安裝版核對。

## 2. 光度學平方反比定律適用條件

- `E = (I / d²) * cos(θ)` 要求：
  - 發光強度 `intensity_cd >= 0`（cd）
  - 觀測距離 `distance_m > 0`（m）
  - 入射角 `angle_rad` 位於 `[-π/2, π/2]`（超過此範圍代表背向受光面，照度應為 0 或報錯）
- **遠場條件**：距離 `d` 至少為光源最大特徵尺寸的 **5 倍**（Five Times Rule），否則應使用 Speos 蒙地卡羅光線追跡。

## 3. 光線追跡收斂與法規標準

- 蒙地卡羅雜訊隨光線數 `N` 依 `1 / sqrt(N)` 遞減，驗證目標區域照度均勻度時須確認局部像素採樣數足夠。
- 引用 GB/SAE/ECE 車燈或航太照明標準前，必須回查專案指定版次與正式 PDF 原文，不可僅依索引摘要判定符合法規。
