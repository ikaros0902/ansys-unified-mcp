# PySAM SysML2 (`ansys-sam-sysml2`)

> 來源文件：[`https://sysml2.docs.pyansys.com/version/stable/`](https://sysml2.docs.pyansys.com/version/stable/)（文件版本 `v 0.4.2`）

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PySAM SysML2（套件／模組：`ansys-sam-sysml2` / `ansys.sam.sysml2`）
- **文件版本**：`v 0.4.2`
- **適用 ANSYS 產品**：**Ansys System Architecture Modeler (SAM)**，亦相容於多數實作標準 SysML2 REST API 的伺服器。
- **ANSYS / Python 版本相容性**：已讀頁面未明列特定 ANSYS SAM 或 Python 版本上下限。

## 2. 核心依賴套件與安裝指令

```bash
python -m pip install ansys-sam-sysml2
```

- 已讀文件未獨立列出相依套件清單。

## 3. 最小可行程式碼範例 (MWE)

```python
from ansys.sam.sysml2 import AnsysSysML2APIConnector, SysML2ProjectManager
from ansys.sam.sysml2.tools import SysMLTools, Factory

connector = AnsysSysML2APIConnector(
    server_url="<SAM Server URL>",
    organization_id="<Orga ID>",
    token="<Token>",
    use_ssl=False,
)

project_manager = SysML2ProjectManager(connector=connector)

# Static approach (適合 IDE 與正式腳本)
project = project_manager.get_sysml_project("<Project ID>")
root = project.get_root_package()

# Dynamic approach (適合 Jupyter 互動探索)
# scripting_project = project_manager.get_scripting_project("<Project ID>")

# 批次寫入建議啟用 Transaction mode
project.start_transactional_mode()
factory = Factory(project, connector)
length_attr = factory.create_attribute_usage(
    declared_name="length",
    owner=root,
    expression="60 [cm]",
)
SysMLTools.parse_and_set_value(length_attr, "65 [cm]")
print(SysMLTools.serialize_expression(length_attr.get_value()))
project.stop_transactional_mode()
```

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

- **子套件結構 (`ansys.sam.sysml2`)**：`api`、`builder`、`classes`、`data_structures`、`diagrams`、`dto`、`exception`、`meta_model`、`observer`、`tools`；屬性 `__version__`。
- **連線與專案管理**：
  - `AnsysSysML2APIConnector(server_url=..., organization_id=..., token=..., use_ssl=...)` → 標準 SysML2 API connector；亦可直接呼叫 `get_projects()`、`get_project_by_id(project_id)`、`create_project(name, desc)`、`get_all_elements(project_id, **kwargs)`（`snake_case` 轉 `camelCase` 如 `includes_derived` → `includesDerived`）、`get_element_by_id(project_id, element_id)`、`get_root_elements(project_id)`、`execute_query(project_id, query)`、`create_commit(project_id, commit)`。
  - `SamApiConnector(server_url=..., token=..., use_ssl=...)`（**僅 Ansys SAM 伺服器支援**）：`get_diagrams_info(project_id)`、`get_single_diagram_info(project_id, diagram_id)`、`get_diagram_image_as_svg/png/jpeg(project_id, diagram_id)`、`get_all_diagram_image_from_project(project_id, file_format)`。
  - `SamDiagramDownloader(connector=sam_api_connector, project_id=project._id)`：`download_all_diagrams(path=..., file_format="svg", filename="<PackageName>_<FileFormat>_diagrams.zip")`、`download_diagram(diagram_id=..., path=..., file_format="svg")`。
  - `SysML2ProjectManager(connector=connector)`：
    - `get_projects() -> list[dict]` → 專案 dict 清單（含 `p['name']`、`p['@id']`）。
    - `get_scripting_project(project_id: str, resolve_standard_libraries=False, includes_derived=True, includes_inherited=True) -> Project` → Dynamic approach（註：快取專案直接回傳，`resolve_standard_libraries` 僅首次載入生效）。
    - `get_sysml_project(project_id: str, resolve_standard_libraries=False, includes_derived=True, includes_inherited=True) -> Project` → Static approach。
    - `create_scripting_project(name: str, description='Project description', resolve_standard_libraries=False, includes_derived=True, includes_inherited=True) -> Project`
    - `create_sysml_project(name: str, description='Project description', resolve_standard_libraries=False, includes_derived=True, includes_inherited=True) -> Project`
    - `update_project(project_id: str, name: str = None, description: str = None) -> dict`
    - `delete_project(project_id: str) -> dict`（**不可逆**）。
  - **`SysMLTools` 靜態工具方法（`ansys.sam.sysml2.tools.sysmltools.SysMLTools`）**：
    - `isinstance(element, element_type: str) -> bool`
    - `serialize_expression(value) -> str | None`
    - `get_element_visibility(element) -> VisibilityKind | None` / `set_element_visibility(element, visibility)`（寫入 owning membership；若無會拋 `AttributeError`）。
    - `parse_and_set_value(feature, expression: str)`
    - `resolve_feature_chaining(connection, end='source') -> Element | None`
    - `get_connector_ends(connection) -> tuple`
  - **認證取得方式（`information.html`）**：建議使用 **Personal Access Token (PAT)**（Account settings → Personal access tokens；舊版可透過 `/api/swagger-ui/index.html` 的 Personal Token API `POST` 產生，預設 30 天），亦可從瀏覽器 DevTools Network 的 `me`/`organizations`/`access-rights` 請求複製 temporary Bearer token（不含 `Bearer ` 前綴）。
- **讀取與解析 (`EObject` / `SysMLTools`)**：
  - `element.get("<name>")` → 回傳子元素或 `None`。
  - `feature.get_value()` → 回傳值元素（如 `LiteralInteger`、`OperatorExpression`）。
  - `SysMLTools.serialize_expression(value_el)` → 將 literal 或含單位/算術/參考/一元運算式轉為正規化文字（如 `'10 [kg]'`、`'5 + 5'`）。
  - `SysMLTools.resolve_feature_chaining(connection, "source"|"target")` → 解析連線端點的 feature chaining。
  - `SysMLTools.get_connector_ends(connection)` → 一次回傳 `(source, target)`（自動偵測 static/dynamic）。
- **寫入與交易模式 (`Factory` / `SysMLTools` / `Project`)**：
  - `feature.set_value(val)` → 僅寫入基本型別 literal（`bool` / `int` / `str` / `float`）。
  - `SysMLTools.parse_and_set_value(feature, expr_str)` → 送至 server 解析為運算式（支援單位如 `"10 [m]"`、算術 `"5 + 5"`、參考 `"baseValue * 3"`、布林 `"not true"`）。
  - `Factory(project, connector).create_<element_type>(declared_name=..., owner=..., value=...|expression=...)` → 建立新元素（例：`create_attribute_usage`）。
  - 移動元素：`new_container.owned_element.append(el)`（dynamic 為 `_owned_element`），會自動從原容器移除。
  - 刪除元素：`owned_element.remove(el)`（警告：若圖表引用該元素會顯示錯誤）。
  - `project.start_transactional_mode()` / `project.stop_transactional_mode()` → 批次寫入避免每次操作都觸發 server 更新。

## 5. 限制、已知坑點或與 IronPython/ACT/Workbench Journal 的差異

- **Dynamic vs Static 兩套記法**：兩者底層共用同一套 generated metamodel（`isinstance(el, PartUsage)` 皆成立），但 dynamic 會動態組合 `(DynamicEObject, GeneratedClass)`，原生屬性須加 `_` 前綴；static 則直接存取 `owned_element` 與屬性。
- **無名元素的 fallback 名稱不同**：dynamic 使用 `ClassName_<id>`（底線分隔），static 使用 `ClassName::<id>`（以 `get("ClassName::<id>")` 取得）。
- **`set_value()` 與 `parse_and_set_value()` 不可互換**：對相同字串 `"1+2+3"`，`set_value("1+2+3")` 存成字串 literal；`parse_and_set_value(f, "1+2+3")` 會在 server 建立運算式，序列化後為 `'1 + 2 + 3'`。
- **連線端點不能直接讀 `source`/`target`**：必須用 `SysMLTools.resolve_feature_chaining` 或 `get_connector_ends`，否則只會拿到未解析的原始 end feature。
- **Dot access 限制（Dynamic 模式）**：名稱重複時只能存取其中一個；名稱含空白（如 `"bike frame"`）無法用點號存取。
- **`name` 為衍生唯讀屬性**：建立元素時應使用 `declared_name`；而直接改名時文件範例仍寫 `my_attribute.name = "New Name"` / `._name = "New Name"`。
- **交易模式效能 pitfall**：未啟用 `start_transactional_mode()` 時，每次寫入都會立即更新模型；批次修改務必包裹在 start/stop transactional mode 中。
- **刪除專案不可逆 & 圖表損壞風險**：`delete_project` 永久刪除；從 `owned_element.remove()` 移除被圖表引用的元素會導致圖表錯誤。
- **與 IronPython/ACT 差異**：PySAM SysML2 是系統架構／MBSE 層的 HTTP REST Python API，不負責幾何、網格或求解器操作，亦不運行於 ANSYS IronPython 2.7。

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 尚未深入的子連結（`[待爬]`）

- 無（原第 6 節 9 項 `[待爬]` 連結已於 Phase 2 續爬完成；`Factory` 完整方法頁含大量生成之 `create_*` 方法，已摘錄其結構與代表性用法）。

### 已追蹤連結狀態表

| 層級 | URL | 狀態 | 備註 |
| --- | --- | --- | --- |
| L0 | `https://sysml2.docs.pyansys.com/version/stable/` | `[已讀]` | 首頁，版本 v 0.4.2 |
| L1 | `https://sysml2.docs.pyansys.com/version/stable/getting_started/index.html` | `[已讀]` | 安裝與連線 MWE |
| L1 | `https://sysml2.docs.pyansys.com/version/stable/user_guide/index.html` | `[已讀]` | User guide 索引 |
| L1 | `https://sysml2.docs.pyansys.com/version/stable/api/index.html` | `[已讀]` | API 索引 |
| L1 | `https://sysml2.docs.pyansys.com/version/stable/examples/index.html` | `[已讀]` | 範例清單 |
| L1 | `https://sysml2.docs.pyansys.com/version/stable/contributing.html` | `[略過-非核心]` | 貢獻指南 |
| L1 | `https://sysml2.docs.pyansys.com/version/stable/changelog.html` | `[略過-非核心]` | 版本異動日誌 |
| L2 | `https://sysml2.docs.pyansys.com/version/stable/api/ansys/sam/sysml2/index.html` | `[已讀]` | 子套件總覽 |
| L2 | `https://sysml2.docs.pyansys.com/version/stable/user_guide/api/approaches.html` | `[已讀]` | Dynamic vs Static 差異 |
| L2 | `https://sysml2.docs.pyansys.com/version/stable/user_guide/api/manage-projects.html` | `[已讀]` | 專案 CRUD 與載入旗標 |
| L2 | `https://sysml2.docs.pyansys.com/version/stable/user_guide/api/read-model.html` | `[已讀]` | 讀取、表達式序列化與 feature chaining |
| L2 | `https://sysml2.docs.pyansys.com/version/stable/user_guide/api/write-model.html` | `[已讀]` | 寫入、Factory 與 Transaction mode |
| L3 | `https://sysml2.docs.pyansys.com/version/stable/user_guide/api/create-conn.html` | `[已讀]` | `AnsysSysML2APIConnector` 與 `SamApiConnector` 直接方法清單 |
| L3 | `https://sysml2.docs.pyansys.com/version/stable/user_guide/api/load-model.html` | `[已讀]` | `resolve_standard_libraries` / `includes_derived` / `includes_inherited` 細節 |
| L3 | `https://sysml2.docs.pyansys.com/version/stable/user_guide/api/diagram-model.html` | `[已讀]` | `SamDiagramDownloader` 下載單張/ZIP 圖表流程（SAM 限定） |
| L3 | `https://sysml2.docs.pyansys.com/version/stable/user_guide/api/information.html` | `[已讀]` | 取得 Project ID、Org ID、Bearer Token 與 PAT 流程 |
| L3 | `https://sysml2.docs.pyansys.com/version/stable/api/ansys/sam/sysml2/builder/sysml2_project_manager/SysML2ProjectManager.html` | `[已讀]` | 完整型別簽名與快取行為註記 |
| L3 | `https://sysml2.docs.pyansys.com/version/stable/api/ansys/sam/sysml2/tools/sysmltools/SysMLTools.html` | `[已讀]` | 補齊 `isinstance`、`get/set_element_visibility` 靜態方法 |
| L3 | `https://sysml2.docs.pyansys.com/version/stable/api/ansys/sam/sysml2/tools/factory/Factory.html` | `[已讀]` | `Factory(project, connector)` 自動生成之 `create_*` 方法總覽 |
| L3 | `https://sysml2.docs.pyansys.com/version/stable/examples/download-diagrams.html` | `[已讀]` | Dynamic/Static 雙版圖表下載範例 |
| L3 | `https://sysml2.docs.pyansys.com/version/stable/examples/creating-elements.html` | `[已讀]` | `create_attribute_usage` 支援 `value=` / `expression=` 直接賦值 |
