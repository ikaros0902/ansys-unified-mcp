---
name: ansys-twin-scade
description: Build digital twin ROMs in Twin Builder and safety logic in SCADE. Use for FMU export, Modelica, DO-178C, and ISO 26262 workflows. Requires Twin Builder or SCADE.
---

# ansys-twin-scade：數位孿生降階模型 (Twin Builder) 與安全關鍵軟體 (SCADE)

本技能整合兩條系統工程主線：**ANSYS Twin Builder / TwinAI** 降階模型（ROM）與 FMU 邊緣部署，以及 **ANSYS SCADE Suite / Scade One** 符合 **ISO 26262 / DO-178C** 的安全關鍵嵌入式控制軟體開發。

## 核心工作流

### 軌道 A：Twin Builder / TwinAI 數位孿生與 ROM
1. 由高保真 3D 模擬（Mechanical / Fluent / Maxwell）執行實驗設計（DOE）並匯出訓練快照資料。
2. 以 SVD / POD 靜態降階或狀態空間動態降階建立 ROM，切分訓練集與獨立驗證集（確認相對誤差 `< 5%`）。
3. 在 Twin Builder 中透過 Modelica / VHDL-AMS 組裝 0D–1D 系統閉環模型。
4. 匯出為標準 FMI/FMU（2.0 / 3.0，Model Exchange 或 Co-Simulation），並執行 `modelDescription.xml` 結構檢核。

### 軌道 B：SCADE / Scade One 安全關鍵軟體
1. 依 V-Model 需求追蹤矩陣，在 SCADE 中以同步資料流語言（Lustre/Swan）建立控制狀態機。
2. 執行靜態型別檢查、形式化驗證（Design Verifier）與模型覆蓋率（MC/DC）測試。
3. 使用合格化程式碼產生器（Qualified Code Generator）產生 C99/MISRA-C 嵌入式程式碼。

## 參考手冊與腳本導讀

| 主題與用途 | 對應檔案 |
| :--- | :--- |
| Twin Builder / TwinAI 降階模型（POD/SVD/狀態空間 ROM）、誤差驗證與 FMU 導出 | [reduced_order_modeling.md](references/reduced_order_modeling.md) |
| SCADE Suite / Scade One 安全關鍵軟體標準（ISO 26262 / DO-178C / MISRA-C / MC/DC） | [scade_iso26262_standards.md](references/scade_iso26262_standards.md) |
| 官方 PyAnsys Scade One 範例與驗證步驟 | [official_examples.md](references/official_examples.md) |
| FMU 封裝檔（`.fmu` ZIP / `modelDescription.xml`）真實檢查 CLI（支援 `--dry-run`） | [fmu_export_tester.py](scripts/fmu_export_tester.py) |

## 真實 MCP 工具對應 (`ansys-unified-mcp`)

| MCP 工具名稱 | 功能說明 |
| :--- | :--- |
| `systems_check_connection` | 檢查本機 System Coupling 與 TwinAI 求解器可用性 |
| `systems_run_twin_rom` | 執行 ANSYS TwinAI 1D 狀態空間降階模型（ROM）步階響應模擬 |

> SCADE Suite / Scade One 目前無獨立 `scade_*` MCP 工具，請透過 `ansys.scadeone.core` 或 `ansys.scade.apitools` 執行。

## 關鍵禁止事項 (Critical Don'ts)

- 嚴禁使用訓練集誤差代表 ROM 精度，必須以未參與訓練的獨立驗證點評估最大相對誤差與 L2 誤差。
- 嚴禁將 FMI 輸出變數超過訓練參數邊界（Extrapolation）的預測結果直接當作安全保護邏輯依據。
- 嚴禁在 SCADE 安全關鍵模組中手動修改自動產生的合格化 C 程式碼，所有變更必須回到模型端並重新驗證。
- 嚴禁跳過 `modelDescription.xml` Schema、變數單位與 FMI 版本相容性檢查即部署 FMU 至 HiL/邊緣端。
