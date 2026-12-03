# ANSYS 技能庫設計

- **作者** Ikaros
- **日期** 2026-11-29

## 概述

本任務的唯一交付目標是完成此專案的 ANSYS 技能庫。使用者或代理從現有 `agents/skills` 進入對應產品技能時，應能找到從 PyAnsys 官方範例原文與程式整理出的操作指引，知道適用條件、需要準備的輸入，以及如何檢查結果。技能編寫遵循 `skill-creator` 與本專案既有的產品分類和 `SKILL.md` 入口。 [技能庫索引](../../agents/skills/README.md) · [目錄重構計畫](../../docs/planning/FOLDER_TREE_REORGANIZATION_PLAN.md)

## 問題

現有官方範例盤點記錄了部分產品的案例入口與未能查閱的項目，部分產品技能也已有操作指引。要把這些範例用於工程任務，仍需核對原始步驟、環境前提及預期輸出，才能判斷案例能否套用到實際模型。現有盤點明列尚未逐例盤點的專案，個別案例也只有入口或來源檔名可追溯。 [官方範例盤點](../../agents/skills/pyansys-official-examples/references/coverage.md) · [Geometry 工作流程](../../agents/skills/geometry-meshing/ansys-spaceclaim/references/pyansys_workflows.md) · [Mechanical 工作流程](../../agents/skills/structural-mechanics/ansys-mechanical/references/pyansys_workflows.md)

## 目標

- 完成納入範圍的官方案例與 ANSYS 產品技能對照。每條技能指引都可追溯至已核對的官方文件或上游範例程式，並保留可取得的來源版本或修訂資訊。
- 將官方範例的實際內容整理成可供工程任務採用的指引，涵蓋用途、執行前提、關鍵操作、輸入與輸出，以及適用限制和結果檢查方式。
- 沿用 `agents/skills` 的產品分類與 `SKILL.md` 入口，依 `skill-creator` 將必要指引放在入口，讓需要更多細節的讀者能找到對應參考資料。
- 逐項記錄來源已索引、內容已核對與案例已執行的情況，並說明無法取得的來源與未驗證範圍，讓技能庫的完成判定有可查對的依據。

## 非目標

- 五層 PCB 建模、求解及結果驗證屬於可選示範，排除於技能庫的必備驗收之外。
- 技能庫交付範圍之外的工作包括 ANSYS MCP 伺服器重構、部署，以及整套官方案例的實機求解驗證。

## 技術方案

```mermaid
flowchart LR
    A[官方文件與上游範例] --> B[官方範例索引與證據紀錄]
    B --> C[主責產品技能的操作指引]
    D[其他參與產品的技能] --> C
    C --> E[由索引回查原文與適用版本]
```

### 來源與版本

從 `pyansys-official-examples` 的入口清單與案例索引擴充盤點。以官方 stable、dev 及 ANSYS 2025 R1、2025 R2、2026 R1 各版為查找範圍。先查指定版本的官方文件、案例頁與下載資產，再核對官方文件指向的上游 repository 版本與範例檔案。stable 與 dev 別名可能移動，應記錄查閱日期及可取得的文件版本、tag 或 commit。同一案例的頁面、腳本和 notebook 可在同一筆中關聯，版本有差異時保留各自的來源與限制。 [官方範例盤點](../../agents/skills/pyansys-official-examples/references/coverage.md) · [來源清單](../../agents/skills/pyansys-official-examples/references/sources.tsv)

每筆案例記錄可回查的來源，以及來源指定的 **ANSYS 產品版本**與 **API 或 Python SDK 版本**。版本支援範圍、來源聲明及本機執行環境分別記錄。任一版本無法由官方資料取得時，標示「不可獲得」並附所查來源。指定版次若查無案例、頁面或資產無法取得，記錄已查範圍、缺項及原因。從其他版次取得材料時保留其原始版本，並將指定版次的相容性列為待確認。 [PyAnsys 來源證據說明](../../docs/architecture/PYANSYS_SOURCE_INTELLIGENCE.md)

### 操作指引的維護位置

正式指引由產品的現有技能維護。用現有 `SKILL.md` 提供任務入口與適用條件，並連到技能內的詳細指引。每條指引說明用途、版本和宿主模式、授權與依賴、輸入和單位、關鍵操作、預期輸出、結果檢查及已知限制，並附案例來源。官方範例技能維護來源、案例對照與證據狀態，供讀者回查。 [技能庫索引](../../agents/skills/README.md) · [官方範例技能](../../agents/skills/pyansys-official-examples/SKILL.md) · [Geometry 操作指引](../../agents/skills/geometry-meshing/ansys-spaceclaim/references/pyansys_workflows.md) · [Mechanical 操作指引](../../agents/skills/structural-mechanics/ansys-mechanical/references/pyansys_workflows.md)

跨產品案例逐案指定一個現有技能主責，並在索引記錄主責與參與技能。主責技能維護完整操作流程及交接條件，其他參與技能連至主責段落。交接條件包括交換檔格式、單位、命名或實體對應，以及接收端的檢查。例如 Geometry 到 Mechanical 的案例需要核對傳入群組的名稱、物件數與幾何單位。 [跨產品來源盤點](../../agents/skills/pyansys-official-examples/references/coverage.md#多產品工作流程) · [Geometry 到 Mechanical 範例](../../agents/skills/pyansys-official-examples/SKILL.md#geometry-到-mechanical-的操作範例)

### 證據與驗收

| 狀態 | 所需證據 |
| --- | --- |
| 未讀 | 已發現的案例入口或上游檔案。內容尚未查閱，或取得受阻並已記錄原因。 |
| 已讀 | 已核對的原文、範例程式和可取得的必要資產，以及核對到的版本與缺項。 |
| 已整理 | 主責技能的指引連結、對應來源，以及已核對的前提、操作、輸出、限制和檢查方式。 |
| 已驗證 | 明列驗證項目、環境與結果證據。以各項的實際證據記錄其狀態。 |

靜態來源核對、在真實 ANSYS 環境執行，以及物理結果驗證各自記錄。真實執行需有本次授權與可用資料、版本及授權環境，並保存產品和 API 版本、輸入、操作紀錄及輸出。物理驗證另需適用的參考結果、比較量、單位與容差。若只完成靜態核對，驗證範圍即記為靜態，實機與物理項目維持未驗證。

以逐版本的來源清單核對案例數、技能源連結與各狀態的證據。下載受限、缺少輸入資料、官方未提供版次或跨產品交接驗證受阻時，將原因與受影響項目保留在盤點，供後續回查。索引擷取工具找到的入口先列為候選，再依官方案例頁及來源樹對帳。 [擷取工具與範圍說明](../../agents/skills/pyansys-official-examples/references/coverage.md#擴充索引)

## 替代方案

### 由中央共用技能集中維護

將各產品的正式操作指引集中放在一個共用技能，由個別產品技能連到對應章節。集中維護可在同一處更新共通步驟，也可讓跨產品流程維持完整。產品專屬的版本、前提與限制仍須按產品整理，從產品技能查閱完整指引時會多一次跳轉。

使用者選擇由各產品技能維護正式操作指引，理由是「區分模組」。跨產品案例依技術方案指定主責產品技能，由其他參與技能連到主責段落。

## 詳細實作計畫

### 1. 建立基線並確認工作清單

以工作樹為基線，先比對技能索引、實際入口及既有變更。2026-11-29 盤點到 17 個第一層目錄、52 個 `SKILL.md`。總索引表列 50 個，缺少根層的 `ansys-midsurface` 及 `pyansys-official-examples`。官方案例技能目前記載 65 個來源入口、113 個 stable 案例頁及 8 個跨產品工作流程目錄。113 是既有索引筆數，後續統計須依實際查得的版次和案例重算。 [技能庫索引](../../agents/skills/README.md) · [官方來源清單](../../agents/skills/pyansys-official-examples/references/sources.tsv) · [既有盤點](../../agents/skills/pyansys-official-examples/references/coverage.md)

以下路徑均以 `agents/skills/` 為根，每個技能名稱對應其 `<分類>/<名稱>/SKILL.md`，根層技能直接對應 `<名稱>/SKILL.md`。全數檢查入口及參考資料，再依案例相符性決定改檔。分類名稱只反映目前的儲存位置。

| 分類目錄 | 現有技能入口 |
| --- | --- |
| 根層技能 | ansys-midsurface、pyansys-official-examples |
| development | pr-review-zh |
| documentation | ansys-ensight-adr、pdf-to-md |
| domains | ansys-electromagnetics、ansys-fluids-cfd、ansys-geometry-meshing、ansys-materials-reliability、ansys-mcp-foundation、ansys-multibody-particles、ansys-optical-engineering、ansys-structural-mechanics、ansys-systems-coupling、ansys-thermal-cooling |
| electromagnetics | ansys-hfss、ansys-maxwell、ansys-motorcad、ansys-q3d-siwave |
| fluids-cfd | ansys-cfx、ansys-chemkin、ansys-fluent、ansys-polyflow-icing |
| geometry-meshing | act-extension-development、ansys-discovery、ansys-mesh、ansys-spaceclaim |
| materials-reliability | ansys-acp-granta、ansys-sherlock、pcb-warpage-analysis |
| mcp-foundation | ansys-error-catalog |
| multibody-particles | ansys-motion、ansys-rocky-dem |
| multiphysics | ansys-aqwa-sound |
| optical-engineering | ansys-lumerical、ansys-speos、ansys-zemax |
| optimization-surrogates | ansys-simai |
| structural-mechanics | ansys-ls-prepost、ansys-lsdyna、ansys-mapdl、ansys-mechanical、ansys-random-vibration、ansys-submodeling-dpf、pymechanical-operations、shock-analysis-workflow |
| systems-coupling | ansys-optislang、ansys-system-coupling、ansys-twin-scade、ansys-workbench |
| thermal-cooling | ansys-icepak、ansys-thermal-analysis |

保留現有未提交編輯及新檔。每批啟動前核對指定路徑的工作樹內容與差異，記錄該批的來源矩陣、主責／參與技能、具體檔案和初始狀態。先從現有資料較完整的 Geometry、Mechanical、optiSLang 與其他已枚舉 gallery 建立實作樣板，同批覆核 Geometry → Mechanical → DPF 的官方流程。其餘來源按產品分類分批補齊。每批交付前須一併更新中央紀錄、主責指引與參與技能連結。

### 2. 依版次盤點並閱讀來源

1. 從正式版及開發版 Projects 目錄、現有 TSV 和官方工作流程站查找來源。對每個專案分別查 stable、dev、2025 R1、2025 R2、2026 R1 的可用入口。先確認官方文件是否採 ANSYS 版次、SDK 版次或二者並用，再比對發布說明、相容性表、上游 tag／commit。保留版次與別名的實際關係，遇到無官方對照的情況寫明查證範圍。
2. 將 gallery、跨站範例、上游範例目錄、User Guide 與 API reference 的候選項和官方建置配置對帳。現有工具可從中央技能目錄以 `python -B scripts/index_examples.py --product PyMechanical --output <未存在的暫存路徑>` 掃描，必要時用 `--sources` 指定相同表頭的暫存清單。逐次保存擷取成功頁、錯誤及未處理 URL。工具退出 1 時保留部分輸出，按失敗網址補查並記下原因。 [擷取入口與限制](../../agents/skills/pyansys-official-examples/references/coverage.md#擴充索引)
3. 案例以官方頁面或上游 repo／revision／檔案路徑辨識。相同版次的 HTML、Python、notebook、ZIP 和輸入資產合併成同一筆，保留各自連結。不同版次有操作、依賴或輸出差異時列出差異；多個入口指向同一修訂時保留入口對應，避免統計重複。以唯讀方式檢視可取得的本體與必要資產，案例被轉址或頁面受阻時，查對同修訂的上游檔案。若只能取得其他修訂，將證據歸入其實際版次。
4. 每筆記錄來源入口、查閱日期、案例識別、可取得的來源修訂、ANSYS 產品版本、API／SDK 版本、原文／程式／必要資產連結、主責／參與技能、狀態與證據、缺項與原因。有版本相符證據才填支援性結論。遇到下載／授權限制、無公開案例、同名不同案例、套件或資產缺項時，保存相應證據並影響該產品版次的盤點統計。來源讀完後，依已核准的定義更新「已讀」，以缺項欄指出仍待取得的材料。

### 3. 撰寫指引並更新檔案

先比對案例的宿主模式、操作目標與既有技能責任。每個案例對應一個主責技能，也可由一份產品工作流程涵蓋採用同一組步驟和檢查方式的多筆案例。逐筆保留版本差異、根據及回查連結。入口留任務判斷和必讀限制。較詳細的資料清單、使用前提、操作順序、輸出與檢查放入產品技能現有的參考資料。跨產品流程明列產出與讀取格式、路徑、單位、實體或命名對應，以及接收端的檢查；參與技能補主責段落連結。

以下是已知會改的索引檔案與可重用的第一批目標。產品兩欄以第一欄的目錄為根，兩欄列出的名稱共同構成具體路徑。既有參考檔以是否涵蓋官方案例來決定實際增補段落。

| 已有檔案 | 實作動作與目的 |
| --- | --- |
| `agents/skills/README.md` | 補兩筆根層技能及校正 52 個入口統計，讓使用者能從總入口發現來源技能和中面技能。 |
| `agents/skills/pyansys-official-examples/SKILL.md` | 更新範例定位與回查方式。將既有 Geometry → Mechanical 操作範例連到該案主責段落，保留案例用途、選擇依據與連結。 |
| `agents/skills/pyansys-official-examples/references/sources.tsv` | 依現有 `product / kind / status / url` 表頭增補可證實的版本化入口、跨站 gallery 及專案目錄中的新來源，維持既有工具的輸入格式。入口未公開的原因及查證依據記在盤點。 |
| `agents/skills/pyansys-official-examples/references/coverage.md` | 更新可按版次重算的來源和案例統計、查閱限制、未能歸類項目、跨產品主責及候選工具的使用方式。 |
| `agents/skills/pyansys-official-examples/references/geometry.md` | 補 Geometry 各案的版本、證據狀態及 SpaceClaim／Discovery 等實際主責段落連結。 |
| `agents/skills/pyansys-official-examples/references/mechanical.md` | 補 embedding 和 remote session 個案的版本、證據狀態及實際主責段落連結，維持不同宿主模式的入口。 |
| `agents/skills/pyansys-official-examples/references/optislang.md` | 補高階 API、直接 Server API、設計研究及其他案例的版本、證據狀態與主責段落連結。 |
| `agents/skills/pyansys-official-examples/references/additional-galleries.md` | 擴充目前的 Fluent Visualization、CFX、TurboGrid、Rocky、HPS 案例紀錄與技能對照。各案的適配程度由實際內容決定。 |

| 既有產品技能目錄 | 第一批候選修改檔案 | 實作動作與目的 |
| --- | --- | --- |
| `agents/skills/geometry-meshing/ansys-spaceclaim/` | `SKILL.md`、`references/pyansys_workflows.md`、`references/named_selections/official_examples.md`、`references/geometry_modeling/official_examples.md` | 從入口接到相應幾何指引。依案例補服務／宿主前提、草圖與建模約束，或命名群組與交換檔的檢查。 |
| `agents/skills/geometry-meshing/ansys-discovery/` | `SKILL.md`、`references/official_examples.md` | 對應可用於 Discovery 的官方來源及宿主版本，補可驗證的建模或交接條件。 |
| `agents/skills/structural-mechanics/ansys-mechanical/` | `SKILL.md`、`references/official_examples.md`、`references/pyansys_workflows.md` | 依宿主模式連到資料準備、分析設定、輸出和檢查；在適用案例核對匯入群組及單位。 |
| `agents/skills/structural-mechanics/pymechanical-operations/` | `SKILL.md`、`references/official_examples.md` | 補因 embedding、remote session 或使用者指定的執行模式而異的版本與操作前提，連到分析主責指引。 |
| `agents/skills/structural-mechanics/ansys-submodeling-dpf/` | `SKILL.md`、`references/official_examples.md` | 補 Geometry → Mechanical → DPF 與相關後處理案例的結果檔、分析集、作用域及輸出單位檢查。 |
| `agents/skills/systems-coupling/ansys-optislang/` | `SKILL.md`、`references/official_examples.md`、`references/pyansys_workflows.md` | 補 API 模式、參數與設計研究前提、輸出及讀取狀態的檢查，接上適用的跨產品案例。 |
| `agents/skills/fluids-cfd/ansys-cfx/` | `SKILL.md`、`references/official_examples.md`、`references/official_practical_workflow.md` | 保留來源清單與實務步驟間的入口，依實際 CFX 個案補輸入、產物與檢查。 |
| `agents/skills/fluids-cfd/ansys-fluent/` | `SKILL.md`、`references/official_examples.md` | 依 Fluent Visualization 或其他已讀案例補版本、資料來源與輸出檢查，保留現有網格準備與求解的授權界線。 |

其餘已存在的官方案例參考檔作為後續批次的優先重用目標。各列同時檢查該目錄的 `SKILL.md` 是否需新增入口。以下檔案依來源核對結果列入改檔清單。

| 待盤點的現有檔案 | 盤點後的修改用途 |
| --- | --- |
| `agents/skills/electromagnetics/ansys-hfss/references/official_practical_workflow.md`、`agents/skills/electromagnetics/ansys-maxwell/references/official_practical_workflow.md` | 補確認屬於該求解器的 PyAEDT 範例步驟、版本及驗收。 |
| `agents/skills/fluids-cfd/ansys-chemkin/references/official_examples.md`、`agents/skills/documentation/ansys-ensight-adr/references/official_examples.md` | 依已讀來源增補化學反應模擬、後處理或報告流程的實際輸入、輸出和使用條件。 |
| `agents/skills/structural-mechanics/ansys-mapdl/references/official_examples.md`、`agents/skills/structural-mechanics/ansys-lsdyna/references/official_examples.md` | 補 PyMAPDL／PyDYNA 對應案例的介面、工作檔型與結果檢查。涉及 DPF 時建立交接連結。 |
| `agents/skills/systems-coupling/ansys-workbench/references/official_examples.md`、`agents/skills/systems-coupling/ansys-system-coupling/references/official_examples.md`、`agents/skills/systems-coupling/ansys-twin-scade/references/official_examples.md` | 依實際案例補專案或元件配置、介面模式與跨產品交接前提。 |
| `agents/skills/optimization-surrogates/ansys-simai/references/official_examples.md` | 補已讀案例的資料要求、模式與結果檢查。 |

| 待定檔案 | 確定條件與用途 |
| --- | --- |
| 中央技能 `agents/skills/pyansys-official-examples/references/` 下待盤點的新案例索引檔 | 當新增官方來源無相符索引頁，或現有頁面達專案長度門檻，按專案／案例範圍決定檔名，先登記路徑再新增。用途為放置來源修訂、案例證據與技能段落對照。 |
| 上表以外的現有產品 `SKILL.md`、現有參考資料或 `references/` 下待盤點的新指引 | 有已讀官方案例與現有技能相符時才補入口或指引。先確認可以擴充的既有參考段落，需新增時在工作清單列出實際檔名、主責技能和理由。 |
| `agents/skills/pyansys-official-examples/scripts/index_examples.py` 及其待定離線測試 | 先沿用工具與現有四欄 TSV。只有在實際來源揭露可重現且影響對帳的缺陷，並且現有配置或逐頁補查無法處理時，才列出最小變更與回歸案例。測試位置按既有測試責任確定。 |
| `tests/unit/test_official_example_skills.py` | 擴充現有官方範例路由測試，確認新增入口能經實際 Markdown 連結抵達主責指引及中央案例紀錄。保留現有 Fluent 授權／執行階段測試。 |
| `tests/unit/test_validate_skills_ci.py` | 修正 `test_full_validation_on_actual_repo` 的技能清單驗收。現有斷言固定 50，檢查器實際掃描 52 個入口。比對驗證結果與總索引的實際技能路徑集合，保留既有錯誤數驗收，讓測試能查出漏列或多列的入口。 |
| `scripts/skill_governance/validate_skills_ci.py`、`tests/unit/test_skills_audit.py` | 作為既有驗證入口。若測試再曝露檢查器缺陷，先重現並評估範圍，再確定是否須改檔。 |

如果官方案例無法歸入現有產品技能，先記錄官方來源、查過的候選與不適配原因。新產品技能、既有責任重劃或資料格式改動須回到設計決策。暫存擷取 JSON、下載資產與測試輸出留在各批次的暫存工作區。此計畫無預定刪除項目。

### 4. 驗收、風險與回復

1. **重算來源與案例矩陣**。逐一核對指定版次的入口、已發現案例、重複、缺項、已讀、已整理和各驗證類別。任何一筆「已整理」都應可從產品入口到達主責段落，由段落回查官方版本和實際操作證據。可取得且納入範圍的案例應完成內容核對與指引對照。找不到資料或取用受阻的列須寫明嘗試過的入口、原因和下一個能解除阻塞的條件。另以一筆可取得來源、受阻來源、同案例多存檔格式及跨版差異各走一次完整對帳，核對分母。
2. **檢查技能及連結**。在已安裝相依套件的專案環境執行 `python -B scripts/skill_governance/validate_skills_ci.py --repo-root .`，確認 exit 0、錯誤與警告均為 0。改動的技能再執行 `skill-creator` 的 `scripts/quick_validate.py <技能目錄>`。核對新增的相對路徑與段落錨點，官方 URL 另檢查能否取得原文或有等價的來源樹證據。符合結構規範的指引仍需進行案例證據審查。
3. **執行離線回歸與金絲雀**。用 `python -m pytest -q tests/unit/test_official_example_skills.py tests/unit/test_validate_skills_ci.py tests/unit/test_skills_audit.py` 驗證路由、技能結構及既有 Fluent 授權邊界。改動 Python 時，對改動檔執行 `python -m ruff check <改動的 Python 檔>`。在暫存副本破壞一條主責連結或錨點，確認路由測試失敗，再恢復並確認全數通過。若有擷取器修復，使用離線固定輸入先重現缺陷再驗證修復。報告 exit code、通過／失敗／跳過數及未測範圍。
4. **逐案驗證內容與授權**。從產品入口抽查單產品、跨產品、版本差異及來源受阻情境，逐項比對原文和指引的輸入、模式、操作、輸出與檢查。跨產品抽查至少核對一組來源端產物及接收端要求。依專案規範由獨立 reviewer 審查。實機與物理驗證另依授權和原始輸出記錄，物理容差依分析型態與來源證據設定。五層 PCB 示範不列入技能庫驗收。

草稿盤點期間已執行技能靜態檢查與上述三個測試檔。靜態檢查掃描 52 個入口，0 錯誤、0 警告。離線回歸為 36 通過、1 失敗。失敗來自 `test_full_validation_on_actual_repo` 仍期待 50 個入口，現有檢查器找到 52 個；測試改動列入上方檔案清單。

| 風險 | 檢查及處置 |
| --- | --- |
| stable 或 dev 指向變動，過往版本連到新 API | 連同查閱日期、實際文件版次、來源修訂一起保存；逐項回查兩種版本欄位，缺證據時保留缺項。 |
| 入口爬取漏項、重複計數，或案例頁可開但資產不可取得 | 對比官方導航、建置配置和來源樹，逐筆記錄版次與資產狀態，以對帳結果更新涵蓋數。 |
| 同一操作在多份技能逐漸出現差異 | 以單一主責段落維護實作內容，參與技能提供連結；驗收時走過雙向路由與資料交接。 |
| 工作樹已有同名檔或未提交變更 | 每批保存修改前版本並檢視差異，精準編輯核對過的段落，將該批交付紀錄與實際文件一併更新。 |

回復單一批次時，依該批差異反向修正自身改動的段落，保留原先的工作樹變更。依相同批次恢復主責指引、參與技能連結、中央案例狀態與統計，使路由一致。需要處理已新增且已有他人修改的檔案時，先檢查變更與回復範圍。重新執行該批的連結、技能結構及離線回歸檢查，將需再查的案例和理由留在盤點。
