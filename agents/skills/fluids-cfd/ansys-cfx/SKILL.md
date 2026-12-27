---
name: ansys-cfx
description: Configure ANSYS CFX turbomachinery and rotating flow simulations. Use for CCL scripting, rotor-stator interfaces, blade meshing, and solver runs. Requires PyCFX or local CFX.
---

# ANSYS CFX：渦輪機械與旋轉流場 CFD 模擬

專責處理壓縮機、渦輪、離心泵與風扇等旋轉機械流場，涵蓋 CCL 腳本自動化、動靜交界面配置、$y^+$ 網格準則與 `cfx5solve` 批次求解。

## 適用情境

- 設定多級壓縮機/渦輪之旋轉座標系與 `Stage` / `Frozen Rotor` / `Transient Rotor-Stator` 交界面
- 透過 CCL（CFX Command Language）與 CEL 表達式批次覆蓋邊界條件
- 搭配 PyTurboGrid 建立結構化葉道六面體網格並以 `cfx5solve` 監控收斂

## 核心工作流

1. 定義流體域、參考壓力、材料性質與旋轉參考座標系（角速度含單位）
2. 選擇湍流模型（`SST` 首選；低雷諾數轉捩用 `Transition SST`）與對應 $y^+$ 網格
3. 設定動靜交界面並以 CCL 明確標註所有物理量的方括號 SI 單位
4. 初場可用 `Upwind` 穩定啟動，正式效能計算切換至 `High Resolution`
5. 透過 `cfx5solve` 提交求解（壓縮機/高長寬比網格啟用 `-double`）
6. 同時核對 RMS 殘差、全域收支不平衡率（Imbalance `< 1%`）與關鍵監測量穩定度

## MCP 工具對應

- 目前 `ansys-unified-mcp` 尚未提供專用 `cfx_*` MCP 工具。
- 請透過本技能的 [cfx_solver_runner.py](scripts/cfx_solver_runner.py)、PyCFX API 或本機 `cfx5solve` 執行。

## 參考文件與腳本路由

| 檔案 | 說明 |
|---|---|
| [ccl_scripting_guide.md](references/ccl_scripting_guide.md) | CCL 階層語法、方括號單位規範、CEL 表達式與批次覆蓋指令 |
| [turbomachinery_best_practices.md](references/turbomachinery_best_practices.md) | 動靜交界面比較、$y^+$ 網格、Physical Timescale 與多重收斂準則 |
| [official_examples.md](references/official_examples.md) | PyCFX 靜態混合器與 PyTurboGrid 多葉排官方範例與驗收條件 |
| [official_practical_workflow.md](references/official_practical_workflow.md) | PyCFX `PreProcessing` / `Solver` / `PostProcessing` 實作片段 |
| [cfx_solver_runner.py](scripts/cfx_solver_runner.py) | 組裝與驗證 `cfx5solve` 指令、偵測環境並輸出合法 JSON（支援 `--dry-run`） |

## 自動化預檢範例

```bash
python agents/skills/fluids-cfd/ansys-cfx/scripts/cfx_solver_runner.py \
  --def-file pump.def --double-precision --partitions 4 --dry-run
```

## API 查詢與禁止事項 (Don'ts)

- 撰寫腳本前先查核 `ansys.cfx.core` API 與 CCL 關鍵字拼法。
- 禁止在 CCL 中省略物理量方括號單位（如 `[m s^-1]`, `[Pa]`, `[K]`）。
- 禁止僅憑 RMS 殘差 `< 1e-4` 即判定收斂，必須同時檢查 Imbalance `< 1%` 與監測量平坦度。
- 禁止將初場用 `Upwind` 結果直接當作最終渦輪效率或總壓損失數據。
- 禁止以 `Frozen Rotor` 結果直接替代多級 `Stage` 周向平均或 `Transient` 脈動分析。
