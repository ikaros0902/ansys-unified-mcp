# PySimAI (`ansys-simai-core`)

> 官方文件：`https://simai.docs.pyansys.com/version/stable/`（最新 release：`v0.5.0`，2026-12-10）  
> 交叉參考：`D:\ANSYS_DOC\Documentation\Ansys_Mesh_課程心得.docx`（代理模型訓練資料網格品質一致性重點）

---

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PySimAI（套件名稱：`ansys-simai-core`）
- **定位**：Ansys SimAI 雲端 AI 物理場預測平台（含 **GeomAI** 生成式幾何設計模組）的 Python 客戶端函式庫，預設連線端點為 `https://api.simai.ansys.com/v2/`（無需本機 ANSYS 求解器安裝，改為透過 HTTPS REST API 與 SSE 即時事件串流互動）。
- **Python 版本需求**（`index.rst.txt`、`changelog.html`）：
  - **v0.5.0（2026-12-10）**：正式支援 **Python 3.11 – 3.15**（新增 3.14、3.15 支援）。
  - **已停止支援 Python 3.9 與 3.10**。
- **近期關鍵架構演進**（`changelog.html`）：
  - `v0.5.0`：新增 `SimAIClient` context manager（`with`）與 `.close()` 方法，安全釋放 HTTP 連線與背景 SSE listener；新增專案星號（`starred`）標記與篩選。
  - `v0.4.9`：新增 GeomAI `geometries`、`projections` 與 `model_manifest`；移除 `GeomAIModelConfiguration.nb_epochs` 的 1000 上限。
  - `v0.4.7`：新增 CI OIDC 預發 `access_token`（`SIMAI_ACCESS_TOKEN`）驗證支援；`GeomAIWorkspace.download_latent_parameters_json` 停用報錯。
  - `v0.4.3`：文件全面將 `boundary_conditions` 改名為 `scalars`。
  - `v0.4.0`：支援 server-side non-parametric optimization（舊 client-side 移至 `LegacyOptimizationDirectory`）；移除 GeomAI beta 標籤。
  - `v0.3.5`：底層 HTTP 客戶端由 `requests`/`niquests` 替換為 `httpx`。

---

## 2. 核心依賴套件與安裝指令

### 安裝指令（官方 PyPI / 開發環境）
```bash
python -m pip install -U pip
python -m pip install ansys-simai-core

# 開發模式安裝（repo 使用 uv）
git clone https://github.com/ansys/pysimai
cd pysimai
```

### 認證與設定方式（`user_guide/configuration_guide/configuration.html`）
支援 `ClientConfig`（Pydantic model）與設定檔（`asc.from_config()`），三種非互動認證**互斥不可混用**：
1. **瀏覽器 Device Auth**（預設 `interactive=True`）
2. **帳號密碼 `Credentials`**（`username`, `password`, 選用 `totp`）
3. **`offline_token`**（長期 Token，透過 `simai_client.me.generate_offline_token()` 產生，可由 `me.consents.list()` / `.revoke("sdk")` 管理撤銷）
4. **`access_token`**（短期 OIDC Bearer Token，適用於 CI/CD，亦支援環境變數 `SIMAI_ACCESS_TOKEN`；SDK 不會自動刷新）

其它常用 `ClientConfig` 欄位：`organization`、`url`、`project`、`workspace`、`geomai_project`、`geomai_workspace`、`https_proxy`、`no_sse_connection`、`skip_version_check`、`tls_ca_bundle`（`None` / `"system"` / `PathLike` / `"unsecure-none"`）。

---

## 3. 最小可行程式碼範例 (MWE)

### MWE 1：連線並執行物理場預測（`configuration.html`、`api_reference/predictions.html`）
```python
import ansys.simai.core as asc

# v0.5.0+ 建議使用 context manager 自動釋放 HTTP 連線與 SSE listener
with asc.SimAIClient(
    organization="my-company",
    offline_token="your-offline-token-here",
    interactive=False,
) as simai_client:
    geometry = simai_client.geometries.list()[0]
    prediction = simai_client.predictions.run(geometry, Vx=10.5, Vy=2.0)

    # 等待非同步計算完成
    prediction.wait(timeout=300)
    if prediction.is_ready:
        print("Confidence:", prediction.confidence_score, prediction.raw_confidence_score)
    else:
        print("Failed:", prediction.failure_reason)
```

### MWE 2：建立專案、上傳訓練資料與訓練模型（`user_guide/pysimai_ug/building_a_model.html`）
```python
import ansys.simai.core as asc
from ansys.simai.core.data.model_configuration import (
    DomainOfAnalysis,
    ModelConfiguration,
    ModelInput,
    ModelOutput,
)

with asc.SimAIClient(organization="my-company") as simai:
    td = simai.training_data.create("my-first-data")
    td.upload_folder("/path/to/folder/where/files/are/stored")

    project = simai.projects.create("my-first-project")
    td.add_to_project(project)

    mdl_conf = ModelConfiguration(
        project=project,
        build_preset="debug",  # 可選: debug, 1_day, 2_days, 7_days
        build_on_top=False,
        input=ModelInput(surface=["wallShearStress"], scalars=["Vx"]),
        output=ModelOutput(surface=["alpha.water"], volume=["p", "p_rgh"]),
        global_coefficients=[('min("alpha.water")', "minalpha")],
        domain_of_analysis=DomainOfAnalysis(
            length=("relative_to_min", 15.321, 183.847),
            width=("relative_to_min", 1.034, 12.414),
            height=("relative_to_min", 2.046, 24.555),
        ),
    )

    if project.is_trainable():
        new_model = simai.models.build(mdl_conf)
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 呼叫鏈 | 輸入參數 | 回傳 / 效果 |
| :--- | :--- | :--- |
| `asc.SimAIClient(**ClientConfig)` / `asc.from_config()` | `organization`, 認證參數、`workspace` 等 | 建立並驗證連線；支援 `with` 與 `.close()` |
| `client.me.generate_offline_token()` / `me.consents.revoke("sdk")` | 無 / `client_id` | 產生長期離線 Token / 撤銷授權 |
| `client.training_data.create(name)` → `.upload_folder(path)` → `.add_to_project(project)` | 名稱、資料夾路徑、`Project` | 上傳模擬訓練資料並關聯專案 |
| `client.projects.create(name)` → `.is_trainable()` | 專案名稱 | 建立專案並檢查是否滿足訓練條件 |
| `client.models.build(ModelConfiguration(...))` | `ModelConfiguration`（含 `ModelInput`/`ModelOutput`/`DomainOfAnalysis`/`global_coefficients`） | 啟動模型訓練任務 |
| `client.geometries.list()` / `geometry.run_prediction(**scalars)` | 可選 workspace / 純量輸入 | 取得幾何清單或直接執行預測 |
| `client.predictions.run(geometry, scalars=..., **kwargs)` | `Geometry \| str`、純量字典或 kwargs | 建立並回傳 `Prediction`（亦可查 `.info` / `.scalars` / `.physical_quantities`） |
| `Prediction.wait(timeout)` | 秒數（預設 `None`） | 阻塞等待直到完成或逾時，回傳 `bool` |
| `Prediction.is_ready` / `.has_failed` / `.failure_reason` / `.confidence_score` / `.raw_confidence_score` | 屬性 | 查詢狀態與信心分數（`confidence_score` 為 `high`/`low`，會阻塞直到計算完成） |
| `Prediction.post` | Namespace (`PredictionPostProcessings`) | 後處理預測結果 |
| `client.workspaces` (`WorkspaceDirectory`) | `create(name, model_id, description)`, `get(id\|name)`, `list(filters, created_by_me)`, `iter()`, `delete()` | 管理工作區；`Workspace` 提供 `download_mer_data()`、`download_model_evaluation_report()`、`list_geometries()`、`list_predictions()`、`set_as_current_workspace()` 與 `.model_manifest`（含 `scalars`、`physical_quantities`、`post_processings`） |
| `run_non_parametric(...)` | `geometry`（`vtp`/`stl`/`zip`/`cgns`）、`offline_token`（30 天效期）、`bounding_boxes`、`symmetries` / `axial_symmetry`、`scalars`、`n_iters`、`max_displacement`、`detail_level`（1–10，預設 5）、`part_morphing`（`OptimizationPartMorphingSchema(part_ids, continuity_constraint)`） | 執行 Server-side 非參數形狀最佳化（單一目標 minimize/maximize）；官方建議與真實求解器驗證迭代至少 3 輪 |
| `simai_client.geomai` (`GeomAIClient`) | `set_current_project(name)`、`set_current_workspace(name)` | 存取 `geometries`、`models`、`predictions`、`projections`、`projects`、`training_data`、`training_data_parts`、`workspaces` |
| `geomai.models.build(project, GeomAIModelConfiguration(...))` | `build_preset`（`debug` 4m / `short` 45m / `default` 3h / `long` 15h，皆 +15s/geo）**互斥** `nb_epochs`（最高 72h）；`nb_latent_param`（2–1024，預設 512） | 訓練 GeomAI 生成式幾何模型（完成後可用 `workspace.download_model_evaluation_report()` 查看 chamfer distance 與 Parameter Importance） |
| `geomai_ws.get_latent_parameters(n=...)` → `GeomAIPredictionConfiguration(latent_params=vec)` | `n` 截斷取前 n 個最重要潛空間維度；`resolution=(x, y, z)` | 於降維空間生成新幾何，適合與 optiSLang 等最佳化工具整合 |

---

## 5. 限制、已知坑點或與 IronPython/ACT/SpaceClaim 的差異

1. **實驗性 API 與棄用異動（須留意版本）**：
   - `user_guide/pysimai_ug/building_a_model.html` 明確標示：**透過 PySimAI 建立模型仍屬 experimental，API 可能變動**。
   - `boundary_conditions` 已棄用，請全面改用 `scalars`（`PredictionDirectory.run` 亦然）。
   - `ModelConfiguration.build_on_top` 與 `GeomAIPredictionConfiguration.margin` 已棄用／移除。
   - `GeomAIWorkspace.download_latent_parameters_json()` 已停用並會拋出錯誤（改用 `get_latent_parameters()`）。
   - `optimizations.get()` 參數已統一為 `id`（`optimization_id` 棄用）。
2. **認證不可混用 & 互動模式陷阱**：
   - `credentials`、`offline_token`、`access_token` 三者**互斥**，不可同時傳入。
   - `interactive=False` 時會關閉瀏覽器登入，若未提供上述三種認證之一會直接報錯。
   - `access_token` 不會由 SDK 自動刷新，過期需重新向外部 OIDC 取得。
3. **資源洩漏風險**：v0.5.0 前後需注意 HTTP 連線與背景 SSE event listener；務必使用 `with asc.SimAIClient(...) as client:` 或明確呼叫 `client.close()`。
4. **訓練資料品質門檻（交叉參考 `Ansys_Mesh_課程心得.docx`）**：
   - 雖然 PySimAI 為雲端 AI 代理模型平台而非本機網格劃分工具，但 `Ansys_Mesh_課程心得.docx` 明確指出：產生 surrogate / PINN 訓練資料時，網格品質與 `Transition` 設定會直接影響應力結果一致性，**應將品質門檻（如最低 Element Quality）納入資料集篩選條件**，避免低品質網格雜訊進入 SimAI 訓練資料池。
5. **非參數最佳化（NPO）與 GeomAI 限制**（`non-parametric_optimization.html`, `configure_npo.html`, `data_preparation.html`, `model_setup_and_goals.html`, `evaluation_and_workflows.html`）：
   - **NPO 強制 `offline_token`**：server-side NPO 需透過 `me.generate_offline_token()` 產生長期 Token（效期 **30 天**）；變形總點數上限為 **$6 \times 10^7$**，`detail_level` 過低/過高會拋出 `InputValueError`。
   - **`part_morphing` 限制**：baseline geometry 必須具備名為 `PartId` 的 cell field；加上 `part_morphing` 後即使原本通過驗證仍可能觸發 Out of Memory，需調降 `detail_level` 或簡化 bounding boxes。
   - **GeomAI 幾何門檻**：訓練資料僅支援 `.vtp` / `.stl`，且必須 **watertight、manifold、無自穿透**（官方建議上傳前以 `pyvista` 驗證 `mesh.is_manifold and mesh.n_open_edges == 0`）。
   - **GeomAI 訓練與生成限制**：`build_preset` 與 `nb_epochs` **互斥**；單次訓練最長 **72 小時**（逾時自動下修有效 epochs）；生成 `resolution` 總體素上限為 **$900^3 = 729,000,000$**（最大約需 10 分鐘）；`sample()` 為 **beta**（官方註記預計 2026 年 10 月重構或退役），不建議用於正式管線。
6. **與 IronPython / ACT 差異**：PySimAI 依賴 `httpx`、`pydantic` 等現代 CPython 3.11+ 套件並使用 SSE 串流，**無法直接運行於 ANSYS 內嵌的 IronPython 2.7（ACT/Mechanical/SpaceClaim）環境**；必須以獨立 CPython 服務或 MCP 工具方式整合。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 尚未深入的子連結（`[待爬]`）
- 本檔案 Phase 2 列管之 `[待爬]` 核心子連結已處理完畢（`_examples/` 下個別完整 notebook 依非核心範例略過）。

### 已追蹤連結狀態表

| 層級 | URL | 狀態 | 備註 |
| :--- | :--- | :--- | :--- |
| L0 | `https://simai.docs.pyansys.com/version/stable/` | `[已讀]` | 入口首頁，HTTP 200 |
| L1 | `https://simai.docs.pyansys.com/version/stable/_sources/index.rst.txt` | `[已讀]` | Python 3.11+ 需求與導覽 |
| L1 | `https://simai.docs.pyansys.com/version/stable/user_guide.html` | `[已讀]` | User Guide 目錄 |
| L1 | `https://simai.docs.pyansys.com/version/stable/api_reference.html` | `[已讀]` | SimAI + GeomAI API 總表 |
| L1 | `https://simai.docs.pyansys.com/version/stable/_examples/index.html` | `[已讀]` | 範例索引（Basics/Utilities/Generative Design） |
| L1 | `https://simai.docs.pyansys.com/version/stable/changelog.html` | `[已讀]` | 完整變更日誌至 `0.5.0 (2026-12-10)` |
| L2 | `https://simai.docs.pyansys.com/version/stable/user_guide/configuration_guide/configuration.html` | `[已讀]` | `ClientConfig`、`Credentials`、offline/access token |
| L2 | `https://simai.docs.pyansys.com/version/stable/user_guide/pysimai_ug/building_a_model.html` | `[已讀]` | 建案、上傳、`ModelConfiguration` 與 `build()` |
| L2 | `https://simai.docs.pyansys.com/version/stable/user_guide/optimization_guide/non-parametric_optimization.html` | `[已讀]` | NPO 定義與五步求解器閉環流程 |
| L2 | `https://simai.docs.pyansys.com/version/stable/user_guide/optimization_guide/configure_npo.html` | `[已讀]` | NPO 全參數、30 天 offline_token、$6\times 10^7$ 點上限、`part_morphing` |
| L2 | `https://simai.docs.pyansys.com/version/stable/user_guide/generative_design_ug/data_preparation.html` | `[已讀]` | GeomAI `.vtp`/`.stl` 水密流形檢核與 PyVista 範例 |
| L2 | `https://simai.docs.pyansys.com/version/stable/user_guide/generative_design_ug/model_setup_and_goals.html` | `[已讀]` | `build_preset` / `nb_epochs`（72h 上限）/ `nb_latent_param` |
| L2 | `https://simai.docs.pyansys.com/version/stable/user_guide/generative_design_ug/evaluation_and_workflows.html` | `[已讀]` | MER chamfer distance、降維潛空間、$900^3$ resolution、`sample()` beta 警告 |
| L2 | `https://simai.docs.pyansys.com/version/stable/api_reference/predictions.html` | `[已讀]` | `PredictionDirectory` 與 `Prediction` 完整簽名 |
| L2 | `https://simai.docs.pyansys.com/version/stable/api_reference/workspaces.html` | `[已讀]` | `WorkspaceDirectory`、`Workspace`、`ModelManifest` |
| L2 | `https://simai.docs.pyansys.com/version/stable/api_reference/geomai/client.html` | `[已讀]` | `GeomAIClient` 屬性與目錄清單 |
| L2 | `https://simai.docs.pyansys.com/version/stable/_examples/` | `[略過-非核心]` | 已讀 `_examples/index.html` 總覽，未逐一展開 notebook |
| L2 | `https://simai.docs.pyansys.com/version/stable/user_guide/configuration_guide/installation.html` | `[略過-非核心]` | 已抓檔（297 chars，僅簡易索引） |
| L2 | `https://simai.docs.pyansys.com/version/stable/user_guide/configuration_guide/config_file.html` | `[略過-非核心]` | 已抓檔未細摘 |
| L2 | `https://simai.docs.pyansys.com/version/stable/user_guide/configuration_guide/proxy.html` | `[略過-非核心]` | 已抓檔未細摘 |
| L2 | `https://simai.docs.pyansys.com/version/stable/user_guide/pysimai_ug/data_exploration.html` | `[略過-非核心]` | 已抓檔未細摘 |
| L2 | `https://simai.docs.pyansys.com/version/stable/user_guide/pysimai_ug/best_practices.html` | `[略過-非核心]` | 已抓檔未細摘 |
| L2 | `https://simai.docs.pyansys.com/version/stable/api_reference/client.html` | `[略過-非核心]` | 已抓檔未細摘 |
| L2 | `https://simai.docs.pyansys.com/version/stable/api_reference/current_user.html` | `[略過-非核心]` | 已抓檔未細摘 |
| L2 | `https://simai.docs.pyansys.com/version/stable/api_reference/data_types.html` | `[略過-非核心]` | 已抓檔未細摘 |
