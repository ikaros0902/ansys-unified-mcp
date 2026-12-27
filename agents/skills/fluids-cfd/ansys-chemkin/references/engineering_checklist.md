# Ansys Chemkin-Pro 工程實戰檢核表

本文件整理化學反應動力學建模的單位制換算、輸入語法檢查、必要資料清單與機制縮減驗收準則。

## 1. 單位制對照

| 參數 | Chemkin 氣相反應檔預設 (cgs/cal) | `chemkin_solve_0d_reactor` MCP 工具 (SI) | 換算 |
| :--- | :--- | :--- | :--- |
| 活化能 `Ea` | `cal/mol` | `J/mol` | `1 cal = 4.184 J` |
| 理想氣體常數 `R` | `1.9872 cal/(mol·K)` | `8.31446 J/(mol·K)` | `R_SI / 4.184 ≈ R_cal` |
| 溫度 `T` | `K` | `K` | 須嚴格 `> 0 K` |
| 濃度 `C` | `mol/cm³` | `mol/m³` | `1 mol/cm³ = 1e6 mol/m³` |

## 2. 反應器與必要資料檢查

- **PSR（完全攪拌反應器）**：不需 transport data（Table 3.1 標記為 `X`）。
- **Pre-Mixed Burner（預混燃燒器）**：必須提供 transport data（標記為 `R`）；氫氣常採 multicomponent transport，其他燃料多採 mixture-averaged。
- **Chemistry Set 前處理**：確認 `therm`、`gas`、`tran` 資料成套匹配，並確認 Pre-processor 輸出無 error flag（`CKINIT` 成功初始化 work arrays）。

## 3. 反應輸入與機制檢查

- `=` / `<=>` 表示可逆反應，`=>` 表示不可逆反應，`!` 後為註解。
- `+M` 與 `(+M)` 代表不同壓力相依形式，不可任意互換。
- Mechanism Merge/Compare 若缺少 canonical SMILES，將退回字面符號配對（`OH` ≠ `HO`）。
- Mechanism Inspector 建議檢查：熱力學多項式分段不連續、過高正／逆速率常數、負值或零前因子 `A`。

## 4. 機制縮減 (DRG/DRGEP/DRGPFA) 驗收

- **Normalized max error `< 1`**：代表相對於未縮減完整機制的 Target project 符合使用者設定容差，不等同實驗誤差。
- 點火延遲（ignition delay）目標可設定只比對最後主要點火事件，避免低溫小放熱事件干擾縮減。
- 保留縮減時的溫度、壓力、當量比範圍作為有效域邊界。
