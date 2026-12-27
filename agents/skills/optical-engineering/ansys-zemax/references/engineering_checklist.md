# Ansys Zemax OpticStudio 工程實戰檢核表

本文件涵蓋 ZOS-API 連線管線、授權釋放、近軸 ABCD 矩陣邊界條件與循序／非循序設計檢核。

## 1. ZOS-API 連線與生命週期

- **四大執行模式**：Standalone（無頭啟動，仍需有效授權）、User Extensions（GUI 外部擴充）、User Analysis（自訂圖表）、User Operands（自訂 DLL 評價運算元）。
- **NetHelper 動態載入**：一律透過 `ZOSAPI_NetHelper.dll` 的 `ZOSAPI_Initializer.Initialize()` 解析匹配本機 build 的 `ZOSAPI.dll`，避免 `COMException` / `TypeLoadException`。
- **釋放授權**：Standalone 模式結束必須放在 `try...finally` 中呼叫 `FinishStandaloneApplication()`（C#）或 `del zos`（Python），防止背景 `OpticStudio.exe` 殘留。
- **版本區分**：產品發行版（如 `2025 R2` / `v252`、`2026 R1` / `v261`）與 ZOS-API 組件建置編號須分開驗證。

## 2. 近軸薄透鏡 ABCD 矩陣邊界

- 單透鏡追跡公式：`[y3, u3]ᵀ = T(d_out) * L(f) * T(d_in) * [y0, u0]ᵀ`。
- 輸入檢核：`focal_length != 0`、`distance_in >= 0`、`distance_out >= 0`。
- 平行光入射（`y0 = 1.0, u0 = 0.0`）時，在後焦面（`d_out = f`）處光線高度 `y3 = 0`、角度 `u3 = -1/f`。
- **物理限制**：ABCD 矩陣假設小角度近軸近似，不包含球差、彗差、像散、場曲與畸變；大 NA 或廣角系統須在 LDE/NSC 執行真實光線追跡與 MTF/Spot Diagram 評估。

## 3. 文件與公差核對

- `OpticStudio_UserManual_zh.pdf` 之文字 sidecar 適合查詢 LDE/MFE/NSC 專有名詞與操作步驟；涉及 Ray Fan Plots、干涉圖樣與公差圖表時須回查原 PDF 實體頁碼。
