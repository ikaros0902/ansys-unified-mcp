---
name: ansys-maxwell
description: Configure ANSYS Maxwell low-frequency electromagnetic simulations. Use for motors, actuators, transformers, core loss, and transient torque. Requires PyAEDT and local AEDT.
---

# ANSYS Maxwell：低頻電磁場與電機瞬態模擬

專責處理 2D/3D 靜磁場、渦流場、靜電場與旋轉電機瞬態電磁模擬，包含鐵損分離、齒槽轉矩與反電動勢評估。

## 適用情境

- 建立永磁同步馬達（PMSM）、BLDC 或感應電機之週期對稱瞬態模型
- 計算鐵芯矽鋼片磁滯/渦流/異常鐵損（Bertotti 三項式模型）與磁鋼渦流損耗
- 評估電磁鐵/致動器吸力、電感矩陣與變壓器漏磁

## 核心工作流

1. 利用槽極數 GCD 建立最小週期模型並設定 Master/Slave 邊界與真實疊長 `Model Depth`
2. 指派鐵心非線性 BH 曲線、疊片係數（Stacking Factor）與磁鋼去磁特性
3. 建立包覆所有運動件的 `Band` 運動域並於氣隙劃分 `3–4` 層環形網格
4. 設定 `Stranded` / `Solid` 繞組激勵與轉子初始對齊角（Initial Position）
5. 計算電氣週期 $T_e = 60 / (p \cdot \text{RPM})$，設定每週期 `50–180` 步並至少模擬 `2` 週期
6. 由穩態第 2 週期擷取平均轉矩、轉矩漣波、反電動勢 THD 與各部件鐵損

## MCP 工具對應

| `ansys-unified-mcp` 工具 | 用途 |
|---|---|
| `aedt_check_connection` | 檢查本機 AEDT 安裝與求解器狀態 |
| `aedt_solve_maxwell` | 求解電磁鐵磁動勢、磁通與吸力（支援 `dry_run=True`） |

## 參考文件與腳本路由

| 檔案 | 說明 |
|---|---|
| [motor_transient_setup.md](references/motor_transient_setup.md) | 週期對稱邊界、Band 運動域、時間步長與轉矩漣波準則 |
| [iron_loss_calculation.md](references/iron_loss_calculation.md) | Bertotti 鐵損係數、BP 曲線單位核對、磁鋼渦流與銅損分離 |
| [official_practical_workflow.md](references/official_practical_workflow.md) | PyAEDT Maxwell 2D 靜電場官方實作片段與單位提醒 |
| [maxwell_setup_generator.py](scripts/maxwell_setup_generator.py) | 計算電氣頻率、瞬態步長與終止時間並輸出合法 JSON（支援 `--dry-run`） |

## 自動化預檢範例

```bash
python agents/skills/electromagnetics/ansys-maxwell/scripts/maxwell_setup_generator.py \
  --motor-type pmsm --rpm 3000 --pole-pairs 4 --steps-per-cycle 60 --dry-run
```

## API 查詢與禁止事項 (Don'ts)

- 撰寫腳本前先查核 `ansys.aedt.core.Maxwell2d` / `Maxwell3d` API 簽名。
- 禁止忽略 2D `Model Depth`（預設 `1 m` 將導致轉矩與磁通數量級錯誤）。
- 禁止混用 `W/kg` 與 `W/m^3` 鐵損曲線單位，或漏設疊片係數 `Stacking Factor`。
- 禁止將啟動第 1 個電氣週期的暫態峰值混入穩態鐵損與轉矩漣波統計。
- 禁止將靜電場範例設定直接當作磁靜態或瞬態電機驗證依據。
