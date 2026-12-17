# Architecture：`ansys-unified-mcp` 目標 MVC 分層架構與模型調度規範

> **基準日期**：2026-12-17  
> **架構原則**：單向依賴（View/Tools → Controller → Service → Core/Bridge/Driver）、無匯入副作用、Maker-Checker 分離

---

## 1. 目標 MVC 與四層分層架構圖

```mermaid
flowchart TB
    subgraph ViewLayer["1. Interface / View Layer (MCP Tools & Envelopes)"]
        direction LR
        T_CORE["tools/*.py<br/>(connection, docs, apikb, sentinel, meta_router)"]
        T_PROD["products/<product>/tools.py<br/>(@mcp.tool + Pydantic Schema + as_envelope)"]
    end

    subgraph ControllerLayer["2. Controller Layer (Session & Request Orchestration)"]
        direction LR
        C_FACADE["products/<product>/facade.py<br/>(ProductController, SessionRegistry 綁定)"]
        C_DISPATCH["products/<product>/dispatch/<domain>.py<br/>(參數正規化、Guard 前置調度)"]
    end

    subgraph ServiceLayer["3. Domain Service & Execution Layer"]
        direction LR
        S_ALGO["products/<product>/services/*.py<br/>(幾何演算法、腳本建構、雙軌邏輯)"]
        S_DRV["products/<product>/driver.py & drivers/base.py<br/>(BaseSolverDriver / BaseDualTrackDriver)"]
        S_WF["workflows/*.py<br/>(跨產品流程編排)"]
    end

    subgraph CoreInfra["4. Core Infrastructure & Bridges (No Product Business Logic)"]
        direction LR
        CORE_SEC["core/security_middleware.py<br/>(PathGuard + ScriptGuard + PermissionGate + DesktopGuard)"]
        CORE_JOB["core/jobs/ & core/sentinel/<br/>(Persistent SentinelQueue + TokenBucketScheduler + Watchdog)"]
        CORE_SES["core/sessions.py & core/paths.py & core/data_sanitizer.py"]
        BRIDGE["bridges/ & core/ipc/<br/>(ConnectionManager Factory, Workbench Transport, Named Pipe)"]
    end

    T_CORE --> C_FACADE
    T_CORE --> CORE_JOB
    T_PROD --> C_FACADE
    T_PROD --> C_DISPATCH

    C_FACADE --> CORE_SEC
    C_FACADE --> CORE_SES
    C_FACADE --> BRIDGE
    C_DISPATCH --> S_ALGO

    S_ALGO --> S_DRV
    S_WF --> S_DRV
    S_DRV --> CORE_SEC
    S_DRV --> CORE_JOB
    S_DRV --> BRIDGE
```

---

## 2. 模組邊界與依賴禁令

| 層級 | 允許的目錄/檔案 | 職責 (What it DOES) | 嚴格邊界禁令 (What it MUST NOT do) |
|---|---|---|---|
| **Interface / View** | `tools/*.py`<br>`products/*/tools.py` | 定義 `@mcp.tool()`、Pydantic 輸入驗證、呼叫 Controller、回傳 `shared.as_envelope()` 扁平 dict | 禁止直接 `subprocess.run()`、禁止直接操作 `bridges/` 內部私有函式、禁止放商業演算法（如散熱片幾何計算） |
| **Controller** | `products/*/facade.py`<br>`products/*/dispatch/*.py` | 管理產品 Session（透過 `core/sessions.SessionRegistry`）、套用 `SecurityMiddleware`、分派請求至 Service | 禁止定義 `@mcp.tool()`、禁止在 module import 時建立全域連線或執行 `logging.basicConfig()` |
| **Service / Driver** | `products/*/services/*.py`<br>`products/*/driver.py`<br>`drivers/base.py` | 純業務邏輯（幾何簡化、腳本組裝、雙軌數值基準）、實作 `BaseSolverDriver` 生命週期契約、統一回報 `execution_mode` | 禁止繞過 `PathGuard` 建立工作目錄、禁止靜默回傳未標記之假數據或模擬數據 |
| **Core & Bridges** | `core/**`、`bridges/**` | 路徑解析與 `PathGuard`、腳本/權限/Session 0 閘門、持久化 `SentinelQueue`、`TokenBucketScheduler`、脫敏與日誌輪轉、傳輸橋接 | 禁止反向依賴任何 `products/*` 業務邏輯、禁止 module top-level 掃描 port 或寫入磁碟狀態 |

### 關鍵重構目標對照

1. **`products/geometry/call_dispatch.py`（1,573 行）**：拆分為 `schemas.py`（工具參數定義）、`dispatch_primitives.py` / `dispatch_simplification.py`（路由與控制）、`services/`（實作），並保留 `call_dispatch.py` 薄轉接相容層。
2. **`products/workbench/tools.py`（1,229 行）**：拆分為 `tools_live.py`（PyWorkbench live）、`tools_batch.py`（批次排程）、`tools_legacy_bridge.py`（相容橋接包裝），由 `workbench/tools.py` 統一註冊，消除對 `bridges/workbench_filequeue.py` 私有 `_` 符號的耦合。
3. **`products/geometry/simplify_heatsink.py`（1,211 行）**：拆分為 `heatsink_features.py`（平面/圓柱特徵萃取）、`heatsink_builder.py`（方塊/等效密度建構）、`simplify_heatsink.py`（門面與 `__all__` 相容）。
4. **`ExecutionSecurityMiddleware`**：統一封裝 `PathGuard` → `PermissionGate` → `check_script(..., block_gui_popups=...)` → `InteractiveDesktopGuard` → `TokenBucketScheduler.preflight_check()`，供所有產品 Controller 與 Driver 共用。

---

## 3. 模型分層調度規範（Carbon / Neon / Hydrogen）

依據全域 `~/.gemini/config/rules/40-workflow-model-tiers.md`，後續實施 Story 01–06 時必須依任務複雜度與 Maker-Checker 原則正確分派模型：

| 層級與工作類型 | Antigravity 具體模型（對照表） | `invoke_subagent` `Model` 參數 | 適用範圍（本專案 Stories） | 禁止事項 |
|---|---|---|---|---|
| **決策與驗收 (High / Pro)** | `gemini-4-neon-high`<br>`gemini-4-carbon-high`<br>`claude-opus-5-5-high` | `pro`（主控 `inherit`） | • 架構拆分審查與介面邊界定錨（Story 03）<br>• 安全閘門與持久化佇列設計驗證（Story 02/04）<br>• 獨立 `loop_reviewer` 異質驗收（建議 Gemini 實作 → Claude `opus-5-5-high` 審查） | 嚴禁將高階 `pro` 模型用於簡單字串替換、檔案搜尋或純格式檢查 |
| **日常生產 (Medium / Flash-Inherit)** | `gemini-4-neon-medium`<br>`claude-sonnet-5-5-medium`<br>`gemini-3.8-flash-medium` | `flash` / `inherit` | • Story 01（IP/路徑清理與規則更新）<br>• Story 02/03/04/05/06 標準功能開發與單元測試撰寫<br>• `second_brain_curator` 知識文件同步 | 不得由實作同一模組的模型自審結案，必須經獨立審查者驗證 |
| **明確大量與極速閘門 (Low / Flash-Lite)** | `gemini-4-hydrogen-medium`<br>`gemini-3.8-flash-low` | `flash_lite` / `flash` | • `system_one_judge` 客觀門禁判決（Exit Code、檔案行數、ASCII/IP 掃描）<br>• 大規模 Regex 掃描、Log 摘要、STE-100 Docstring 批次檢查 | 禁止用於複雜多檔狀態機設計或跨模組併發除錯 |

### 調度護欄

1. **`invoke_subagent` 參數契約**：僅可傳入 `'inherit'`、`'flash_lite'`、`'flash'`、`'pro'`，不可直接把 `'gemini-4-carbon-high'` 等具體型號字串傳入 `Model` 參數。
2. **異質防偏 (Maker-Checker)**：每個 Story 完成實作與自測後，須派獨立 `loop_reviewer`（異質模型家族）依據該 Story 的 BDD Given-When-Then 與驗證指令進行零寬容驗收。
3. **上下文分片**：執行任一 Story 時，僅提供對應 `docs/bmad/stories/story-XX.md` 與本檔介面邊界，避免載入過多無關規格造成上下文膨脹。
