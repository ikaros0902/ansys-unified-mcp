# PyHPS Data Transfer (`ansys-hps-data-transfer-client`)

> 來源文件：[`https://data-transfer.hps.docs.pyansys.com/version/stable/`](https://data-transfer.hps.docs.pyansys.com/version/stable/)（文件版本 `0.5.1`）

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PyHPS Data Transfer（套件／模組：`ansys-hps-data-transfer-client` / `ansys.hps.data_transfer.client`）
- **文件版本**：`0.5.1`
- **Python 版本相容性**：明載支援 **Python 3.9, 3.10, 3.11, 3.12**。
- **服務需求**：需搭配運行中的 **Ansys HPS** 部署與 data transfer service（端點為 `<hps_url>/dt/api/v1`）。

## 2. 核心依賴套件與安裝指令

```bash
python -m pip install -U pip
python -m pip install ansys-hps-data-transfer-client
```

- 權限管理指南中額外使用 `python-keycloak`（`from keycloak import KeycloakAdmin`）查詢 Keycloak `user_id`。
- 官方 `Getting started` 未獨立列出其餘相依套件清單。

## 3. 最小可行程式碼範例 (MWE)

### 同步操作（`Client` + `DataTransferApi`）

```python
from ansys.hps.data_transfer.client import Client, DataTransferApi
from ansys.hps.data_transfer.client.authenticate import authenticate
from ansys.hps.data_transfer.client.models import SrcDst, StoragePath

hps_url = "https://localhost:8443/hps"
auth_url = f"{hps_url}/auth/realms/rep"
dt_url = f"{hps_url}/dt/api/v1"

token = authenticate(username="repadmin", password="repadmin", verify=False, url=auth_url)
token = token.get("access_token", None)

client = Client()
client.binary_config.update(
    verbosity=3,
    debug=True,
    insecure=True,
    token=token,
    data_transfer_url=dt_url,
    log=True,
)
client.start()

api = DataTransferApi(client)
api.status(wait=True)

# 查詢可用儲存後端
storages = api.storages()

# 建立目錄、上傳檔案、列舉與清理
base_dir = "basic-example"
mkdir_op = api.mkdir([StoragePath(path=base_dir)])
api.wait_for([mkdir_op.id])

op = api.copy([
    SrcDst(
        src=[StoragePath(path="local/file.txt", remote="local")],
        dst=[StoragePath(path=f"{base_dir}/file.txt")],
    )
])
op = api.wait_for([op.id])

client.stop()
```

### 非同步操作（`AsyncClient` + `AsyncDataTransferApi`）

```python
from ansys.hps.data_transfer.client import AsyncClient, AsyncDataTransferApi, get_log_level

client = AsyncClient(clean=True)
client.binary_config.update(
    verbosity=3, debug=False, insecure=True, token=token, data_transfer_url=dt_url
)
await client.start()

api = AsyncDataTransferApi(client)
await api.status(wait=True)
storages = await api.storages()
mkdir_op = await api.mkdir([StoragePath(path="basic-example")])
await api.wait_for([mkdir_op.id])
await client.stop()
```

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

- **子套件與子模組 (`ansys.hps.data_transfer.client`)**：
  - Subpackages：`api`（含 `api`、`async_api`、`handler`、`retry`）、`models`（含 `models`）、`utils`
  - Submodules：`authenticate`、`binary`、`client`、`exceptions`、`token`
- **認證與 Token**：
  - `authenticate(username=..., password=..., verify=..., url=...)` → 回傳包含 `"access_token"` 的 dict。
  - `token.prepare_token(token)` → 確保 token 具備 `Bearer` 前綴。
- **Worker Binary 管理 (`binary.py`)**：
  - `BinaryConfig(data_transfer_url='https://localhost:8443/hps/dt/api/v1', log_to_file=False, log_message=default_log_message, monitor_interval=0.5, path=None, token=None, host='127.0.0.1', port=None, verbosity=3, insecure=False, debug=False, auth_type=None, env=None, max_restarts=5)`；具 `update(**kwargs)` 方法與 `port`、`token`、`url`、`env`、`log_message` 屬性。
  - `Binary(config=None)`：`start()`、`stop(wait=5.0)`、`is_started`。
  - `PrepareSubprocess`：`disable_vfork` context manager；工具函式 `get_log_level(verbosity, debug=False) -> int`。
- **例外階層 (`exceptions.py`)**：
  - `HPSError`（繼承自 `requests.exceptions.RequestException`，含 `reason`、`description`、`give_up`）
    - `APIError`、`ClientError`、`BinaryError`、`NotReadyError`、`TimeoutError`
  - 檢查函式：`raise_for_status(response: httpx.Response)`、`async_raise_for_status(response: httpx.Response)`。
- **Client 生命週期**：
  - `Client()` / `AsyncClient(clean=True)`
  - `client.binary_config.update(verbosity=..., debug=..., insecure=..., token=..., data_transfer_url=..., log=...)`
  - `client.start()` → 啟動背景 data transfer binary client。
  - `client.stop()` → 停止 client。
- **資料傳輸 API（`DataTransferApi(client)` / `AsyncDataTransferApi(client)`）**：
  - `api.status(wait=True)` → 等待服務就緒。
  - `api.storages()` → 回傳可用儲存清單（含 `name`、`type`）。
  - `api.mkdir([StoragePath(path=...)])` → 回傳操作物件 `op`（含 `op.id`）。
  - `api.copy([SrcDst(src=[StoragePath(...)], dst=[StoragePath(...)])])` → 回傳 `op`。
  - `api.list([StoragePath(path=...)])` → 回傳 `op`（`wait_for` 後結果於 `op[0].result`）。
  - `api.get_metadata([StoragePath(path=...)])` → 回傳 `op`（`op[0].result[path]` 為 metadata）。
  - `api.rmdir([StoragePath(path=...)])` → 移除目錄。
  - `api.wait_for([op.id])` → 等待非同步作業完成並回傳操作結果清單（含 `state`、`result`）。
- **權限管理（`acl-sync` / `openfga` 插件）**：
  - `api.set_permissions([RoleAssignment(resource=Resource(path=..., type=ResourceType.Doc), role=RoleType.Writer, subject=Subject(id=user_id, type=SubjectType.User))])`
  - `api.check_permissions([RoleAssignment(...)])`（官方 `set_permissions_example.py` 實際傳入 `RoleAssignment`；回傳含 `resp.allowed`）
  - `api.remove_permissions([RoleAssignment(...)])`
  - 支援角色：`reader`、`writer`、`administrator`；主體類型：`user`、`group`、`any`。

## 5. 限制、已知坑點或與 IronPython/ACT/Workbench Journal 的差異

- **底層依賴獨立 binary**：此函式庫透過 `client.binary_config` 管理並啟動外部 binary 程序（`client.start()` / `client.stop()`），忘記呼叫 `stop()` 可能殘留背景程序。
- **路徑格式規則**：遠端路徑格式為 `[remote or keyword]:/path/to/file.txt`：
  - `any:mnt/test/path.txt` 或 `:mnt/test/path.txt`：依優先序存取任意可用 remote。
  - `s3test:some/test/path.txt`：指定名為 `s3test` 的 remote。
  - `another/test/path.txt`（無冒號）：本機路徑。
- **官方文件範例筆誤提醒**：
  - `run_async.html` 頁面開頭 import 誤寫為 `Client, DataTransferApi`，但下方程式碼呼叫 `AsyncClient` 與 `AsyncDataTransferApi`。
  - `get_metadata` 範例中傳入 `api.wait_for(op.id)`（未加 `[]`），其餘方法皆傳入 `api.wait_for([op.id])`。
- **權限設定前置**：`acl-sync` + `openfga` 插件需要 Keycloak UUID 與系統使用者名稱映射（透過 Keycloak custom attribute 或 `user_mapping`）。
- **TLS 安全性**：範例使用 `verify=False` 與 `insecure=True` 連本機自簽憑證；正式環境應配置合法憑證。
- **與 IronPython/ACT 差異**：僅支援 CPython 3.9–3.12（含 `async/await`），用於 HPC 大檔/跨儲存傳輸，不運行於 ANSYS IronPython 內嵌環境。

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 尚未深入的子連結（`[待爬]`）

- 無（原第 6 節 9 項 `[待爬]` 連結已於 Phase 2 續爬完成；其中 `models/index.html` 頁面僅列子模組名稱 `models`）。

### 已追蹤連結狀態表

| 層級 | URL | 狀態 | 備註 |
| --- | --- | --- | --- |
| L0 | `https://data-transfer.hps.docs.pyansys.com/version/stable/` | `[已讀]` | 首頁，版本 0.5.1 |
| L1 | `https://data-transfer.hps.docs.pyansys.com/version/stable/getting_started/index.html` | `[已讀]` | Python 3.9–3.12 與安裝指令 |
| L1 | `https://data-transfer.hps.docs.pyansys.com/version/stable/user_guide/index.html` | `[已讀]` | 同步操作與路徑格式規則 |
| L1 | `https://data-transfer.hps.docs.pyansys.com/version/stable/api/index.html` | `[已讀]` | API 索引 |
| L1 | `https://data-transfer.hps.docs.pyansys.com/version/stable/examples/index.html` | `[已讀]` | 範例清單與 CLI 參數 |
| L1 | `https://data-transfer.hps.docs.pyansys.com/version/stable/contribute.html` | `[略過-非核心]` | 貢獻指南 |
| L2 | `https://data-transfer.hps.docs.pyansys.com/version/stable/api/ansys/hps/data_transfer/client/index.html` | `[已讀]` | 子套件與子模組結構 |
| L2 | `https://data-transfer.hps.docs.pyansys.com/version/stable/user_guide/run_async.html` | `[已讀]` | 非同步操作流程 |
| L2 | `https://data-transfer.hps.docs.pyansys.com/version/stable/user_guide/permissions.html` | `[已讀]` | `acl-sync` / `openfga` 權限管理 |
| L3 | `https://data-transfer.hps.docs.pyansys.com/version/stable/api/ansys/hps/data_transfer/client/api/index.html` | `[已讀]` | 子模組清單：`api`/`async_api`/`handler`/`retry` |
| L3 | `https://data-transfer.hps.docs.pyansys.com/version/stable/api/ansys/hps/data_transfer/client/models/index.html` | `[已讀]` | 僅含 `models` 子模組連結 |
| L3 | `https://data-transfer.hps.docs.pyansys.com/version/stable/api/ansys/hps/data_transfer/client/binary/index.html` | `[已讀]` | `BinaryConfig` / `Binary` / `PrepareSubprocess` 完整簽名 |
| L3 | `https://data-transfer.hps.docs.pyansys.com/version/stable/api/ansys/hps/data_transfer/client/exceptions/index.html` | `[已讀]` | 例外階層與 `httpx` `raise_for_status` |
| L3 | `https://data-transfer.hps.docs.pyansys.com/version/stable/api/ansys/hps/data_transfer/client/token/index.html` | `[已讀]` | `prepare_token(token)` |
| L3 | `https://data-transfer.hps.docs.pyansys.com/version/stable/examples/basic/01_async_data_transfer_client.html` | `[已讀]` | 確認正確 `AsyncClient` / `AsyncDataTransferApi` import |
| L3 | `https://data-transfer.hps.docs.pyansys.com/version/stable/examples/basic/00_file_operations_client.html` | `[已讀]` | 同步 `mkdir`/`copy`/`list`/`get_metadata`/`rmdir` 完整 CLI 範例 |
| L3 | `https://data-transfer.hps.docs.pyansys.com/version/stable/examples/permissions/set_permissions_example.html` | `[已讀]` | 補齊 `remove_permissions` 與 `RoleAssignment` 實例 |
| L3 | `https://data-transfer.hps.docs.pyansys.com/version/stable/examples/transfer_files/transfer_files.html` | `[已讀]` | Round-trip 吞吐量量測、`checksum` 與 `filecmp.cmp` 範例 |
