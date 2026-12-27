# Ansys Lumerical 工程實戰檢核表

本文件涵蓋 Lumapi Session 管理、資料型別轉換規則、平板波導 TE0 解析邊界與 FDTD 網格收斂檢核。

## 1. Lumapi 連線與指令規則

- 建構子：`lumapi.FDTD()`、`lumapi.MODE()`、`lumapi.DEVICE()`、`lumapi.INTERCONNECT()`，建議搭配 Python `with` context manager 自動關閉。
- **Position vs Keyword**：非建構子命令（如 `fdtd.set("x span", 1e-6)`）不可使用 keyword arguments；屬性含空格時若用於建構子 `kwargs` 須改為底線（`x_span`）。
- **參數順序敏感**：使用 `collections.OrderedDict` 避免關鍵字順序不定。
- **值複製語義**：Python 與 Lumerical 間傳值為副本；整數在 Lumerical workspace 會轉為 float，複數需包在單元素 NumPy array。
- **Dataset 保留**：勿刪除 `getresult()` 回傳 dict 內的 `Lumerical_dataset` metadata key。

## 2. 平板波導解析邊界與物理檢查

- 全反射導引條件：`n_core > n_clad > 0`。
- 波長 `wavelength > 0`（m）、核心厚度 `thickness > 0`（m）。
- 結果須滿足 `n_clad < n_eff < n_core`；若 `n_eff` 接近 `n_clad`，表示模態接近截止（cutoff），需加大模擬區間與 PML 距離。

## 3. FDTD 收斂與安全檢查

- **網格收斂**：由粗至細至少比較兩級 mesh accuracy（如 2 → 4 → 6）或固定最小 mesh override 確認 S 參數變化 `< 1%`。
- **PML 距離**：邊界距離波導核心至少半個有效波長，避免消逝場受 PML 反射幹擾。
- **遠端安全**：Linux Interop Server 在 **2025 R2.4** 前無用戶端認證，務必限定於受限內網與非特權帳號；2025 R2.4 起啟用 mTLS。
- **HPC 排程**：`lumslurm` 僅支援 Slurm 與 2023 R2.2 以上版本，執行前可用 `fdtd_memory_estimate(filename)` 預估記憶體。
