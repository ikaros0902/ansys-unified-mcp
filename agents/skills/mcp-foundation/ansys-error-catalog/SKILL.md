---
name: ansys-error-catalog
description: "Diagnose ANSYS and IronPython runtime errors from root cause. Use for Workbench, Mechanical, SpaceClaim, ACT NameError, and missing scoping issues."
---

# ANSYS 錯誤分類目錄

本目錄來自實際開發 session 中遭遇的錯誤，按模組與 function 分類。
每筆紀錄包含：觸發場景、錯誤訊息、根因、解決方案。

載入對應的 `references/<module>.md` 來查閱詳細錯誤清單。

---

## 分類索引

| 模組 | 檔案 | 涵蓋錯誤類型 |
|---|---|---|
| Workbench ACT Plugin | `references/workbench_act.md` | `_PROJECT_ROOT` NameError, `exec` closure SyntaxError, FileSystemWatcher 事件重複觸發 |
| Mechanical Scripting | `references/mechanical_scripting.md` | Scoping 未指定 (❓ 圖示), `Quantity` 未定義, gRPC 連線失敗, `run_python_script` 環境差異 |
| SpaceClaim / PyGeometry | `references/spaceclaim_pygeometry.md` | gRPC TLS 警告, `rename_object` 限制, `read_existing_design` 逾時與空回傳, 原生 API：`Name` 唯讀, `Direction.Dot()` 不存在, `Frame.DirZ` 反向陷阱, `ThickenFaces` 微特徵自交, `GetRootPart`/`MM` 命名空間遺失 |
| IronPython 2.7 通用 | `references/ironpython_general.md` | `exec` 閉包限制, `__name__` 差異, `clr.AddReference` 重複, `reload()` 必要性, `re.sub` 不支援 `flags=` |

---

## 快速查找

遇到錯誤時，依據以下關鍵字快速定位：

- **NameError: global name '...' is not defined** → 先查 `ironpython_general.md`，再查對應模組
- **StandardError: Exception has been thrown by the target** → 查 `workbench_act.md`（通常是 .NET 內部呼叫失敗）
- **gRPC / connection refused** → 查 `mechanical_scripting.md` 的連線段
- **Scoping 黃色 ❓** → 查 `mechanical_scripting.md` 的 Location 段
- **SyntaxError in exec** → 查 `ironpython_general.md` 的閉包段
