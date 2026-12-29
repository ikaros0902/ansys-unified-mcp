# PyHPS (`ansys-hps-client`)

> 來源文件：[`https://hps.docs.pyansys.com/version/stable/`](https://hps.docs.pyansys.com/version/stable/)（文件版本 `0.13.0`）
> 備註：任務說明提及官方具 `✨ MCP` 徽章；本次已讀的 `0.13.0` 文件頁面中未見 MCP API 說明，故不推測其 MCP 端點。

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PyHPS（套件／模組：`ansys-hps-client` / `ansys.hps.client`）
- **文件版本**：`0.13.0`
- **Python 版本相容性**：明載支援 **Python 3.9, 3.10, 3.11, 3.12**。
- **HPS Server 版本相容性**（摘自官方 `Getting started` 相容性矩陣與註腳）：
  - `[1]` HPS `1.3.45` 對 task definition templates schema 導入破壞性變更；PyHPS `< 0.11.X` 相關功能可能無法正常運作。
  - `[2]` PyHPS `0.11.X` 以上版本，task definition templates 功能僅相容於 **HPS `1.3.45` 及以上**。
  - `[3]` PyHPS `0.12.X` 以上版本，Route Creation Service (RCS) 功能僅相容於 **HPS `1.4.10` 及以上**。
  - 表格列出的 HPS 版本：`1.0.2`、`1.1.1`、`1.2.0`、`1.3.45`、`1.4.10`、`1.5.12`；PyHPS `0.13.X` 受 `[2] [3]` 規範。

## 2. 核心依賴套件與安裝指令

```bash
python -m pip install -U pip
python -m pip install ansys-hps-client
```

官方明載的核心依賴套件：
- `requests`
- `marshmallow`
- `marshmallow_oneofschema`
- `pydantic`
- `PyJWT`

## 3. 最小可行程式碼範例 (MWE)

```python
from ansys.hps.client import Client, HPSError
from ansys.hps.client.jms import JmsApi, ProjectApi
from ansys.hps.client.rms import RmsApi

try:
    client = Client(
        url="https://localhost:8443/hps",
        username="repuser",
        password="repuser",
    )
    jms_api = JmsApi(client)
    print(jms_api.get_api_info()["build"]["version"])

    # 查詢專案與統計
    projects = jms_api.get_projects(statistics=True)
    num_running = sum(p.statistics["eval_status"]["running"] for p in projects)

    # 查詢已連線的 evaluators (Windows / Linux)
    rms_api = RmsApi(client)
    evaluators = rms_api.get_evaluators()
    print(len([e for e in evaluators if e.platform == "windows"]))
    print(len([e for e in evaluators if e.platform == "linux"]))
except HPSError as e:
    print(e)
```

### 以字典回傳資料供 `pandas` 處理

```python
import pandas

project = jms_api.get_project_by_name(name="Mapdl Motorbike Frame")
project_api = ProjectApi(client, project.id)
jobs = project_api.get_jobs(fields=["id", "values"], eval_status="evaluated", as_objects=False)
df = pandas.json_normalize(jobs)
```

### 查詢參數（過濾 / 欄位 / 排序 / 分頁）

```python
# 支援運算子：lt, le, =, ne, ge, gt, in, contains
jobs = project_api.get_jobs(eval_status=["prolog", "running"])
jobs = project_api.get_jobs(**{"note.contains": "search_string", "fitness.lt": 1.8})

# 欄位挑選、降冪排序（- 前綴）與分頁
jobs = project_api.get_jobs(
    fields=["name", "elapsed_time"],  # fields="all" 回傳全部欄位
    sort="-creation_time",            # 亦可傳清單如 ["values.tube1", "values.weight"]
    eval_status="evaluated",
    limit=5,
    offset=0,
)
```

### OIDC 瀏覽器登入（Authorization Code + PKCE）

```python
from ansys.hps.client import Client
from ansys.hps.client.auth.api.oidc_login import browser_login

tokens = browser_login(hps_url="https://localhost:8443/hps", verify_ssl=True)
client = Client(
    url="https://localhost:8443/hps",
    access_token=tokens["access_token"],
    refresh_token=tokens.get("refresh_token"),
    token_storage="memory",  # 亦支援 system keyring 與 disk storage 範例
    verify=True,
)
```

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

- **Client 與認證 (`ansys.hps.client`)**：
  - `authenticate([auth_url, grant_type, scope, ...])` → 向 HPS Keycloak 認證服務取得憑證。
  - `create_session([access_token, verify, ...])` → 回傳已配置 token 的 `requests.Session`。
  - `ping(session, url[, timeout])` → 測試目標 URL 連通性。
  - `Client([url, username, password, realm, ...])` → 核心 client 物件。
- **Auth Service (`ansys.hps.client.auth`，對應 `https://hostname:port/hps/auth/api`)**：
  - `AuthApi(client)` → Keycloak API 最小封裝。
  - Resource：`User([id, username, password, first_name, ...])`。
- **Job Management Service / JMS (`ansys.hps.client.jms`，對應 `https://hostname:port/hps/jms/api`)**：
  - `JmsApi(client)`（屬性：`url`、`version`）：
    - `get_api_info()` → 伺服器建置與版本資訊 dict。
    - `get_projects([as_objects])`、`get_project_by_name(name[, last_created])`、`get_project(id)`（不存在拋 `404` `ClientError`）。
    - `create_project(project[, replace, ...])`、`update_project(project[, as_objects])`、`delete_project(project)`、`restore_project(path)`。
    - `get_storage()`、`get_operation(id[, as_object])`、`get_operations([as_objects])`、`monitor_operation(operation_id[, ...])`（指數退避輪詢）。
    - `copy_task_definition_templates(templates)`、`create_task_definition_templates(...)`、`get_task_definition_templates([...])`、`update_task_definition_templates(...)`、`delete_task_definition_templates(...)`、`get/update_task_definition_template_permissions(...)`。
  - `ProjectApi(client, project_id)`（屬性：`jms_api_url`、`url`、`version`）：
    - 專案操作：`archive_project(path[, ...])`、`copy_project([wait])`、`get_permissions([as_objects])`、`update_permissions(permissions[, as_objects])`。
    - 作業與任務：`get_jobs([as_objects])`、`create_jobs`、`update_jobs`、`delete_jobs`、`copy_jobs(jobs[, wait])`、`sync_jobs(jobs)`、`get_tasks`、`update_tasks`、`get_task_commands`、`create_task_commands`、`get_task_command_definitions`、`queue_task_command(task_id, name, ...)`。
    - 定義與參數：`get/create/update/delete_job_definitions`、`copy_job_definitions`、`get/create/update/delete_job_selections`、`get/create/update/delete_task_definitions`、`copy_task_definitions`、`analyze_task_definition(...)`、`get/create/update/delete_parameter_definitions`、`get/create/update/delete_parameter_mappings`、`get/create/update/delete_algorithms`、`get/create/update/delete_license_contexts`。
    - 檔案與腳本：`get_files([as_objects, content])`、`create_files`、`update_files(files[, as_objects])`、`delete_files`、`download_file(file, target_path)`、`copy_default_execution_script(...)`、`copy_execution_script(template)`。
  - 主要 JMS Resources：`Project`, `File`, `Job`, `JobDefinition`, `JobSelection`, `Task`, `TaskDefinition`, `TaskCommand`, `TaskCommandDefinition`, `TaskDefinitionTemplate`, `FloatParameterDefinition`, `IntParameterDefinition`, `BoolParameterDefinition`, `StringParameterDefinition`, `ParameterMapping`, `FitnessDefinition`, `FitnessTermDefinition`, `Software`, `HpcResources`, `ResourceRequirements`, `SuccessCriteria`, `Licensing`, `Algorithm`, `Permission` 等。
- **Resource Management Service / RMS (`ansys.hps.client.rms`，對應 `https://hostname:port/hps/rms/api`)**：
  - `RmsApi(client)`（屬性：`url`、`version`）：
    - `get_api_info()`、`analyze(requirements[, analytics, ...])`。
    - `get_evaluators([as_objects])`、`get_evaluators_count(**query_params)`、`get_evaluator_configuration(id[, ...])`、`update_evaluator_configuration(id, ...)`。
    - `get_compute_resource_sets([as_objects])`、`get_compute_resource_sets_count(...)`、`get_compute_resource_set(id[, as_object])`、`get_cluster_info(compute_resource_set_id)`。
    - `get_scalers([as_objects])`、`get_scalers_count(**query_params)`。
  - Resources：`EvaluatorRegistration`, `EvaluatorConfiguration`, `EvaluatorConfigurationUpdate`, `ScalerRegistration`, `ComputeResourceSet`, `ClusterInfo`。
- **Monitor Service (`ansys.hps.client.monitor`)**：
  - `MonitorApi(client[, ws_connection_options, ...])`：WebSocket pub/sub bus 即時日誌/指標串流（例：`list_topics()`、`stream_task_host_resources()`）。
  - 常見 tag keys：`task_id`、`evaluator_name`、`client_type`（如 `ansys.rep.evaluator.file_tail`、`ansys.rep.evaluator.host_resources`）、`file_path`、`job_id`、`project_id`、`status`。
  - Models：`BuildInfoResponse`、`MonitorMessage`、`MessageEnvelope`、`ListTagsCommand([limit])`、`ListTagsResponse(tag_list)`、`SubscribeCommand(topics[, backlog_limit])`。
- **Route Creation Service / RCS (`ansys.hps.client.rcs`)**：
  - `RcsApi(client)`：`health_check()`、`get_api_info()`、`register_instance(RegisterInstance(url=..., service_name=..., routing="path_prefix"))`、`unregister_instance(UnRegisterInstance(resource_name=...))`。
  - Resources：`RegisterInstance`、`RegisterInstanceResponse`、`UnRegisterInstance`、`UnRegisterInstanceResponse`。
- **使用者管理（`AuthApi` vs `python-keycloak`）**：
  - `AuthApi(cl).get_users(firstName=..., exact=False)` / `get_user(id=job.created_by)` 僅供唯讀查詢；建立/修改/刪除使用者與密碼需使用第三方 `python-keycloak`（`KeycloakAdmin`）。
- **Exceptions (`ansys.hps.client.exceptions`)**：
  - `HPSError`（基底類別）
    - `ClientError`（HTTP `4xx`，如認證失敗 `401`、資源不存在 `404`）
    - `APIError`（HTTP `5xx`，伺服器端錯誤）

## 5. 限制、已知坑點或與 IronPython/ACT/Workbench Journal 的差異

- **官方文件範例筆誤已核實**：`User guide` 的「Replace a file in a project」段落寫了 `project.update_files([file])`；經核實 `ProjectApi` API 參考，`update_files(files[, as_objects])` 確實屬於 **`ProjectApi`** 方法（非 `Project` 物件方法）。
- **DCS → HPS 遷移差異（摘自 `dcs_migration.html`）**：
  - 術語對應：`Configuration` → `Job definition`、`Design point` → `Job`、`Process step` → `Task definition`、`Parameter location` → `Parameter mapping`。
  - 所有資源 ID 改為字串（由伺服器端指派）；`cpu_core_usage` 改名為 `num_cores`；`memory` 與 `disk_space` 單位由 MB 改為 **bytes**。
  - `Client` 不再直接暴露服務 API，須改用 `JmsApi(client)`、`ProjectApi(client, project_id)`、`RmsApi(client)`。
- **REST API 封裝而非本機 GUI 控制**：PyHPS 封裝的是 HPS REST API（Keycloak + JMS + RMS + Monitor + RCS），必須有運行中的 HPS server，與 ACT/IronPython 直接操作本機 Mechanical/Workbench UI 的執行環境完全不同。
- **Schema 與版本相容坑點**：HPS `1.3.45` 對 `TaskDefinitionTemplate` schema 有破壞性變更；RCS 則需 PyHPS `>= 0.12` 且 HPS `>= 1.4.10`。
- **物件 vs 字典效能與用途**：預設回傳 Marshmallow/Pydantic 物件，若要匯入 `pandas` / `NumPy` 應傳入 `as_objects=False`。
- **預設認證端點**：帳密認證會對 `/hps/auth/realms/rep/protocol/openid-connect/token` 發送 POST，官方範例亦提供 OIDC Authorization Code + PKCE 流程。
- **Python 版本上限**：官方明列 `3.9–3.12`，較新版 Python（如 3.13+）未列入測試聲明。

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 尚未深入的子連結（`[待爬]`）

- 無（原第 6 節 11 項 `[待爬]` 連結已於 Phase 2 續爬完成）。

### 已追蹤連結狀態表

| 層級 | URL | 狀態 | 備註 |
| --- | --- | --- | --- |
| L0 | `https://hps.docs.pyansys.com/version/stable/` | `[已讀]` | 首頁，版本 0.13.0 |
| L1 | `https://hps.docs.pyansys.com/version/stable/getting_started/index.html` | `[已讀]` | Python 3.9–3.12、依賴與 HPS 相容矩陣 |
| L1 | `https://hps.docs.pyansys.com/version/stable/user_guide/index.html` | `[已讀]` | 連線、專案/作業/參數/evaluator 操作 |
| L1 | `https://hps.docs.pyansys.com/version/stable/api/index.html` | `[已讀]` | API 模組總覽 |
| L1 | `https://hps.docs.pyansys.com/version/stable/examples/index.html` | `[已讀]` | 範例目錄與 CLI 參數說明 |
| L1 | `https://hps.docs.pyansys.com/version/stable/contribute.html` | `[略過-非核心]` | 貢獻指南 |
| L2 | `https://hps.docs.pyansys.com/version/stable/api/client.html` | `[已讀]` | Client/auth/connection 總覽 |
| L2 | `https://hps.docs.pyansys.com/version/stable/api/auth.html` | `[已讀]` | Keycloak AuthApi |
| L2 | `https://hps.docs.pyansys.com/version/stable/api/jms.html` | `[已讀]` | JMS API 與 Resources 清單 |
| L2 | `https://hps.docs.pyansys.com/version/stable/api/rms.html` | `[已讀]` | RMS API 與 Resources 清單 |
| L2 | `https://hps.docs.pyansys.com/version/stable/api/exceptions.html` | `[已讀]` | 例外階層 |
| L2 | `https://hps.docs.pyansys.com/version/stable/user_guide/exceptions.html` | `[已讀]` | 例外處理範例 |
| L3 | `https://hps.docs.pyansys.com/version/stable/api/_autosummary/ansys.hps.client.jms.api.JmsApi.html` | `[已讀]` | `JmsApi` 完整方法清單 |
| L3 | `https://hps.docs.pyansys.com/version/stable/api/_autosummary/ansys.hps.client.jms.api.ProjectApi.html` | `[已讀]` | `ProjectApi` 完整方法清單，核實 `update_files` 歸屬 |
| L3 | `https://hps.docs.pyansys.com/version/stable/api/_autosummary/ansys.hps.client.rms.api.RmsApi.html` | `[已讀]` | `RmsApi` 完整方法清單 |
| L3 | `https://hps.docs.pyansys.com/version/stable/api/monitor.html` | `[已讀]` | `MonitorApi` 與 typed models |
| L3 | `https://hps.docs.pyansys.com/version/stable/api/rcs.html` | `[已讀]` | `RcsApi` 與 Register/UnRegister resources |
| L3 | `https://hps.docs.pyansys.com/version/stable/user_guide/query_parameters.html` | `[已讀]` | 過濾運算子、`fields`、`sort`、`limit`/`offset` |
| L3 | `https://hps.docs.pyansys.com/version/stable/user_guide/managing_users.html` | `[已讀]` | `AuthApi` 唯讀查詢與 `python-keycloak` 管理範例 |
| L3 | `https://hps.docs.pyansys.com/version/stable/user_guide/dcs_migration.html` | `[已讀]` | DPS → JMS 術語、單位與結構遷移重點 |
| L3 | `https://hps.docs.pyansys.com/version/stable/examples/ex_oidc_login.html` | `[已讀]` | `browser_login` 與 `token_storage="memory"` 範例 |
| L3 | `https://hps.docs.pyansys.com/version/stable/examples/ex_monitor_topics.html` | `[已讀]` | WebSocket `list_topics()` 與 tag keys 說明 |
| L3 | `https://hps.docs.pyansys.com/version/stable/examples/ex_rcs_route_creation.html` | `[已讀]` | `RcsApi` 健康檢查、註冊與反註冊完整範例 |
