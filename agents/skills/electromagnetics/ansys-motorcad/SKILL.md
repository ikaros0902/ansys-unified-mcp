---
name: ansys-motorcad
description: Configure ANSYS Motor-CAD electromagnetic and thermal motor studies. Use for PMSM efficiency maps, LPTN thermal sizing, and duty cycles. Requires PyMotorCAD and local Motor-CAD.
---

# ANSYS Motor-CAD：電機多物理快速設計與熱路分析

專責處理永磁同步馬達（PMSM）等旋轉電機之電磁效率地圖（EMag / Lab）、集總參數熱路（LPTN）與駕駛循環溫升評估。

## 適用情境

- 快速產生牽引電機轉矩-轉速（Torque-Speed）效率地圖與弱磁包絡線
- 建立水冷套、油冷噴淋或自然風冷之 LPTN 等效熱路模型並評估熱點溫升
- 篩選槽極拓撲、絕緣等級與冷卻流量，再匯出關鍵工況至 Maxwell 複核

## 核心工作流

1. 設定電機拓撲參數、直流母線電壓、最大相電流與最高轉速
2. 定義繞組與磁鋼參考溫度，啟動 Lab 效率地圖計算（MTPA + 弱磁控制）
3. 核對高效率區間面積比例及機械摩擦/風阻損耗假設
4. 設定槽絕緣、浸漆良率、定子-機殼間隙熱阻與冷卻道進口溫度/流量
5. 執行 EMag–Thermal 雙向耦合迭代，直至繞組最高溫度變化 `< 1.0 degC`
6. 針對基速、最高效率與最高轉速點匯出至 Maxwell 交叉驗證（容差 `<= 5%`）

## MCP 工具對應

| `ansys-unified-mcp` 工具 | 用途 |
|---|---|
| `motorcad_check_connection` | 檢查本機 Motor-CAD 安裝與可用性 |
| `motorcad_solve_efficiency_point` | 計算單一工況反電動勢、銅損與電磁效率（支援 `dry_run=True`） |

## 參考文件與腳本路由

| 檔案 | 說明 |
|---|---|
| [efficiency_map_generation.md](references/efficiency_map_generation.md) | 效率地圖輸入參數、MTPA/弱磁電壓圓檢核與 PyMotorCAD Lab 流程 |
| [lptn_thermal_modeling.md](references/lptn_thermal_modeling.md) | LPTN 關鍵熱阻介面、絕緣/磁鋼溫升門檻與雙向電磁-熱耦合 |
| [motorcad_duty_cycle_eval.py](scripts/motorcad_duty_cycle_eval.py) | 計算額定轉矩、弱磁比與最高電氣頻率並輸出合法 JSON（支援 `--dry-run`） |

## 自動化預檢範例

```bash
python agents/skills/electromagnetics/ansys-motorcad/scripts/motorcad_duty_cycle_eval.py \
  --rated-power-kw 150 --base-rpm 4500 --max-rpm 16000 --dry-run
```

## API 查詢與禁止事項 (Don'ts)

- 撰寫腳本前先查核 `ansys.motorcad.core.MotorCAD` 變數名稱與單位。
- 禁止忽略定子-機殼接觸間隙與槽內浸漆良率，直接以理想接觸低估繞組熱點。
- 禁止在高速（> 10,000 rpm）效率地圖中省略風阻與軸承摩擦損耗。
- 禁止未檢查磁鋼最高工作溫度與弱磁反向場即宣稱無不可逆去磁風險。
- 禁止直接將 LPTN 結果替代 3D CFD 局部油冷噴淋對流係數標定。
