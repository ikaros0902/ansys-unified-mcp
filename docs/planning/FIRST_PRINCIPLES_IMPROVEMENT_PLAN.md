# `ANSYS-unified-MCP` 第一性原理深度分析與系統改善計畫（BMAD 總綱）

- **文件版本**：1.0.0
- **基準日期**：2026-12-28
- **目標工作區**：`d:\Ikaros\ANSYS-unified-MCP`（`ansys-unified-mcp` v3.0.0，`pyproject.toml`）
- **工程參考背景**：`d:\Ikaros\ACT_Test`
- **撰寫範圍與誠信聲明**：本文件為規劃與架構藍圖交付物，**未修改任何既有程式碼或追蹤文件**；所有外部開源專案（包含 `ANSYS-Workbench-mcp` 與跨軟體自動化方案）僅進行抽象架構原則比較，**嚴禁複製原始碼或引入第三方框架作為核心架構依賴**（Clean-Room 原則）。

---

## 1. 執行摘要與第一性原理核心命題

### 1.1 為什麼要從第一性原理重新檢視？

多數 AI 工程系統在演進過程中容易陷入「工具越多越強」的線性擴張誤區。對 `ansys-unified-mcp`（v3.0.0）執行實測盤點後發現，專案雖已具備健全的工程安全底座（`ExecutionSecurityMiddleware`、`Gatekeeper`、`SentinelQueue`、`WatchdogDaemon`、`CircuitBreaker`、`TokenBucketLicenseScheduler`），但在**資訊理論與計算經濟學的第一性原理**層面，仍存在根本性的架構張力：

1. **原語最小化定理（Minimal Primitive Principle）**：`docs/architecture/ARCHITECTURE.md` 明定核心理念為 `thin generic script runner`，但實測啟動（`ANSYS_MCP_PROFILE=all`）卻在握手指階段一次暴露 **178** 個工具、注入 **103,217 字元**（約 **25k–30k tokens**），而 `TOOL_REGISTRY` 總註冊項更達 **288** 項（223 Canonical + 65 Legacy Aliases）。
2. **有效產出／Token 消耗比定理（Effective Output / Token Ratio）**：依「AI Agent 輔助模擬工程：三階段學習路徑」（Lin, Ming Chih, © 2026 Ansys）第 2 頁揭示的核心法則——**「少數人建工具，全研發團隊受益」**。若每個日常工程任務都必須喚醒 LLM 讀取數萬 Token 的 MCP Schema 再臨時生成腳本，邊際 Token 成本永遠不為零；唯有將高頻穩定工作流固化為**確定性腳本與零 Token GUI（HTML/JS/CSS、`.ps1`、ACT、FastAPI）**，才能讓團隊邊際 Token 消耗趨近於 **0**。
3. **物理真實性不可讓渡定理（Non-Negotiable Physical Fidelity）**：在雙軌求解（Native Solver vs Benchmark/1D 近似）與幾何前處理中，僅檢核能量比例（如 `HG/IE < 10%`）並不足以保證物理正確。`D:\ANSYS_DOC\20261228_EPE_LS-DYNA_技術研究分享.pptx` 實證顯示，1D 模型與 3D LS-DYNA 在 Peak G（差達 $+11.59\text{ G}$）、峰值時間（差近 $5\text{ ms}$）與 SRS（差達 $+19.8\%$）存在系統性偏差，且 `HG/IE < 10%` 仍可同時發生 **$3.19\text{ mm}$** 接觸面穿透。

### 1.2 現況關鍵量化基線（2026-12-28 實測）

| 盤點維度 | 實測數值 | 來源位置 / 證據 |
| :--- | ---: | :--- |
| 預設啟動可見工具 (`list_tools`) | **178** | 雙入口皆硬寫預設 `ANSYS_MCP_PROFILE="all"`：[__main__.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/__main__.py#L235) 與 [server.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/server.py#L19) |
| 全量規範工具 (Canonical Tools) | **223** | 含 `tools/visibility.py` 預設隱藏 5 模組＋11 工具共 45 項 |
| `TOOL_REGISTRY` 總登錄項 | **288** | 223 Canonical + 65 `ALIAS_REGISTRY` 舊版別名 |
| 預設握手注入總字元數 | **103,217** | 描述 `29,021` 字元（平均 `163.0`）+ JSON Schema `74,196` 字元 |
| 全量 223 工具文字總字元數 | **139,690** | 描述 `37,406` 字元 + Schema `102,284` 字元 |
| 非 ASCII / 超長違規工具描述 | **10 / 1 / 16（舊口徑）** | 舊口徑僅計 `tools.py` docstring（213/223 全 ASCII）；新口徑納管 `schemas.py` JSON Schema 後，[geometry/schemas.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/products/geometry/schemas.py#L6-L55) 另含中文描述與 emoji 待清零 |
| Skills 檔案數多口徑漂移 | **40+1 vs 42 vs 49** | 磁碟實測 40 `SKILL.md`＋1 子技能 `TRACK2_SKILL.md`；`agents/skills/README.md` 列 42（含不存在的 `documentation/` 2 筆）；`ANSYS_MCP_EVOLUTION_PLAN.md` 記錄 49 |
| 官方 PyAnsys MCP 套件數對比 | **6 vs 7** | `pyproject.toml` `[official-mcp]` 列 6 套（含 `ansys-cfx-mcp`）；PyAnsys `projects.html` 標註 `✨ MCP` 徽章共 7 套（含 `PyAnsys Geometry`、`PyHPS`，無 `PyCFX`） |

---

## 2. 第一性原理假設檢討與根因診斷（`IMP-01` ~ `IMP-06`）

本節不預設任何現行架構設計為正確，逐一拆解「原設計假設 → 實測證據反駁 → 結構性根因 → 改善項目（`IMP-01`..`IMP-06`）」。

### 2.1 `IMP-01`：核心原語 vs 223/288 工具膨脹，以及官方 6 vs 7 PyAnsys MCP 邊界

- **既有假設**：「以 `ANSYS_MCP_PROFILE="all"` 單一進程載入全產品工具，讓 LLM 在單一會話擁有全量能力，再靠 `ans_session_set_workspace` 收斂即可。」
- **第一性原理反駁**：
  1. **Context Tax（上下文稅）先於執行發生**：主流 MCP 客戶端（Antigravity、Claude Desktop、Kiro CLI）在握手階段即快取 `tools/list`。當 `__main__.py`（L235）與 `server.py`（L19）雙入口預設 `ANSYS_MCP_PROFILE="all"` 時，會話一開始便強制吞入 178 個工具、103,217 字元 Schema（Top 5 模組佔比：`mechanical` 44、`geometry` 27、`fluent` 20、`workbench.tools_legacy_bridge` 12、`workbench.tools_live` 8 / `dyna` 8 / `session_manager_tools` 7）。在 128k–200k context window 中，光是「還沒開始做任何模擬」就先浪費 15%–20% 上下文並拉低工具選取準確率（Tool Confusion）。
  2. **原語原則遭細粒度包裝侵蝕**：`ARCHITECTURE.md` 定義核心原語為 `run_script`，但實際維護了大量單一參數或單一模板包裝（例如 `mechanical` 44 個中大量細粒度載荷／邊界變體、`workbench` 11 個 `create_*_system_live` 雖被列於 `DEFAULT_HIDDEN_TOOLS` 仍佔用註冊與維護成本）。
  3. **與官方 PyAnsys MCP 護城河重疊**：官方 `pyproject.toml` 已列出 **6** 套 MCP（`ansys-mechanical-mcp`、`ansys-fluent-mcp`、`ansys-mapdl-mcp`、`ansys-aedt-mcp`、`ansys-cfx-mcp`、`ansys-lumerical-mcp`），而官方 `https://docs.pyansys.com/version/dev/projects.html` 頁面上實際標註 `✨ MCP` 徽章者達 **7** 個（`PyFluent`, `PyMAPDL`, `PyAEDT`, `PyMechanical`, `PyAnsys Geometry`, `PyLumerical`, `PyHPS`）。若自研持續把能量耗在重造官方已提供的單產品 CRUD 工具，將失去差異化護城河。
- **根因定位**：預設 profile 採最大化暴露而非最小化核心暴露；`ans_list_domain_tools` 一次回傳完整 `parameters` JSON Schema 而無摘要分層；官方 MCP 與自研 MCP 尚未建立「官方接單產品通用 CRUD、自研聚焦跨產品 Workbench/ACT/SpaceClaim/DPF/物理門禁/確定性工作流」的執行邊界契約。
- **改善方向 (`IMP-01`)**：預設核心暴露收斂為 **Core Meta-Tools（$\le 20$ 工具）**；將 `ans_list_domain_tools` 升級為兩階段漸進揭露（Stage 1 `detail_level="summary"` 僅回傳工具名＋STE 摘要，Stage 2 `detail_level="schema"` 依單一 `tool_name` 查詢完整 Schema）；建立「官方 6/7 MCP 委派與差異化護城河矩陣」。

### 2.2 `IMP-02`：確定性腳本固化斷層與「少數人建工具、多數人零 Token 使用」缺口

- **既有假設**：「透過 MCP 動態讓 AI 現場組字串呼叫 `mechanical_run_script` 或 `workflow_run_*` 即足以交付給工程團隊使用。」
- **第一性原理反駁**：
  1. **每次重新生成腳本 = 重複支付隨機性風險與 Token 成本**：目前僅 `products/geometry/spaceclaim_scripts/` 沉澱了 7 個 `.ironpy` 與 `products/workbench/scripts/` 有 1 個 `.wbjn`；`products/mechanical/`（如 `mesh_ops.py`、`boundary_ops.py`）仍在 Python 內以字串拼接生成 IronPython 腳本。
  2. **缺少「階段 3 產品化交付層」**：對比 17 頁三階段簡報與 3 張實作截圖，成熟的 CAE AI 系統必須支援三種**零執行期 LLM Token** 的現場工具形態：
     - **形態 A（軟體內嵌 GUI）**：如 AEDT 2026 R1.4 Stackup Editor（IronPython + 內嵌 HTML/JS/CSS、Excel `Ctrl+C/V`、2D 截面即時預覽）。
     - **形態 B（零環境依賴桌面腳本）**：如 AEDT M×N Box Array `.ps1`（Windows 右鍵「用 PowerShell 執行」啟動 WinForms/WPF、即時計算總範圍、呼叫 COM 建模並顯示日誌，終端工程師免配 Python）。
     - **形態 C（區網 / 本地服務）**：MVC + FastAPI 非同步背景任務 + Swagger/HTML 報告 + 離線 `.whl`。
  3. **`ACT_Test` 實戰護欄未制度化納入**：`d:\Ikaros\ACT_Test` 已驗證四條關鍵規範——`compiled="true"` 檢查（`4.Script/utilities/check_act_compiled.py`）、嚴禁 `execfile`/`__file__`/`os.path.isfile`、內嵌腳本全英文 ASCII、重數學邏輯（如 `shell_pair_solver.py`）拆至 CPython 子程序透過檔交換協同。這些在 `ansys-unified-mcp` 尚未形成自動化「Skill → 確定性產物」封裝管線。
- **根因定位**：缺少標準化的「流程固化產線（Distillation Pipeline）」與「三層交付包裝規範（MCP 研發態 → CLI/Batch 腳本態 → `.ps1`/HTML/FastAPI 零 Token 應用態）」。
- **改善方向 (`IMP-02`)**：建立確定性腳本外部化與模板倉規範（消除 Python f-string 拼 ACT）、將 `ACT_Test` 的 `compiled="true"` / CPython 子程序橋接模式納入 Skill 固化標準、提供 CLI/FastAPI/`.ps1`/HTML 四種零 Token 交付入口契約。

### 2.3 `IMP-03`：執行期模型複雜度派工空白與 Token 浪費根因

- **既有假設**：「`docs/bmad/architecture.md` §3 已定義開發期 Story 01–06 的模型分層，足以控制成本與品質。」
- **第一性原理反駁**：
  1. **開發期分層 $\neq$ 執行期分層**：現有 `architecture.md` §3 只規範開發者如何派工寫 Story，但當終端用戶或協調代理在執行期呼叫 `ansys-unified-mcp` 時，系統完全沒有**執行期任務複雜度分類器與路由提示**。
  2. **高階模型被低階 I/O 吞噬**：簡單查版號（`ans_list_installed_versions`）、查 APIKB 簽名（`cli.py apikb-query`）、或跑已驗證的重複性案例，若沒有分流到 **Tier 0（零 Token CLI/GUI）** 或 **Tier 1（`flash_lite` / `flash`）**，會直接讓高階 `pro` 模型承擔 100% 讀取與格式檢查消耗。
  3. **Meta-Router 缺乏摘要模式**：`ans_list_domain_tools` 一次吐出數十個工具的完整 `parameters` Schema，導致呼叫一次即消耗大量輸入 Token，使輕量級 Tier 1 模型容易超出上下文預算或發生參數幻覺。
- **根因定位**：缺少 `Runtime Tiering Policy`（Tier 0 確定性零 Token / Tier 1 `flash_lite`–`flash` 路由與檢索 / Tier 2 `inherit` 常規單域編排 / Tier 3 `pro` 跨物理場架構與 Root-Cause 除錯）及 `Token Budget` 可觀測指標。
- **改善方向 (`IMP-03`)**：定義執行期四層派工路由器、將 `cli.py`（零 MCP 啟動副作用）接軌為 Tier 0 首選路徑、並為工具與 `ans_list_domain_tools` 引入分層摘要與預算守衛。

### 2.4 `IMP-04`：確定性腳本與雙軌物理真實性斷層

- **既有假設**：「透過 `BaseDualTrackDriver` 標註 `execution_mode="benchmark_fallback"`，以及用 `CircuitBreaker` 監控 `HG/IE < 5%` 或 `< 10%`，即可保證雙軌安全性與物理可靠性。」
- **第一性原理反駁**：
  1. **大量「Staging 假工具」與解析近似並存**：`tools/meta_router_registry.py` 內的 `VIRTUAL_DOMAIN_TOOLS` 僅做 Pydantic 參數驗證便回傳 `status="validated_staging"`；`products/aedt/driver.py` 的 `solve_hfss_patch()` 與 `solve_maxwell_magnetic_circuit()` 實際執行傳輸線腔體公式／磁路公式而非呼叫 `pyaedt`；`products/icepak/tools.py` 允許 `allow_synthetic=True` 產出合成結果，且契約欄位（`is_synthetic`）仍待與 `execution_mode` 全面統一。
  2. **1D 降階模型無法等價替代 3D 顯式動力學（EPE PPTX 實證）**：`20261228_EPE_LS-DYNA_技術研究分享.pptx` 用 49 組 ASTM D1596 / JSP 實驗與 3D LS-DYNA 回比證明，Python 1D 模型雖可用於逆向辨識初篩，但在 2 in / 3 in 泡棉工況下與 3D LS-DYNA Peak G 差達 **$+11.01\text{ G}$ ~ $+11.59\text{ G}$**、SRS 在 300 Hz 差達 **$+19.8\%$**、峰值時間差達 **$4.99\text{ ms}$**（18 in / 3 in）。
  3. **單看沙漏能指標存在致命盲區（EPE PPTX Slide 15 實證）**：`01` 材料在 `H36_T3_Q07`（$21.998\text{ ms}$）即使 `HG/IE < 10%`，下接觸面仍發生 **$3.19\text{ mm}$** 的幾何穿透；而 `08E-U01` 雖在 27/49 點觸發 `HG/IE >= 10%`，卻必須透過與實驗數據矩陣（MAPE、低估點數、最大低估幅度）比對才能選出主卡 `09E`（低估點數 9/49、最大低估 11.32%）。
  4. **缺少模型狀態防護原語**：對照 `ANSYS-Workbench-mcp`，本專案尚缺唯讀複本檢查（`inspect_model`）、修改前快照／回滾（`snapshot_model`/`restore_model`）與網格／時間步獨立性自動驗證（`verify_refinement`）。
- **根因定位**：`Gatekeeper` 與 `CircuitBreaker` 聚焦於「前置參數檢核」與「求解器能量日誌」，缺少**接觸幾何穿透量測閘門**、**網格／時間步獨立性驗證閘門**、**實測基準矩陣對齊合約**，以及**1D/解析近似與 3D 商業求解器的硬性分級標示**。
- **改善方向 (`IMP-04`)**：統一 `execution_mode` 五級真值契約（`native_solver` / `reduced_order_1d` / `benchmark_fallback` / `validated_staging` / `synthetic_mock`）與雙軌溯源信封欄位（`is_commercial_solver_result`、`signoff_eligible`、`scope_disclaimer`、`valid_envelope`）；在 `Gatekeeper` 與 `WatchdogDaemon` 新增接觸穿透距離檢查與 `verify_refinement` 收斂獨立性閘門、導入模型複本唯讀檢查與快照還原原語。

### 2.5 `IMP-05`：文件與 Skill 清冊漂移（40+1 vs 42 vs 49）、STE-100 治理不全與 Clean-Room 邊界

- **既有假設**：「`agents/skills/README.md` 與 `docs/index.md` 代表當前系統真實狀態，且 `shared.INSTRUCTIONS` 已合規即代表 MCP 工具說明合規。」
- **第一性原理反駁**：
  1. **三處清冊實測互不相符**：
     - 磁碟實測：`agents/skills/` 下共有 **40** 份 `SKILL.md` + **1** 份子技能 `materials-reliability/pcb-warpage-analysis/references/odb_workflow/TRACK2_SKILL.md`（合計 41 份 `*SKILL*.md`）。
     - `agents/skills/README.md`：宣稱「共 42 個技能，13 個模組分類」，其全量清冊內仍列出已不存在於磁碟的 `documentation/ansys-ensight-adr` 與 `documentation/pdf-to-md`（`Test-Path` 為 `False`）。
     - `docs/planning/ANSYS_MCP_EVOLUTION_PLAN.md`：記錄舊歷史口徑 **49** 個 `SKILL.md`。
  2. **過時白皮書掛在入口索引**：`docs/index.md` 仍連結 2026-09-14 v2.0 `ANSYS_UNIFIED_MCP_ARCHITECTURE_AND_SPECIFICATION_REPORT.md`，該檔引用已移除的 `drivers/sim_impl.py` 與 `tools/mechanical.py`，容易誤導 AI 代理。
  3. **ASD-STE100 僅覆蓋頂層 `INSTRUCTIONS`**：靜態掃描 223 個工具描述發現 **10** 個含中文非 ASCII（`sentinel_tools.py` 4 個、`intent_tools.py` 1 個、`session_manager_tools.py` 5 個）、1 個單句 36 字（`ans_session_connect`）、16 個冗長描述（Top 1 為 `geometry_create_hole_groups` 1,250 字元）。
- **根因定位**：文件與 Skill 數量靠人工手寫同步，缺乏以程式直接盤點磁碟與 AST 的單一真相來源（SSOT）對帳閘門；`BUSINESS_RULES.md` Rule M02 僅檢查 `shared.INSTRUCTIONS`。
- **改善方向 (`IMP-05`)**：建立自動同步的 `Skills & Tools SSOT` 稽核門禁、將過時 v2.0 報告標註退場、把 ASD-STE100 機械審計擴展至全量工具描述與 Meta-Router 目錄摘要，並以 Git Diff/Clean-Room 守衛確保零污染。

### 2.6 `IMP-06`：PyAnsys 安全傳輸預設矛盾、版本/棄用風險與破壞性操作裸露

- **既有假設**：「`geometry` 等產品工具預設使用 `insecure` 即可簡化本機連線，且外部 SDK 版本與破壞性參數交由使用者自行把關。」
- **第一性原理反駁**：
  1. **實作與 Schema 自我矛盾且違反安全預設原則**：[geometry/schemas.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/products/geometry/schemas.py#L10) 宣稱預設 `wnua` 且 `enum` 缺 `"mtls"`，但 [geometry/tools.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/products/geometry/tools.py#L38)、[geometry/facade.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/products/geometry/facade.py#L154)、[geometry/call_dispatch.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/products/geometry/call_dispatch.py#L312) 與 [geometry/session_state.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/products/geometry/session_state.py#L22) 皆預設 `"insecure"`，並存在 `host`（`localhost` vs `127.0.0.1`）與 `connect_timeout`（`15` vs `30`）不一致。
  2. **官方安全傳輸與版本矩陣全面轉向預設加密（`[⏳ ACK]` 來源：`docs/pyansys-knowledge/`）**：2024 R2 SP05+ / 2025 R1 SP04+ / 2025 R2 SP03+ / 2026 R1+ 預設啟用 `wnua`/`uds`/`mtls`，且 Windows 上 `ANSYS_GRPC_CERTIFICATES` 僅讀 User-level；同時存在 `pyproject.toml`（`>=3.12`）與 `PyEnSight 3.8–3.11`/`PyHPS 3.9–3.12`/`PyScadeOne .NET 8` 的落差、`PyPrimeMesh` 1:1 鎖定、`PyDYNA` 棄用 `solvers`/`pre`、`PyAEDT` COM 棄用及 `PyFluent` 不支援 Pro license 等硬限制。
  3. **高風險破壞性操作缺乏顯式護欄（`[⏳ ACK]`）**：`PyTwin` `modify_pytwin_working_dir(erase=True)` 會清空非空目錄、`PySystemCoupling` `case.open(coupling_step=...)` 會刪除後續 restart 檔。
- **根因定位**：缺乏跨產品統一的 gRPC 安全傳輸契約、啟動前置版本/棄用檢核表，以及未來破壞性 Wrapper 的硬阻斷預設。
- **改善方向 (`IMP-06`)**：落地 `FP-Story-09` 與 `BDD-07`/`Canary-07`——統一 `geometry` `enum`（含 `"mtls"`）、`host`/`connect_timeout` 預設與 5 個顯式錯誤碼（`INVALID_ARGUMENTS`、`INVALID_TRANSPORT_MODE`、`UNSUPPORTED_SECURE_TRANSPORT`、`MISSING_GRPC_CERTIFICATES`、`DESTRUCTIVE_OP_BLOCKED`）。

---

## 3. 全來源追溯矩陣與跨軟體對標表

### 3.1 五大指定輸入來源追溯矩陣

| 來源編號 | 來源名稱與路徑 | 關鍵實證與事實細節 | 對應根因與改善項目 |
| :--- | :--- | :--- | :--- |
| **SRC-01** | `D:\ANSYS_DOC\20261228_EPE_LS-DYNA_技術研究分享.pptx`（21 頁） | • 49 組 ASTM D1596 / JSP 首次落摔實驗（18/30/36 in × 1/2/3 in），比較 `01`/`08E`/`09E`/`08E-U01`；選定 `09E` 為主卡（MAPE 11.94%、低估 9/49、最大低估 11.32% 優於 `08E` 16.75%）。<br>• Slide 12–14, 18：`Python 1D`（$m\ddot{x} = mg - A\sigma(\varepsilon, r)$）vs 3D `LS-DYNA`：Peak G 差 $-1.63\text{ G}$ ~ $+11.59\text{ G}$、峰值時間差達 $+4.99\text{ ms}$、SRS（300 Hz）差 $-13.0\%$ ~ $+19.8\%$。<br>• Slide 11, 15：`08E-U01` 有 27/49 點 `HG/IE >= 10%`；`01` 材料於 `H36_T3_Q07`（21.998 ms）在 `HG/IE < 10%` 下仍出現 **$3.19\text{ mm}$** 下接觸面幾何穿透。<br>• Slide 16, 19–21：3 款泡棉（EPE 1.7/6 pcf、PU 1.1 pcf）45 件壓縮規格與全矩陣比較圖。 | `IMP-04`（1D/3D 嚴格分流標記、幾何穿透距離檢查、實驗基準矩陣驗證）<br>`FP-Story-06`, `FP-Story-07` |
| **SRC-02** | 17 頁簡報「AI Agent 輔助模擬工程：三階段學習路徑」（Lin, Ming Chih, © 2026 Ansys） | • Slide 2：**「少數人建工具，全研發團隊受益」**（專家建流程 → 固化工具 → 其他工程師免懂 AI 直接使用）。<br>• Slide 4, 8–16：階段 1（單點：`pyaedt-mcp` + `.venv` + Git Diff 安全網）→ 階段 2（全流程 Skill：`references/`/`scripts/`/`assets/` + `uv` + HTML 報告 + `.env`）→ 階段 3（產品化：MVC + FastAPI 非同步背景任務 + GUI 拖放防呆 + `.whl`/`.exe`/內網服務）。<br>• Slide 5–7：Vibe Coding 與上線系統性（18 項指標）落差；工程師由「泥水匠」轉型「建築師」。 | `IMP-02`（Stage 3 產品化與零 Token 交付）<br>`IMP-03`（有效產出／Token 比優化）<br>`FP-Story-03`, `FP-Story-04`, `FP-Story-05` |
| **SRC-03** | 3 張 GUI 實作截圖（`media_1798440306819_38030a47.jpg`、`4c753d4a.jpg`、`00363853.png`） | • **圖 1（Stackup Editor）**：AEDT 2026 R1.4 內嵌 **IronPython + HTML/JS/CSS** 疊構編輯器（讀取 13 層、支援 Excel `Ctrl+C/V`、2D 截面預覽與總厚度 80.1 mil 即時重算、零 LLM Token）。<br>• **圖 2 & 3（M×N Box Array `.ps1`）**：Windows 檔案總管右鍵「**用 PowerShell 執行**」`create_box_array_ng.ps1` / `box_array_gui.ps1` 啟動 WinForms GUI（選 AEDT 2026.1、填 M×N 與間距、即時顯示 `共 9 個 box，總範圍 40 x 40 mm`、可選啟動視窗、即時進度日誌）。 | `IMP-02`（低門檻零 Token GUI/腳本模板庫：HTML/JS/CSS 內嵌面板與 `.ps1` 右鍵啟動器）<br>`FP-Story-04` |
| **SRC-04** | 外部參考 `https://github.com/hongwenwang36-eng/ANSYS-Workbench-mcp` | • **Clean-Room 僅比對架構（零程式碼複製）**：精簡暴露 **79** tools + **3** Resources；支援 Live Bridge（Workbench JSON、ICEM Tcl）與 Batch（SpaceClaim、獨立 Meshing `generate_ansys_mesh`、System Coupling 雙向 FSI）；混合 **Qwen3 + BM25 RAG** 支援原文分頁回讀；提供 `inspect_model`（複本讀取）、`snapshot_model`/`restore_model`、`verify_refinement`（網格/時間步獨立性）、`setup.cmd -CheckLicense` 真實授權冒煙驗證。 | `IMP-01`（工具數收斂至核心集）<br>`IMP-04`（唯讀複本檢視、快照還原、`verify_refinement`）<br>`IMP-05`（Clean-Room 邊界）<br>`FP-Story-01`, `FP-Story-07`, `FP-Story-08` |
| **SRC-05** | 模型複雜度派工規範 ＋ `d:\Ikaros\ACT_Test` 背景實踐 | • **模型分層派工**：主對話框僅負責派工與回覆；依任務複雜度分派至 `flash_lite` / `flash` / `inherit` / `pro`。<br>• **`ACT_Test` 工程實踐**：`compiled="true"` 護欄（`check_act_compiled.py`）、ACT/SCDM 全英文 ASCII、禁止 `execfile`/`__file__`/`os.path.isfile`、重數學拆至 CPython 子程序（如 `shell_pair_solver.py`）。 | `IMP-02`（ACT 編譯相容與雙軌子程序規範）<br>`IMP-03`（執行期＋開發期模型分層派工）<br>`FP-Story-03`, `FP-Story-05` |

### 3.2 跨軟體 CAE / CAD MCP 與自動化方案對標表（Clean-Room 架構比較）

| 比較維度 | COMSOL Multiphysics | Abaqus (SIMULIA) | SolidWorks (Dassault) | Creo Parametric (PTC) | `ANSYS-Workbench-mcp`（開源參考） | `ANSYS-unified-MCP` 目標演進態 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **底層自動控制介面** | 統一 Java / Python API + LiveLink；支援官方 **COMSOL MCP Server** | 內嵌 Python 腳本（`abaqus python` / Replay `.rpy`）與 `.inp` deck | **COM API**（VBA / C# / `win32com`）遍歷 FeatureManager 樹 | **J-Link (Java)**、Pro/TOOLKIT (C/C++)、Creo Py | Workbench JSON Bridge + ICEM Tcl + 獨立 Batch 子程序 | **雙軌整合**：PyAnsys 官方 MCP/gRPC + Workbench JSON + IronPython/ACT 獨立腳本倉 |
| **工具粒度與表面策略** | 模型物件導向單一語法（Model Builder 樹同步），工具集中 | 薄 Python Script Runner + 結果讀取器，不膨脹上百個單點包裝 | 依特徵/組合件摘要暴露，避免把數百個 COM Method 全部映射為 MCP Tool | 非同步 Socket 代理 + 參數與質量查詢原語 | **79** 工具 + **3** Resources（精簡實戰導向） | **Core $\le 20$ 恆可見工具** + 兩階段漸進 Meta-Router + 委派官方 6/7 MCP |
| **上下文與狀態呈現** | 直接對照 Model 樹節點與研究步驟 | 讀取 `.msg`/`.dat`/`.odb` 摘要統計 | 特徵依賴圖 + 邊界盒/面數語意 JSON（避免傾倒完整 B-Rep） | 再生（Regenerate）狀態與干涉/質量屬性摘要 | `inspect_model` 複本唯讀 + `snapshot_model`/`restore_model` | 新增模型唯讀複本檢查與快照回滾原語；B-Rep/網格僅輸出結構化摘要 |
| **非同步與長求解治理** | 批次 Solver 與授權狀態輪詢 | 提交 `.inp` 後輪詢 `.sta`/`.msg` 避免連線逾時 | 同步 GUI 操作居多，長計算交 Simulation 獨立佇列 | 異步 Agent 執行重生成與輸出 | `start_ansys_job` / `get_ansys_job` + 日誌診斷 | 持久化 `SentinelQueue` + `WatchdogDaemon` + `TokenBucketLicenseScheduler` |
| **物理驗收與收斂閉環** | 內建 Mesh/Time-step Study 參數掃描 | 收斂診斷腳本檢視殘差與接觸穿透 | 幾何干涉檢查 + 有限元應力收斂檢查 | 質量/公差再生驗證 | `verify_physics` + `verify_refinement`（網格/時間步獨立性）+ 零字節濾除 | 補齊**接觸穿透距離閘門**、`verify_refinement` 獨立性閘門與實驗 MAPE 矩陣 |
| **零 Token 現場交付** | COMSOL Application Builder（編譯獨立 GUI App） | Abaqus RSG Plug-in GUI（免寫程式填表） | SolidWorks Macro / Task Pane Add-in | Creo Mapkey / UI Toolkit 對話框 | `setup.cmd -CheckLicense` 冒煙腳本 | **三層交付**：HTML/JS/CSS 內嵌面板 + `.ps1` 右鍵 GUI + FastAPI/CLI 零 Token 服務 |

---

## 4. 六維改善計畫、優先順序、風險矩陣與量化目標

### 4.1 改善項目總覽與 P0–P3 優先順序矩陣

| 優先級 | 改善 ID | 改善主題 | 核心交付摘要 | 對應 Story |
| :---: | :--- | :--- | :--- | :--- |
| **P0** | **`IMP-01`** | MCP 工具表面瘦身與漸進揭露 | 雙入口（`__main__.py`、`server.py`）預設/可選 `core` 啟動暴露 $\le 20$ 工具；`ans_list_domain_tools` 支援 `detail_level="summary"|"schema"` 搭配單一 `tool_name`；明確劃定官方 6/7 MCP 委派邊界。 | `FP-Story-01`, `FP-Story-02` |
| **P0** | **`IMP-06`** | PyAnsys 安全傳輸、版本相容矩陣、API 棄用與破壞性參數護欄 | 統一 `geometry` `transport_mode`（補 `"mtls"`）、`host="127.0.0.1"`、`connect_timeout=30` 與失敗錯誤碼；納管 `ANSYS_GRPC_CERTIFICATES` 跨平台規則、版本/棄用/授權護欄與未來破壞性操作 Wrapper 硬阻斷契約。 | `FP-Story-09` |
| **P0** | **`IMP-04`** | 物理真實性、1D/3D 分流與穿透閘門 | 強制區分五級 `execution_mode`（`native_solver`/`reduced_order_1d`/`benchmark_fallback`/`validated_staging`/`synthetic_mock`）並強制輸出 `is_commercial_solver_result`/`signoff_eligible`/`scope_disclaimer`/`valid_envelope`；新增接觸幾何穿透距離規則與 `verify_refinement` 收斂獨立性檢查；導入複本檢查與快照還原。 | `FP-Story-06`, `FP-Story-07` |
| **P1** | **`IMP-02`** | 確定性腳本固化與零 Token GUI 交付層 | 消除 Python 內拼裝 ACT 字串，外部化至版本化 `.ironpy`/`.wbjn`；納入 `ACT_Test` `compiled="true"` 與 CPython 子程序規範；定義 `.ps1` GUI、HTML/JS/CSS 與 FastAPI 三種零 Token 交付包契約。 | `FP-Story-03`, `FP-Story-04` |
| **P1** | **`IMP-03`** | 任務複雜度分層與成本感知模型路由 | 建立 Tier 0（零 Token CLI/GUI）→ Tier 1（`flash_lite`/`flash`）→ Tier 2（`inherit`）→ Tier 3（`pro`）執行期派工規格與 Token 預算可觀測紀錄。 | `FP-Story-05` |
| **P2** | **`IMP-05`** | 清冊 SSOT 對齊、全表面 STE-100 與 Clean-Room 門禁 | 修正 40+1 vs 42 vs 49 漂移並設自動化對帳腳本；歸檔 v2.0 過時報告；全量 223 工具 docstring ＋ `schemas.py` JSON Schema 推進 ASD-STE100；Clean-Room 與零既有檔修改守衛。 | `FP-Story-08` |
| **P3** | **跨期演進** | 官方 `ansys-common-mcp` 共用層試點整合 | 在 P0–P2 穩定後，依 `ANSYS_MCP_EVOLUTION_PLAN.md` P2/P4 對 Mechanical/Fluent/MAPDL/AEDT/Geometry 官方 MCP 進行 A/B 等價試點與相容退場。 | 繼承既有 Evolution Plan |

### 4.2 有效產出／Token 消耗比（Effective Output / Token Ratio）量化目標

| 指標 | 現況基線 (2026-12-28) | Phase 1 目標（工具瘦身與路由） | Phase 2 目標（固化腳本與零 Token 交付） | 量測方式 |
| :--- | :---: | :---: | :---: | :--- |
| **啟動握手注入字元／Token 數** | `103,217` 字元（~25k–30k tokens） | $\le 12,000$ 字元（~3k tokens，降幅 $\ge 88\%$） | $\le 8,000$ 字元（~2k tokens） | `tools/list` 序列化字元統計 |
| **單次 Domain 探索回傳開銷** | 全量 JSON Schema 傾倒 | 摘要模式 $\le 150$ 字元／工具（降幅 $\ge 75\%$） | 含快取命中＋按需單工具展開 | `ans_list_domain_tools(detail_level="summary")` |
| **高頻重複作業 LLM Token 消耗** | 每次重新由 LLM 組腳本（>10k tokens/次） | Tier 0/1 分流降載 50% | **0 LLM Tokens**（`.ps1` / HTML / FastAPI / CLI 直接執行） | 任務執行軌跡與 `.ps1`/CLI 覆蓋率 |
| **工具描述 STE-100 與 ASCII 合規率** | 舊口徑 `213/223` 全 ASCII（僅計 `tools.py` docstring）；新口徑納管 `schemas.py` 待全量盤點 | **100%** 全 ASCII + 零超 25 字長句（Core） | **100%** 全量 docstring + `schemas.py` 合規 | `check_file_policy` + STE-100 機械審計 |
| **安全傳輸預設一致性（gRPC）** | `geometry/schemas.py` 預設 `wnua`（缺 `mtls`）vs 實作預設 `insecure` | **100%** 跨檔一致 + 錯誤碼契約通過 | 100% 產品對齊版本 SP 安全門檻（`[⏳ ACK]` 實機驗證） | `BDD-07` + `Canary-07` + Gate B |
| **版本 / Python / 棄用矩陣覆蓋率** | 未納管（`pyproject.toml` `>=3.12` 與 48 專案文件存在落差） | 100% 納入 48 專案知識庫靜態對照 | 100% 啟動前置版本與棄用警告阻斷（`[⏳ ACK]`） | Gate C（[OPTIMIZATION_REVIEW_PLAN.md](../testing/OPTIMIZATION_REVIEW_PLAN.md)） |
| **物理假陽性攔截覆蓋率** | 僅能量比（遺漏接觸穿透與 1D 越權） | 補齊五級 `execution_mode`＋溯源信封（`is_commercial_solver_result`/`signoff_eligible`/`scope_disclaimer`/`valid_envelope`）與穿透規則 | 100% 顯式/網格任務經穿透＋獨立性閘門 | BDD `BDD-04` + Canary 破壞測試 |

### 4.3 風險與緩解矩陣（Risk & Mitigation Matrix）

| 風險 ID | 風險描述 | 影響程度 | 發生機率 | 緩解策略與回退機制 |
| :--- | :--- | :---: | :---: | :--- |
| **RSK-01** | 收斂預設可見工具為 `core` 後，舊版外部自動化腳本或習慣呼叫全量工具的使用者找不到工具 | 高 | 中 | 保留 `ANSYS_MCP_PROFILE="all"` 向後相容開關與 `AliasRoutingMiddleware` 透明重導；於 `INSTRUCTIONS` 引導代理優先呼叫 `ans_list_domain_tools` 探索並依需開啟 `ans_session_set_workspace`。 |
| **RSK-02** | MCP 客戶端（Antigravity / Codex / Claude Desktop）快取啟動期 `tools/list`，動態切換 `workspace` 後介面未即時刷新 | 中 | 高 | 核心暴露保留 `ans_list_domain_tools` + `ans_call_domain_tool` 雙元路由器，無須客戶端重刷 `tools/list` 即可直接跨領域呼叫任何工具。 |
| **RSK-03** | 將現有工作流固化為 `.ps1` / HTML GUI 後，Windows 執行原則（ExecutionPolicy）或離線環境阻擋執行 | 中 | 中 | 延用 `scripts/maintenance/launch_spaceclaim_auto.bat` 包裝策略（以 `.bat` 搭配 `-ExecutionPolicy Bypass` 呼叫 `.ps1`），並保留純 CLI 入口（`cli.py`）作為無 GUI 備援。 |
| **RSK-04** | 新增幾何穿透與 `verify_refinement` 門禁導致合法粗網格快速初篩被過度阻斷 | 中 | 中 | 採分級處置：初篩設 `diagnostic_mode="screening"` 發出 WARNING（允許觀察）；正式簽收模式 `diagnostic_mode="signoff"` 強制阻塞 `penetration > threshold` 或未完成網格獨立性檢核者。 |
| **RSK-05** | Clean-Room 參考外部開源專案（`ANSYS-Workbench-mcp` 等）時誤觸授權或程式碼抄襲風險 | 高 | 低 | 嚴格執行僅比對抽象介面契約（不複製程式碼、不引入第三方核心依賴），並於 `docs/maintenance/EXTERNAL_SOURCE_ADOPTION.md` 記錄查閱邊界。 |
| **RSK-06** | 舊版 ANSYS（2024 R1–2024 R2 SP04，`[⏳ ACK]`）或企業 Proxy 環境不支援預設安全 gRPC / Windows 誤設 System-level `ANSYS_GRPC_CERTIFICATES`（`[⏳ ACK]`）導致連線失敗 | 高 | 高 | 嚴格禁止靜默降級為 `insecure`；明確回傳 `UNSUPPORTED_SECURE_TRANSPORT` / `MISSING_GRPC_CERTIFICATES` 並引導顯式設定或移至 Windows User-level 環境變數。 |

### 4.4 分期實施路線圖（Roadmap）

- **Stage A（P0 基線收斂，1–2 週）**：`FP-Story-01`（Core 瘦身與漸進摘要）→ `FP-Story-02`（官方 6/7 MCP 邊界與委派規範）→ `FP-Story-06`（`execution_mode` 嚴格標記與 `VIRTUAL_DOMAIN_TOOLS` 標示）→ `FP-Story-07`（接觸穿透、模型快照還原與獨立性閘門）→ `FP-Story-09`（安全傳輸一致性、版本/棄用護欄與破壞性操作硬阻斷）。
- **Stage B（P1 固化與路由，2–3 週）**：`FP-Story-03`（腳本外部化與 ACT 編譯/CPython 子程序固化標準）→ `FP-Story-04`（Stage 3 零 Token `.ps1`/HTML/FastAPI 交付範本）→ `FP-Story-05`（執行期四層模型派工與 Token 預算可觀測性）。
- **Stage C（P2 治理與閉環，1 週）**：`FP-Story-08`（Skills 40+1/42/49 SSOT 對帳、v2.0 報告退場標示、全表面 STE-100 與 Clean-Room CI 門禁）。

---

## 5. 與既有規劃文件之繼承／增補／取代界線

為維持文件連續性且嚴守「不改動既有追蹤文件」約束，本計畫與專案既有文件之關係界定如下：

1. **繼承 `docs/bmad/`（2026-12-17，`Story 01..06`）**：
   - 既有 `Story 01..06` 聚焦於「IP/路徑清理、Icepak 契約、>1,000 行 MVC 拆分、`SentinelQueue` 持久化、離線 wheelhouse、`execution_mode` 基礎統整」。
   - 本計畫視 `Story 01..06` 為**底座衛生與 MVC 層（Base Hygiene Layer）**，不重複編號或推翻，而是以獨立命名 **`FP-Story-01` ~ `FP-Story-09`** 向上增補「工具表面瘦身、三階段零 Token 交付、執行期模型派工、物理穿透與獨立性門禁、Skills SSOT 對帳、安全傳輸與破壞性操作護欄」。
   - `docs/bmad/architecture.md` §3 原僅定義開發期模型派工，本計畫於 `FP-Story-05` 增補**執行期（Runtime）四層派工矩陣**形成雙軌完整規範。
2. **繼承並校準 `docs/planning/ANSYS_MCP_EVOLUTION_PLAN.md`（2026-11-17）**：
   - 沿用其「官方 MCP 接手通用單產品 CRUD、自研聚焦跨產品 Workbench/ACT/SpaceClaim/DPF」策略及 `B01..B16` 實機試點邏輯。
   - 增補修正基準口徑：將工具數從舊 218 更新為 2026-12-28 實測 **223 Canonical / 288 Registry / 178 預設暴露**；Skill 數從 49 更正為實測 **40 `SKILL.md` + 1 `TRACK2_SKILL.md`**；官方 MCP 清單明確並陳 `pyproject.toml` **6 套**與 PyAnsys `projects.html` **7 套 `✨ MCP`** 之差異。
3. **繼承並擴展 `docs/testing/BUSINESS_RULES.md`**：
   - 保留 `P01..P03`、`D01..D02`、`M01..M03`、`C01`。
   - 透過本次 M2 獨立產出之 `docs/testing/IMPROVEMENT_BDD_SPECS.md` 與 `docs/architecture/TOOL_DESCRIPTION_STE100_SPEC.md`，將 Rule M02 的 STE-100 強制範圍由 `shared.INSTRUCTIONS` 擴展至全量工具描述與 `Meta-Router` 摘要，並新增幾何穿透、Clean-Room 與安全傳輸／破壞性操作規則（`BDD-01..BDD-07`）。
4. **標示過時待退場文件（Supersede Candidate）**：
   - `docs/architecture/ANSYS_UNIFIED_MCP_ARCHITECTURE_AND_SPECIFICATION_REPORT.md`（v2.0, 2026-09-14）仍將已刪除的 `drivers/sim_impl.py`、`tools/mechanical.py`、`SKILLs/` 列為現況，建議於後續維護任務將其移入 `docs/archive/` 並更新 `docs/index.md`（本次規劃不直接編輯該等既有檔）。

---

## 6. BMAD 整體藍圖與垂直分片故事（`FP-Story-01` ~ `FP-Story-09`）

### 6.1 BMAD 四階段總覽（Brief → PRD → Architecture Delta → Sharded Stories）

- **Phase 1 — Brief（核心問題與非目標）**：解決 `ansys-unified-mcp` 上下文膨脹（103k 字元握手）、缺乏零 Token 交付層、缺乏執行期模型複雜度路由、以及雙軌/物理穿透驗證盲區。**非目標**：本階段不改動程式碼、不直接引入開源框架替代自有核心、不要求無授權環境實跑商業求解器。
- **Phase 2 — PRD（可驗證產品需求）**：
  1. `FP-PRD-01`：核心啟動暴露工具數 $\le 20$，握手字元降幅 $\ge 88\%$，Meta-Router 摘要模式降幅 $\ge 75\%$。
  2. `FP-PRD-02`：確定性工作流可匯出為零 Token `.ps1` GUI / HTML/JS/CSS / CLI / FastAPI 包，且符合 `ACT_Test` `compiled="true"` 與純 ASCII 規範。
  3. `FP-PRD-03`：具備四層執行期派工規格與 `TokenBucket` / Token 預算稽核欄位。
  4. `FP-PRD-04`：100% 工具嚴格回報 5 級 `execution_mode`；顯式/網格任務強制經過幾何穿透距離檢查與 `verify_refinement` 獨立性檢查。
  5. `FP-PRD-05`：Skills 盤點（40+1）、工具描述全量 STE-100（`TOOL_DESCRIPTION_STE100_SPEC.md`）與 Clean-Room 守衛實現自動化 0 漂移。
  6. `FP-PRD-06`：全產品 gRPC 安全傳輸預設一致（含 `geometry` 補 `"mtls"`、`host`/`connect_timeout` 收斂）、不靜默降級、跨平台 `ANSYS_GRPC_CERTIFICATES` 檢核、版本/棄用護欄與未來破壞性操作 Wrapper 硬阻斷（`IMP-06` / `FP-Story-09`）。
- **Phase 3 — Architecture Delta（架構增量）**：在既有四層 MVC（View → Controller → Service → Core/Bridge）上，新增 (a) **Progressive Meta-Router** 摘要快取層、(b) **Stage 3 Packaging Templates**（`scripts/deploy/` 與獨立 `.ironpy`/`.wbjn` 倉）、(c) **Runtime Complexity Router**、(d) **Model Snapshot & Geometric Penetration Gate**，以及 (e) **SSOT Governance Validator**。

### 6.2 跨里程碑識別碼對齊表（對應 `SPEC.md` §5.1 與 [OPTIMIZATION_REVIEW_PLAN.md](../testing/OPTIMIZATION_REVIEW_PLAN.md)）

| 改善項目 ID | 改善主題 | 對應 BMAD Stories | 對應 BDD 規則（見 [IMPROVEMENT_BDD_SPECS.md](../testing/IMPROVEMENT_BDD_SPECS.md)） | 對應 Canary 防線 |
| :--- | :--- | :--- | :--- | :--- |
| **`IMP-01`** | MCP 工具表面瘦身、漸進揭露與官方 MCP 護城河分工 | `FP-Story-01`, `FP-Story-02` | `BDD-01` | `Canary-01` |
| **`IMP-02`** | 三階段 Skill 固化與零 Token GUI/腳本交付層（`.ps1`/HTML/ACT） | `FP-Story-03`, `FP-Story-04` | `BDD-02` | `Canary-02` |
| **`IMP-03`** | 任務複雜度分層派工與成本感知模型／Token 路由 | `FP-Story-05` | `BDD-03` | `Canary-03` |
| **`IMP-04`** | 物理真實性、1D/3D 分流與幾何穿透／獨立性門禁 | `FP-Story-06`, `FP-Story-07` | `BDD-04` | `Canary-04` |
| **`IMP-05`** | 文件與 Skill 清冊對齊、ASD-STE100 全表面治理與 Clean-Room 邊界 | `FP-Story-08` | `BDD-05`, `BDD-06` | `Canary-05`, `Canary-06` |
| **`IMP-06`** | PyAnsys 安全傳輸、版本相容矩陣、API 棄用與破壞性參數護欄 | `FP-Story-09` | `BDD-07` | `Canary-07` |

### 6.3 分片故事清單（Sharded Stories：`FP-Story-01` ~ `FP-Story-09`）

---

#### `FP-Story-01`：核心 Profile 收斂與 Meta-Router 兩階段漸進揭露

- **優先級**：`P0` ｜ **對應**：`IMP-01` ↔ `BDD-01` ｜ **建議模型分層**：`inherit` / `pro`（`loop_reviewer` 獨立審查）
- **目標**：將預設或 `core` 模式啟動暴露工具壓縮至 $\le 20$ 項通用核心與路由原語，並為 `ans_list_domain_tools` 新增 `detail_level`（`"summary"` vs `"schema"`）與單一 `tool_name` 過濾參數，徹底消除握手階段 103k 字元上下文膨脹。
- **具體模組介面簽名與目標檔案路徑**：
  - [__main__.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/__main__.py#L235)（既有待改）
    - 新增或收斂設定常數：`DEFAULT_PROFILE: str = "core"`（保留 `ANSYS_MCP_PROFILE="all"` 完整相容切換），`_load_server_modules(profile: str) -> None` 支援 `"core"` 僅載入 `tools/*.py` 核心模組並延遲載入 `products/*/tools.py`。
  - [server.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/server.py#L19)（既有待改 — **第二入口同步收斂**）
    - `_active_profile` 預設值必須由 `"all"` 同步改為引用 `DEFAULT_PROFILE`（`"core"`），避免 `fastmcp run ansys_unified_mcp.server:mcp` 繞過收斂仍注入全量 178 工具。
  - `src/ansys_unified_mcp/tools/visibility.py`（既有待改）
    - `CORE_RESIDENT_TOOLS: frozenset[str]`（限制 $\le 20$ 項通用診斷、連線、路由與作業守護工具）
    - `WorkspaceVisibilityMiddleware.on_list_tools(self, context: Any, call_next: Any) -> Sequence[Any]`
  - `src/ansys_unified_mcp/tools/meta_router_tools.py`（既有待改）
    - 更新 `ListDomainToolsInput` 與工具簽名：
      `async def ans_list_domain_tools(domain: str, detail_level: Literal["summary", "schema"] = "summary", tool_name: Optional[str] = None) -> dict`
    - 行為契約：`detail_level="summary"` 僅回傳 `{"name", "summary_ste100", "annotations"}`（不含完整 `parameters` JSON Schema）；僅當 `detail_level="schema"` 且傳入有效 `tool_name` 時才回傳該單一工具的完整 Schema；若 `detail_level == "schema"` 但 `tool_name` 缺失或為空字串，回傳結構化錯誤（`status="error"`, `error_code="INVALID_ARGUMENTS"`）。
- **Out of Scope**：
  - 不刪除或重新命名既有 223 個工具，不破壞 `ANSYS_MCP_PROFILE="all"` 向後相容行為。
  - 不在本 Story 處理官方 PyAnsys MCP 委派或實體求解器接線。
- **客觀驗證指令**：
  ```powershell
  # 既有基線測試
  .venv\Scripts\pytest.exe tests\unit\test_mcp_resilience_and_profiles.py tests\unit\test_envelope_contract.py
  # [實作後驗證] core profile 工具數 <= 20 與漸進揭露行為
  .venv\Scripts\python.exe -c "from ansys_unified_mcp.__main__ import _load_server_modules; from ansys_unified_mcp.shared import mcp; import asyncio; _load_server_modules('core'); tools = asyncio.run(mcp.list_tools()); print(len(tools)); assert len(tools) <= 20"
  ```

---

#### `FP-Story-02`：官方 6/7 PyAnsys MCP 差異化邊界與委派路由表

- **優先級**：`P0` ｜ **對應**：`IMP-01` ↔ `BDD-01` ｜ **建議模型分層**：`inherit`（開發）、`pro`（審查）
- **目標**：建立程式化的「官方 PyAnsys MCP（`pyproject.toml` 6 套＋PyAnsys `projects.html` 7 個 `✨ MCP` 徽章）vs 自研護城河」能力分派矩陣，讓代理在單產品通用操作時可優先提示或委派官方 MCP，自研專注於 Workbench/SpaceClaim/DPF/ACT/物理門禁與跨產品工作流。
- **具體模組介面簽名與目標檔案路徑**：
  - `src/ansys_unified_mcp/tools/meta_router_registry.py`（既有待改）
    - 新增常數表：`OFFICIAL_MCP_COVERAGE: dict[str, dict[str, Any]]`（含 `pyproject_optional_mcp` 6 套與 `pyansys_badge_mcp` 7 套之套件名、覆蓋產品、官方文件 URL、自研差異化邊界）。
  - `src/ansys_unified_mcp/core/capabilities.py`（`[待實作時新增]`）
    - `class CapabilityOwnership(str, Enum): OFFICIAL_CANDIDATE | UNIFIED_MOAT | DUAL_TRACK`
    - `def resolve_tool_ownership(tool_name: str, product: str) -> dict[str, Any]`（回傳擁有權分類、官方對應套件、及是否建議委派）。
  - `src/ansys_unified_mcp/tools/connection_tools.py`（既有待改）
    - 新增或擴充回傳欄位於 `check_ansys_installation() -> dict`：附帶 `official_mcp_installed: dict[str, bool]`（僅以 `importlib.util.find_spec` 唯讀探測）。
- **Out of Scope**：
  - 不自動 `pip install` 官方 MCP 套件，不修改現有產品工具的執行實作。
  - 不覆寫 `docs/planning/ANSYS_MCP_EVOLUTION_PLAN.md` 既有歷史基準。
- **PyAnsys 知識庫補註（2026-12-28 48/48 萃取結果）**：
  - **`[⚠️ UNVERIFIED]` `PyHPS` 官方 MCP 套件實況**：`projects.html` 標註 `PyHPS ✨ MCP`，但已讀 [pyhps.md](file:///d:/Ikaros/ANSYS-unified-MCP/docs/pyansys-knowledge/core-platform/pyhps.md)（`0.13.0`）文件頁面未見 MCP 端點或套件說明；須於實作委派前以實際 PyPI / GitHub 查證確認。
  - **`PyEDB-Core` 獨立文件站**：[pyedb-core.md](file:///d:/Ikaros/ANSYS-unified-MCP/docs/pyansys-knowledge/electronics-em/pyedb-core.md) 已查證除共用 `edb.docs.pyansys.com` 外，另有獨立文件站 `https://edb.core.docs.pyansys.com/version/stable/`（`0.3.3`）。
  - **已查證官方 MCP 邊界**：`PyAEDT`（`ansys/pyaedt-mcp`，FastMCP，見 [pyaedt.md](file:///d:/Ikaros/ANSYS-unified-MCP/docs/pyansys-knowledge/electronics-em/pyaedt.md)）、`PyMAPDL`（`mapdl-mcp`，見 [pymapdl.md](file:///d:/Ikaros/ANSYS-unified-MCP/docs/pyansys-knowledge/mechanical-structural/pymapdl.md)）、`PyAnsys Geometry`（`pyansys-geometry-mcp`，HTTP 模式無內建驗證警示，見 [pyansys-geometry.md](file:///d:/Ikaros/ANSYS-unified-MCP/docs/pyansys-knowledge/geometry-meshing/pyansys-geometry.md)）。
- **客觀驗證指令**：
  ```powershell
  # 既有基線測試
  .venv\Scripts\pytest.exe tests\unit\test_multi_version_and_readiness.py
  # [實作後驗證] capabilities.py 新增後執行
  .venv\Scripts\python.exe -c "from ansys_unified_mcp.core.capabilities import resolve_tool_ownership; r = resolve_tool_ownership('mechanical_get_model_info', 'mechanical'); assert r['ownership'] in ('OFFICIAL_CANDIDATE', 'UNIFIED_MOAT', 'DUAL_TRACK')"
  ```

---

#### `FP-Story-03`：確定性腳本外部化、ACT 編譯相容與 CPython 子程序橋接標準

- **優先級**：`P1` ｜ **對應**：`IMP-02` ↔ `BDD-02` ｜ **建議模型分層**：`inherit` / `flash`（腳本搬移）、`pro`（契約審查）
- **目標**：消除 Python 工具層內部的 f-string ACT 腳本拼接（先以 `mechanical` 網格/邊界與 `geometry` 補齊為範本），將確定性腳本外部化為純 ASCII 模板檔案，並把 `d:\Ikaros\ACT_Test` 驗證過的 `compiled="true"` 護欄、禁止 `execfile`/`__file__` 與 CPython 子程序橋接契約納入規範化門禁。
- **具體模組介面簽名與目標檔案路徑**：
  - `src/ansys_unified_mcp/products/mechanical/scripts/`（`[待實作時新增]` 腳本模板目錄，比照 `products/geometry/spaceclaim_scripts/`）
    - 獨立純 ASCII `.ironpy` 模板（例如 `mesh_operations.ironpy`、`boundary_operations.ironpy`）。
  - `src/ansys_unified_mcp/core/script_templates.py`（`[待實作時新增]`）
    - `def load_deterministic_script(product: str, template_name: str, params: Mapping[str, Any]) -> str`（強制參數型別跳脫與純 ASCII 輸出檢核，未通過立即拋出 `ValueError`）。
  - `scripts/maintenance/check_file_policy.py`（既有待改）
    - 擴充檢查選項 `--check act-compiled-compat`：掃描 `scripts/deploy/act_plugins/*.xml` 與 `products/*/plugins/*.py` 確認 `compiled="true"`、無 `execfile`/`__file__`/`os.path.isfile` 且純 ASCII。
- **Out of Scope**：
  - 不改寫 `d:\Ikaros\ACT_Test` 任何檔案（僅借鑑其規則）。
  - 不重寫既有 `products/geometry/spaceclaim_scripts/*.ironpy` 既有幾何演算法邏輯。
- **客觀驗證指令**：
  ```powershell
  # 既有基線 ASCII 檢查
  .venv\Scripts\python.exe scripts\maintenance\check_file_policy.py --check ascii src\ansys_unified_mcp\products\geometry\spaceclaim_scripts scripts\deploy\act_plugins
  # [實作後驗證] --check act-compiled-compat 實作後執行
  .venv\Scripts\python.exe scripts\maintenance\check_file_policy.py --check act-compiled-compat scripts\deploy\act_plugins
  ```

---

#### `FP-Story-04`：Stage 3 零 Token 交付封裝標準（`.ps1` GUI / HTML+JS+CSS / FastAPI）

- **優先級**：`P1` ｜ **對應**：`IMP-02` ↔ `BDD-02` ｜ **建議模型分層**：`inherit`（開發）、`pro`（審查）
- **目標**：補齊三階段學習路徑中缺失的「Stage 3 全團隊零 Token 交付層」，讓通過驗證的 Skill / 確定性腳本可以一鍵匯出或包裝為三種標準產物：(1) 內嵌 HTML/JS/CSS 面板（對齊 AEDT Stackup Editor 截圖）、(2) Windows 右鍵「用 PowerShell 執行」`.ps1` WinForms/WPF GUI＋`.bat` 啟動器（對齊 Box Array 截圖）、(3) 輕量 CLI / FastAPI 背景微服務，使終端工程師執行階段 **LLM Token = 0**。
- **具體模組介面簽名與目標檔案路徑**：
  - `src/ansys_unified_mcp/cli.py`（既有擴充）
    - 新增子命令與介面契約：`run-deterministic --workflow <name> --params-json <path> --json`（直接觸發底層 `workflows/*` 或 `scripts/*`，不啟動 FastMCP 伺服器亦不呼叫 LLM）。
  - `scripts/deploy/templates/`（`[待實作時新增]` 交付模板目錄）
    - `gui_launcher_template.ps1`（純標準 WinForms 表單範本：版本下拉、參數驗證、即時範圍預覽、執行日誌輸出，透過 `Start-Process` 呼叫確定性 Python/CLI，無第三方框架依賴）。
    - `embedded_panel_template.html`（離線單檔 HTML/JS/CSS 介面範本：零外部 CDN、支援表格貼上與 SVG 2D 截面預覽）。
  - `src/ansys_unified_mcp/core/distill_manifest.py`（`[待實作時新增]`）
    - `class DeliveryTarget(str, Enum): CLI_BATCH | POWERSHELL_GUI | EMBEDDED_HTML | FASTAPI_SERVICE`
    - `def validate_zero_token_manifest(manifest_path: Path) -> tuple[bool, list[str]]`（驗證產物宣告不含外部 CDN、不含未定參數佔位符、通過路徑安全檢核）。
- **Out of Scope**：
  - 不在本次實作引入 React/Electron/Streamlit 等重型第三方前端框架作為核心依賴。
  - 不修改 `scripts/deploy/act_plugins/` 既有佈署檔。
- **客觀驗證指令**：
  ```powershell
  .venv\Scripts\python.exe -m ansys_unified_mcp --help
  .venv\Scripts\python.exe -c "from pathlib import Path; assert Path('src/ansys_unified_mcp/cli.py').is_file()"
  ```

---

#### `FP-Story-05`：執行期模型複雜度分層路由器與 Token 預算可觀測性

- **優先級**：`P1` ｜ **對應**：`IMP-03` ↔ `BDD-03` ｜ **建議模型分層**：`pro`（設計與審查）、`flash`（單元測試）
- **目標**：將 `docs/bmad/architecture.md` §3 的開發期模型分層延伸至執行期（Runtime），提供確定性任務分類與路由器（Tier 0–3），並於 `.runtime/telemetry/` 記錄工具喚醒次數與 Schema Token 預估消耗，量化驗證 Effective Output / Token Ratio 提升。
- **具體模組介面簽名與目標檔案路徑**：
  - `src/ansys_unified_mcp/core/routing_policy.py`（`[待實作時新增]`）
    - `class ExecutionTier(str, Enum): TIER0_ZERO_TOKEN | TIER1_LIGHTWEIGHT | TIER2_STANDARD | TIER3_EXPERT`
    - `def classify_task_tier(intent_or_tool: str, context: Mapping[str, Any] | None = None) -> dict[str, Any]`（回傳 `{"tier": ExecutionTier, "recommended_model_class": "none|flash_lite|flash|inherit|pro", "reason": str, "prefer_cli_or_gui": bool}`）。
  - `src/ansys_unified_mcp/tools/meta_router_tools.py`（既有待改）
    - 於 `ans_list_domain_tools` 與 `ans_call_domain_tool` 回傳信封之 `summary` / `telemetry` 中附帶估計字元數與建議執行層級（不破壞現有 `create_response_envelope` 契約）。
  - `src/ansys_unified_mcp/core/telemetry.py`（`[待實作時新增]`）
    - `def record_tool_token_metric(tool_name: str, payload_chars: int, tier: str) -> None`（寫入 `.runtime/telemetry/token_metrics.jsonl`，經 `DataSanitizer` 脫敏，不污染 stdout）。
- **Out of Scope**：
  - 不由 MCP Server 主動呼叫外部 LLM API（僅提供路由中繼資料與可觀測指標給呼叫端 Orchestrator）。
  - 不重寫 `SentinelQueue` 排程核心。
- **客觀驗證指令**：
  ```powershell
  # 既有基線單元測試
  .venv\Scripts\pytest.exe tests\unit\
  # [實作後驗證] routing_policy.py 新增後執行
  .venv\Scripts\python.exe -c "from ansys_unified_mcp.core.routing_policy import classify_task_tier; res = classify_task_tier('ans_list_installed_versions'); assert res['recommended_model_class'] in ('none', 'flash_lite', 'flash')"
  ```

---

#### `FP-Story-06`：雙軌五級真實性契約統一與解析/1D 近似嚴格邊界

- **優先級**：`P0` ｜ **對應**：`IMP-04` ↔ `BDD-04` ｜ **建議模型分層**：`pro`（設計與審查）、`inherit`（實作）
- **目標**：徹底消除 `VIRTUAL_DOMAIN_TOOLS`（`validated_staging`）、解析公式引擎（`aedt/driver.py`、`benchmarks/*_engine.py`）、1D 降階模型與 `IcepakDriver`（`is_synthetic`）之間的誠實標記斷層，統一回傳五級 `execution_mode` 與溯源信封欄位，確保任何非商業 3D/全波原生求解結果無法被誤認或用於簽收。
- **具體模組介面簽名與目標檔案路徑**：
  - `src/ansys_unified_mcp/drivers/base.py`（既有待改）
    - `class ExecutionModeEnum(str, Enum): NATIVE_SOLVER | REDUCED_ORDER_1D | BENCHMARK_FALLBACK | VALIDATED_STAGING | SYNTHETIC_MOCK`
    - `BaseDualTrackDriver.with_backend_metadata(self, payload: dict[str, Any], *, execution_mode: ExecutionModeEnum, scope_disclaimer: str = "", valid_envelope: dict[str, Any] | None = None) -> dict[str, Any]`
    - 契約欄位：統一輸出 `execution_mode`、`is_commercial_solver_result: bool`（僅 `NATIVE_SOLVER` 為 `True`）、`signoff_eligible: bool`（僅 `NATIVE_SOLVER` 且通過物理門禁後方可為 `True`，其餘一律 `False`）、`scope_disclaimer: str`（`execution_mode != NATIVE_SOLVER` 時為必填），以及 `valid_envelope: dict[str, Any]`（明確列出適用物理假設與參數邊界）。
  - `src/ansys_unified_mcp/products/icepak/driver.py` & `src/ansys_unified_mcp/products/aedt/driver.py`（既有待改）
    - 將 `is_synthetic` 與解析腔體/磁路計算統一接入 `with_backend_metadata(..., execution_mode=..., scope_disclaimer=..., valid_envelope=...)`。
  - `src/ansys_unified_mcp/tools/meta_router_tools.py`（既有待改）
    - `VIRTUAL_DOMAIN_TOOLS` 回傳強制附加 `execution_mode="validated_staging"`、`is_commercial_solver_result=False`、`signoff_eligible=False`、`native_solver_available=False`、`scope_disclaimer` 與 `valid_envelope`（不得回傳 `verified=True`）。
  - `tests/unit/test_dual_track_provenance.py`（`[待實作時新增]`，驗證五級 `ExecutionModeEnum` 與溯源信封欄位）。
- **Out of Scope**：
  - 不刪除既有的教學/基準引擎（保留離線展示價值，但硬性鎖死不可簽收）。
  - 不在無授權測試環境嘗試啟動真實 AEDT/Icepak 二進位檔。
- **客觀驗證指令**：
  ```powershell
  # 既有基線雙軌與物理對抗測試
  .venv\Scripts\pytest.exe tests\adversarial\test_m1_dual_path_adversarial.py tests\adversarial\test_benchmark_physics_adversarial.py tests\unit\test_bdd_guardrails.py
  .venv\Scripts\python.exe -c "from ansys_unified_mcp.products.aedt.driver import AEDTDriver; d = AEDTDriver(); r = d.solve_hfss_patch(29.0, 38.0, 1.6); assert r.get('execution_mode', 'benchmark_fallback') != 'native_solver'"
  ```

---

#### `FP-Story-07`：物理穿透深度、模型複本快照還原與網格/時間步獨立性門禁

- **優先級**：`P0` ｜ **對應**：`IMP-04` ↔ `BDD-04` ｜ **建議模型分層**：`pro`（物理架構與審查）
- **目標**：針對 EPE LS-DYNA 研究暴露的「`HG/IE < 10%` 下仍發生 $3.19\text{ mm}$ 接觸穿透」與「1D vs 3D 系統偏差」盲區，以及參考 `ANSYS-Workbench-mcp` 的狀態防護理念，在 `Gatekeeper`、`CircuitBreaker` 與會話操作層補齊三道物理護欄：(1) **接觸幾何穿透距離閘門**、(2) **網格/時間步獨立性驗證 (`verify_refinement`)**、(3) **模型唯讀複本檢查與快照還原 (`snapshot_model`/`restore_model`)**。
- **具體模組介面簽名與目標檔案路徑**：
  - `src/ansys_unified_mcp/core/gatekeeper/rules/drop_impact_rules.py`（既有擴充）
    - 新增規則類別 `class ContactPenetrationRule(BaseGateRule):`（`rule_id = "GATE-DRP-004"`，檢查 `max_penetration_mm` 與 `penetration_to_thickness_ratio`；若 `max_penetration_mm > threshold_mm`，於 `signoff` 模式回傳 `RuleStatusEnum.BLOCKED`）。
    - 新增規則類別 `class RefinementIndependenceRule(BaseGateRule):`（`rule_id = "GATE-VER-001"`，比對前後兩組網格尺寸或時間步長的核心輸出變化率 `relative_delta_pct <= max_delta_pct`）。
  - `src/ansys_unified_mcp/core/gatekeeper/gatekeeper.py`（既有擴充）
    - `def check_contact_penetration(self, max_penetration_mm: float, thickness_mm: float, max_allowed_mm: float = 0.5) -> CheckResult`
    - `def verify_refinement(self, coarse_metric: float, fine_metric: float, max_delta_pct: float = 5.0) -> CheckResult`
  - `src/ansys_unified_mcp/core/sessions.py`（既有擴充）
    - 新增輕量檔案級快照介面：`def snapshot_project_copy(source_path: Path, snapshot_dir: Path) -> Path` 與 `def restore_project_snapshot(snapshot_path: Path, target_path: Path) -> Path`（嚴禁原地覆寫未備份檔案）。
- **Out of Scope**：
  - 不修改既有 `GATE-VIB-001..002`、`GATE-DRP-001..003`、`GATE-THM-001..002`、`GATE-UNI-001` 門檻定義。
  - 不針對第三方開源 repo 進行任何程式碼複製（Clean-Room 獨立以本專案 Pydantic/Dataclass 模型實作）。
- **客觀驗證指令**：
  ```powershell
  .venv\Scripts\pytest.exe tests\unit\ tests\adversarial\
  ```

---

#### `FP-Story-08`：Skills/Docs SSOT 自動對帳、全表面 ASD-STE100 與 Clean-Room 守衛

- **優先級**：`P2` ｜ **對應**：`IMP-05` ↔ `BDD-05`, `BDD-06` ｜ **建議模型分層**：`flash`（掃描與腳本）、`pro`（審查）
- **目標**：建立自動化 SSOT 稽核腳本解決「40+1 vs 42 vs 49」Skills 漂移、標示退場過時 v2.0 架構報告、將 ASD-STE100 機械審計擴展至全量 223 個工具描述（消除現存 10 個非 ASCII 與 36 字長句），並建立離線可執行的 Clean-Room 邊界檢查。
- **具體模組介面簽名與目標檔案路徑**：
  - `scripts/skill_governance/validate_skills_ci.py`（既有擴充）
    - 新增函式 `def audit_skills_index_sync(skills_root: Path, readme_path: Path) -> list[SkillViolation]`（雙向比對磁碟實際 `SKILL.md` 集合與 `agents/skills/README.md` 清冊集合，存在幽靈條目或漏列即報錯 Exit Code 1）。
  - `scripts/maintenance/check_file_policy.py`（既有擴充）
    - 新增 `--check ste100-tools` 模式：讀取 [TOOL_DESCRIPTION_STE100_SPEC.md](../architecture/TOOL_DESCRIPTION_STE100_SPEC.md) 規格要求，對 `src/ansys_unified_mcp/{tools,products}/*/tools.py` 的 tool docstring **以及 `src/ansys_unified_mcp/**/schemas.py` 內嵌 JSON Schema `description` 欄位**進行抽取，驗證全 ASCII、零分號 `;`、單句指令 $\le 20$ / 描述 $\le 25$ words、零禁止行銷詞。
    - **口徑切換聲明**：舊基線 `213/223 全 ASCII` 僅計 `tools.py` docstring；新口徑納管 `schemas.py`（如 [geometry/schemas.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/products/geometry/schemas.py#L6-L55) 內含繁中與 emoji）為 `post_impl_gate` 正式驗收門檻。
  - `docs/architecture/ANSYS_UNIFIED_MCP_ARCHITECTURE_AND_SPECIFICATION_REPORT.md` & `docs/index.md`（後續維護目標，**本輪不動**）
    - 後續依規劃加上過時橫幅並移至 `docs/archive/`。
- **Out of Scope**：
  - 不在本次規劃文件交付階段直接修改任何現有文件、Skills 或 `check_file_policy.py`。
  - 不強制依賴商業 ASD 官方詞典資料庫（採機械結構規則＋同文件單字單義＋純 ASCII 強制門禁）。
- **客觀驗證指令**：
  ```powershell
  # 既有基線技能與檔案狀態檢查
  .venv\Scripts\python.exe scripts\skill_governance\validate_skills_ci.py
  git status --short
  # [實作後驗證] --check ste100-tools 實作後執行
  .venv\Scripts\python.exe scripts\maintenance\check_file_policy.py --check ste100-tools src\ansys_unified_mcp
  ```

---

#### `FP-Story-09`：PyAnsys 安全傳輸、版本相容矩陣、API 棄用與破壞性參數護欄

- **優先級**：`P0` ｜ **對應**：`IMP-06` ↔ `BDD-07` / `Canary-07` ｜ **建議模型分層**：`pro`（設計與審查）、`inherit`（實作）
- **目標**：依據 48/48 PyAnsys 官方知識庫（來源：`docs/pyansys-knowledge/`，標記 `[⏳ ACK]` 待實機驗證），消除跨模組 gRPC `transport_mode` 安全預設矛盾，建立版本/Python/棄用/授權前置檢查與未來破壞性操作 Wrapper 硬阻斷契約。
- **具體契約與目標檔案路徑**：
  - [geometry/schemas.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/products/geometry/schemas.py#L10)、[geometry/tools.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/products/geometry/tools.py#L38)、[geometry/facade.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/products/geometry/facade.py#L154)、[geometry/call_dispatch.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/products/geometry/call_dispatch.py#L312)、[geometry/session_state.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/products/geometry/session_state.py#L22)（既有待改）
    - `transport_mode` `enum` 補入 `"mtls"`，統一為 `["wnua", "uds", "mtls", "insecure"]`。
    - 統一 `geometry` 跨欄位預設值契約：`host="127.0.0.1"`、`connect_timeout=30`；本機 `host` 集合固定為 `{"127.0.0.1", "localhost", "::1"}`。
    - 預設傳輸模式解析（2024 R2 SP05+ / 2025 R1 SP04+ / 2025 R2 SP03+ / 2026 R1+）：Windows 本機預設 `wnua`、Linux/Docker 本機預設 `uds`、遠端強制 `mtls`。
    - 明確失敗契約：
      1. `connect_timeout <= 0` → fail-fast 回傳 `INVALID_ARGUMENTS`。
      2. 遠端 `host` 誤傳 `wnua`/`uds`，或跨 OS 本機誤傳不支援之模式（如 Linux/Docker 傳 `wnua`、不支援 `uds` 之 Windows 執行期傳 `uds`）→ fail-fast 回傳 `INVALID_TRANSPORT_MODE`。
      3. 舊版 ANSYS（2024 R1–2024 R2 SP04）不支援預設安全傳輸 → **禁止靜默降級**，回傳 `UNSUPPORTED_SECURE_TRANSPORT` 並要求顯式指定 `transport_mode="insecure"`。
      4. `ANSYS_GRPC_CERTIFICATES` 跨平台檢核：Windows 檢核 **User-level** 環境變數（避免僅設於 System-level 失效）；Linux/Docker 檢核行程環境變數指向之路徑存在且可讀。只要最終解析傳輸模式為 `mtls`（**不論本機或遠端**），缺失／Windows 僅設於 System-level／路徑不存在或不可讀 → fail-fast 阻斷並回傳 `MISSING_GRPC_CERTIFICATES`。
  - **版本、Python、棄用與授權護欄**（`[⏳ ACK]` 官方文件記載，待實機環境驗證）：
    - `pyproject.toml`（`requires-python = ">=3.12"`）vs 48 專案 Python 支援矩陣提示：`PyEnSight 3.8–3.11`（[pyensight.md](file:///d:/Ikaros/ANSYS-unified-MCP/docs/pyansys-knowledge/fluids-cfd/pyensight.md)）、`PyHPS`/`PyTurboGrid`/`PyDynamicReporting` `3.9–3.12`、`PyScadeOne` `3.11–3.13` 且需 `.NET Runtime 8`（[pyscadeone.md](file:///d:/Ikaros/ANSYS-unified-MCP/docs/pyansys-knowledge/materials-acoustics-embedded/pyscadeone.md)）。
    - `PyPrimeMesh` client ↔ Ansys 1:1 鎖定（[pyprimemesh.md](file:///d:/Ikaros/ANSYS-unified-MCP/docs/pyansys-knowledge/geometry-meshing/pyprimemesh.md)）、`PyDYNA` 已棄用 `solvers`/`pre`（[pydyna.md](file:///d:/Ikaros/ANSYS-unified-MCP/docs/pyansys-knowledge/mechanical-structural/pydyna.md)）、`PyAEDT` COM 2024 R1+ 棄用與 2027 R1+ Python 3.13 重建 venv/Toolkits 提醒（[pyaedt.md](file:///d:/Ikaros/ANSYS-unified-MCP/docs/pyansys-knowledge/electronics-em/pyaedt.md)）、`PyFluent` 不支援 Pro license（[pyfluent.md](file:///d:/Ikaros/ANSYS-unified-MCP/docs/pyansys-knowledge/fluids-cfd/pyfluent.md)）。
  - **破壞性操作未來 Wrapper 契約**（`[⏳ ACK]` 目前 `src/` 尚未實作對應呼叫）：
    - `PyTwin` `modify_pytwin_working_dir(erase=True)`（[pytwin.md](file:///d:/Ikaros/ANSYS-unified-MCP/docs/pyansys-knowledge/system-optimization-multiphysics/pytwin.md)）與 `PySystemCoupling` `case.open(coupling_step=...)` 刪除後續 restart 檔（[pysystemcoupling.md](file:///d:/Ikaros/ANSYS-unified-MCP/docs/pyansys-knowledge/system-optimization-multiphysics/pysystemcoupling.md)）：預設硬阻斷並回傳 `DESTRUCTIVE_OP_BLOCKED`，僅在顯式傳入 `allow_destructive=True` 時放行。
- **Out of Scope**：
  - 本次規劃任務不修改任何 `src/` 或 `pyproject.toml` 檔案；實機 `mTLS`/`WNUA` 握手列為 `[⏳ ACK]` 待授權環境補測。
- **客觀驗證指令**：
  ```powershell
  # [本輪規劃基線檢查] 確認程式碼/設定路徑零修改
  git diff --exit-code -- src/ tests/ pyproject.toml scripts/
  git status --porcelain -- src/ tests/ pyproject.toml scripts/
  # [實作後驗證] 執行 Gate B / BDD-07 單元與 Canary-07 測試（見 OPTIMIZATION_REVIEW_PLAN.md）
  ```

---

## 7. 驗收簽收摘要（M1 Self-Check Checklist）

- [x] 全文使用繁體中文（保留技術識別碼、路徑、CLI 與專有名詞）。
- [x] 涵蓋 `IMP-01` ~ `IMP-06` 第一性原理假設檢討與根因診斷（實測 178/223/288 工具與 103,217 字元、雙入口 `__main__.py` + `server.py`、6 vs 7 官方 MCP 與 `PyHPS` `[⚠️ UNVERIFIED]`、40+1 vs 42 vs 49 Skills 漂移、舊/新口徑 STE-100 與 `geometry/schemas.py` `wnua` vs `insecure` 矛盾）。
- [x] 完整追溯 5 大指定來源（EPE PPTX 21 頁、17 頁三階段 PDF、3 張截圖、`ANSYS-Workbench-mcp`、模型分層派工＋`ACT_Test`）、**48/48 PyAnsys 官方知識庫**並附 **COMSOL / Abaqus / SolidWorks / Creo** 跨軟體對標表。
- [x] 包含 P0–P3 優先順序矩陣、風險與緩解矩陣、Effective Output / Token Ratio 量化目標、分期路線圖、以及與 `docs/bmad/` (`Story 01..06`) / `ANSYS_MCP_EVOLUTION_PLAN.md` 的繼承增補界線。
- [x] 具備完整 BMAD 藍圖、`FP-Story-01` ~ `FP-Story-09` 與 `IMP-01`–`IMP-06` ↔ `BDD-01`–`BDD-07` ↔ `Canary-01`–`Canary-07` 四欄對齊映射表。
- [x] 零複製外部專案核心程式碼，且未修改任何既有程式碼檔案。
