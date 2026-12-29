# `ANSYS-unified-MCP` 系統改善行為驅動開發規格書（BDD Specifications）

- **文件版本**：1.0.0
- **建立日期**：2026-12-28
- **適用專案**：`d:\Ikaros\ANSYS-unified-MCP`（對齊 `SPEC.md` §5.1 / §5.3 與 `docs/testing/BUSINESS_RULES.md`）
- **規格範疇**：定義核心改善項目 `IMP-01` 至 `IMP-06` 對應之 `BDD-01` 至 `BDD-07` 可執行行為規格與 `Canary-01` 至 `Canary-07` 破壞性防線，不修改既有程式碼或 `tests/features/core_guardrails.feature`。

---

## 1. 總覽與跨文件映射契約（Cross-Milestone Traceability）

本文件承接 `docs/testing/BUSINESS_RULES.md`（`P01..P03`、`D01..D02`、`M01..M03`、`C01`）與 `tests/features/core_guardrails.feature`，向下細化系統改善計畫（`FIRST_PRINCIPLES_IMPROVEMENT_PLAN.md`）中 `IMP-01` 至 `IMP-06` 的自動化驗收行為。

| BDD 規格 ID | 改善項目 ID | 對應 BMAD Stories | 核心驗證對象（現有基線模組） | 金絲雀防線 |
| :--- | :--- | :--- | :--- | :--- |
| **`BDD-01`** | `IMP-01` | `FP-Story-01`, `FP-Story-02` | `__main__.py` (`ANSYS_MCP_PROFILE`)、`tools/visibility.py` (`WorkspaceVisibilityMiddleware`)、`tools/meta_router_tools.py` (`ans_list_domain_tools`)、`shared.py` (`AliasRoutingMiddleware`) | `Canary-01` |
| **`BDD-02`** | `IMP-02` | `FP-Story-03`, `FP-Story-04` | `products/geometry/spaceclaim_scripts/*.ironpy`、`products/workbench/scripts/*.wbjn`、`core/security_middleware.py` (`ScriptGuard`, `InteractiveDesktopGuard`)、Stage-3 `.ps1` / HTML / FastAPI 交付層 | `Canary-02` |
| **`BDD-03`** | `IMP-03` | `FP-Story-05` | 執行期任務複雜度路由器（Tier 0–3）、`ans_session_set_workspace` Token 預算守衛 | `Canary-03` |
| **`BDD-04`** | `IMP-04` | `FP-Story-06`, `FP-Story-07` | `drivers/base.py`（`execution_mode="benchmark_fallback"`）、`core/gatekeeper/`（`DropVelocityVectorRule`, `EnergyConservationGate`）、幾何穿透／網格獨立性閘門 | `Canary-04` |
| **`BDD-05`** | `IMP-05` | `FP-Story-08` | `shared.INSTRUCTIONS`、全量 223 工具描述、`tools/sentinel_tools.py`、`tools/intent_tools.py`、`tools/session_manager_tools.py`、`tools/meta_router_registry.py` | `Canary-05` |
| **`BDD-06`** | `IMP-05` | `FP-Story-08` | Git 零變更守衛、`agents/skills/`（40 `SKILL.md` + 1 `TRACK2_SKILL.md`）與 `agents/skills/README.md` 一致性、Clean-Room 邊界檢查 | `Canary-06` |
| **`BDD-07`** | `IMP-06` | `FP-Story-09` | `geometry` 安全傳輸預設與錯誤碼契約、`ANSYS_GRPC_CERTIFICATES` 跨平台檢核、`PyTwin` / `PySystemCoupling` 未來 Wrapper 破壞性操作預設硬阻斷（`[⏳ ACK]`） | `Canary-07` |

### 撰寫與執行紀律（對齊 `bdd/SKILL.md`）
1. **宣告式 What 原則**：所有 `Scenario` / `Scenario Outline` 僅描述業務行為與客觀可觀測狀態，**嚴禁**出現任何 UI 操作選擇器（如 `click #...`、`xpath=`）或內部私有變數細節。
2. **單一行為原則**：每個 `Scenario` 僅驗證一條獨立規則或一個邊界分岐，避免多規則混測。
3. **覆蓋率底線**：每條 `BDD-XX` 規則皆包含至少 **1 個 Happy Path** 與 **2 個以上 Edge / Error Cases**（含 `Scenario Outline` + `Examples` 邊界矩陣）。
4. **金絲雀防假陽性**：每條規則必配對 1:1 `Canary-XX` 破壞檢查；未經破壞實證（Exit Code 1）的測試不得視為有效驗收。

---

## 2. `BDD-01`：Profile 最小暴露、工作區隔離與漸進揭露

- **對應改善項目**：`IMP-01`（MCP 工具表面瘦身、漸進揭露與官方 MCP 護城河分工）
- **對應 Stories**：`FP-Story-01`, `FP-Story-02`
- **實證基線問題**：`__main__.py` 預設 `ANSYS_MCP_PROFILE="all"` 會在初次握手注入 `178` 個工具（共 `103,217` 字元）；`ans_list_domain_tools(domain)` 一次傾倒整個領域所有工具的完整 JSON Parameter Schema。

### Example Mapping 摘要
- **Happy Path 1**：以 `core` Profile 啟動並透過 `ans_session_set_workspace` 收斂至 `geometry`，僅暴露通用核心與幾何工具，且另一 Session 維持獨立視圖。
- **Happy Path 2**：呼叫 `ans_list_domain_tools(domain="structural", detail_level="summary")` 僅回傳名稱與一句話摘要，不回傳完整 JSON Schema。
- **Edge Case 1**：傳入無效 product 名稱至 `ans_session_set_workspace` 時回傳錯誤信封並維持既有 Session 可見集合不變。
- **Edge Case 2**：`ans_list_domain_tools` 內部使用 `internal_discovery()` 掃描後，不可將 `DEFAULT_HIDDEN_MODULES`（如 `intent_tools`、`sound_tools`）洩漏至後續頂層 `list_tools`。
- **Error / Compat Case 3**：在 `ANSYS_MCP_EXPOSE_ALIASES=0` 預設狀態下，`list_tools` 隱藏 65 個舊版別名，但 `AliasRoutingMiddleware` 仍將舊別名呼叫透明路由至規範工具。

```gherkin
Feature: BDD-01 Minimal Tool Exposure, Workspace Isolation, and Progressive Disclosure
  As an ANSYS MCP platform maintainer
  I want minimal default tool exposure, isolated session workspaces, and progressive schema disclosure
  So that initial LLM handshake token overhead drops without breaking legacy alias calls

  Rule: Default core profile and session workspace convergence minimize top-level tool surface
    Scenario: Session converges visible tools to geometry without affecting another session
      Given an MCP server started with profile "core" and alias exposure disabled
      And Session A and Session B are independently connected
      When Session A calls ans_session_set_workspace with products ["geometry"]
      Then Session A list_tools contains only common core tools and geometry product tools
      And Session A list_tools excludes mechanical, fluent, and default-hidden modules
      And Session B list_tools remains unchanged in its own workspace scope

    Scenario: Invalid product name in workspace convergence preserves prior session state
      Given Session A has already converged its workspace to ["geometry"]
      When Session A calls ans_session_set_workspace with products ["nonexistent_solver"]
      Then the response returns ok equal to false with an explicit invalid product error
      And Session A list_tools continues to expose only common core tools and geometry tools

    Scenario: Deprecated alias stays hidden in list_tools but routes transparently on call
      Given ANSYS_MCP_EXPOSE_ALIASES is set to "0"
      And "run_drop_test" is a registered alias for canonical tool "workflow_run_drop_test"
      When a client queries list_tools
      Then "run_drop_test" is absent from the returned tool list
      When the client invokes "run_drop_test" with valid workflow parameters
      Then AliasRoutingMiddleware routes the call to canonical tool "workflow_run_drop_test"

  Rule: Meta-Router enforces progressive disclosure and prevents internal discovery leakage
    Scenario Outline: Domain discovery returns compact summary by default and full schema only on single-tool lookup
      Given an MCP session with profile "core"
      When the client calls ans_list_domain_tools for domain "<domain>" with detail_level "<detail_level>" and tool_name "<tool_name>"
      Then the response status is "<status>"
      And full JSON parameter schema inclusion is "<includes_schema>"

      Examples:
        | domain     | detail_level | tool_name                 | status  | includes_schema |
        | structural | summary      |                           | success | false           |
        | structural | schema       | mechanical_solve_analysis | success | true            |
        | structural | schema       |                           | error   | false           |
        | unknown_x  | summary      |                           | error   | false           |

    Scenario: Internal domain discovery does not leak default-hidden modules into top-level list_tools
      Given an MCP server with EXPOSE_OFFLINE_TOOLS disabled
      And Session A is scoped to "core"
      When Session A calls ans_list_domain_tools for domain "workflow"
      And Session A subsequently calls top-level list_tools
      Then top-level list_tools still excludes default-hidden workflow and sound tools
```

### `Canary-01` 破壞性防線
- **注入破壞**：在測試治具中暫時停用 `WorkspaceVisibilityMiddleware` 的產品過濾邏輯，或強制 `ans_list_domain_tools(..., detail_level="summary")` 仍然回傳完整 `parameters` JSON Schema。
- **預期失效結果**：對應斷言（`excludes mechanical, fluent` 與 `includes_schema == false`）必觸發失敗並回傳 **`Exit Code 1`**，證明工具暴露與漸進揭露測試非空轉假陽性。

---

## 3. `BDD-02`：確定性腳本固化與零 Token 執行（Stage-3 GUI／腳本交付層）

- **對應改善項目**：`IMP-02`（三階段 Skill 固化與零 Token GUI/腳本交付層）
- **對應 Stories**：`FP-Story-03`, `FP-Story-04`
- **實證基線問題**：現有 `products/mechanical/` 仍大量在 Python 內用 f-string 拼接 ACT 腳本，且終端工程師日常重複作業仍須經過 LLM 對話消耗 Token，尚未對齊 AEDT IronPython+HTML/JS/CSS 與 `.ps1` 右鍵零 Token 交付模式。

### Example Mapping 摘要
- **Happy Path**：已通過驗證的參數化工作流固化為 Stage-3 獨立交付包（`.ps1` GUI、內嵌 HTML/JS/CSS ACT 腳本或本地 FastAPI Runner），終端執行消耗 `0` LLM Token 並產出確定性幾何／日誌結果。
- **Edge Case 1（ASCII 編碼底線）**：任何匯出給 Mechanical / SpaceClaim / Workbench / AEDT 執行的 `.ironpy` 或 ACT 腳本若含非 ASCII 字元，於靜態掃描與 `ScriptGuard` 階段即遭阻斷。
- **Edge Case 2（參數與環境前置防呆）**：當使用者輸入不合法幾何參數（如陣列列數 `<= 0`）或本機找不到對應 ANSYS/AEDT 版本路徑時，Stage-3 封裝層在前置檢核階段即回報錯誤並中止，不啟動無效進程也不破壞既開專案。
- **Error Case 3（無桌面 GUI 防護）**：在無桌面會話（`Session 0` / `InteractiveDesktopGuard` 禁令下）執行含 GUI 彈窗指令的腳本時，安全中介層阻斷彈窗並回傳 `ok=False`。

```gherkin
Feature: BDD-02 Deterministic Script Solidification and Zero-Token Stage-3 Execution
  As a CAE automation architect
  I want validated workflows packaged into deterministic scripts and zero-token local launchers
  So that end engineers run repeatable tasks without LLM token cost or encoding failures

  Rule: Stage-3 deterministic runners execute validated parameters with zero LLM tokens
    Scenario: Parameterized Stage-3 launcher executes a validated task without invoking any LLM
      Given a validated Stage-3 workflow bundle with an embedded deterministic script and input schema
      And valid engineering parameters are provided to the launcher interface
      When the deterministic execution pipeline runs to completion
      Then the execution succeeds with zero LLM token consumption
      And an execution log and output artifact manifest are recorded in the workspace

  Rule: Embedded solver scripts strictly enforce ASCII-only safety and pre-flight guards
    Scenario Outline: Script guard blocks non-ASCII characters and GUI popup hazards before solver dispatch
      Given a target embedded script payload "<payload_desc>" for host "<host_env>"
      When the script safety guard validates the payload under headless policy "<headless>"
      Then the validation verdict is "<verdict>"
      And the returned error code is "<error_code>"

      Examples:
        | payload_desc                          | host_env   | headless | verdict | error_code             |
        | pure_ascii_midsurface_script          | spaceclaim | true     | PASS    |                        |
        | script_with_chinese_comment_non_ascii | mechanical | true     | BLOCKED | NON_ASCII_SCRIPT_ERROR |
        | script_with_modal_messagebox_popup    | workbench  | true     | BLOCKED | GUI_POPUP_BLOCKED      |

    Scenario: Stage-3 launcher rejects out-of-range geometric parameters before starting solver process
      Given a Stage-3 array generator runner bound to ANSYS version "251"
      And an invalid row count parameter equal to 0
      When pre-flight validation evaluates the runner configuration
      Then pre-flight validation fails with a structured parameter range error
      And no solver or COM process is launched
      And any pre-existing open CAD or AEDT session remains intact
```

### `Canary-02` 破壞性防線
- **注入破壞**：在產出的 SpaceClaim / Mechanical 內嵌腳本中刻意插入一個中文註解字元（如 `# 測試註解`），或將陣列參數負數／零值防呆上限移除。
- **預期失效結果**：`ScriptGuard` ASCII 檢核與參數範圍測試必回傳 **`Exit Code 1`** 並精準指出違規字元／欄位，防止含非 ASCII 腳本進入 IronPython 2.7 解譯器崩潰。

---

## 4. `BDD-03`：任務複雜度分層路由與 Token 預算控制

- **對應改善項目**：`IMP-03`（任務複雜度分層派工與成本感知模型／Token 路由）
- **對應 Story**：`FP-Story-05`
- **實證基線問題**：`docs/bmad/architecture.md` §3 僅規範開發期 Story 的模型分層，缺乏執行期「Tier 0 確定性零 Token ↔ Tier 1 輕量檢索 (`flash_lite`/`flash`) ↔ Tier 2 單產品設定 (`inherit`) ↔ Tier 3 跨產品除錯 (`pro`)」的成本感知路由與預算熔斷規則。

### Example Mapping 摘要
- **Happy Path**：例行參數化重跑或單純文件／APIKB 查詢會依序路由至 Tier 0（零 Token 確定性腳本）或 Tier 1（`flash_lite`/`flash`），並滿足預期 Token 預算上限。
- **Edge Case 1（複雜任務防降級）**：多物理場耦合（CHT/FSI）或求解發散根因除錯任務不可被降級派給 `flash_lite`；若下層級連續失敗超過重試閾值，路由策略須升級至 Tier 3（`pro`）或顯式中止。
- **Error Case 2（非法路由參數／預算）**：傳入未定義的 Tier 名稱或 `token_budget <= 0`（非 Tier 0 零 Token 情境）時，路由器立即回傳驗證錯誤，不得靜默放行無上限 `pro` 呼叫。
- **Edge Case 3（未收斂上下文預算告警）**：單一 Session 在未呼叫 `ans_session_set_workspace` 收斂前即連續展開多域 Schema 並超出預設探索預算閾值時，觸發預算告警並建議切換至目標工作區。

```gherkin
Feature: BDD-03 Runtime Task Complexity Tiering and Cost-Aware Token Routing
  As a platform cost and reliability architect
  I want runtime tasks routed by complexity tier with explicit token budgets
  So that trivial or repeatable tasks avoid expensive high-tier LLM consumption

  Rule: Routine lookups and solidified workflows avoid Tier-3 reasoning models
    Scenario Outline: Runtime router assigns the minimum sufficient execution tier by task profile
      Given a runtime task classified as "<task_class>" with deterministic_bundle_ready "<has_bundle>"
      When the cost-aware router selects an execution tier
      Then the assigned tier is "<expected_tier>"
      And the assigned model hint is "<model_hint>"

      Examples:
        | task_class                     | has_bundle | expected_tier | model_hint  |
        | repeatable_parametric_run      | true       | tier_0        | none_script |
        | apikb_signature_lookup         | false      | tier_1        | flash_lite  |
        | single_product_mesh_setup      | false      | tier_2        | inherit     |
        | multiphysics_divergence_debug  | false      | tier_3        | pro         |

  Rule: Complexity guardrails prevent unsafe downgrades and invalid budget configurations
    Scenario: Multiphysics coupling failure debug cannot be downgraded to flash_lite
      Given a task classified as "multiphysics_divergence_debug"
      When a caller requests a forced override to model tier "flash_lite"
      Then the router rejects the unsafe downgrade with an explicit policy error
      And recommends Tier 3 escalation

    Scenario: Invalid token budget configuration fails fast without defaulting to unlimited pro
      Given a routing policy request with model tier "tier_2" and token_budget -100
      When the routing policy validator evaluates the configuration
      Then validation fails with ok equal to false and error code "INVALID_TOKEN_BUDGET"

    Scenario: Unconverged discovery exceeding token threshold emits scope-convergence advisory
      Given a session running under profile "all" without ans_session_set_workspace convergence
      And cumulative schema discovery tokens have exceeded the session warning threshold
      When the session issues another broad domain discovery request
      Then the router attaches a budget advisory recommending ans_session_set_workspace
```

### `Canary-03` 破壞性防線
- **注入破壞**：在路由對照表中將 `apikb_signature_lookup` 錯誤映射至 `pro`，或讓 `token_budget = -100` 通過驗證並靜默 fallback 為無上限。
- **預期失效結果**：`BDD-03` 測試套件必回傳 **`Exit Code 1`**，確保成本分層邏輯與預算守衛未被繞過。

---

## 5. `BDD-04`：Track 2 誠實標記與幾何穿透／獨立性物理門禁

- **對應改善項目**：`IMP-04`（物理真實性、1D/3D 分流與幾何穿透／獨立性門禁）
- **對應 Stories**：`FP-Story-06`, `FP-Story-07`
- **實證基線問題**：
  1. `D:\ANSYS_DOC\20261228_EPE_LS-DYNA_技術研究分享.pptx` 證實：1D Python 模型與 3D LS-DYNA 在 Peak G（差 $+11.59\text{ G}$）、峰值時間（差近 $5\text{ ms}$）與 SRS（差 $+19.8\%$）存在系統差異；且在 `01` 材料案例中即使 `HG/IE < 10%`，仍發生 **3.19 mm** 下接觸面幾何穿透。
  2. `ANSYS-Workbench-mcp` 提供 `verify_refinement`（網格／時間步獨立性）與複本檢查機制。
  3. 系統中部分雙軌模組與 `VIRTUAL_DOMAIN_TOOLS`（`status="validated_staging"`）不可偽裝為 3D 商業求解器簽收成果。

### Example Mapping 摘要
- **Happy Path**：3D 顯式動力學求解滿足沙漏能比例門檻、接觸穿透容差（`<= penetration_tol_mm`）與網格／時間步獨立性檢核（`refinement_delta_pct <= 5.0%`），且真實商業求解器回傳 `execution_mode="native_solver"`、`is_commercial_solver_result=True`、`signoff_eligible=True` 與 `verified=True`。
- **Edge Case 1（5 級雙軌與 1D/Staging 誠實分流）**：回傳信封統一採用 5 級 `execution_mode`（`"native_solver" | "reduced_order_1d" | "benchmark_fallback" | "validated_staging" | "synthetic_mock"`）；凡屬非 `native_solver` 軌道（含 `reduced_order_1d`、`benchmark_fallback`、`validated_staging`、`synthetic_mock`），皆須強制附帶 `is_commercial_solver_result=False`、`signoff_eligible=False`、`scope_disclaimer` 與 `valid_envelope`（`dict[str, Any]`），禁止標註為 3D 商業簽收通過。
- **Error Case 2（低沙漏能但發生幾何穿透）**：即使 `hourglass_energy_ratio_pct = 3.2%`（低於 5%），只要 `max_contact_penetration_mm = 3.19` 大於容差（例如 `0.1 mm`），物理門禁必須判定 **`FAIL`** 並將 `signoff_eligible` 鎖定為 `False`。
- **Error Case 3（網格／時間步未收斂）**：`verify_refinement` 比對粗細兩套網格或時間步結果之關鍵指標差異超過收斂容差（如 `12.4% > 5.0%`）時，回傳 `verdict="INCONCLUSIVE"`（或 `FAIL`）並將 `signoff_eligible` 設為 `False`，開立加密網格／縮減時間步處方。

```gherkin
Feature: BDD-04 Dual-Track Provenance, Geometric Penetration Guard, and Refinement Independence
  As a CAE physics verification engineer
  I want strict separation between 1D approximations and 3D solves plus penetration and refinement gates
  So that unphysical contact penetration or mesh-dependent artifacts never pass as verified sign-off

  Rule: Five-level execution_mode provenance prevents non-commercial modes from claiming sign-off
    Scenario Outline: Non-native execution modes enforce non-commercial flags, scope_disclaimer, and valid_envelope
      Given a solver or staging run returning execution_mode "<exec_mode>"
      When the result payload is finalized through the provenance envelope contract
      Then execution_mode is "<exec_mode>"
      And is_commercial_solver_result is <is_commercial>
      And signoff_eligible is <signoff_eligible>
      And scope_disclaimer is non-empty for non-native execution modes
      And valid_envelope provides a structured parameter boundary dictionary

      Examples:
        | exec_mode          | is_commercial | signoff_eligible |
        | native_solver      | true          | true             |
        | reduced_order_1d   | false         | false            |
        | benchmark_fallback | false         | false            |
        | validated_staging  | false         | false            |
        | synthetic_mock     | false         | false            |

    Scenario: Virtual staging tool reports validated_staging without fabricating solver physics
      Given a domain tool backed only by a VIRTUAL_DOMAIN_TOOLS Pydantic schema
      When ans_call_domain_tool invokes that virtual staging tool with valid inputs
      Then the response status is "validated_staging" and execution_mode is "validated_staging"
      And is_commercial_solver_result is false and signoff_eligible is false
      And the response does not claim verified equal to true or commercial solver execution

  Rule: Post-solve physics gate enforces both energy balance and geometric penetration limits
    Scenario Outline: Explicit dynamics post-solve gate rejects penetration even when hourglass energy is low
      Given an explicit drop simulation post-solve summary
      And hourglass_energy_ratio_pct is <hg_pct> with limit 5.0
      And max_contact_penetration_mm is <pen_mm> with tolerance 0.10
      When the post-solve physics gatekeeper evaluates the summary
      Then the gate verdict is "<verdict>"
      And report sign-off permission is "<signoff_allowed>"

      Examples:
        | hg_pct | pen_mm | verdict | signoff_allowed |
        | 3.2    | 0.02   | PASS    | true            |
        | 3.2    | 3.19   | FAIL    | false           |
        | 11.4   | 0.01   | FAIL    | false           |

  Rule: Refinement verification confirms mesh and time-step independence before sign-off
    Scenario Outline: Mesh or time-step refinement check evaluates relative response drift
      Given a baseline solve peak metric of 100.0 and a refined solve peak metric of <refined_val>
      And the independence tolerance is 5.0 percent
      When verify_refinement evaluates convergence between baseline and refined runs
      Then the refinement verdict is "<verdict>"

      Examples:
        | refined_val | verdict      |
        | 102.5       | PASS         |
        | 112.4       | INCONCLUSIVE |
```

### `Canary-04` 破壞性防線
- **注入破壞**：在測試輸入中將 `hourglass_energy_ratio_pct` 設為 `2.0%`、同時將 `max_contact_penetration_mm` 設為 `3.19`，或移除 `benchmark_fallback` 回傳中的 `scope_disclaimer` 欄位。
- **預期失效結果**：幾何穿透閘門與雙軌契約測試必失敗並回傳 **`Exit Code 1`**，證實門禁不會對「低沙漏能卻穿模」產生假陽性放行。

---

## 6. `BDD-05`：ASD-STE100 全表面工具契約合規

- **對應改善項目**：`IMP-05`（文件與 Skill 清冊對齊、ASD-STE100 全表面治理與 Clean-Room 邊界）
- **對應 Story**：`FP-Story-08`
- **實證基線問題**：現有 `223` 個工具中有 **10** 個含非 ASCII 中文描述（`sentinel_tools.py`、`intent_tools.py`、`session_manager_tools.py`）、`ans_session_connect` 含 **36 words** 長句、`16` 個工具描述超過 `500` 字元，且 `BUSINESS_RULES.md` Rule M02 僅稽核 `shared.INSTRUCTIONS`。

### Example Mapping 摘要
- **Happy Path**：`shared.INSTRUCTIONS`、所有暴露於 MCP 的工具描述與 Meta-Router 一句話摘要皆符合 STE-100 結構規範與 ASCII 底線。
- **Edge Case 1（非 ASCII 攔截）**：任一工具描述或 `INSTRUCTIONS` 出現非 ASCII 字元（例如中文說明），稽核閘門立即以 `Exit Code 1` 阻斷並輸出工具名稱。
- **Edge Case 2（結構違規攔截）**：工具描述含分號 `;`、單句指令 `> 20` 字／描述 `> 25` 字、片語動詞（如 `spin up`、`set up` 動詞片語）或行銷形容詞（如 `seamless`、`robust`）時，稽核失敗並回傳具體違規規則。
- **Error / Modality Case 3（情態詞保留）**：將含不確定語氣（如 `"may have failed"`）的原始狀態訊息改寫為 STE-100 時，不得將不確定推測篡改為確定事實（`"failed"`）。

```gherkin
Feature: BDD-05 ASD-STE100 Compliance Across Instructions, Tool Descriptions, and Router Summaries
  As an AI agent protocol maintainer
  I want all English instructions, tool descriptions, and router summaries to satisfy STE-100 structural rules
  So that LLM agents parse tool contracts deterministically without ambiguity or encoding errors

  Rule: All MCP tool descriptions, instructions, and router summaries pass structural STE-100 checks
    Scenario: Compliant STE-100 strict block passes mechanical ASCII and sentence checks
      Given an English tool specification block marked as ste-strict
      When the STE-100 structural linter validates character encoding, punctuation, and sentence word counts
      Then the linter confirms 100 percent ASCII characters and zero semicolons
      And every instruction sentence contains at most 20 words
      And every description sentence contains at most 25 words
      And zero banned marketing adjectives or soft phrasal verbs are detected

    Scenario Outline: Non-ASCII text, semicolons, over-long sentences, or banned phrasing fail the STE-100 gate
      Given a candidate tool description "<candidate_text>" for tool "<tool_name>"
      When the STE-100 structural linter checks the candidate text
      Then the linter outcome is "<outcome>"
      And the reported violation category includes "<violation>"

      Examples:
        | tool_name             | candidate_text                                                                                        | outcome | violation          |
        | submit_simulation_job | 立即建立作業沙盒並送入非同步執行隊列。                                                                | FAIL    | non_ascii          |
        | ans_session_connect   | Connect to an active session; wait for handshake completion.                                          | FAIL    | semicolon          |
        | ans_session_connect   | This tool connects to one active ANSYS product instance across mechanical, geometry, fluent, or optislang using a flat options dictionary passed at runtime without restarting the server process. | FAIL    | sentence_too_long  |
        | ans_session_launch    | Spin up a seamless and robust solver session immediately.                                             | FAIL    | banned_style       |

    Scenario: STE-100 rewrite preserves epistemic modality on hedged error statements
      Given a source status text stating "The solver request may have failed due to timeout."
      When the text is rewritten under STE-100 Strict mode
      Then the rewritten text retains the uncertainty hedge "may have"
      And does not assert unconditional certainty such as "The solver request failed."
```

### `Canary-05` 破壞性防線
- **注入破壞**：在 `TOOL_DESCRIPTION_STE100_SPEC.md` 任一 ` ```ste-strict ` 受檢區塊中暫時插入 `"This seamless tool spins up a solver; wait for finish."` 或一個 `28` 字單句。
- **預期失效結果**：STE-100 機械稽核腳本必偵測到分號／行銷形容詞／片語動詞／超長句並回傳 **`Exit Code 1`**。

---

## 7. `BDD-06`：Clean-Room 智慧財產邊界、Skill 清冊與零既有檔修改守衛

- **對應改善項目**：`IMP-05`（文件與 Skill 清冊對齊、ASD-STE100 全表面治理與 Clean-Room 邊界）
- **對應 Story**：`FP-Story-08`
- **實證基線問題**：本次規劃任務處於 `demo` 誠信模式，嚴禁改動既有追蹤檔案或複製 `ANSYS-Workbench-mcp` 程式碼；同時實機盤點發現 `agents/skills/` 存在 `40` 份 `SKILL.md` + `1` 份 `TRACK2_SKILL.md`（共 `41` 份），與 `agents/skills/README.md`（`42` 個）及 `ANSYS_MCP_EVOLUTION_PLAN.md`（`49` 個）口徑漂移。

### Example Mapping 摘要
- **Happy Path**：`git diff --exit-code` 與 `git diff --cached --exit-code` 皆回傳 `0`、`git status --short` 僅列預期新增文件；Clean-Room 掃描確認無複製程式碼與第三方框架取代核心之提案；Skill 清冊報告明確對齊實機 `40 + 1` 盤點口徑。
- **Edge Case 1（既有檔案遭修改）**：只要任何既有追蹤檔案（`src/`、`agents/`、`tests/`、`pyproject.toml` 或既有 `docs/*.md`）出現未授權 diff，Git 完整性門禁即失敗（`Exit Code 1`）。
- **Edge Case 2（Clean-Room 邊界違規）**：若規格或計畫文件中出現從 `ANSYS-Workbench-mcp` 直接複製之核心實作片段，或要求以現成第三方框架取代自有核心架構，Clean-Room 稽核即失敗。
- **Error Case 3（Skill 清冊漂移未對齊）**：若盤點工具比對磁碟實際 `*SKILL*.md` 數量與清單登記數不符且未標註差異稽核註記，清冊一致性檢查回傳失敗。

```gherkin
Feature: BDD-06 Clean-Room Integrity, Skill Inventory Alignment, and Zero-Existing-Edit Guard
  As a repository integrity reviewer
  I want strict enforcement of zero edits to existing files, clean-room boundaries, and accurate skill counts
  So that planning deliverables remain verifiable, non-destructive, and free of copied external code

  Rule: Planning deliverables must leave all existing tracked repository files untouched
    Scenario: Repository diff check passes when only approved new documentation files are added
      Given the documentation deliverable set under docs/
      When the repository integrity gate runs git diff and git status checks
      Then unstaged tracked diff exit code is 0
      And staged tracked diff exit code is 0
      And untracked entries in git status consist solely of approved documentation files

    Scenario: Any modification to existing source, test, or config files fails the integrity gate
      Given a simulated one-line edit in an existing tracked source or test file
      When the repository integrity gate evaluates git status
      Then the integrity gate exits with code 1 and names the modified tracked path

  Rule: Specifications enforce Clean-Room provenance and accurate on-disk Skill inventory
    Scenario: Clean-Room audit rejects copied open-source implementation or third-party core replacement
      Given a specification document proposing architecture changes
      When the Clean-Room audit checks provenance and dependency rules
      Then any verbatim code copied from external repositories such as ANSYS-Workbench-mcp fails the check
      And any proposal replacing core server or solver dispatch with a third-party framework fails the check

    Scenario: Skill inventory reconciliation detects count mismatch against on-disk SKILL.md files
      Given 40 root SKILL.md files and 1 TRACK2_SKILL.md file exist under agents/skills/
      When an inventory audit compares on-disk files against a stale registry claiming 49 skills without reconciliation notes
      Then the inventory check reports a count drift mismatch and exits with code 1
```

### `Canary-06` 破壞性防線
- **注入破壞**：在測試治具中模擬對任一既有追蹤檔插入 1 行空白變更，或將 Skill 清冊比對期望值故意寫為 `49` 且不附差異說明。
- **預期失效結果**：Git 零變更守衛與 Skill 清冊對齊檢查必回傳 **`Exit Code 1`**，確保文件與程式碼邊界受客觀機器驗證保護。

---

## 8. `BDD-07`：gRPC 安全傳輸預設一致性、跨平台證書檢核與破壞性操作硬阻斷

- **對應改善項目**：`IMP-06`（PyAnsys 安全傳輸、版本相容矩陣、API 棄用與破壞性參數護欄）
- **對應 Story**：`FP-Story-09`（審查對接：[OPTIMIZATION_REVIEW_PLAN.md](OPTIMIZATION_REVIEW_PLAN.md) Gate B / Gate D）
- **實證基線問題**：[geometry/schemas.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/products/geometry/schemas.py#L10) 宣稱預設 `wnua`（且 `enum` 缺少 `"mtls"`），但實作層（`tools.py`/`facade.py`/`call_dispatch.py`/`session_state.py`）預設 `"insecure"`，且存在 `host`（`localhost` vs `127.0.0.1`）與 `connect_timeout`（`15` vs `30`）矛盾。此外 `PyTwin` `modify_pytwin_working_dir(erase=True)` 與 `PySystemCoupling` `case.open(coupling_step=...)` 為高風險破壞性操作（`[⏳ ACK]` 目前 `src/` 尚未實作對應呼叫，以下為未來 Wrapper 契約）。

### Example Mapping 摘要
- **Happy Path 1**：本機連線（`host` 屬於 `{"127.0.0.1", "localhost", "::1"}`）在 2024 R2 SP05+ / 2025 R1 SP04+ / 2025 R2 SP03+ / 2026 R1+（`[⏳ ACK]` 官方文件記載）下自動解析安全模式（Windows `wnua`、Linux/Docker `uds`），遠端自動解析 `mtls` 且預設 `connect_timeout=30`。
- **Edge Case 1（無效逾時與傳輸模式）**：`connect_timeout <= 0` 回傳 `INVALID_ARGUMENTS`；遠端 `host` 誤傳 `wnua`/`uds`，或跨 OS 本機誤傳不支援之模式（如 Linux/Docker 傳 `wnua`、不支援 `uds` 之 Windows 執行期傳 `uds`），一律 fail-fast 回傳 `INVALID_TRANSPORT_MODE`。
- **Edge Case 2（舊版 ANSYS 不靜默降級）**：對不支援預設安全傳輸的舊版 ANSYS（2024 R1–2024 R2 SP04）未顯式指定 `transport_mode="insecure"` 時，回傳 `UNSUPPORTED_SECURE_TRANSPORT`。
- **Error Case 3（`ANSYS_GRPC_CERTIFICATES` 跨平台缺失）**：只要最終解析模式為 `mtls`（**不論本機或遠端**），若變數缺失、Windows 僅設於 System-level、或 Linux/Docker 路徑不存在／不可讀，fail-fast 回傳 `MISSING_GRPC_CERTIFICATES`。
- **Error Case 4（破壞性操作未來 Wrapper 阻斷）**：呼叫 `PyTwin` `erase=True` 或 `PySystemCoupling` `case.open(coupling_step=...)` 且未顯式傳入 `allow_destructive=True` 時，一律硬阻斷並回傳 `DESTRUCTIVE_OP_BLOCKED`。

```gherkin
Feature: BDD-07 gRPC Transport Security Defaults, Certificate Validation, and Destructive Operation Guards
  As a platform security reviewer
  I want consistent secure gRPC defaults, strict error codes, and destructive-operation guards
  So that sessions never silently downgrade to insecure transport or delete user data unexpectedly

  Rule: Geometry transport defaults and boundary checks fail fast without silent downgrade
    Scenario Outline: Transport resolution and validation enforce host, OS, version, and timeout contracts
      Given the host platform is "<os>" and target ANSYS version is "<ansys_ver>"
      And the Geometry schema and runtime share defaults host "127.0.0.1" and connect_timeout 30
      When a client requests geometry connection with host "<host>", transport_mode "<mode>", and connect_timeout <timeout>
      Then the resolved outcome is "<outcome>"
      And the error code is "<error_code>"

      Examples:
        | os           | ansys_ver   | host         | mode     | timeout | outcome | error_code                   |
        | windows      | 2026R1      | 127.0.0.1    | default  | 30      | wnua    |                              |
        | linux_docker | 2026R1      | 127.0.0.1    | default  | 30      | uds     |                              |
        | windows      | 2026R1      | 10.0.0.5     | wnua     | 30      | error   | INVALID_TRANSPORT_MODE       |
        | linux_docker | 2026R1      | 127.0.0.1    | wnua     | 30      | error   | INVALID_TRANSPORT_MODE       |
        | windows      | 2024R1      | 127.0.0.1    | default  | 30      | error   | UNSUPPORTED_SECURE_TRANSPORT |
        | windows      | 2026R1      | 127.0.0.1    | default  | 0       | error   | INVALID_ARGUMENTS            |

    Scenario Outline: Any resolved mTLS session enforces cross-platform ANSYS_GRPC_CERTIFICATES validation
      Given the resolved transport_mode is "mtls" for host "<host>"
      And the platform environment is "<os>" with certificate state "<cert_state>"
      When the client validates gRPC certificate configuration
      Then the validation exits with error code "MISSING_GRPC_CERTIFICATES"

      Examples:
        | host      | os           | cert_state           |
        | 10.0.0.5  | windows      | missing              |
        | 10.0.0.5  | windows      | system_level_only    |
        | 127.0.0.1 | windows      | system_level_only    |
        | 10.0.0.5  | linux_docker | path_not_readable    |
        | 127.0.0.1 | linux_docker | missing              |

  Rule: Future destructive wrapper operations are hard-blocked unless explicitly acknowledged
    Scenario Outline: Destructive wrapper calls require explicit allow_destructive confirmation
      Given a future wrapper for "<operation>" is invoked with allow_destructive set to <allow>
      When the safety guard evaluates the call
      Then the call outcome is "<outcome>"
      And the error code is "<error_code>"

      Examples:
        | operation                              | allow | outcome | error_code             |
        | pytwin.modify_working_dir(erase=True)  | false | blocked | DESTRUCTIVE_OP_BLOCKED |
        | pytwin.modify_working_dir(erase=True)  | true  | allowed |                        |
        | systemcoupling.case_open(step=5)       | false | blocked | DESTRUCTIVE_OP_BLOCKED |
        | systemcoupling.case_open(step=5)       | true  | allowed |                        |
```

### `Canary-07` 破壞性防線
- **注入破壞**：在測試治具中 (a) 暫時將 `geometry` 預設傳輸改回 `"insecure"` 或移除 `ANSYS_GRPC_CERTIFICATES` User-level 檢核，或 (b) 強制將破壞性操作防護的 `allow_destructive` 預設改為 `True`。
- **預期失效結果**：對應 `BDD-07` 斷言（`UNSUPPORTED_SECURE_TRANSPORT`、`MISSING_GRPC_CERTIFICATES`、`DESTRUCTIVE_OP_BLOCKED`）必觸發失敗並回傳 **`Exit Code 1`**，證明安全傳輸與破壞性護欄測試非空轉假陽性。
