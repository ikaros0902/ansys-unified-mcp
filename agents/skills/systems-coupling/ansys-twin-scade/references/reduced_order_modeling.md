# ANSYS Twin Builder / TwinAI 降階模型 (ROM) 與 FMU 部署參考

本手冊說明從 3D 物理場模擬萃取降階模型（ROM）、靜態與動態 ROM 比較、驗證誤差指標，以及標準 FMI/FMU 打包與部署檢核流程。

## 1. 降階模型類型與適用場景

| ROM 類型 | 數學基礎 | 輸入/輸出特性 | 適用場景 |
| :--- | :--- | :--- | :--- |
| **Static ROM (SVD / POD + Kriging)** | 正交分解 + 代理模型 | 穩態參數 -> 3D 場或純量輸出 | 散熱器溫度場、結構應力雲圖即時預測 |
| **Dynamic Linear ROM (State-Space / LTI)** | 狀態空間矩陣 $(A, B, C, D)$ | 時間序列激勵 -> 響應曲線 | 結構振動、熱網絡、電池熱管理 |
| **Dynamic Nonlinear ROM (LSTM / Neural)** | 時序神經網路 / ARX | 非線性暫態輸入 -> 多變數輸出 | 閥門啟閉、馬達瞬態控制、化學反應器 |

## 2. ROM 建立與驗證標準流程

1. **DOE 取樣**：使用 Latin Hypercube 或 Optimal Space-Filling 涵蓋所有操作工況上下界，至少保留 `15%–20%` 樣本作為獨立測試集（Hold-out Validation）。
2. **模式截斷（Truncation）**：檢視奇異值衰減曲線（Singular Value Spectrum），保留累積能量 `>= 99.9%` 的前 $r$ 階模態，避免過度擬合高頻雜訊。
3. **誤差驗收指標**：
   - **最大相對誤差（MRE）**：關鍵熱點溫度/應力誤差建議 `< 5%`。
   - **決定係數（$R^2$）**：驗證集目標值 $R^2 \ge 0.99$。
   - **物理單調性與邊界檢查**：確認極端邊界輸入不會輸出非物理負溫度或負質量。

## 3. FMI / FMU 打包規範

- **FMI 2.0 / 3.0**：
  - **Model Exchange (ME)**：由外部宿主求解器控制積分步長（適合連入 Simulink / Twin Builder 變步長求解）。
  - **Co-Simulation (CS)**：FMU 內建求解器並以固定通訊步長交換資料（適合邊緣部署與跨工具 HiL）。
- **必檢項目**：確認壓縮包根目錄含合法 `modelDescription.xml`、對應目標 OS/架構的二進位庫（如 `binaries/win64/` 或 `binaries/linux64/`），以及輸入/輸出變數單位標註完整。

## 4. `ansys-unified-mcp` TwinAI ROM 快速驗證

```python
systems_check_connection()
systems_run_twin_rom(
    time_steps=50,
    dt_s=0.1,
    input_magnitude=1.0,
    damping_ratio=0.15,
    natural_frequency_rad_s=5.0,
)
```

## 5. PyTwin (`pytwin`) 執行骨架

```python
from pytwin import TwinModel

twin_model = TwinModel("thermal_network.twin")
twin_model.initialize_evaluation(inputs={"power_in": 100.0})
for _ in range(10):
    twin_model.evaluate_step_by_step(step_size=0.1, inputs={"power_in": 100.0})
    print(twin_model.outputs)
```

> 註：實際方法簽名請依本機安裝之 `pytwin` 版本核對。
