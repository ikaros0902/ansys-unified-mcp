---
name: pyansys-official-examples
description: Find and adapt official PyAnsys examples to engineering tasks. Use when choosing scripts, checking prerequisites, or connecting PyAnsys workflows.
---

# PyAnsys 官方範例

## 選擇範例

1. 確認工程目標、產品、輸入與交付物。依 [來源範圍](references/coverage.md) 選擇對應官方 gallery。優先挑選分析型態、連線模式及輸出最接近的案例。
2. 開啟案例頁，閱讀官方腳本、資料取得方式與 API 文件。比對 Python 套件版本、ANSYS 版本、授權、作業系統、宿主模式、輸入檔及單位。API 與使用中版本有差異時，改查對應的版本化文件。
3. 將原範例的輸入、操作、輸出與實際任務逐項對應。另記接下來會啟動的服務、安裝的相依套件、會修改或產生的檔案，以及任何求解動作。有多種做法時，依使用者的目標選擇最短、可驗證的一條路徑。
4. 把官方範例調整為可重現的操作步驟。使用指定工作目錄和輸出路徑，改用工作副本以保留原模型。先閱讀下載腳本和相依檔案，再依本任務授權執行。只有取得本任務的求解授權才啟動求解或提交工作。
5. 報告原始案例、採用的版本與模式、變更與輸出。按實際證據區分來源已讀、前置檢查、操作已執行和物理結果已驗證。物理驗收使用該題的參考結果、單位與容差。

## 常用入口

| 任務 | 官方案例索引 | 相關專案技能 |
| --- | --- | --- |
| 草圖、幾何、修補、CAD 交接 | [PyAnsys Geometry](references/geometry.md) | [ansys-geometry-meshing](../domains/ansys-geometry-meshing/SKILL.md)、[ansys-spaceclaim](../geometry-meshing/ansys-spaceclaim/SKILL.md)、[ansys-discovery](../geometry-meshing/ansys-discovery/SKILL.md) |
| Mechanical 內嵌或遠端自動化 | [PyMechanical](references/mechanical.md) | [ansys-mechanical](../structural-mechanics/ansys-mechanical/SKILL.md)、[pymechanical-operations](../structural-mechanics/pymechanical-operations/SKILL.md) |
| 設計研究、優化、optiSLang API | [PyOptiSLang](references/optislang.md) | [ansys-optislang](../systems-coupling/ansys-optislang/SKILL.md) |
| 多產品交接與其他官方套件 | [其他已逐例盤點的案例](references/additional-galleries.md)、[來源範圍與探索方法](references/coverage.md) | 依使用的產品查 [ANSYS 技能索引](../README.md) |

## 操作檢查

- **Geometry** 確認宿主與服務連線方式。對作用中的 CAD 檔，先唯讀核對設計與 body 清單。匯出後檢查檔案格式、單位、body 類型及 named selections，再交給 Mechanical 或 Fluent。
- **Mechanical** 先辨識 embedding 的 `App` 或 remote session 的 `launch_mechanical()` 與 `run_python_script()`。用對應模式讀取物件與結果。對分析案例核對材料、網格、接觸、邊界條件、授權及可比較的結果量。
- **optiSLang** 優先採用符合情境的高階介面。用直接 Server API 前查官方 query 和 command 定義，先核對目前專案及節點。參數寫入、儲存、啟動評估與設計研究都須符合本任務授權。完成後僅釋放本次建立的 session。

## Geometry 到 Mechanical 的操作範例

1. 選用 [官方 STEP 與 named selections 案例](https://geometry.docs.pyansys.com/version/stable/examples/04_applied/04_mechanical_named_selections.html)。把輸入換成工作副本，列出 body，依工程意義建立 named selections，並記錄各群組涵蓋的 body。
2. 依案例匯出帶群組的 PMDB。使用 Mechanical embedding 時可參照 [穩態熱案例](https://mechanical.docs.pyansys.com/version/stable/examples/gallery_examples/01_basic/steady_state_thermal_analysis.html) 的 `app.helpers.import_geometry(..., process_named_selections=True)`。以 Mechanical 中的群組名稱、選取物件數和幾何單位作為交接驗收。
