# PySystemCoupling (`ansys-systemcoupling-core`)

> **官方文件**：<https://systemcoupling.docs.pyansys.com/version/stable/>（文件版本 `0.13.1`）

---

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

| 項目 | 官方明載內容 |
| --- | --- |
| 專案 / 套件名稱 | PySystemCoupling（PyPI 套件：`ansys-systemcoupling-core`） |
| 官方文件版本 | `0.13.1` |
| 適用 ANSYS 版本 | 支援 Ansys System Coupling `2023 R1` 及以上；目前 API 文件基準版本為 `2026 R1` |
| 授權需求 | System Coupling 本身不需授權，但**必須具備所有參與耦合分析之 Ansys 產品授權**（如 Fluent、MAPDL 等） |
| Python 版本相容性 | Python `3.10` – `3.14` |
| 作業系統支援 | Windows、Linux |
| 通訊架構 | gRPC（`launch()` 啟動本地背景服務，或 `connect(host, port)` 連線遠端伺服器，回傳 `Session` 物件） |

---

## 2. 核心依賴套件與安裝指令

- **使用者安裝（PyPI）**：
  ```bash
  pip install ansys-systemcoupling-core
  ```
- **從 GitHub 安裝最新版**（註：官方頁面文字寫作 `pip install git https://...`，標準 pip 語法通常需 `git+https://`）：
  ```bash
  pip install git+https://github.com/ansys/pysystem-coupling.git
  ```
- **開發者模式安裝**：
  ```bash
  git clone https://github.com/ansys/pysystem-coupling.git
  cd pysystem-coupling
  pip install -e .
  ```
- **環境前置需求**：需本地安裝 Ansys System Coupling（`2023 R1+`）。

---

## 3. 最小可行程式碼範例 (MWE)

```python
import ansys.systemcoupling.core as pysystemcoupling

with pysystemcoupling.launch() as syc:
    assert syc.ping()
    syc.start_output()

    setup = syc.setup
    # 1. 加入參與者（participant setup file: *.scp）
    fluent_part = setup.add_participant(input_file="fluent.scp")
    mapdl_part = setup.add_participant(input_file="mapdl.scp")

    # 2. 建立耦合介面
    interface_name = setup.add_interface(
        side_one_participant=mapdl_part,
        side_one_regions=["FSIN_1"],
        side_two_participant=fluent_part,
        side_two_regions=["wall_deforming"],
    )

    # 3. 加入資料傳遞（Force / Displacement）
    setup.add_data_transfer(
        interface=interface_name,
        target_side="One",
        target_variable="FORC",
        source_variable="force",
    )
    setup.add_data_transfer(
        interface=interface_name,
        target_side="Two",
        source_variable="INCD",
        target_variable="displacement",
    )

    # 4. 設定暫態時間步與結束時間，並檢查狀態訊息
    setup.solution_control.time_step_size = "0.1 [s]"
    setup.solution_control.end_time = "1.0 [s]"
    errors = [m for m in setup.get_status_messages() if m["level"] == "Error"]
    assert not errors, errors

    # 5. 求解與匯出收斂診斷 CSV / EnSight
    syc.solution.solve()
    syc.solution.write_csv_chart_files()
    syc.solution.write_ensight(file_name="EnSightResults")
```

---

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 呼叫鏈 | Input（主要參數） | Output / 行為 |
| --- | --- | --- |
| `pysystemcoupling.launch(*, connection_type, port, ...)` | 選填連線參數 | 啟動本地 System Coupling gRPC 伺服器並回傳 `Session` |
| `pysystemcoupling.connect(host, port[, connection_type])` | `host`, `port` | 連線至已啟動的遠端伺服器並回傳 `Session` |
| `Session.ping()` | 無 | 回傳 `True` 代表 gRPC 伺服器存活，否則拋例外 |
| `Session.start_output([handle_output])` / `end_output()` | 選填輸出 handler | 開啟/關閉伺服器 `stdout`/`stderr` 串流 |
| `Session.exit()` | 無 | 關閉伺服器（建議改用 `with launch() as syc:` 自動清理） |
| `Session.setup.add_participant(input_file=...)` 或 `add_participant(participant_session=...)` | `.scp`/FMU/SCDT 檔路徑，或已連線之 PyFluent/PyMAPDL session | 回傳建立的參與者名稱（如 `'FLUENT-1'`, `'MAPDL-2'`） |
| `Session.setup.add_interface(side_one_participant, side_one_regions, side_two_participant, side_two_regions)` | 兩側參與者與 region 清單 | 回傳介面名稱（預設 `CouplingInterface#`） |
| `Session.setup.add_data_transfer(interface, target_side, source_variable, target_variable)` | 介面名、目標側 (`"One"`/`"Two"`)、變數名 | 回傳資料傳遞物件名稱 |
| `Session.setup.print_state()` / `get_status_messages()` | 無 | 檢視 Data Model 狀態或回傳 Error/Warning dict 清單 |
| `Session.solution.solve()` | 無 | **同步執行**耦合求解 |
| `Session.solution.interrupt()` / `abort()` | 無（須於**不同執行緒**呼叫） | 中斷（可 `solve()` 續算）或強制中止 |
| `Session.solution.initialize()` / `step()` / `create_restart_point()` / `shutdown()` | 進階控制 | 低階逐步求解控制 |
| `Session.solution.write_ensight(file_name=...)` / `write_csv_chart_files()` | 檔名 | 輸出 EnSight 結果檔或 `<interface>.csv` 收斂圖檔 |
| `Session.case.save()` / `open([coupling_step])` / `clear_state()` | 選填 restart 步數 | 讀寫 `SyC/` 目錄下的 `settings.h5` 與 `Results/` |
| `Session.case.save_snapshot(snapshot_name)` / `open_snapshot(...)` / `get_snapshots()` / `delete_snapshot(...)` | 快照名稱 | 管理 `SyCSnapshots/*.zip` 全域快照 |
| `LOG.set_level("ERROR")` / `LOG.log_to_stdout()` | logging 等級 | 透過 `from ansys.systemcoupling.core import LOG` 設定日誌 |
| `Session._native_api.<Command>(...)` | 原生 CamelCase 參數 | 直接呼叫原生 System Coupling API（官方明註為特殊/過渡用後門） |

**Data Model 階層（`syc_datamodel.html`）**：
- `root` → `participant`（`variable`, `region`）、`analysis_control`（singleton）、`coupling_interface`（`side` 固定為 `One`/`Two`、`data_transfer`）、`solution_control`（singleton）、`output_control`（singleton）。
- 底層為 `Container`（屬性：`child_names`, `property_names_types`, `command_names`；方法：`get_state()` / `set_state()` / `print_state()`）與 `NamedContainer`（支援 `[]` 與 `get_object_names()`）。
- 雖然可用 `setup.coupling_participant.create("Part1")` 直接建立，但官方不建議用於從零建立分析，應優先使用 `add_participant()`。

---

## 5. 限制、已知坑點或與 IronPython/ACT 的差異

1. **所有指令皆為同步執行且無並行保護**：`solution.solve()` 等指令會阻塞主執行緒；若需非同步求解，官方建議手動使用 `threading.Thread(target=syc_session.solution.solve)`，但求解期間應避免呼叫多數 Session API，僅允許從另一執行緒呼叫 `solution.interrupt()` 或 `solution.abort()`。
2. **`get_status_messages()` 命名格式未自動轉譯**：回傳錯誤訊息內的設定名稱（例如 `'TimeStepSize'`, `'EndTime'`）是原生 API 的 CamelCase，與 PySystemCoupling 的 `snake_case`（`time_step_size`, `end_time`）不同，需自行對應轉換。
3. **`<None>` vs `"None"`**：在 `print_state()` 輸出中，字串 `"None"` 是合法選項值（例如 `global_stabilization.option = "None"`），而 `<None>` 才代表未設定值（Python 查詢時為 `None` 或 `[]`）。
4. **Restart 開啟會刪除後續步數**：使用 `case.open(coupling_step=2)` 開啟非最後一步的 restart 點，會**刪除**該步之後的所有 restart 檔案；若需保留完整結果應先使用 `case.save_snapshot()`。
5. **Snapshot 目錄結構限制**：`case.save_snapshot()` 依賴 `SyC/` 及所有參與者工作目錄都必須是 System Coupling 工作目錄的**子目錄**。
6. **官方文件安裝指令筆誤提醒**：`getting_started/index.html` 中 GitHub 安裝範例漏了 `+` 號（寫為 `pip install git https://...`），實際 pip 應使用 `git+https://`。
7. **與 IronPython/Workbench ACT 的差異**：PySystemCoupling 是對 System Coupling CLI/gRPC Data Model 的 Pythonic 薄封裝，不依賴 Workbench GUI 或 IronPython 2.7，可獨立啟動多個並行 `Session`。
8. **官方進階耦合範例重點**：
   - `cht_pipe.html`：Fluent + MAPDL（`SOLID279`）共軛熱傳（CHT），直接以 `add_participant(participant_session=fluent/mapdl)` 整合 live session。
   - `fluid_swirl.html`：SCDT 點雲檔單向傳遞至 Fluent（需 Fluent `> 24.1`）。
   - `heating_tank_fmu_fmu.html`：純 FMU-FMU 協同模擬（`add_participant(input_file=fmu_file)`）。
   - `turek_hron_fsi2.html`：Fluent + MAPDL 暫態雙向 FSI 基準測試。

---

## 6. 尚未深入的子連結清單與已追蹤連結狀態表

### 尚未深入的子連結（`[待爬]`）
- 本批原列 `[待爬]` 項目均已完成首輪深挖並移至下方狀態表。

### 已追蹤連結狀態表

| URL | 層級 | 狀態 | 備註 |
| --- | --- | --- | --- |
| `https://systemcoupling.docs.pyansys.com/version/stable/` | L0 | `[已讀]` | 專案首頁，確認文件版號 `0.13.1` |
| `https://systemcoupling.docs.pyansys.com/version/stable/getting_started/index.html` | L1 | `[已讀]` | 安裝、授權、Python `3.10–3.14`、2023 R1+ |
| `https://systemcoupling.docs.pyansys.com/version/stable/users_guide/index.html` | L1 | `[已讀]` | `launch()`、`Session`、輸出串流、`LOG` |
| `https://systemcoupling.docs.pyansys.com/version/stable/examples/index.html` | L1 | `[已讀]` | 範例清單 |
| `https://systemcoupling.docs.pyansys.com/version/stable/api/index.html` | L1 | `[已讀]` | API 索引 |
| `https://systemcoupling.docs.pyansys.com/version/stable/api/core/launching.html` | L2 | `[已讀]` | `launch`, `connect`, `ConnectionType` |
| `https://systemcoupling.docs.pyansys.com/version/stable/api/core/_autosummary/ansys.systemcoupling.core.session.Session.html` | L2 | `[已讀]` | `Session` 方法與屬性 |
| `https://systemcoupling.docs.pyansys.com/version/stable/users_guide/system_coupling_concepts.html` | L2 | `[已讀]` | 已抓取頁面 |
| `https://systemcoupling.docs.pyansys.com/version/stable/users_guide/analysis_setup.html` | L2 | `[已讀]` | Participant / Interface / Data Transfer / Error 檢查 |
| `https://systemcoupling.docs.pyansys.com/version/stable/users_guide/syc_datamodel.html` | L2 | `[已讀]` | Data Model 階層與 `Container` / `NamedContainer` |
| `https://systemcoupling.docs.pyansys.com/version/stable/api/core/adaptor/api.html` | L2 | `[已讀]` | 原生 API 對照與 `session._native_api` 後門 |
| `https://systemcoupling.docs.pyansys.com/version/stable/examples/00-systemcoupling/cht_pipe.html` | L2 | `[已讀]` | Fluent+MAPDL CHT（live session） |
| `https://systemcoupling.docs.pyansys.com/version/stable/examples/00-systemcoupling/fluid_swirl.html` | L2 | `[已讀]` | SCDT→Fluent 單向傳遞（需 Fluent > 24.1） |
| `https://systemcoupling.docs.pyansys.com/version/stable/examples/00-systemcoupling/heating_tank_fmu_fmu.html` | L2 | `[已讀]` | FMU-FMU 協同模擬 |
| `https://systemcoupling.docs.pyansys.com/version/stable/examples/00-systemcoupling/turek_hron_fsi2.html` | L2 | `[已讀]` | Fluent+MAPDL 雙向 FSI2 基準 |
| `https://systemcoupling.docs.pyansys.com/version/stable/users_guide/syc_solution.html` | L2 | `[已讀]` | 同步求解、interrupt/abort、EnSight、CSV |
| `https://systemcoupling.docs.pyansys.com/version/stable/users_guide/syc_persistence.html` | L2 | `[已讀]` | `case.save/open` 與 `SyCSnapshots` |
| `https://systemcoupling.docs.pyansys.com/version/stable/examples/00-systemcoupling/oscillating_plate.html` | L2 | `[已讀]` | 已抓取頁面 |
| `https://systemcoupling.docs.pyansys.com/version/stable/contributing.html` | L1 | `[略過-非核心]` | 貢獻指南 |
| `https://systemcoupling.docs.pyansys.com/version/stable/changelog.html` | L1 | `[略過-非核心]` | 變更日誌 |
| `https://systemcoupling.docs.pyansys.com/version/stable/genindex.html` | L1 | `[略過-非核心]` | Sphinx 索引頁 |
| `https://systemcoupling.docs.pyansys.com/version/stable/_sources/index.rst.txt` | L1 | `[略過-非核心]` | 原始 RST |
