---
name: ansys-system-coupling
description: Configure two-way co-simulation in ANSYS System Coupling. Use for FSI, CHT, interface mapping, and Aitken convergence. Requires System Coupling or PySystemCoupling.
---

# ansys-system-coupling：雙向多物理場協同耦合 (SyC)

本技能涵蓋 **ANSYS System Coupling (SyC)** 跨求解器雙向耦合建模，包括流固耦合（**FSI**：Fluent/CFX ↔ Mechanical）與共軛熱傳（**CHT**），涵蓋介面映射、欠鬆弛與 Aitken 動態收斂加速。

## 核心工作流

1. 確認參與求解器（Fluent、CFX、Mechanical、MAPDL）之單位制與介面座標系完全一致。
2. 於各參與求解器端定義耦合交界面（Fluid-Solid Interface）命名選集。
3. 在 System Coupling 中建立 `coupling_interface` 並配對雙向 `data_transfer`（Force/Displacement 或 Heat Rate/Temperature）。
4. 選擇守恆映射（Conservative：力、熱流率）與輪廓保留映射（Profile-Preserving：位移、溫度）。
5. 配置隱式固定點耦合迭代、欠鬆弛因子或 Aitken 動態加速，設定介面收斂殘差（預設 `0.01`）。
6. 監控映射覆蓋率（`>= 99%`）、總力/總熱量守恆誤差與每個時間步的耦合收斂狀態。

## 參考手冊與腳本導讀

| 主題與用途 | 對應檔案 |
| :--- | :--- |
| FSI 雙向映射演算法、動網格穩定性、Aitken 加速與 Added-Mass 效應 | [fsi_mapping_convergence.md](references/fsi_mapping_convergence.md) |
| CHT 共軛熱傳交界面熱阻平衡、熱流率守恆與雙向收斂準則 | [cht_thermal_transfers.md](references/cht_thermal_transfers.md) |
| 官方 PySystemCoupling FSI 範例與驗收步驟 | [official_examples.md](references/official_examples.md) |
| 耦合介面配對與映射演算法預檢 CLI（支援 `--dry-run` JSON 輸出） | [syc_participant_validator.py](scripts/syc_participant_validator.py) |

## 真實 MCP 工具對應 (`ansys-unified-mcp`)

| MCP 工具名稱 | 功能說明 |
| :--- | :--- |
| `systems_check_connection` | 檢查本機 System Coupling 與 TwinAI 求解器可用性 |
| `systems_solve_coupling_cht` | 求解雙向共軛熱傳（CHT）耦合與 Aitken 動態鬆弛加速 |

## 關鍵禁止事項 (Critical Don'ts)

- 嚴禁對力（Force）或熱流率（Heat Rate）使用非守恆內插，必須使用 Conservative 映射以確保能量與動量守恆。
- 嚴禁忽略交界面未映射節點比例警告；未映射覆蓋率過低會造成局部受力或熱流遺失。
- 嚴禁在強耦合高附加質量比（如輕質薄膜於不可壓縮液體中）FSI 問題省略欠鬆弛或動態加速，否則極易發散。
- 嚴禁混用不同參考溫度、壓力基準或幾何單位制（m vs mm）於耦合兩端參與者。
