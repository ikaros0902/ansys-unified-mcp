---
name: ansys-q3d-siwave
description: Configure ANSYS Q3D Extractor and SIwave PCB simulations. Use for RLCG parasitic extraction, ECAD validation, PDN impedance, and DC IR drop. Requires PyAEDT and local AEDT.
---

# ANSYS Q3D Extractor / SIwave：寄生參數與電源完整性模擬

專責處理 PCB 與 IC 封裝之 ECAD 疊層驗證、準靜態 RLCG 寄生矩陣萃取（Q3D）、直流壓降（DC IR Drop）與 PDN 阻抗分析（SIwave）。

## 適用情境

- 匯入 ODB++、IPC-2581、Allegro `.brd` 或 `.aedb` 並核對疊層與 Net 類別
- 在 Q3D Extractor 萃取焊球、鍵合線、連接器或短微帶線之 RLCG 矩陣
- 在 SIwave 評估整板電源銅皮 DC IR Drop、電流密度與過孔熱點

## 核心工作流

1. 驗證 ECAD 檔案格式、銅厚單位（`oz` 轉 `um`）、介電 `Dk/Df` 與工作溫度銅電導率
2. 分類 `Power`、`Ground` 與 `Signal` 網路並確認參考地連通性
3. **Q3D 路徑**：確認結構長度 `< lambda_g / 10`，指派 Source/Sink 並求解 CG、DC RL 與 AC RL
4. **SIwave 路徑**：指定 VRM 電壓源與 IC Load 電流槽，求解 DC IR Drop 與電流密度
5. 檢查矩陣對稱/正定性、IR Drop 百分比（`<= 2%–5%`）與過孔電流上限
6. 視需求匯出 Touchstone / SPICE 等價模型，或串接 Icepak 進行電熱耦合

## MCP 工具對應

| `ansys-unified-mcp` 工具 | 用途 |
|---|---|
| `aedt_check_connection` | 檢查本機 AEDT 安裝與求解器狀態 |
| `aedt_extract_rlcg` | 萃取微帶線 RLCG 寄生參數與特性阻抗（支援 `dry_run=True`） |

> 註：SIwave 整板 DC IR Drop 尚無獨立 MCP 封裝工具，請透過 PyEDB / SIwave CLI 執行。

## 參考文件與腳本路由

| 檔案 | 說明 |
|---|---|
| [rlcg_extraction_rules.md](references/rlcg_extraction_rules.md) | 準靜態頻率上限、Source/Sink 設定、趨膚深度與矩陣驗證 |
| [siwave_pi_ir_drop.md](references/siwave_pi_ir_drop.md) | ECAD 匯入檢核、DC IR Drop、PDN 目標阻抗與電熱耦合 |
| [ecad_import_validator.py](scripts/ecad_import_validator.py) | 驗證 ECAD 副檔名與 PyAEDT/PyEDB 環境並輸出合法 JSON（支援 `--dry-run`） |

## 自動化預檢範例

```bash
python agents/skills/electromagnetics/ansys-q3d-siwave/scripts/ecad_import_validator.py \
  --ecad-file board_sample.aedb --dry-run
```

## API 查詢與禁止事項 (Don'ts)

- 撰寫腳本前先查核 `ansys.aedt.core.Q3d` 與 `Edb` API 簽名。
- 禁止在結構長度超過 $\lambda_g / 10$ 時仍採用 Q3D 準靜態求解（須改用 HFSS）。
- 禁止在未指派成對 Source/Sink 的情況下萃取 AC/DC 電感矩陣。
- 禁止在 SIwave DC IR Drop 中使用室溫銅電導率忽略高溫（如 `85 degC`）壓降惡化。
- 禁止在未檢查負電感或矩陣非對稱前直接匯出 SPICE/Touchstone 模型。
