# 來源範圍

以官方 stable 範例入口及它直接指定的官方子站為統計範圍，盤點日期為 2026-11-29。每個唯一案例頁計一項。頁面附帶的 Python、notebook、ZIP 以及同一項目的導航與主內容連結共用一筆。不同入口下的同名案例依頁面路徑保留。

| 來源 | 索引頁數 | 範圍 |
| --- | ---: | --- |
| [PyAnsys Geometry](geometry.md) | 37 | 入門 7、草圖 3、建模 16、應用 6、工具 4、範本 1 |
| [PyMechanical](mechanical.md) | 23 | 基本 embedding 8、進階 embedding 5、remote session 10 |
| [PyOptiSLang](optislang.md) | 25 | API 1、評估 1、直接 Server API 2、設計研究 3、腳本 11、工作流程 7 |
| [其他已逐例盤點的官方 galleries](additional-galleries.md) | 28 | PyFluent Visualization 2、PyCFX 2、PyTurboGrid 6、PyRocky 4、PyHPS 14 |

optiSLang Server API 是以上案例的 API 參照，收錄其介面、查詢與命令入口。上表頁數只涵蓋案例。索引以 stable 別名連結官方頁面，該別名會更新。將案例用於正式工作時，需記錄文件版本或來源 tag／commit、套件版本與宿主版本。[optiSLang Server API](https://optislang.docs.pyansys.com/version/stable/osl_server_api/index.html)

總計收錄 113 筆案例頁。首批 85 筆中有 17 筆 stable 頁面無法透過瀏覽工具開啟，索引以 ※ 標記，並以官方索引標題和上游檔名核對。此盤點未執行案例或求解。

## 多產品工作流程

官方 PyAnsys Workflows 倉庫主目錄有以下 8 組工作流程。以下為來源目錄索引，對應的 docs 版本、個案頁與輸入資產尚未逐項盤點。閉合交接鏈時，查對上游資料輸出、下游讀取格式、實體／邊界名稱和使用各步驟的產品版本。[官方工作流程網站](https://workflows.docs.pyansys.com/) · [官方來源](https://github.com/ansys/pyansys-workflows)

- [Fluent → Mechanical](https://github.com/ansys/pyansys-workflows/tree/main/fluent-mechanical)
- [Geometry → Mechanical → DPF](https://github.com/ansys/pyansys-workflows/tree/main/geometry-mechanical-dpf)
- [Geometry → Mesh → Fluent](https://github.com/ansys/pyansys-workflows/tree/main/geometry-mesh-fluent)
- [Geometry → Mesh](https://github.com/ansys/pyansys-workflows/tree/main/geometry-mesh)
- [MAPDL → DPF](https://github.com/ansys/pyansys-workflows/tree/main/mapdl-dpf)
- [Maxwell 2D → Lumerical](https://github.com/ansys/pyansys-workflows/tree/main/maxwell2d-lumerical)
- [Q3D → Lumerical](https://github.com/ansys/pyansys-workflows/tree/main/q3d-lumerical)
- [Speos → optiSLang](https://github.com/ansys/pyansys-workflows/tree/main/speos-optislang)

## 尚未逐例盤點的官方專案

- 結構與後處理涵蓋 PyMAPDL、PyMAPDL Reader、PyAnsys Math、PyDYNA、PyDPF Core、PyDPF Post、PyDPF Composites、PyACP、PyAdditive 與 PyAnsys Sound。
- 流體、網格、報表與材料涵蓋 PyFluent、PyPrimeMesh、PyEnSight、PyDynamicReporting、PyChemkin、PyGranta 與 PySherlock。
- 電子與光學涵蓋 PyAEDT、PyEDB、PyEDB Core、PyMotorCAD、PySpeos、PyLumerical、PyConceptEV、PySeascape 及 PyAEDT 工具包。
- 平台、連接、系統、AI 與嵌入式涵蓋 PySystemCoupling、PyWorkbench、PyTwin、PyScadeOne、PySAM SysML2、PyModelCenter、PySTK、PyHPS Data Transfer、PyPIM、PySimAI 及開發版目錄新增的產品。

以上為擴充入口；每個專案是否公開案例，依官方文件與來源樹確認。較舊版本、開發版及散見於 User Guide 或 API reference 的片段亦未盤點。[正式版專案目錄](https://docs.pyansys.com/version/stable/projects.html) · [開發版專案目錄](https://docs.pyansys.com/version/dev/projects.html)

此輪瀏覽工具已抽查所有列為 gallery 的剩餘入口。PyPrimeMesh stable 未能開啟，PyFluent 獨立案例站根址指向 dev 入口且轉址後未能開啟。Windows shell 嘗試抓取兩個 PyAnsys Projects 目錄時遇到 DNS 解析失敗，整批線上重跑尚未驗證。

## 擴充索引

[機器可讀來源清單](sources.tsv) 列出 65 個文件入口。 `enumerated` 對應上方已逐例核對的範圍。 `published_entry` 代表已找到官方入口。 `docs_only` 記錄有官方文件、尚未找到可逐例枚舉的入口。 `repository_directories` 表示目前依上游主目錄盤點。在官方專案目錄可見名稱、仍未列入 TSV 的兩項來源另見 [Electronic Transformer ToolKit 原始碼](https://github.com/ansys/ansys-pyetk) 與 [PyResultExplorer 官方專案目錄](https://docs.pyansys.com/version/dev/projects.html)。

從技能資料夾執行下列命令，並指定尚未存在的輸出檔名。省略 `--product` 會掃描 TSV 所有入口。

```powershell
python -B scripts/index_examples.py --product PyMechanical --output mechanical-example-candidates.json
```

工具唯讀擷取官方 HTML 連結。輸出保留擷取成功頁、錯誤、因上限未擷取的 URL 和每筆候選來源。候選項需與官方 gallery 逐頁對帳，可能含分類頁，也可能漏掉 JavaScript、其他網域、特定 HTML 路徑和 docs snippets。跨站 gallery 各以一筆來源登錄。遇到擷取錯誤或仍有待處理頁時，程式寫出當次 JSON 並以狀態碼 1 結束。

1. 從官方 Projects 目錄進入產品文件，記錄專案、版本和所有官方 gallery 入口。追蹤官方文件指向的跨站範例，Mechanical 的兩個獨立子站即為一例。
2. 依各專案上游 Sphinx 配置核對已發布 gallery。Sphinx-Gallery 可查配置的來源及輸出目錄。Notebook gallery 可直接比對 `nbgallery` 清單。額外查閱文件原始碼的含案例區段與上游 examples 目錄。若可取得 `sitemap.xml` 或 `objects.inv`，可作交叉檢查。[官方文件建置指南](https://dev.docs.pyansys.com/how-to/documenting.html)
3. 以案例 URL 或上游 repo／revision／檔案路徑為識別。同一案例的下載格式記在同一筆。維持各入口的項目、重複、排除、斷鏈、未能讀取與實際執行數，讓每類覆蓋率能用其自身的分母重算。
