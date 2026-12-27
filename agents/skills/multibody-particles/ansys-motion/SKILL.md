---
name: ansys-motion
description: Model rigid and flexible multibody systems in ANSYS Motion. Use for joints, bushings, gear contacts, and modal stress recovery. Requires ANSYS Motion or Mechanical.
---

# ansys-motion：多體動力學 (MBD) 建模與接觸分析

本技能涵蓋 **ANSYS Motion** 剛柔耦合多體動力學建模、運動副拓撲、齒輪嚙合接觸、模態柔性體與動態應力恢復。

## 核心工作流

1. 建立剛體與柔性體子系統拓撲，確認全域重力方向與各部件質量慣性矩。
2. 定義運動副與連接件（Revolute、Translational、Spherical、Fixed、Bushing），檢查機構自由度（DOF）。
3. 依據零件變形程度選擇剛體（Rigid）、模態柔性體（Modal Flex / CMS）或完整非線性柔性體（FFlex）。
4. 建立齒輪嚙合與曲面接觸（Surface-to-Surface Contact），設定法向剛度、阻尼與摩擦係數。
5. 配置驅動器、扭矩/載荷函數與暫態積分參數，執行求解並檢查多餘約束（Redundant Constraints）。
6. 提取鉸鏈反力、接觸力、傳動誤差與柔性體模態應力歷程。

## 參考手冊與腳本導讀

| 主題與用途 | 對應檔案 |
| :--- | :--- |
| 剛體、模態柔性體（CMS/MNF）與 FFlex 彈性體配方、阻尼與應力恢復 | [flexible_body_formulations.md](references/flexible_body_formulations.md) |
| 齒輪嚙合接觸剛度、側隙、摩擦、傳動誤差與動態載荷檢核 | [gear_contact_mechanisms.md](references/gear_contact_mechanisms.md) |
| 運動副與自由度（DOF）拓撲預檢 CLI（支援 `--dry-run` JSON 輸出） | [motion_joint_builder.py](scripts/motion_joint_builder.py) |

## 真實 MCP 工具對應 (`ansys-unified-mcp`)

目前 `ansys-unified-mcp` 無獨立 `motion_*` 產品工具，請透過 Mechanical 橋接工具搭配腳本執行：

| MCP 工具名稱 | 功能說明 |
| :--- | :--- |
| `mechanical_check_connection` | 檢查本機 ANSYS Mechanical / Motion 宿主連線狀態 |
| `mechanical_create_joints_from_groups` | 由群組快速建立機構運動副 |
| `mechanical_convert_part_to_point_mass` | 將非關鍵剛性元件簡化為集中質量 |
| `mechanical_setup_and_solve_modal` | 建立並求解模態分析以供 CMS 柔性體縮減參考 |
| `mechanical_run_script` | 執行全英文 ASCII 註解的 ACT / Python Motion 自動化腳本 |

## 關鍵禁止事項 (Critical Don'ts)

- 嚴禁忽略 Grübler / Kutzbach 自由度檢查與多餘約束警告，避免鉸鏈反力出現數值尖峰或奇異矩陣。
- 嚴禁在未確認剛體質量與慣性矩張量（單位制一致）前啟動暫態求解。
- 嚴禁對高頻齒輪嚙合衝擊使用過大固定時間步長，應依嚙合頻率與接觸穿透容差限制最大步長。
- 嚴禁對大型非線性柔性體（FFlex）未先以剛體 / 模態柔性體驗證機構運動即直接全模型求解。
