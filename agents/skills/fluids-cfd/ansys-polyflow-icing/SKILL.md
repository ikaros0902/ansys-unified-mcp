---
name: ansys-polyflow-icing
description: Configure ANSYS Polyflow polymer processing and FENSAP-ICE icing simulations. Use for viscoelastic extrusion, die swell, droplet impingement, and ice accretion. Requires local ANSYS CFD tools.
---

# ANSYS Polyflow / FENSAP-ICE：高分子加工與飛行結冰模擬

專責處理兩大專用流體領域：Polyflow 非牛頓/黏彈性高分子擠出與吹塑成型，以及 FENSAP-ICE 飛行器大氣結冰（FENSAP / DROP3D / ICE3D）模擬。

## 適用情境

- **Polyflow**：高分子熔體擠出模頭脹大（Die Swell）、吹塑壁厚預測與黏彈性流動分析
- **FENSAP-ICE**：翼型/進氣道水滴撞擊極限（Collection Efficiency $\beta$）、霧凇/明冰形狀預測

## 核心工作流

### Polyflow（高分子加工）
1. 選擇黏度模型（`Power Law`、`Bird-Carreau`、`Cross`）或黏彈性本構（`PTT`、`Giesekus`）
2. 高 Weissenberg 數（$Wi > 1$）啟用 `Evolution` 參數演化法並搭配 EVSS / Log-Conformation
3. 定義自由表面邊界與網格自適應重劃（Optimesh / Method of Spines），檢核脹大比收斂

### FENSAP-ICE（飛行結冰）
1. 依 FAA Appendix C 條件設定 `LWC`、`MVD`、靜溫與自由流速度，判別霧凇或明冰型態
2. 於翼型前緣加密網格並控制邊界層首層高度 $y^+ \le 1$
3. 依序執行 `FENSAP`（流場）→ `DROP3D`（水滴收集率）→ `ICE3D`（冰形累積），必要時採多步 Multi-shot 更新

## MCP 工具對應

- 目前 `ansys-unified-mcp` 尚未提供專用 `polyflow_*` 或 `fensap_*` MCP 工具。
- 請透過本技能的 [icing_grid_importer.py](scripts/icing_grid_importer.py) 執行輸入預檢，並於本機 ANSYS 工作環境執行求解。

## 參考文件與腳本路由

| 檔案 | 說明 |
|---|---|
| [viscoelastic_models.md](references/viscoelastic_models.md) | GNF/黏彈性本構方程、Weissenberg 數演化收斂與 Die Swell 自由表面 |
| [icing_physics_setup.md](references/icing_physics_setup.md) | LWC/MVD/SAT 參數、霧凇/明冰判別與 FENSAP-DROP3D-ICE3D 工作流 |
| [icing_grid_importer.py](scripts/icing_grid_importer.py) | 驗證 Polyflow 或 FENSAP-ICE 參數、預判冰型並輸出合法 JSON（支援 `--dry-run`） |

## 自動化預檢範例

```bash
python agents/skills/fluids-cfd/ansys-polyflow-icing/scripts/icing_grid_importer.py \
  --mesh airfoil.cgns --mode icing --lwc-g-m3 0.6 --mvd-um 20 --static-temp-c -8 --dry-run
```

## API 查詢與禁止事項 (Don'ts)

- 禁止將 Polyflow 高分子黏彈性模型與 FENSAP-ICE 大氣結冰設定混為同一求解物理場。
- 禁止在高 $Wi$ 數黏彈性流場中省略 `Evolution` 漸進收斂直接硬解。
- 禁止將 `Oldroyd-B` 視為工業高伸長率熔體擠出的可靠預測模型（優先改用 `PTT`）。
- 禁止在 FENSAP-ICE 明冰工況下放寬前緣壁面網格至 $y^+ > 1$（對流換熱係數會失真）。
- 禁止對大厚度結冰省略 Multi-shot 網格更新而只做單次線性外推。
