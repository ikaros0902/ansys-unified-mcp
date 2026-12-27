---
name: ansys-hfss
description: Configure ANSYS HFSS high-frequency electromagnetic simulations. Use for S-parameters, antennas, waveguides, RCS, and RF ports. Requires PyAEDT and local AEDT.
---

# ANSYS HFSS：高頻全波電磁與天線模擬

專責處理高頻全波電磁場、微帶與陣列天線、波導元件、雷達截面積（RCS）及射頻封裝互連分析。

## 適用情境

- 設計微帶貼片天線、波導轉接頭與高頻濾波器並計算 $S_{11}/S_{21}$
- 評估遠場輻射場型、增益、副瓣與天線間耦合隔離度
- 執行高頻封裝/連接器寬頻 S 參數萃取並驗證被動性與因果性

## 核心工作流

1. 建立 3D 電磁幾何與基板堆疊（單位明確設為 `mm` 或 `mil`）
2. 指派介電常數 $\varepsilon_r$、損耗角正切 $\tan\delta$ 與導體表面粗糙度
3. 設定激勵埠（Wave Port / Lumped Port）與 Integration Line 參考極化方向
4. 配置輻射邊界（Radiation / PML / FE-BI），確保距輻射體至少 $\lambda_0/4$（Radiation）
5. 設定求解頻率、`MaxDeltaS`（`0.005–0.02`）與 `MinimumConvergedPasses >= 2`
6. 執行頻率掃描（Interpolating / Fast / Discrete）並檢核收斂表與遠場指標

## MCP 工具對應

| `ansys-unified-mcp` 工具 | 用途 |
|---|---|
| `aedt_check_connection` | 檢查本機 AEDT 安裝與求解器狀態 |
| `aedt_solve_hfss` | 求解微帶貼片天線共振頻率、$S_{11}$ 與頻寬（支援 `dry_run=True`） |

## 參考文件與腳本路由

| 檔案 | 說明 |
|---|---|
| [adaptive_meshing_convergence.md](references/adaptive_meshing_convergence.md) | 求解頻率選擇、$\Delta S$ 收斂準則、$\lambda$ 網格與掃頻比較 |
| [port_setup_guidelines.md](references/port_setup_guidelines.md) | Wave/Lumped Port 尺寸、Integration Line 與輻射邊界準則 |
| [official_practical_workflow.md](references/official_practical_workflow.md) | PyAEDT HFSS 波導與頻率掃描官方實作片段 |
| [hfss_project_setup.py](scripts/hfss_project_setup.py) | 驗證 HFSS 參數、計算 $\lambda_0/4$ 氣域並輸出合法 JSON（支援 `--dry-run`） |

## 自動化預檢範例

```bash
python agents/skills/electromagnetics/ansys-hfss/scripts/hfss_project_setup.py \
  --project patch_2p4g --freq-ghz 2.4 --delta-s 0.01 --dry-run
```

## API 查詢與禁止事項 (Don'ts)

- 撰寫 PyAEDT 腳本前先查核 `ansys.aedt.core.Hfss` API 簽名，勿猜測舊版屬性名稱。
- 禁止將 Wave Port 置於求解域內部且未加 PEC Back Cap。
- 禁止在未指定 Integration Line 下比較多埠相位或執行差分對去嵌入。
- 禁止只執行 1 次 Adaptive Pass 或忽略 `MinimumConvergedPasses` 即採信 S 參數。
- 禁止跳過頻段最高頻的網格波長檢核（$\text{MaxLength} \le \lambda_g / 10$）。
