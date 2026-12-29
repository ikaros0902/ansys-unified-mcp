# `ANSYS-unified-MCP` 最佳化審查計畫（Optimization Review Plan）

- **文件版本**：1.0.0
- **建立日期**：2026-12-28
- **適用專案**：`d:\Ikaros\ANSYS-unified-MCP`
- **上游依據**：
  - [FIRST_PRINCIPLES_IMPROVEMENT_PLAN.md](../planning/FIRST_PRINCIPLES_IMPROVEMENT_PLAN.md)（`IMP-01`–`IMP-06`、`FP-Story-01`–`FP-Story-09`）
  - [IMPROVEMENT_BDD_SPECS.md](IMPROVEMENT_BDD_SPECS.md)（`BDD-01`–`BDD-07`、`Canary-01`–`Canary-07`）
  - [TOOL_DESCRIPTION_STE100_SPEC.md](../architecture/TOOL_DESCRIPTION_STE100_SPEC.md)
  - [PyAnsys 48/48 全量知識庫](../pyansys-knowledge/README.md)

---

## 1. 全量交叉映射總表（四組 ID 單一對齊）

| 改善項目 ID | 對應 BMAD Stories | 對應 BDD 規格 | 對應 Canary 防線 | 對應審查閘門 |
| :--- | :--- | :--- | :--- | :--- |
| **`IMP-01`** | `FP-Story-01`, `FP-Story-02` | `BDD-01` | `Canary-01` | Gate A, Gate E |
| **`IMP-02`** | `FP-Story-03`, `FP-Story-04` | `BDD-02` | `Canary-02` | Gate A, Gate E |
| **`IMP-03`** | `FP-Story-05` | `BDD-03` | `Canary-03` | Gate A |
| **`IMP-04`** | `FP-Story-06`, `FP-Story-07` | `BDD-04` | `Canary-04` | Gate D |
| **`IMP-05`** | `FP-Story-08` | `BDD-05`, `BDD-06` | `Canary-05`, `Canary-06` | Gate A, Gate E |
| **`IMP-06`** | `FP-Story-09` | `BDD-07` | `Canary-07` | Gate B, Gate C, Gate D |

---

## 2. 五道審查閘門（PyAnsys Reality-Check Rubric）

每道閘門嚴格區分：
- **`baseline_only`**：本輪純規劃／規格階段即可客觀驗證 **PASS** 的靜態對帳項。
- **`post_impl_gate`**：標記 `[⏳ ACK]`，待後續程式碼實作與具備授權／版本環境後才執行的驗收門檻。

---

### Gate A：Surface & Token（工具表面瘦身與 STE-100 口徑）

- **對應 ID**：`IMP-01`, `IMP-02`, `IMP-03`, `IMP-05` ｜ `FP-Story-01`–`FP-Story-05`, `FP-Story-08` ｜ `BDD-01`–`BDD-03`, `BDD-05`
- **責任角色**：Maker = 實作代理；Checker = `loop_reviewer` / `Goldfish Reviewer`
- **審查對象**：[__main__.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/__main__.py#L235)、[server.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/server.py#L19)、`tools/meta_router_tools.py`、`tools.py` docstrings + `schemas.py` JSON Schema `description`
- **口徑切換聲明**：舊口徑（僅 `tools.py` docstring，基線 `213/223 全 ASCII`）僅作歷史對照；新口徑（`tools.py` docstring + `schemas.py` JSON Schema，含 [geometry/schemas.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/products/geometry/schemas.py#L6-L55) 中文與 emoji 待清零）為 `post_impl_gate` 正式門檻。

| 階段 | 檢查項 | 客觀指令 / 驗證方式 | PASS / FAIL 門檻 | 失敗處置 |
| :--- | :--- | :--- | :--- | :--- |
| `baseline_only` | 雙入口現況與 `FP-Story-01` 覆蓋確認 | 檢視 `FIRST_PRINCIPLES_IMPROVEMENT_PLAN.md` 是否同列 `__main__.py` 與 `server.py` | 雙入口皆列管且路徑存在 | 阻斷並補齊計畫 |
| `post_impl_gate` `[⏳ ACK]` | 雙入口 `core` profile 暴露工具數 | 分別以 `__main__` 與 `server:mcp` 載入 `core` 呼叫 `list_tools()` | 兩入口皆 `<= 20` 工具、握手字元 `<= 12,000` | 阻斷合併，退回 `FP-Story-01` |
| `post_impl_gate` `[⏳ ACK]` | `ans_list_domain_tools` 漸進揭露 | 執行 `BDD-01` + `Canary-01` | `summary` 不含完整 Schema；`Canary-01` Exit Code `1` | 阻斷合併 |
| `post_impl_gate` `[⏳ ACK]` | 新口徑 STE-100 / ASCII 全表面掃描 | `.venv\Scripts\python.exe scripts\maintenance\check_file_policy.py --check ste100-tools src\ansys_unified_mcp` | `tools.py` + `schemas.py` 100% ASCII、0 分號、句長達標 | 阻斷合併，回填修正 |

---

### Gate B：gRPC Transport & Security（傳輸安全與跨平台證書契約）

- **對應 ID**：`IMP-06` ｜ `FP-Story-09` ｜ `BDD-07` / `Canary-07`
- **責任角色**：Maker = 實作代理；Checker = `loop_reviewer` / 安全審查代理
- **審查對象**：[geometry/schemas.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/products/geometry/schemas.py#L10)、[geometry/tools.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/products/geometry/tools.py#L38)、[geometry/facade.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/products/geometry/facade.py#L154)、[geometry/call_dispatch.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/products/geometry/call_dispatch.py#L312)、[geometry/session_state.py](file:///d:/Ikaros/ANSYS-unified-MCP/src/ansys_unified_mcp/products/geometry/session_state.py#L22)
- **本機 `host` 集合**：`{"127.0.0.1", "localhost", "::1"}`

| 階段 | 檢查項 | 客觀指令 / 驗證方式 | PASS / FAIL 門檻 | 失敗處置 |
| :--- | :--- | :--- | :--- | :--- |
| `baseline_only` | 跨檔預設矛盾與契約完整記錄 | 檢視 `FIRST_PRINCIPLES_IMPROVEMENT_PLAN.md` `FP-Story-09` 與 `BDD-07` | 明列 `enum` 補 `"mtls"`、`host="127.0.0.1"`、`connect_timeout=30` 與 4 個錯誤碼 | 阻斷並補齊規格 |
| `post_impl_gate` `[⏳ ACK]` | `geometry` 跨檔預設與失敗契約 | 執行 `BDD-07` 單元測試（本機 Windows `wnua` / Linux `uds` / 遠端 `mtls`） | 跨檔一致；`connect_timeout <= 0` → `INVALID_ARGUMENTS`；遠端或跨 OS 本機誤傳 `wnua`/`uds` → `INVALID_TRANSPORT_MODE`；舊版不靜默降級 → `UNSUPPORTED_SECURE_TRANSPORT` | 阻斷合併 |
| `post_impl_gate` `[⏳ ACK]` | `ANSYS_GRPC_CERTIFICATES` 跨平台檢核 | 最終解析為 `mtls`（不論本機或遠端）時模擬缺失／Windows 僅 System-level／不可讀路徑 | 全部 fail-fast 回傳 `MISSING_GRPC_CERTIFICATES` | 阻斷合併 |
| `post_impl_gate` `[⏳ ACK]` | 禁止無驗證 HTTP/plain TCP 誤報安全連線 | 靜態與單元檢核 `ansys-geometry-mcp` HTTP、`PyOptiSLang` TCP、`PyTurboGrid` plain TCP 註記 | 絕不將上述通道標記為 `tls`/`mtls` 安全通道 | 阻斷合併 |

---

### Gate C：Version / Python / Deprecation / License（48 專案相容矩陣）

- **對應 ID**：`IMP-06` ｜ `FP-Story-09` ｜ `BDD-07`
- **責任角色**：Maker = 實作代理；Checker = `loop_reviewer`
- **審查對象**：[pyproject.toml](file:///d:/Ikaros/ANSYS-unified-MCP/pyproject.toml#L10)（`requires-python = ">=3.12"`）與 [docs/pyansys-knowledge/](../pyansys-knowledge/README.md) 實證紀錄

| 階段 | 檢查項 | 參考來源（官方文件 `[⏳ ACK]`） | PASS / FAIL 門檻 | 失敗處置 |
| :--- | :--- | :--- | :--- | :--- |
| `baseline_only` | `PyHPS` 官方 MCP 狀態誠實標註 | [pyhps.md](../pyansys-knowledge/core-platform/pyhps.md) | 顯式標記 `[⚠️ UNVERIFIED]`，禁止在未查證前列入自動委派 | 阻斷並標註 |
| `baseline_only` | Python 版本與相依風險清單 | [pyensight.md](../pyansys-knowledge/fluids-cfd/pyensight.md) (`3.8–3.11`)、[pyhps.md](../pyansys-knowledge/core-platform/pyhps.md) (`3.9–3.12`)、[pyscadeone.md](../pyansys-knowledge/materials-acoustics-embedded/pyscadeone.md) (`.NET 8`) | 風險已登錄並標 `[⏳ ACK]` | 補齊對照表 |
| `post_impl_gate` `[⏳ ACK]` | 棄用與 1:1 鎖定前置檢查 | `PyPrimeMesh` 1:1、`PyDYNA` 棄用 `solvers`/`pre`、`PyMAPDL Reader` Legacy、`PyAEDT` COM 棄用與 2027 R1 Python 3.13、`PyFluent` 不支援 Pro license | 偵測不匹配時輸出明確警告或阻斷，無靜默錯誤 | 阻斷合併 |

---

### Gate D：Units / Destructive Ops / Physical Truth（單位陷阱與破壞性保護）

- **對應 ID**：`IMP-04`, `IMP-06` ｜ `FP-Story-06`, `FP-Story-07`, `FP-Story-09` ｜ `BDD-04`, `BDD-07` / `Canary-04`, `Canary-07`
- **責任角色**：Maker = 實作代理；Checker = `ansys_cae_specialist` / `loop_reviewer`

| 階段 | 檢查項 | 客觀指令 / 驗證方式 | PASS / FAIL 門檻 | 失敗處置 |
| :--- | :--- | :--- | :--- | :--- |
| `baseline_only` | 五級 `execution_mode` 與單位陷阱覆蓋 | 檢視 `FP-Story-06`、`FP-Story-07`、`FP-Story-09` | 涵蓋 SpaceClaim Meters vs Geometry Pint、Chemkin CGS、DPF `d3plot` 缺 `actunits`、Composites `elements_volume` 回傳面積（標 `[⏳ ACK]`） | 阻斷並補齊 |
| `post_impl_gate` `[⏳ ACK]` | 五級 `execution_mode` 與溯源信封 | `.venv\Scripts\pytest.exe tests\unit\test_dual_track_provenance.py` + `tests\adversarial\` | 非 `native_solver` 一律 `signoff_eligible=False`；`Canary-04` Exit Code `1` | 阻斷合併 |
| `post_impl_gate` `[⏳ ACK]` | 接觸穿透與 `verify_refinement` 門禁 | 模擬 `HG/IE < 10%` 但 `penetration = 3.19 mm` | `signoff` 模式必回傳 `BLOCKED` | 阻斷合併 |
| `post_impl_gate` `[⏳ ACK]` | 破壞性操作未來 Wrapper 硬阻斷 | 模擬呼叫 `PyTwin` `erase=True` 與 `PySystemCoupling` `case.open(coupling_step=...)`（未帶 `allow_destructive=True`） | 預設回傳 `DESTRUCTIVE_OP_BLOCKED`；顯式 `allow_destructive=True` 才放行；`Canary-07` Exit Code `1` | 阻斷合併 |

---

### Gate E：Clean-Room & SSOT（零改碼、零複製與文件一致性）

- **對應 ID**：`IMP-01`, `IMP-02`, `IMP-05` ｜ `FP-Story-01`–`FP-Story-04`, `FP-Story-08` ｜ `BDD-06` / `Canary-06`
- **責任角色**：Maker = 實作代理；Checker = 獨立審查代理

| 階段 | 檢查項 | 客觀指令 | PASS / FAIL 門檻 | 失敗處置 |
| :--- | :--- | :--- | :--- | :--- |
| `baseline_only` | 程式碼/設定路徑零未授權變更 | `git diff --exit-code -- src/ tests/ pyproject.toml scripts/`<br>`git diff --cached --exit-code -- src/ tests/ pyproject.toml scripts/`<br>`git status --porcelain -- src/ tests/ pyproject.toml scripts/` | 前兩項 Exit Code `0`；第三項**輸出為空**（零 untracked `??`） | 立即回滾越界變更 |
| `baseline_only` | 連結與四組交叉 ID 一致性 | 掃描 `FIRST_PRINCIPLES_IMPROVEMENT_PLAN.md`、`OPTIMIZATION_REVIEW_PLAN.md`、`IMPROVEMENT_BDD_SPECS.md` | 斷鏈數 `= 0`；`IMP-01`–`IMP-06`、`FP-Story-01`–`FP-Story-09`、`BDD-01`–`BDD-07`、`Canary-01`–`Canary-07` 缺漏數 `= 0` | 阻斷並修正連結/ID |
| `post_impl_gate` `[⏳ ACK]` | Clean-Room 邊界與 Skills SSOT 對帳 | `.venv\Scripts\python.exe scripts\skill_governance\validate_skills_ci.py` | 零複製外部專案核心程式碼；Skills 清冊對齊磁碟 `40 + 1`（無幽靈項目） | 阻斷合併 |

---

## 3. 未驗證外部假設與延後實證清單

- **`[⚠️ UNVERIFIED]` `PyHPS` 官方 MCP 套件實況**：`projects.html` 標註 `PyHPS ✨ MCP`，但已讀 `hps.docs.pyansys.com` `0.13.0` 文件頁面未見 MCP 端點或套件說明；實作 `FP-Story-02` 前須以 PyPI / GitHub 來源驗證。
- **`[⏳ ACK]` 48 份 `docs/pyansys-knowledge/` 引用之版本/授權/單位/API 陷阱與未來破壞性操作 Wrapper**：待進入程式碼實作階段並具備對應商業授權／版本環境時，依 Gates A–E 逐項補跑實機驗收。
