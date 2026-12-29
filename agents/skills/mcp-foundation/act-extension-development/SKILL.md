---
name: act-extension-development
description: "Build and debug ANSYS ACT extensions with XML and IronPython 2.7. Use for FileSystemWatcher IPC and encrypted wbex wizards."
---

# ANSYS ACT 擴充外掛開發主控手冊

本技能提供 ANSYS ACT 外掛開發實務規範，涵蓋 IronPython 2.7 底層限制、跨環境（Workbench vs. Mechanical）通訊架構與 ACT Wizard 程式化調用。

---

## 一、核心開發 SOP

```mermaid
flowchart LR
    A[1. 定義 XML 介面與回呼] --> B[2. IronPython 腳本實作]
    B --> C[3. 避開 exec 閉包陷阱]
    C --> D[4. FileSystemWatcher 非同步通訊]
    D --> E[5. WPF Dispatcher 安全執行]
```

1. **環境隔離**：確認外掛運行於 Workbench（Project Schematic）或 Mechanical（Model Window），選用對應 API 上下文。
2. **IronPython 語法防禦**：避免在動態 `exec` 中使用閉包，類別與函式採頂層定義。
3. **IPC 通訊**：採用 .NET `FileSystemWatcher` 搭配 WPF Dispatcher，實現 0% CPU 佔用的安全非同步事件監聽。

---

## 二、模組路由表 (Module Router)

深入知識規劃外置於 `references/`：

| 主題分類 | 參考文件 | 核心內容 |
| :--- | :--- | :--- |
| **ACT API 查證** | `api_search(query, product="mechanical")` | ACT Wizard/Extension 相關類別存在性查證；深度語法用 `search_ansys_docs` 查 ACT Developer's Guide |
| **IronPython 2.7 陷阱** | [`references/ironpython_quirks.md`](references/ironpython_quirks.md) | `exec` 閉包限制、`__name__` 差異、`clr` 重複載入防護 |
| **IronPython → CPython 遷移** | [`references/ironpython_to_cpython_migration.md`](references/ironpython_to_cpython_migration.md) | 2026 R1 雙引擎差異：`str()`/`len()`/`out`參數/Enum解析/`import`順序、`Ansys.UI.Toolkit` 相容限制 |
| **Extension XML 完整結構** | [`references/extension_xml_schema.md`](references/extension_xml_schema.md) | `<extension>` 根節點所有子標籤與屬性、`<interface>`/`<simdata>`/`<workflow>`/`<wizard>` schema |
| **XML 參考總覽** | [`references/act_xml_reference_summary.md`](references/act_xml_reference_summary.md) | ACT XML 結構快速索引與核心標籤總覽 |
| **XML UI 元件** | [`references/act_xml_ui_elements.md`](references/act_xml_ui_elements.md) | Toolbar/Property/Wizard 常用 XML UI 元件語法與範例 |
| **XML 回呼與事件** | [`references/act_xml_callbacks_events.md`](references/act_xml_callbacks_events.md) | `onclick`/`oninit`/`onupdate`/屬性與求解器回呼簽章 |
| **開發者上手與打包 SOP** | [`references/act_developer_onboarding_sop.md`](references/act_developer_onboarding_sop.md) | 效益追蹤整合、防空轉底線、`.wbex` 打包與 BDD 驗收（已去識別化） |
| **Workbench vs Mechanical API** | [`references/workbench_vs_mechanical_api.md`](references/workbench_vs_mechanical_api.md) | DataModel 入口點對照、API 命名空間對照、Task/Parameter/Property 存取範例 |
| **非同步檔案監聽** | [`references/filesystemwatcher_pattern.md`](references/filesystemwatcher_pattern.md) | `FileSystemWatcher`、WPF Dispatcher 與去重鎖 |
| **Wizard 程式化呼叫** | [`references/wizard_api.md`](references/wizard_api.md) | `ExtensionManager` 操作加密 `.wbex` 與 Component 刷新 |
| **Wizard Manifest 骨架** | [`assets/wbex_manifest_template.xml`](assets/wbex_manifest_template.xml) | `.wbex` 外掛描述檔 XML 骨架，含 Extension name/version、Interfaces、Wizard entry point 與 Step/Group/Property 佔位符，欄位對應 `scripts/invoke_act_wizard.py` 與 `scripts/act_wizard_automation.py` 之 `GetWizardByName` / `Steps[].Properties[][]` 呼叫 |
| **`compiled="true"` 發佈檢查** | [`scripts/check_act_compiled.py`](scripts/check_act_compiled.py) | 遞迴掃描 ACT XML 強制 `<script compiled="true">`、偵測 `execfile`/`__file__`/`os.path.isfile` 風險與選用腳本順序檢查 |

> 實作參考可暫先查閱 `scripts/` 下的可執行範例。

---

## 三、發佈護欄與絕對禁止事項 (Don'ts)

發佈 `.wbex` 前應執行編譯旗標檢查，確保所有 `<script>` 維持 `compiled="true"` 並排查檔案載入風險：

```bash
python scripts/check_act_compiled.py --root <extensions_dir>
```

- 被編譯的腳本不得依賴 `execfile`、`__file__` 或 `os.path.isfile`；若多檔子腳本間存在同名輔助函式，請改採 **Embedded-Source** 模式以 `exec(compile(...))` 在隔離 `namespace` 執行。
- 除錯載入錯誤時應先查 layout 名稱、guid 與檔案編碼，不可批次關閉 `compiled` 屬性。

> [!CAUTION]
> 1. **嚴禁在 ACT 內嵌腳本與 XML 中撰寫中文註解**：
>    IronPython 2.7 對非 ASCII 字元處理脆弱，中文註解極易引發編碼崩潰。
> 2. **嚴禁在 FileSystemWatcher 背景執行緒直接呼叫 ExtAPI**：
>    跨執行緒調用 ANSYS COM/UI 物件會導致死鎖或記憶體存取違規，必須透過 WPF Dispatcher。
