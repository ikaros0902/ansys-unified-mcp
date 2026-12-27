---
name: ansys-acp-granta
description: Model composite layups in ACP and query materials in Granta MI. Use for ply stackups, failure criteria, and compliance checks. Requires ANSYS ACP or PyGranta.
---

# ansys-acp-granta：複材鋪層與 Granta MI 材料治理

本技能整合 **ANSYS Composite PrepPost (ACP)** 複材鋪層分析與 **Granta MI** 企業材料資料庫管理。
無本機授權時，可透過 `ansys-unified-mcp` 的 `granta_*` 工具執行材料查詢、溫度退化與法規合規評估。

## 核心工作流

1. 透過 Granta MI 查詢核準材料牌號、溫度退化曲線與環保法規（RoHS / REACH）狀態。
2. 確認單位制一致性（`SI` 或 `N-mm-s`），並建立正交異性單層板（Orthotropic UD / Woven）材料卡。
3. 在 ACP (Pre) 定義幾何鋪層方向（Rosettes、Oriented Selection Sets）與鋪層堆疊序列。
4. 執行覆蓋模擬（Draping Simulation），檢查纖維剪切角變形與起皺風險。
5. 將多層殼或實體複材網格傳遞至 Mechanical 求解，於 ACP (Post) 評估 Tsai-Wu、Puck 或 Hashin 失效準則。

## 參考手冊與腳本導讀

| 主題與用途 | 對應檔案 |
| :--- | :--- |
| ACP 複合材料失效準則（Tsai-Wu / Hashin / Puck / LaRC04）、鋪層與覆蓋檢核 | [failure_criteria_composites.md](references/failure_criteria_composites.md) |
| Granta MI 材料治理、PyGranta RecordLists API、溫度退化與 RoHS/REACH 合規 | [granta_material_governance.md](references/granta_material_governance.md) |
| 鋪層序列生成與對稱性 / 平衡性預檢 CLI（支援 `--dry-run` JSON 輸出） | [ply_stackup_generator.py](scripts/ply_stackup_generator.py) |

## 真實 MCP 工具對應 (`ansys-unified-mcp`)

| MCP 工具名稱 | 功能說明 |
| :--- | :--- |
| `granta_check_connection` | 檢查 Granta MI 服務與資料庫連線狀態 |
| `granta_search_material` | 依關鍵字與類別（`all`/`metal`/`composite`/`plastic`）檢索材料 |
| `granta_evaluate_compliance` | 評估材料對 `RoHS`、`REACH`、`Conflict_Minerals` 的合規性 |
| `granta_get_temperature_curve` | 計算指定溫度下材料物性退化與折減係數 |

> ACP 鋪層建立與失效分析目前無獨立 `acp_*` MCP 工具，請透過 `pyansys-acp`（`ansys.acp.core`）或 Mechanical / Workbench 橋接工具（如 `mechanical_assign_materials_from_bom`）執行。

## 關鍵禁止事項 (Critical Don'ts)

- 嚴禁未確認材料方向座標系（Rosette 與纖維 0° 軸）即建立鋪層堆疊。
- 嚴禁混用不同單位制（如 MPa 與 Pa、mm 與 m）載入正交異性彈性模數與強度極限。
- 嚴禁只看最大應力準則判定層合板安全，必須併查層間剝離（ILSS / Delamination）與基體開裂（Puck / Hashin）。
- 嚴禁將未通過 Granta MI 合規審核或無溫度修正的常溫物性直接用於高溫 / 認證工況。
