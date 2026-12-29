# `ANSYS-unified-MCP` 工具描述 ASD-STE100 契約與三層介面規格書

- **文件版本**：1.0.0
- **建立日期**：2026-12-28
- **適用專案**：`d:\Ikaros\ANSYS-unified-MCP`（對齊 `SPEC.md` §2.3 / §5.1 / §5.3(4) / §5.4(4) 與 `docs/testing/BUSINESS_RULES.md` Rule M02）
- **文件定位**：定義全量工具描述之 ASD-STE100 Strict 改寫標準、漸進揭露（Progressive Disclosure）Meta-Router 摘要、`shared.INSTRUCTIONS` 演進契約，以及「確定性腳本／零 Token GUI／MCP Schema」三層Clean-Room 介面契約。本文件僅作規劃與驗收規格，不直接修改現有原始碼。

---

## 1. ASD-STE100 範圍聲明與稽核邊界（Scope Caveat）

依據 `asd-ste100/SKILL.md`（§Source and Scope 與 §Core Rewrite Rules）規範，本規格嚴格區分「結構規則」與「詞彙詞典規則」之可驗證邊界：

1. **為何不內嵌 ASD 官方詞典**：ASD-STE100 Issue 9（Jan 2025）允許免費取得標準，但第 2 頁明文禁止未經書面授權轉散布其約 900 個核准字（Approved Words）與約 1,200 個禁用字詞典。本專案不屬於其豁免散布類別，故不在倉儲內複製或宣稱逐字核對官方航太詞典。
2. **本規格強制執行（Hard Enforcement）之項目**：
   - **100% ASCII 底線**：所有受檢區塊（` ```ste-strict `）僅允許標準 ASCII 字元（`0x20`–`0x7E` 與換行），禁止中文、全形標點、長破折號（`—`）或特殊符號。
   - **零分號（Rule 8.1）**：禁止出現任何分號 `;`，複合句一律拆分為獨立短句。
   - **句長硬性上限**：指令／程序（`INSTRUCTIONS`、操作步驟）每句 $\le 20$ words；一般工具描述與摘要每句 $\le 25$ words（本規格統一壓縮至 $\le 20$ words 以同時通過兩項門檻）。
   - **主動語態（Active Voice）與簡單時態**：避免被動語態（如 `is returned`、`are checked`）與完成式複合時態，採祈使句或簡單現在式。
   - **禁用片語動詞與行銷形容詞**：禁止 `spin up`、`set up`（動詞片語）、`kick off`、`dive into`、`reach out` 等軟性片語動詞，以及 `seamless`、`robust`、`powerful`、`effortless`、`cutting-edge`、`blazing-fast` 等行銷詞。
   - **名詞堆疊上限（Noun Clusters）**：連續名詞片語不超過 3 個名詞（`<= 3` words）。
   - **同文件單字單義（One-Word-One-Meaning Consistency）**：所有 ` ```ste-strict ` 區塊內統一動詞映射：`run`（執行模擬／工作流）、`check`（檢核／驗證狀態）、`stop`（中斷作業）、`start`（啟動實例）、`configure`（設定參數）、`select`（選擇版本／項目）、`return`（回傳結果）、`find`（搜尋文件／工具）、`limit`（限制範圍）。
3. **詞彙方向性聲明（Directional Plain-English Only）**：凡未經官方 ASD-STE100 ~900 字詞典逐字比對之一般技術詞彙，僅代表「簡明單義英語（Plain-English Clarity）」之實作方向，**不宣稱取得航太國防級官方 ASD-STE100 認證**。
4. **可機讀圍欄規範**：本文件中所有供未來原始碼套用及 Section 5.4(4) 機械審計之合規英文規格，皆置於獨立的 **` ```ste-strict `** 圍欄區塊內；圍欄外之繁體中文解說與「Before 原始違規對照」不納入 STE-100 機械通過判定。

---

## 2. 10 個非 ASCII 與超長句工具之 Before / After 改寫規格

靜態盤點顯示全量 223 個工具中共有 **10** 個含非 ASCII 中文描述，且 `ans_session_connect` 同時包含 **36 words** 單區塊無句點長句違規。以下逐一列出違規診斷與改寫後之 ` ```ste-strict ` 契約：

### 2.1 `tools/sentinel_tools.py`（4 項）

| 工具名稱 | Before（現況摘錄） | 主要違規 |
| :--- | :--- | :--- |
| `submit_simulation_job` | `立即建立作業沙盒並送入非同步執行隊列，500ms 內返回，防止 MCP 客戶端逾時。` | 非 ASCII 中文、含未定義縮寫風險 |
| `get_simulation_status` | `獲取作業即時狀態、進度百分比、時間步、殘差與物理守護健康度。` | 非 ASCII 中文、名詞堆疊 |
| `tail_simulation_log` | `串流獲取作業求解即時日誌 (solve.out, glstat, matter.out, fluent.log, stdout.log)。` | 非 ASCII 中文、名詞堆疊 |
| `abort_simulation_job` | `優雅中斷求解器進程，釋放授權，並將作業狀態置為 ABORTED。` | 非 ASCII 中文、動詞切換（中斷/置為） |

```ste-strict
[submit_simulation_job]
Create a job sandbox and put the simulation job in the background queue.
Return a job ID within 500 ms to prevent client timeout.
Args:
- workflow_type: Target workflow name such as 'drop_test', 'shock_analysis', 'random_vibration', 'thermal_warpage', 'train_surrogate_model', 'workbench_journal', or 'mechanical_script'.
- config: Dictionary with geometry, material, load, and boundary settings.
Returns:
Envelope dictionary with ok, job_id, sandbox_dir, and status 'QUEUED'.

[get_simulation_status]
Read the current status, progress percentage, time step, residual, and watchdog health for one job.
Args:
- job_id: Unique job identifier string.
Returns:
Envelope dictionary with ok, job_id, status, progress_pct, current_step, physical_health, and elapsed_seconds.

[tail_simulation_log]
Read the last lines from a solver log file for one active or finished job.
Args:
- job_id: Unique job identifier string.
- lines: Number of lines to read from the file end. Default is 100.
- log_type: Log file type ('solve_out', 'glstat', 'matter', 'fluent', 'stdout', or 'stderr').
Returns:
Envelope dictionary with ok, job_id, log_type, lines, and total_lines.

[abort_simulation_job]
Stop a running solver process, release its license, and change job status to 'ABORTED'.
Args:
- job_id: Unique job identifier string.
- reason: Stop reason string. Default is 'user_requested'.
Returns:
Envelope dictionary with ok, job_id, status 'ABORTED', and reason.
```

### 2.2 `tools/intent_tools.py`（1 項非 ASCII：`workflow_train_surrogate_model`）

- **Before（現況摘錄）**：`執行 optiSLang 代理模型 (MOP) 訓練工作流。進行參數化取樣 (LHS/Sobol)、批次計算、最佳預測係數 (CoP) 評估與元模型擬合，若 CoP >= cop_target 則匯出 ProxySolver；若未達標則給出自適應補點處方。`
- **主要違規**：非 ASCII 中文、含分號 `；`（Rule 8.1）、單句過長。

```ste-strict
[workflow_train_surrogate_model]
Run the optiSLang metamodel training workflow and check the CoP score.
This tool runs LHS or Sobol sampling and fits a metamodel.
If CoP meets cop_target, this tool exports a ProxySolver file.
If CoP fails cop_target, this tool returns an adaptive sampling plan.
Args:
- workflow_config: Optional dictionary with base analysis settings.
- design_parameters: List of variable bounds such as [{'name': 't', 'min': 1.0, 'max': 3.0}].
- target_responses: List of output response names such as ['max_stress', 'max_deformation'].
- num_samples: Number of sampling points. Default is 50.
- sampling_method: Sampling algorithm ('LHS' or 'Sobol').
- cop_target: Minimum CoP threshold. Default is 0.80.
- tag: Custom job label.
Returns:
Envelope dictionary with ok, job_id, status, sandbox_dir, or error details.
```

### 2.3 `tools/session_manager_tools.py`（5 項非 ASCII，含 `ans_session_connect` 36 字長句違規）

| 工具名稱 | Before（現況摘錄） | 主要違規 |
| :--- | :--- | :--- |
| `ans_session_diagnose` | `唯讀檢查產品安裝、SDK 與已登錄 session；不啟動產品或修改模型。...` | 非 ASCII 中文、分號 `；` |
| `ans_session_connect` | `連線至既有的 ANSYS 實例（跨產品統一入口）。依 product 委派至對應 controller...`（跨列無句點構成 36 words 長句） | 非 ASCII 中文、36-word 單區塊超長句（超過 25 字上限） |
| `ans_session_launch` | `啟動新的 ANSYS 實例（跨產品統一入口）。依 product 委派至對應 controller 的 launch...` | 非 ASCII 中文、句子過長 |
| `ans_session_status` | `查詢指定產品目前的連線狀態（跨產品統一入口）。` | 非 ASCII 中文 |
| `ans_session_disconnect` | `中斷指定產品的連線（跨產品統一入口）。依 product 委派至對應 controller...` | 非 ASCII 中文 |

```ste-strict
[ans_session_diagnose]
Check product installation, SDK packages, and registered sessions in read-only mode.
This tool does not start a product or change any model.
It marks transport, script, model, and license status as unknown without live probing.
Args:
- product: Target product name ('mechanical', 'geometry', 'fluent', or 'optislang').
Returns:
Envelope dictionary with ok, product, and diagnostic check results.

[ans_session_connect]
Connect to an active ANSYS product session through one common interface.
This tool passes the options dictionary to the selected product controller.
Use port and pid keys for mechanical.
Use port, host, and connect_timeout keys for geometry or fluent.
Use project_path and ini_timeout keys for optislang.
Args:
- product: Target product name ('mechanical', 'geometry', 'fluent', or 'optislang').
- options: Optional dictionary of native controller arguments.
Returns:
Envelope dictionary with ok and connection details.

[ans_session_launch]
Start a new ANSYS product session through one common interface.
This tool passes the options dictionary to the selected product controller.
Args:
- product: Target product name ('mechanical', 'geometry', 'fluent', or 'optislang').
- options: Optional dictionary of native controller arguments.
Returns:
Envelope dictionary with ok and session details.

[ans_session_status]
Read the current connection status for one ANSYS product.
Args:
- product: Target product name ('mechanical', 'geometry', 'fluent', or 'optislang').
- options: Optional dictionary of native status arguments.
Returns:
Envelope dictionary with ok and session status details.

[ans_session_disconnect]
Close the active connection for one ANSYS product.
Args:
- product: Target product name ('mechanical', 'geometry', 'fluent', or 'optislang').
- options: Optional dictionary of native disconnect arguments.
Returns:
Envelope dictionary with ok and disconnect status.
```

---

## 3. Top 6 高冗長工具描述瘦身（Verbose Description Reduction）

現行註冊表中前 6 名高冗長工具描述合計耗用 **6,341 字元**（單次握手即消耗近 1.8k tokens）。依 STE-100 精簡原則移除冗餘 `If True` 與長定語後，總長度可壓降至約 **1,850 字元（降幅 > 70%）**，同時完整保留每個參數之單位與合法枚舉值：

| 工具名稱 | 原始字元數 | 原始核心問題 |
| :--- | ---: | :--- |
| `geometry_create_hole_groups` | 1,250 | 17 個參數重複「in mm / If True / Named selection prefix」，堆疊長定語 |
| `workflow_run_drop_test` | 1,169 | 14 個參數重覆描述，且未在描述中區分沙漏與穿透門禁語意 |
| `geometry_simplify_heatsink` | 1,149 | 16 個參數包含多層括號補充與被動條件句 |
| `workflow_run_random_vibration` | 1,032 | 12 個參數重複說明與過長複合條件句 |
| `workflow_run_thermal_warpage` | 883 | 9 個參數含長名詞堆疊（`reduced-order composite homogenization`） |
| `workflow_run_shock_analysis` | 858 | 11 個參數重複描述脈衝與阻尼比 |

```ste-strict
[geometry_create_hole_groups]
Find circular holes and pair coaxial holes into RM connection groups.
Args:
- diameter_min_mm: Minimum hole diameter in mm.
- diameter_max_mm: Maximum hole diameter in mm.
- mode: Detection mode (0 for circular holes, 1 for selected edges).
- pairing_strategy: Pairing scope ('Ignore Component' or 'Within Component').
- distance_min_mm: Minimum spacing between paired holes in mm.
- distance_max_mm: Maximum spacing between paired holes in mm.
- holes_axis_dist_max_mm: Maximum axis offset in mm for coaxial pairing.
- deg_max_circles: Maximum angle in degrees for non-circular edge pairing.
- grp_name_create: Group name prefix for found holes.
- index_grp_start: Start index for hole group names.
- rm_grp_create: True creates RM connection groups.
- rm_grp_name_create: Group name prefix for RM connection groups.
- index_rm_start: Start index for RM group names.
- grp_name_not_go: Exclusion group name to skip edges.
- enable_distance_grouping: True adds Near, Medium, or Far suffixes.
- distance_level1_mm: Upper limit in mm for Near group.
- distance_level2_mm: Upper limit in mm for Medium group.

[workflow_run_drop_test]
Run the drop impact workflow after velocity, contact, and CFL checks.
This tool checks hourglass energy, mass scaling, and contact penetration after solve.
Args:
- cad_path: Path to geometry file.
- drop_height_mm: Free-fall height in mm. Default is 1000.0.
- impact_velocity_mps: Impact speed in m/s. Omit to compute from drop_height_mm.
- gravity_direction: Gravity vector [gx, gy, gz]. Default is [0, 0, -1].
- drop_orientation_angles_deg: Euler angles [rx, ry, rz] in degrees.
- floor_type: Floor model ('rigid_wall' or 'elastic_floor').
- target_duration_ms: Analysis duration in ms. Default is 5.0.
- mass_scaling_dt2ms: LS-DYNA mass scaling value. Default is -1.0e-7.
- hourglass_type: Hourglass control code. Default is 4.
- material_yield_strength_mpa: Yield strength in MPa.
- youngs_modulus_pa: Elastic modulus in Pa.
- density_kg_m3: Material density in kg/m^3.
- mesh_min_size_mm: Minimum element size in mm.
- tag: Custom job label.

[geometry_simplify_heatsink]
Simplify heatsink bodies into block solids with equivalent mass density.
Args:
- source: Primary heatsink body name.
- result_name: Output body name. Default is '<source>_sim'.
- density: Density override in kg/m^3.
- material: Material key ('aluminum' or 'copper').
- keep_source: True keeps original heatsink bodies.
- named_selection: Named selection for bottom mating face.
- name_density_suffix: True appends equivalent density to body name.
- hole_min_dia_mm: Minimum hole throat diameter in mm. Default is 2.5.
- extra_sources: Additional body names or glob patterns.
- body_densities: Map of body name to density or material.
- all_instances: True processes all matching component instances.
- contact_body: Contact base body name or glob pattern.
- fin_box: Fin box mode ('largest' or 'all').
- hole_select: Hole filter mode ('screw', 'outer', or 'all').
- timeout_s: Timeout in seconds. Default is 600.
- diagnose_only: True checks geometry without building solids.

[workflow_run_random_vibration]
Run the random vibration workflow after modal mass and frequency checks.
Modal mass ratios must reach 90 percent.
Cutoff frequency must reach 1.5 times the upper excitation limit.
Args:
- cad_path: Path to geometry file.
- psd_table: List of [frequency_hz, g2_per_hz] pairs.
- direction: Excitation axis ('X', 'Y', or 'Z').
- num_modes: Mode count to extract. Default is 50.
- damping_ratio: Structural damping ratio. Default is 0.02.
- sigma_levels: Sigma output levels. Default is [1, 2, 3].
- material_yield_strength_mpa: Yield strength in MPa.
- effective_mass_ratio: Cumulative modal mass ratio dictionary.
- cutoff_frequency_hz: Highest modal cutoff frequency in Hz.
- youngs_modulus_pa: Elastic modulus in Pa.
- density_kg_m3: Material density in kg/m^3.
- tag: Custom job label.

[workflow_run_thermal_warpage]
Run the thermal warpage workflow for a PCB or package model.
This tool checks nonzero secant CTE and reference temperature before solve.
It links thermal and structural analyses with 3-2-1 support.
Args:
- cad_or_stackup_file: Path to geometry or stackup file.
- temperature_ref_c: Zero-stress reference temperature in C.
- temperature_operating_c: Operating or reflow temperature in C.
- support_type: Support mode. Use '3-2-1' for determinate support.
- enable_rom_composite: True enables composite homogenization.
- secant_cte: Secant thermal expansion coefficient in 1/K.
- material_yield_strength_mpa: Yield strength in MPa.
- youngs_modulus_pa: Elastic modulus in Pa.
- tag: Custom job label.

[workflow_run_shock_analysis]
Run the shock response workflow for half-sine, trapezoidal, or sawtooth pulses.
Args:
- cad_path: Path to geometry file.
- pulse_shape: Pulse shape ('half_sine', 'trapezoidal', or 'sawtooth').
- peak_acceleration_g: Peak acceleration in G.
- pulse_duration_ms: Pulse duration in ms.
- direction: Excitation axis ('X', 'Y', or 'Z').
- analysis_method: Solver method ('transient_dynamics' or 'response_spectrum').
- damping_ratio: Structural damping ratio. Default is 0.02.
- material_yield_strength_mpa: Yield strength in MPa.
- youngs_modulus_pa: Elastic modulus in Pa.
- density_kg_m3: Material density in kg/m^3.
- tag: Custom job label.
```

---

## 4. Progressive-Disclosure Meta-Router 摘要與 `shared.INSTRUCTIONS` 更新規格

### 4.1 `ans_list_domain_tools` 與 `ans_call_domain_tool`（漸進揭露介面）
現行 `tools/meta_router_tools.py` 呼叫 `ans_list_domain_tools(domain)` 會一次吐出整個領域所有工具之完整 JSON Schema。依 `IMP-01`、`FP-Story-01` 與 `BDD-01` 設計，統一採用以下 Python 函式簽名實作兩階段漸進揭露（預設 `detail_level="summary"` 僅回傳名稱 + 一句話 STE-100 摘要；指定 `detail_level="schema"` 與單一 `tool_name` 時才回傳完整 JSON Schema）：

```python
async def ans_list_domain_tools(
    domain: str,
    detail_level: Literal["summary", "schema"] = "summary",
    tool_name: Optional[str] = None,
) -> dict: ...
```

```ste-strict
[ans_list_domain_tools]
List tools in one physics domain with compact summaries or a single-tool schema.
Use detail_level 'summary' first to limit token usage.
Use detail_level 'schema' with tool_name to read full JSON parameters.
Args:
- domain: Target physics domain name or 'all'.
- detail_level: Output mode ('summary' or 'schema'). Default is 'summary'.
- tool_name: Exact tool name when detail_level is 'schema'.
Returns:
Envelope dictionary with domain metadata, tool summaries, or one tool schema.

[ans_call_domain_tool]
Run one tool in a physics domain by name and return an envelope dictionary.
Args:
- domain: Target physics domain name.
- tool_name: Canonical tool name or registered alias.
- arguments: Optional dictionary of tool arguments.
Returns:
Envelope dictionary with execution results or error details.
```

### 4.2 `DOMAIN_CATALOG` 18 個物理領域與 `VIRTUAL_DOMAIN_TOOLS` 一句話 STE-100 摘要
以下定義供 `tools/meta_router_registry.py`（`DOMAIN_CATALOG` 及漸進揭露摘要索引）採用的純淨一句話摘要：

```ste-strict
[DOMAIN_CATALOG_SUMMARIES]
structural: Run Mechanical, LS-DYNA, MAPDL, and DPF structural finite element tasks.
fluids: Run Fluent and CFX fluid flow and heat transfer tasks.
electromagnetics: Run HFSS, Maxwell, and Q3D electromagnetic field tasks.
optics: Run Speos and Zemax optical ray tracing tasks.
multibody: Run rigid body motion, joints, and particle dynamics tasks.
thermal: Run steady and transient heat conduction, convection, and radiation tasks.
coupling: Run conjugate heat transfer and fluid-structure interaction tasks.
materials: Assign composite layups and material properties from engineering libraries.
geometry: Model, defeature, midsurface, and simplify 3D geometry in SpaceClaim.
optimization: Run optiSLang parameter sampling and metamodel training tasks.
sound: Compute acoustic wave decay and Zwicker loudness metrics.
aqwa: Compute marine vessel diffraction, radiation, and heave responses.
lumerical: Run FDTD and waveguide mode optical simulations.
chemkin: Solve 0D and 1D chemical reactor kinetics mechanisms.
motorcad: Compute electric machine electromagnetic losses and efficiency maps.
workbench: Manage Workbench project schematics, journals, and system updates.
common: Check sessions, installation paths, documentation, and background jobs.
workflow: Run multi-step engineering workflows with physics gates.

[VIRTUAL_DOMAIN_TOOL_DISCLAIMER]
Staging tools check input parameters against Pydantic schemas and return status 'validated_staging'.
Staging tools do not start a commercial solver or compute physics fields.
```

### 4.3 `shared.py` `INSTRUCTIONS` 更新規格（Rule M02 延伸）
現行 `src/ansys_unified_mcp/shared.py` 的 `INSTRUCTIONS` 涵蓋規則 1–5（健康檢查、多版本選擇、ASCII 腳本、雙軌誠實標記、工作區收斂）。配合 `IMP-01`–`IMP-05` 新增 **規則 6（漸進揭露）** 與 **規則 7（Stage-3 確定性腳本與零 Token 卸載）**，每條指令皆嚴格控制在 $\le 20$ words 且無分號：

```ste-strict
You control the ANSYS Unified MCP server.
Follow these rules for all operations:

1. Health Check Rule:
Call check_ansys_installation or ans_session_diagnose before you run simulation commands.
Check that the target solver executable exists on disk.

2. Multiple Version and Instance Rule:
Scan active instances before you connect.
If multiple ANSYS versions or instances exist, show the list to the user.
Ask the user to select the target version or instance.
Do not guess the target version.
Use ans_set_active_version to change the active version when requested.

3. Script Language Rule:
Write all internal comments in ASCII English for Mechanical, SpaceClaim, and Workbench scripts.
Do not put non-ASCII characters in solver scripts.

4. Dual-Track Indicator Rule:
This server uses benchmark engines when commercial solvers are unavailable.
When execution_mode is 'benchmark_fallback', state clearly that results come from the internal benchmark engine.
Do not present benchmark estimates or staging checks as commercial solver results.

5. Scope Convergence Rule:
Call ans_session_set_workspace to limit visible tools to the target product.

6. Progressive Disclosure Rule:
Call ans_list_domain_tools with detail_level 'summary' before requesting full JSON schemas.
Request a full parameter schema for one tool at a time.

7. Deterministic Offload Rule:
Recommend an existing Stage-3 script or local GUI launcher for repeated parametric tasks.
Do not spend LLM tokens when a checked deterministic script exists.
```

---

## 5. Clean-Room 三層介面契約：確定性腳本／零 Token GUI／MCP Schema

依據 `ORIGINAL_REQUEST.md` 附帶之 17 頁「AI Agent 輔助模擬工程：三階段學習路徑」、AEDT IronPython＋HTML/JS/CSS Stackup Editor 截圖、AEDT PowerShell `.ps1` 右鍵執行截圖，以及嚴禁複製外部開源程式碼與零第三方核心架構依賴之 Clean-Room 規範，定義跨三層共享的單一輸入／輸出契約（Single Source of Schema Truth）：

```mermaid
flowchart TB
    L3["Layer 3: MCP 機率意圖層 (LLM + FastMCP)<br/>@register_tool + Pydantic Flat Schema<br/>僅於探索與組裝新流程時消耗 Token"]
    L2A["Layer 2A: Windows .ps1 GUI<br/>.NET WinForms / WPF (零外部依賴)<br/>檔案總管右鍵執行 (0 Token)"]
    L2B["Layer 2B: 內嵌 HTML/JS/CSS UI<br/>IronPython + 原生 WebBrowser/ACT<br/>Excel 貼上與 2D 預覽、零外部 CDN (0 Token)"]
    L2C["Layer 2C: 本地 Web API Runner (可選)<br/>同契約非同步背景服務 (0 Token)"]
    SCHEMA["共享 JSON 輸入 / StructuredEnvelope 輸出契約<br/>(參數 Schema + ASCII Guard + 雙軌 Provenance)"]
    L1["Layer 1: 確定性求解腳本層 (Deterministic Core)<br/>版本化 .ironpy / .wbjn / .apdl / .k (全 ASCII)<br/>獨立 CLI 入口 + SHA-256 產物清單 + 執行日誌"]

    L3 --> SCHEMA
    L2A --> SCHEMA
    L2B --> SCHEMA
    L2C --> SCHEMA
    SCHEMA --> L1
```

### 5.1 三層職責與 Clean-Room 實作約束

| 層級 | 載體形式與技術限制（Zero Third-Party Core Dependency） | Token 成本 | 核心輸入／輸出規則 |
| :--- | :--- | :---: | :--- |
| **Layer 1：確定性腳本層** | 獨立版本化 `.ironpy`、`.wbjn`、`.apdl`、`.k` 或純標準庫 Python CLI（嚴禁 `execfile`、`__file__` 相對脆弱寫法，對齊 `ACT_Test` `compiled="true"` 規範）。 | **0** | 嚴格 **100% ASCII**；接收單一 JSON config 檔或標準 CLI 旗標；產出實體結果檔 + SHA-256 清單 + stdout/stderr 日誌。 |
| **Layer 2A：`.ps1` 零門檻 GUI** | Windows 原生 PowerShell 5.1+ 呼叫系統內建 `.NET` `System.Windows.Forms` / `PresentationFramework`（無須安裝 Python 或第三方 GUI 套件）；右鍵「以 PowerShell 執行」。 | **0** | 下拉選擇已偵測 ANSYS/AEDT 版本、輸入幾何與陣列參數、前置範圍檢核（`> 0`）、即時顯示邊界尺寸與執行日誌。 |
| **Layer 2B：內嵌 HTML/JS/CSS UI** | IronPython 2.7/3 驅動原生瀏覽器元件或 ACT Wizard 視窗，採純原生 HTML5 + Vanilla JS + CSS；**嚴禁連網外部 CDN**（離線完全可用）。 | **0** | 支援 Tab 分隔表格（Excel `Ctrl+C / Ctrl+V`）雙向解析、即時 SVG/Canvas 2D 截面預覽、將驗證後參數寫入 Layer 1 JSON。 |
| **Layer 2C：本地非同步 Runner** | 若需跨機或瀏覽器共用，採用現有 `FastAPI` + `SentinelQueue` 契約，重用相同 JSON Schema 與沙盒隔離，不引入額外重型任務框架。 | **0** | 非同步送算回傳 `job_id` 與 `status='QUEUED'`；輪詢讀取狀態與物理守護結果，不佔用 LLM 對話上下文。 |
| **Layer 3：MCP 機率意圖層** | FastMCP `@register_tool` + `validate_flat_pydantic`，以 `core` Profile + `ans_session_set_workspace` + 漸進 Meta-Router 暴露。 | **僅探索期** | 所有工具描述符合 `ste-strict`；經測試驗證穩定後，可直接匯出同等 Schema 的 Layer 1 + Layer 2 交付包供全團隊零 Token 重複使用。 |

### 5.2 共享 JSON 輸入與輸出信封契約（JSON Interface Contract）
無論由 **Layer 3 MCP Tool**、**Layer 2A `.ps1` GUI**、**Layer 2B 內嵌 HTML UI** 或 **Layer 2C 本地 Runner** 呼叫 **Layer 1 確定性腳本**，一律共用同一份扁平參數 JSON 與標準化結果信封欄位：

1. **輸入契約（Flat Parameter JSON）**：
   - `schema_version` (`str`)：契約版本（例如 `"1.0"`）。
   - `ansys_version` (`str`)：明確目標版本（例如 `"251"`、`"261"`），禁止空白猜測。
   - `execution_mode_requested` (`"native_solver"` | `"benchmark_fallback"`): 顯式指定求解軌道；未授權時不得靜默偽裝。
   - `parameters` (`dict[str, float | int | str | bool | list]`)：對應 Pydantic Flat Schema 之純量或扁平陣列參數（含單位後綴如 `_mm`、`_mpa`、`_ms`）。
   - `output_dir` (`str`)：沙盒或授權工作目錄路徑（受 `PathGuard` 邊界約束）。
2. **輸出契約（對齊 `shared.StructuredEnvelope`、`FP-Story-06` 與 `BDD-04` 誠信欄位）**：
   - `ok` (`bool`)：整體成功與否。
   - `verified` (`bool`)：是否通過物理門禁（含能量守恆、幾何穿透容差、網格／時間步獨立性檢核）。
   - `partial_failure` (`bool`)：是否為部分失敗。
   - `execution_mode` (`"native_solver" | "reduced_order_1d" | "benchmark_fallback" | "validated_staging" | "synthetic_mock"`)：實際執行後端之 5 級規範軌道。
   - `is_commercial_solver_result` (`bool`)：僅於真實商業求解器完成且 `execution_mode == "native_solver"` 時為 `True`。
   - `signoff_eligible` (`bool`)：是否具備商業工程簽收資格；非 `native_solver` 軌道或未通過物理門禁時強制為 `False`。
   - `scope_disclaimer` (`str`)：當 `execution_mode != "native_solver"` 時為必填非空字串，明確說明適用範圍與禁止作為商業簽收依據。
   - `valid_envelope` (`dict[str, Any]`)：定義該執行結果之適用物理邊界、參數假設與幾何／材料有效區間（對齊 `FP-Story-06` 1:1 欄位）。
   - `trace_id` (`str`) 與 `artifacts` (`list[{"path": str, "sha256": str}]`)：全鏈路可追溯識別碼與產出物雜湊清單。

```ste-strict
[LAYER_CONTRACT_SUMMARY]
Layer 1 runs ASCII solver scripts with flat JSON inputs and writes artifact hashes.
Layer 2 runs local PowerShell or embedded HTML interfaces with zero LLM tokens.
Layer 3 runs MCP tools only when agents explore or assemble new workflows.
All three layers share one flat input schema and one output envelope contract.
```
