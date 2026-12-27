# Ansys Sherlock 工程實戰檢核表

本文件整理 PySherlock 連線生命週期、版本相容性邊界與 Steinberg 隨機振動／BGA 熱疲勞評估的物理假設檢核。

## 1. 版本與連線生命週期

- **SDK 與產品分離**：`ansys-sherlock-core 2.1.4 / 2.1.5` 對應 Sherlock 桌面版 `2022 R2` 以上。
- **`launch_and_connect()` 邊界**：僅 **2025 R2 及更新版本** 支援自動啟動並連線；`2022 R2`–`2024 R2` 須先手動啟動 Sherlock gRPC server 再連線。
- **通道清理**：所有連線必須放在 `try...finally` 內並呼叫 `client.close()`。
- **傳輸模式配對**：`insecure`、`mtls`（預設）、`uds`、`wnua`（僅 Windows）須在 client 與 server 端完全一致。

## 2. 隨機振動 Steinberg 三帶法邊界條件

- 基準腳本 `calculate_steinberg_random_vibration_life(z_3sigma, z_limit)` 假設：
  - `z_3sigma > 0` 且 `z_limit > 0`（單峰 3σ 位移與 PCB 允許撓曲極限）。
  - 損傷累積指數採 `6.4`（典型錫鉛／無鉛焊點經驗斜率）。
  - 元件位於簡支板中心附近且一階模態主導動態響應。
- 若 PCB 具不對稱鎖固、多模態耦合或非均質加強筋，必須透過 Sherlock / Mechanical 模態與諧響應 FEA 取得應變。

## 3. ECAD 匯入與熱疲勞檢查

- ODB++ / IPC-2581 / Gerber 匯入後，核對疊層厚度、銅箔殘銅率、貫孔 (Via) 電鍍厚度與 BOM 封裝尺寸。
- 執行 `sherlock_run_thermal_fatigue_life` 前確認 `delta_t_c > 0`、`solder_joint_height_mm > 0`、`package_diagonal_mm > 0` 與 `delta_cte_ppm` 單位為 `ppm/°C`。
