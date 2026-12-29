# PyPIM (`ansys-platform-instancemanagement`)

> 來源文件：[`https://pypim.docs.pyansys.com/version/stable/`](https://pypim.docs.pyansys.com/version/stable/)

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PyPIM（Product Instance Management Python client；套件／模組：`ansys-platform-instancemanagement` / `ansys.platform.instancemanagement`，慣例縮寫 `pypim`）
- **Python 版本相容性**：明載於 Windows 與 Linux 上測試支援 **Python 3.10 through Python 3.14**。
- **性質與 ANSYS 產品關聯**：純 Python gRPC client，不綁定單一 ANSYS 版本；由遠端 PIM server 決定可啟動的產品與版本（範例使用 `product_name="mapdl", product_version="221"`）。
- **官方狀態提示**：文件註明 "The PIM API is a work in progress. Even though the API definition and the PyPIM client are published, the service itself is not publicly exposed."

## 2. 核心依賴套件與安裝指令

```bash
pip install ansys-platform-instancemanagement
```

- 函式庫整合時的建議依賴版本字串（`Integration` 頁明載）：`"ansys-platform-instancemanagement~=1.0"`。
- 核心依賴：純 Python + **gRPC**（`grpc`）；安全性傳輸範例另引用 `ansys.tools.common.cyberchannel.CertificateFiles`。

## 3. 最小可行程式碼範例 (MWE)

### 使用環境設定檔（`ANSYS_PLATFORM_INSTANCEMANAGEMENT_CONFIG`）啟動 MAPDL

```python
import ansys.platform.instancemanagement as pypim
from ansys.mapdl.core import Mapdl

if pypim.is_configured():
    with pypim.connect() as pim:
        with pim.create_instance(
            product_name="mapdl", product_version="221"
        ) as instance:
            instance.wait_for_ready()
            channel = instance.build_grpc_channel(
                options=[("grpc.max_receive_message_length", 8 * 1024**2)]
            )
            mapdl = Mapdl(channel=channel)
            mapdl.prep7()
```

### 程式化 mTLS 連線（不依賴設定檔）

```python
import ansys.platform.instancemanagement as pypim
from ansys.platform.instancemanagement import ConnectionSecurity, MtlsSettings
from ansys.tools.common.cyberchannel import CertificateFiles

client = pypim.connect(
    uri="dns:pim.svc.com:80",
    headers={"identity": "james"},
    security=ConnectionSecurity(
        transport="mtls",
        cert_files=CertificateFiles(
            cert_file="client.crt", key_file="client.key", ca_file="ca.crt"
        ),
    ),
)
instance = client.create_instance(
    product_name="mapdl",
    security_settings=MtlsSettings(certificates_directory="/path/to/certs"),
)
```

### 其他 PyAnsys 函式庫整合時的透明啟動

```python
from ansys.mapdl.core import launch_mapdl

# 若環境已設定 PyPIM，將自動透過 PIM 啟動遠端實例
mapdl = launch_mapdl()
```

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

- **頂層入口函式 (`ansys.platform.instancemanagement`)**：
  - `is_configured() -> bool` → 檢查環境變數 `ANSYS_PLATFORM_INSTANCEMANAGEMENT_CONFIG` 是否已配置。
  - `connect(uri: str | None = None, headers: dict | None = None, security: ConnectionSecurity | None = None) -> Client`
    - 未提供 `uri` 且未配置設定檔時拋 `NotConfiguredError`。
    - 設定無效時拋 `InvalidConfigurationError`。
- **`Client(channel: Channel, configuration: Configuration | None = None)`**：
  - `list_definitions([product_name, ...])` → 查詢 server 支援的產品定義清單 (`Definition`)。
  - `list_instances([timeout])` → 列出目前存在的遠端實例。
  - `get_instance(name[, timeout])` → 依名稱取得 `Instance`。
  - `create_instance(product_name: str, product_version: str | None = None, requests_timeout: float | None = None, security_settings: InsecureSettings | MtlsSettings | WnuaSettings | UdsSettings | None = None) -> Instance` → 建立遠端 `Instance`（不可用拋 `UnsupportedProductError`；建立後尚未就緒，必須再呼叫 `wait_for_ready()`）。
  - `close()` → 關閉連線（支援 `with` context manager）。
- **`Instance(definition_name, name, ready, status_message, services, stub=None, configuration=None)`**：
  - `wait_for_ready(polling_interval: float = 0.5, timeout_per_request: float | None = None) -> None` → 輪詢等待實例就緒（可能拋 `InstanceNotFoundError`、`RemoteError`）。
  - `update([timeout])` → 更新遠端狀態。
  - `build_grpc_channel(service_name: str = 'grpc', **kwargs) -> grpc.Channel` → 依 server 回報的 `Service.transport` 與憑證自動建立安全 gRPC channel（未就緒拋 `InstanceNotReadyError`；無該服務拋 `UnsupportedServiceError`；多 port 可指定 `service_name` 如 `"filemanagement"`）。
  - `delete([timeout])` → 刪除遠端實例（支援 `with` 自動呼叫）。
  - 屬性：`definition_name`、`name`、`ready`、`status_message`、`services: Mapping[str, Service]`。
- **`Service(uri: str, headers: Mapping[str, str], security: ServiceSecurity | None = None)`**：
  - 屬性：`uri`、`headers`、`transport`（由 server 安全資訊解析）。
- **設定與安全傳輸型別**：
  - `Configuration(headers, uri, access_token=None, transport=None, cert_files=None, certs_dir=None)`
    - 建構工廠方法：`from_environment()`、`from_file(config_path)`（支援 v1 / v2 schema）、`from_parameters(uri, ...)`。
    - 屬性：`access_token`、`cert_files`、`certs_dir`、`headers`、`tls`、`transport`（正規化為 `insecure`/`tls`/`uds`/`mtls`/`wnua`）、`uri`。
  - Client → PIM Server：`ConnectionSecurity(transport: str = 'insecure', cert_files: CertificateFiles | None = None, certs_dir: str | None = None)`（`mtls` 下 `cert_files` 與 `certs_dir` 最多提供其一）。
  - 產品實例建立請求：`InsecureSettings`、`MtlsSettings`（`certificates_directory` 或 `MtlsCertificatePaths`）、`UdsSettings`（`socket_path` 或 `socket_directory`/`socket_identifier`）、`WnuaSettings`（Windows 限定）。
- **例外類別**：
  - `NotConfiguredError`
  - `InvalidConfigurationError`
  - `InstanceNotReadyError`
  - `UnsupportedServiceError`
  - `UnsupportedProductError`

## 5. 限制、已知坑點或與 IronPython/ACT/Workbench Journal 的差異

- **設定優先順序的文件差異（值得實測留意）**：
  - `api/index.html` 明載 **parameter-first**：「when `uri` is provided, the configuration file is ignored in full」。
  - `security.html` 卻寫 **file-exclusive**：「if `is_configured()` is True, that file is used in full and the `uri`, `headers`, and `security` parameters are ignored entirely」。
  - 實作時應明確避免同時設置環境變數設定檔與程式化參數，並以實際安裝版本行為為準。
- **五種傳輸協定與限制**：
  - `insecure`：預設無加密。
  - `tls`：**僅用於 client → PIM server**，且 `headers.authorization` 必須包含 `Bearer <token>`。
  - `mtls`：`cert_files` 與 `certs_dir` 不可同時提供（會拋 `ValueError`）。
  - `uds`：使用 `unix:` URI，載入設定時即會檢查 socket 檔是否存在。
  - `wnua`：僅限 Windows 本機連線。
- **安全設定只是「請求」**：`create_instance(..., security_settings=...)` 僅為請求，實際使用的傳輸協定由 PIM server 決定，並透過 `instance.services[...].transport` 回報。
- **非工作排程器**：官方明確指出 PIM API 不是 job management system 或無狀態服務編排 API，只用於管理需要明確生命週期的有狀態（stateful）服務型應用。
- **與 IronPython/ACT 差異**：PyPIM 為純 CPython gRPC 基礎設施（3.10–3.14），不適用 ANSYS 內嵌 IronPython 2.7。
- **單元測試建議**：官方 `Integration` 指南明確建議測試時以 `unittest.mock.create_autospec` mock PyPIM，不應依賴真實 PIM server。

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 尚未深入的子連結（`[待爬]`）

- 無（原第 6 節 6 項 `[待爬]` 連結已於 Phase 2 續爬完成）。

### 已追蹤連結狀態表

| 層級 | URL | 狀態 | 備註 |
| --- | --- | --- | --- |
| L0 | `https://pypim.docs.pyansys.com/version/stable/` | `[已讀]` | 首頁含安裝、設定、Python 3.10–3.14 與 MWE |
| L1 | `https://pypim.docs.pyansys.com/version/stable/security.html` | `[已讀]` | v1/v2 設定檔 schema 與五種傳輸安全 |
| L1 | `https://pypim.docs.pyansys.com/version/stable/api/index.html` | `[已讀]` | `connect()`、`is_configured()` 與全部類別清單 |
| L1 | `https://pypim.docs.pyansys.com/version/stable/integration.html` | `[已讀]` | PyAnsys 整合模式與 mock 測試指南 |
| L1 | `https://pypim.docs.pyansys.com/version/stable/contributing.html` | `[略過-非核心]` | 貢獻指南 |
| L2 | `https://pypim.docs.pyansys.com/version/stable/api/_autosummary/ansys.platform.instancemanagement.Client.html` | `[已讀]` | `Client` 方法總覽 |
| L2 | `https://pypim.docs.pyansys.com/version/stable/api/_autosummary/ansys.platform.instancemanagement.Instance.html` | `[已讀]` | `Instance` 方法與屬性總覽 |
| L3 | `https://pypim.docs.pyansys.com/version/stable/api/_autosummary/ansys.platform.instancemanagement.Client.create_instance.html` | `[已讀]` | 完整參數簽名與 UDS/mTLS 範例 |
| L3 | `https://pypim.docs.pyansys.com/version/stable/api/_autosummary/ansys.platform.instancemanagement.Instance.build_grpc_channel.html` | `[已讀]` | 完整簽名與多 service (`filemanagement`) 範例 |
| L3 | `https://pypim.docs.pyansys.com/version/stable/api/_autosummary/ansys.platform.instancemanagement.Instance.wait_for_ready.html` | `[已讀]` | `polling_interval=0.5`、`InstanceNotFoundError`/`RemoteError` |
| L3 | `https://pypim.docs.pyansys.com/version/stable/api/_autosummary/ansys.platform.instancemanagement.Service.html` | `[已讀]` | `uri`/`headers`/`transport` 屬性 |
| L3 | `https://pypim.docs.pyansys.com/version/stable/api/_autosummary/ansys.platform.instancemanagement.ConnectionSecurity.html` | `[已讀]` | `transport='insecure'` 與 `cert_files`/`certs_dir` 互斥說明 |
| L3 | `https://pypim.docs.pyansys.com/version/stable/api/_autosummary/ansys.platform.instancemanagement.Configuration.html` | `[已讀]` | `from_environment`/`from_file`/`from_parameters` 與屬性 |
