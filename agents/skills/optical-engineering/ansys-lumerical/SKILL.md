---
name: ansys-lumerical
description: Automate Ansys Lumerical FDTD and MODE waveguide simulations. Use for Lumapi scripts, effective index checks, and photonic inverse design workflows. Requires Python 3 and optional Lumerical 2023 R2 or newer.
---

# Ansys Lumerical 光子學與波導模擬

本技能規範 Ansys Lumerical FDTD / MODE / DEVICE / INTERCONNECT 的自動化與雙軌基準流程。支援透過 `ansys-unified-mcp` 的 `optics_*` 工具計算波導 TE0 有效折射率與侷限因子。

## 核心工作流

1. **環境連線檢查**：呼叫 `optics_check_connection` 確認本機 Lumerical / 光學求解器可用狀態。
2. **查詢 API 與字典**：呼叫 `api_search(product='lumerical')` 與 `ans_get_knowledge_dictionary(product='lumerical')` 核對 Lumapi 與 LSL 指令支援範圍。
3. **執行波導基準求解**：呼叫 `optics_solve_lumerical_waveguide` 計算對稱平板波導 TE0 本徵值、有效折射率 `n_eff` 與侷限因子（可先設 `dry_run=True`）。
4. **腳本驗證與基準驗收**：對 Lumapi 腳本執行 `api_validate_script`，並執行 `scripts/verify_lumerical_baseline.py --dry-run` 驗證解析基準（Exit Code 0）。

## 真實 MCP 工具與介面路由

| 需求類型 | MCP 工具 / API | 說明 |
| :--- | :--- | :--- |
| 光學求解器檢查 | `optics_check_connection` | 檢查本機 Lumerical / Zemax / Speos 求解器可用狀態 |
| 平板波導 TE0 求解 | `optics_solve_lumerical_waveguide` | 計算 TE0 本徵值、有效折射率與光場侷限因子（支援 `dry_run`） |
| API 與知識檢索 | `api_search`, `ans_get_knowledge_dictionary` | 檢索 Lumapi、Lumopt、Interop Server 與 Slurm 文件 |
| 腳本靜態檢查 | `api_validate_script` | 靜態驗證 Python / Lumapi 腳本 |

## 參考文件與腳本路由

| 檔案 | 用途 |
| :--- | :--- |
| [api_and_workflows.md](references/api_and_workflows.md) | 知識字典摘錄：Lumapi Session、LSL 命令、Lumopt 與 lumslurm |
| [engineering_checklist.md](references/engineering_checklist.md) | 網格收斂與 PML 邊界、Lumapi 資料轉換與 Interop Server 安全檢核 |
| [verify_lumerical_baseline.py](scripts/verify_lumerical_baseline.py) | 環境預檢與平板波導 TE0 有效折射率 JSON 基準腳本（支援 `--help` / `--dry-run`） |

## 工程 Don'ts

- **勿對 `fdtd.set()` 使用 keyword arguments**：官方文件明載非建構子命令須傳 positional arguments，例如 `fdtd.set("x span", 1e-6)`。
- **勿刪除 `getresult()` 回傳 dict 中的 `Lumerical_dataset` 鍵**：刪除後會破壞回傳 Lumerical workspace 時的資料結構 round-trip。
- **勿將 `n_core <= n_clad` 帶入全反射波導公式**：折射率導引波導必須滿足 `n_core > n_clad` 且波長與厚度為正值。
- **勿於 2025 R2.4 前將 Interop Server 暴露於未受信任網路**：舊版 Interop Server 無用戶端認證，遠端指令具啟動者權限。
- **勿把早期 `lumopt.readthedocs.io` 當成內建版本規格**：須以隨 Lumerical 安裝包附帶的 bundled Lumopt 範例與 API 為準。
