# Ansys 穩態與暫態熱分析工程檢核清單

## 1. 穩態 vs. 暫態材料與初始條件

| 項目 | Steady-State Thermal | Transient Thermal |
| :--- | :--- | :--- |
| 必要物性 | 導熱係數 $k$ | $k$、密度 $\rho$、比熱 $c_p$ |
| 初始條件 | 僅用於非線性疊代起點 | 必須設定均勻初始溫度或上游穩態場 |
| 非線性來源 | 溫度相依 $k(T)$、輻射、對流 $h(T)$ | 同左，加上隨時間變化的熱載荷 |
| 輸出控制 | 平衡溫度、熱通量 | 需確認 `Output Controls` 保存時刻是否涵蓋峰值 |

## 2. 熱應力映射（Thermal-Stress）檢核

- **熱應變開關**：確認目標 Body 的 `Thermal Strain Effects = Yes`。
- **參考溫度區分**：確認結構分析的 stress-free Reference Temperature，勿直接與環境溫度或 CHT 對流參考溫度 $T_{\text{ref}}$ 混淆。
- **映射演算法選擇**：
  - `Profile Preserving`：適用溫度場（保留空間分佈）。
  - `Conservative`：僅限力／熱率等總量守恆需求，**勿用於溫度映射**。
- **Binary 檔限制**：使用 `To Binary File` 時，同一個 Imported Body Temperature 物件內不可重複 `Source Time`。

## 3. System Coupling CHT 變數與方法

- **Mechanical Wall Region 變數**：`HFLW`（Heat Rate, W）、`TEMP`（溫度）、`HCOE`（對流係數）、`TBULK`（近壁流體溫度）。
- **`q-T` vs `T-hTref`**：
  - `q-T`：直接交換熱通量與溫度，物理守恆性好。
  - `T-hTref`：交換對流係數與參考溫度，數值穩定性通常較高，但界面熱率不保證嚴格守恆。
- **Fluent 邊界注意**：勾選 `via System Coupling` 卻未連接耦合資料時，邊界會等同絕熱（adiabatic）。
