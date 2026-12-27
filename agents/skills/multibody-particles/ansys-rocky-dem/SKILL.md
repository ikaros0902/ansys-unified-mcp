---
name: ansys-rocky-dem
description: Configure particle simulations and CFD-DEM coupling in ANSYS Rocky. Use for particle shapes, breakage, wear, and deposition analysis. Requires ANSYS Rocky.
---

# ansys-rocky-dem：離散元顆粒模擬與 CFD-DEM 耦合

本技能涵蓋 **ANSYS Rocky** 離散元法（DEM）非球形顆粒建模、破碎/磨損模型、GPU 加速時間步控制與 **Fluent–Rocky CFD-DEM** 雙向耦合。

## 核心工作流

1. 確認求解器環境與單位制（`SI`），匯入邊界幾何（進料斗、輸送帶、滾筒、篩板）。
2. 定義真實顆粒形狀（多面體 Polyhedron、纖維 Fiber、圓柱、自訂 CAD 或球體）與粒徑分佈（PSD）。
3. 設定顆粒–顆粒與顆粒–壁面接觸參數（恢復係數、靜/動摩擦係數、滾動阻力、黏結力模型）。
4. 依需求啟用破碎模型（Ab-T10 / Tavares）、壁面磨損（Archard）或 CFD-DEM 耦合（1-Way / 2-Way）。
5. 依據 Rayleigh 時間步長原則與 GPU 記憶體限制配置求解器與輸出頻率。
6. 檢核質量守恆、能量耗散、顆粒偏析（Segregation）與邊界磨損深度分佈。

## 參考手冊與腳本導讀

| 主題與用途 | 對應檔案 |
| :--- | :--- |
| 多面體/纖維顆粒形狀定義、PSD、接觸力學模型與破碎/磨損設定 | [particle_shape_definition.md](references/particle_shape_definition.md) |
| Fluent–Rocky 1-Way / 2-Way CFD-DEM 耦合、曳力模型與時間步同步 | [cfd_dem_coupling_guide.md](references/cfd_dem_coupling_guide.md) |
| 顆粒進料流率、單顆粒質量與 Rayleigh 時間步預檢 CLI（支援 `--dry-run`） | [rocky_particle_injector.py](scripts/rocky_particle_injector.py) |

## 真實 MCP 工具對應 (`ansys-unified-mcp`)

| MCP 工具名稱 | 功能說明 |
| :--- | :--- |
| `rocky_check_connection` | 檢查本機 ANSYS Rocky DEM 求解器可用性 |
| `rocky_solve` | 求解離散元顆粒自由落下、碰撞與堆積能量耗散 |

## 關鍵禁止事項 (Critical Don'ts)

- 嚴禁在未確認粒徑與楊氏模數比例前直接套用預設時間步長，避免顆粒數值爆炸飛出計算域。
- 嚴禁在 2-Way CFD-DEM 耦合時忽略固體體積分率（Volume Fraction）限制或隨意使用過細 CFD 網格（建議 `Delta_x >= 3 * d_p`）。
- 嚴禁將粗糙碎石或長纖物料簡化為無滾動阻力的純球體，導致休止角（Angle of Repose）嚴重失真。
- 嚴禁未檢查進出口質量平衡（Mass Balance）與能量耗散收斂即採信磨損或流率結論。
