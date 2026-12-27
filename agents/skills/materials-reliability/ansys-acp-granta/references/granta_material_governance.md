# Granta MI 材料治理、溫度退化與法規合規參考

本手冊說明 ANSYS Granta MI 企業材料資料庫治理、PyGranta API 整合方式、材料屬性隨溫度退化模型，以及對應 `ansys-unified-mcp` 的 `granta_*` 工具流程。

## 1. Granta MI 材料資料治理原則

- **單一真實來源（Single Source of Truth）**：設計部門、CAE 團隊與採購端應共用受版本控管的 Granta MI 核準牌號，避免手動輸入散落於各別 `.wbpj` 或試算表。
- **追溯性（Traceability）**：每個 CAE 材料指派需記錄 `material_id`、資料庫版本、測試標準（如 ASTM / ISO）與核準狀態（Approved / Restricted / Deprecated）。
- **屬性完整性檢查**：結構熱耦合分析前，必須確認彈性模數 `E(T)`、降伏強度 `Sy(T)`、熱膨脹係數 `CTE(T)` 與熱傳導係數 `k(T)` 在工作溫度區間內無缺漏或外插失真。
- **BOM 材料映射**：大型裝配體可用 `mechanical_assign_materials_from_bom` 搭配 Granta MI 核準清單批次指派材料，降低人為漏設風險。

## 2. 環境與法規合規檢查（Compliance）

| 法規框架 | 管制重點 | CAE / 選材階段檢核項目 |
| :--- | :--- | :--- |
| **RoHS** | 電機電子設備有害物質（Pb, Hg, Cd, Cr6+, PBB, PBDE 等） | 確認焊料、塗層與塑膠阻燃劑是否低於限值或具合法豁免 |
| **REACH (SVHC)** | 歐盟高度關切物質清單 | 追蹤表面處理、密封材與複合樹脂固化劑是否含 SVHC |
| **Conflict Minerals** | 錫、鉭、鎢、金（3TG）來源追溯 | 連接器與電子封裝材料需保留供應鏈合規聲明 |
| **LCA / 碳足跡** | 搖籃到大門（Cradle-to-Gate）CO2e 與可回收性 | 比較替代金屬、再生塑膠與碳纖維方案之隱含碳排放 |

## 3. PyGranta (`ansys.grantami`) 查詢範例

```python
# 透過 PyGranta BoM Analytics 或 RecordLists 查詢核準材料
from ansys.grantami.recordlists import Connection

client = Connection("https://granta.example.internal/mi_servicelayer").with_autologon().connect()
# 取得已核準的材料清單或記錄，實際端點與 API 依伺服器版本而定
lists = client.get_all_lists()
for rec_list in lists:
    print(rec_list.name, rec_list.identifier)
```

> 註：`ansys-grantami-recordlists`、`ansys-grantami-bomanalytics`、`ansys-grantami-dataflow-extensions` 為獨立子套件；無企業伺服器授權時，改用下方 MCP 工具之內建分析降級模式。

## 4. `ansys-unified-mcp` 工具調用與溫度退化檢核

1. **連線確認**：先呼叫 `granta_check_connection()` 確認本機或遠端服務狀態與後端模式。
2. **關鍵字檢索**：呼叫 `granta_search_material(query_name="aluminum", category="metal", dry_run=False)` 取得候選材料清單與基礎物性。
3. **法規合規**：呼叫 `granta_evaluate_compliance(material_id="structural_steel", regulation="RoHS")` 檢查 RoHS / REACH / Conflict_Minerals 狀態。
4. **溫度退化評估**：呼叫 `granta_get_temperature_curve(material_id="structural_steel", temperature_c=250.0, property_name="youngs_modulus_gpa")` 取得折減係數與工作溫度物性。

## 5. 驗收標準與常見陷阱

- **禁止盲目外插**：超過資料庫實驗溫度上限時，不得直接以線性外插用於疲勞或潛變壽命計算。
- **單位與狀態確認**：核對熱處理狀態（如 `Al 6061-T6` vs `Al 6061-O`），兩者降伏強度差異可達數倍。
- **合規狀態區分**：區分「通過（Compliant）」、「條件式豁免（Exempted）」與「無資料（Unknown）」，嚴禁將 `Unknown` 當作合規。
