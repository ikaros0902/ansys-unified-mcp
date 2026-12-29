# PyConceptEV (`ansys-conceptev-core`)

> 來源文件：[`https://conceptev.docs.pyansys.com/version/stable/`](https://conceptev.docs.pyansys.com/version/stable/)（文件版本：**0.12.1**，2026-09-28）

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PyConceptEV（套件名稱：`ansys-conceptev-core`；模組：`ansys.conceptev.core`）。
- **產品定位**：Ansys ConceptEV 服務的 Python client library，用於 **電動車動力總成（EV powertrains）概念設計與模擬**（同時支援本機 v2 server 與雲端 SaaS legacy API）。
- **本機服務路徑（`user_guide.html`）**：
  - GUI 模式（預設）：`%ProgramFiles%/ANSYS Inc/{RELEASE}/motorcad`（自動啟動 `ConceptEV.exe`）
  - Headless 模式：`%ProgramFiles%/ANSYS Inc/{RELEASE}/motorcad/resources/desktop-api`
  - 可透過設定 `local_server_path`、`local_server_headless_path`、`local_server_timeout` 或 `LOCAL_SERVER_MODE` 覆寫。
- **Python / Ansys 版本**：已讀取的官方頁面（首頁、`getting_started.html`、`user_guide.html`、`changelog.html` 前段）**未明列具體 Python 版本範圍或最低 Ansys `{RELEASE}` 版號**；已知與 Motor-CAD 同安裝目錄發布。

## 2. 核心依賴套件與安裝指令

```bash
# 先更新 pip
python -m pip install -U pip

# 基本安裝
python -m pip install ansys-conceptev-core

# 安裝執行範例所需的選用依賴
python -m pip install ansys-conceptev-core[examples]

# Linux 加密功能選用依賴（Debian 範例）
sudo apt install libgirepository1.0-dev libcairo2-dev python3-dev gir1.2-secret-1
python -m pip install ansys-conceptev-core[linux-encryption]
```

## 3. 最小可行程式碼範例 (MWE)

### 本機服務 v2 API（無需驗證，自動啟動 `ConceptEV.exe`）

```python
from ansys.conceptev.core.app import get_local_client
from ansys.conceptev.core.generated.api.concept_v2 import (
    create_concept,
    create_concept_part,
    create_job,
    get_job,
)
from ansys.conceptev.core.generated.models import (
    AeroInput,
    ArchitectureInput,
    BatteryFixedVoltagesInput,
    ConceptInput,
    DynamicRequirementInput,
    MassInput,
    TransmissionLossCoefficientsInput,
    WheelInput,
)
from ansys.conceptev.core.generated.models.job_request import JobRequest

with get_local_client() as client:
    concept = create_concept.sync(
        client=client,
        body=ConceptInput(name="My Study"),
    )
    concept_id = concept.id

    aero = create_concept_part.sync(
        id=concept_id, part_type="configuration", client=client,
        body=AeroInput(name="Aero", drag_coefficient=0.3, cross_sectional_area=2.0),
    )
    mass = create_concept_part.sync(
        id=concept_id, part_type="configuration", client=client,
        body=MassInput(name="Mass", mass=2000.0),
    )
    wheel = create_concept_part.sync(
        id=concept_id, part_type="configuration", client=client,
        body=WheelInput(name="Wheel", rolling_radius=0.3),
    )
    transmission = create_concept_part.sync(
        id=concept_id, part_type="component", client=client,
        body=TransmissionLossCoefficientsInput(
            name="Transmission", gear_ratios=[5.0], headline_efficiencies=[0.95],
            max_torque=500.0, max_speed=2000.0, static_drags=[0.5], friction_ratios=[60.0],
        ),
    )
    battery = create_concept_part.sync(
        id=concept_id, part_type="component", client=client,
        body=BatteryFixedVoltagesInput(name="Battery", voltage_max=400.0),
    )
    arch = create_concept_part.sync(
        id=concept_id, part_type="architecture", client=client,
        body=ArchitectureInput(
            battery_id=battery.id,
            number_of_front_motors=1,
            front_transmission_id=transmission.id,
        ),
    )
    req = create_concept_part.sync(
        id=concept_id, part_type="requirement", client=client,
        body=DynamicRequirementInput(
            name="Req 1", aero_id=aero.id, mass_id=mass.id, wheel_id=wheel.id,
        ),
    )
    job = create_job.sync(
        concept_id=concept_id, client=client,
        body=JobRequest(name="My Job", requirement_ids=[req.id], architecture_id=arch.id),
    )
    print(f"Job submitted: {job.id}, status: {job.status}")
```

### 雲端 SaaS 服務連線（MSAL 驗證）

```python
from ansys.conceptev.core.app import get_conceptev_client

with get_conceptev_client() as client:
    # 可與相同的 generated API 模組搭配使用
    ...
```

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

- **Client 工廠函式（`ansys.conceptev.core.app`）**：
  - `get_local_client()` → 連線本機 ConceptEV v2 服務（未啟動時自動啟動 `ConceptEV.exe` 並等待 health endpoint；無需認證；回傳 typed generated client）。
  - `get_conceptev_client()` → 連線雲端 ConceptEV 服務（MSAL 認證；回傳 typed generated client；token 快取於 `token_cache.bin`，可透過 `cache_filepath` 覆寫）。
  - `get_http_client()` → 舊版（legacy）原始 `httpx` client（MSAL 認證）。
- **Generated v2 API 模組（`ansys.conceptev.core.generated.api.concept_v2`）**：
  - `create_concept.sync(client, body=ConceptInput(...))` → 建立 study，回傳含 `id` 的 concept 物件。
  - `create_concept_part.sync(id, part_type, client, body=...)` → 支援 `part_type`：`"configuration"`（`AeroInput`/`MassInput`/`WheelInput`）、`"component"`（`TransmissionLossCoefficientsInput`/`BatteryFixedVoltagesInput`/`MotorLabInput`）、`"architecture"`（`ArchitectureInput`）、`"requirement"`（`DynamicRequirementInput`）。
  - `create_file_item.sync(id, client, body=BodyCreateFileItem(file=...), name=..., component_file_type="motor_lab_file")` → 上傳檔案型元件（如 `.lab` 馬達檔），v2 範例使用 `ansys.conceptev.core.generated.types.File(payload=f, file_name=..., mime_type="application/octet-stream")` 傳入，回傳 `id` 與 `calculated_values`（如 `calculated_values["max_speed"]`）。
  - `create_job.sync(concept_id, client, body=JobRequest(...))` → 提交計算任務。
  - `get_job` → 查詢任務狀態／結果。
- **舊版雲端 SaaS `app` 輔助函式（`01_simple_workflow.html` / `02_get_results_workflow.html`）**：
  - 專案與概念：`app.get_token(client)`、`get_account_id`、`get_default_hpc`、`get_product_id`、`create_new_project`、`create_new_concept`、`create_design_instance`、`copy_concept(template_id, design_instance_id, client)`、`delete`、`delete_project`。
  - 元件與結果：`post_component_file(client, path, "motor_lab_file" | "motor_torque_grid_file")`、`/components:get_display_data`、`create_submit_job`、`get_job_info(token, job_id)`、`read_results(client, job_info, calculate_units=..., filtered=...)`、`get_component_id_map`、`get_design_title`（另含 `settings.ocm_url`）。
- **設定檔**：`config.toml`（預設於 `src/ansys/conceptev/core/resources/config.toml`），可設定 `account_name`（或環境變數 `ACCOUNT_NAME`）與 `ssl_cert_file`（或環境變數 `SSL_CERT_FILE`）。

## 5. 限制、已知坑點或與 IronPython/COM/ACT 的差異

- **新舊兩代 API 並存**：
  - 新版 `0.12.1`（`#344` / `#396`）已導入 codegen 產生的 **typed v2 API**（`ansys.conceptev.core.generated.api.concept_v2`），與本機 `ConceptEV.exe` 搭配無需 MSAL 認證。
  - `api_ref.html` 頁面仍停留於舊版 REST verb 範例（甚至原文中有拼寫錯誤 `pyconcetpev.post(client, "/configurations", data=data)`），實際開發應優先參考 `user_guide.html` 的 v2 generated API。
- **檔案上傳編碼細節**：`user_guide.html` 舊範例使用 `f.read().decode("latin-1")` 轉字串傳入；但 `local_v2_study.html` 的 v2 generated API 已提供 `ansys.conceptev.core.generated.types.File(payload=motor_file, file_name=..., mime_type="application/octet-stream")` 直接以 binary stream 上傳。
- **舊版雲端範例效能與筆誤提醒**：
  - 上傳馬達 loss map 或呼叫 `/components:get_display_data` 與批次 `read_results` 時，官方範例均手動拉高 `client.timeout = 2000`。
  - `short_results = True`（傳給 `calculate_units` / `filtered`）僅對 **2024-11-15 後建立之結果**有效（效能更佳且以使用者單位回傳）。
  - `02_get_results_workflow.html` 官方範例彙整 Excel 時有一處欄位對應筆誤（`"Rear Transmission": rear_inverter_name`），複製參考時須自行修正。
- **企業防火牆 / SSL 憑證**：若處於公司代理環境，需設定 `SSL_CERT_FILE` 環境變數或 `config.toml` 的 `ssl_cert_file`（若使用自簽 CA，需將公司 CA 與 `certifi/cacert.pem` 合併）。
- **雲端範例限制**：`auto_examples/index.html` 明載範例需要 ConceptEV SaaS 存取權限。
- **架構差異**：純 Python HTTP/REST + OpenAPI codegen，無 IronPython/COM/ACT 依賴；且 `0.10.3` changelog 顯示已加入 optiSLang 整合測試（`#261`）。

## 6. 尚未深入的子連結清單（`[待爬]`）與已追蹤連結狀態表

| 狀態 | URL | 說明 |
| --- | --- | --- |
| `[已讀]` | `https://conceptev.docs.pyansys.com/version/stable/index.html` | 首頁（0.12.1） |
| `[已讀]` | `https://conceptev.docs.pyansys.com/version/stable/getting_started.html` | 安裝與選用依賴（examples / linux-encryption） |
| `[已讀]` | `https://conceptev.docs.pyansys.com/version/stable/user_guide.html` | Local v2 / Cloud MSAL / 檔案上傳 / SSL 設定 |
| `[已讀]` | `https://conceptev.docs.pyansys.com/version/stable/api_ref.html` | 舊版 REST verb 說明 |
| `[已讀]` | `https://conceptev.docs.pyansys.com/version/stable/auto_examples/index.html` | 範例索引 |
| `[已讀]` | `https://conceptev.docs.pyansys.com/version/stable/changelog.html` | Release notes（0.12.1 / 0.10.3） |
| `[已讀]` | `https://conceptev.docs.pyansys.com/version/stable/auto_examples/local_v2_study.html` | 完整 Local ConceptEV v2 範例（`File` 二進位上傳、`StaticRequirementInput`） |
| `[已讀]` | `https://conceptev.docs.pyansys.com/version/stable/auto_examples/01_simple_workflow.html` | 雲端 SaaS 基本工作流（舊版 `app.get_http_client()` 完整生命週期） |
| `[已讀]` | `https://conceptev.docs.pyansys.com/version/stable/auto_examples/02_get_results_workflow.html` | 結果擷取與 Excel 匯出工作流（含 `short_results` 與官方筆誤記錄） |
| `[略過-非核心]` | `https://conceptev.docs.pyansys.com/version/stable/contributing.html` | 貢獻指南 |
