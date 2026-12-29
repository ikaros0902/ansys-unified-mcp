# SpaceClaim RM 群組標記、Defeature 簡化、Share Topology 與大地平面工作流

本文件彙整獨立 SpaceClaim 與 Workbench SpaceClaim 腳本在裝配體前處理中的四大通用工作流原則。所有腳本邏輯均須遵守全英文 ASCII、動態載入 SpaceClaim API 版本（`V22`–`V262`）且不依賴硬編碼本機路徑。

---

## 一、RM 群組配對與標記流程（Remote / Screw Group Creation）

適用於從大量緊固件孔洞自動建立成對 Named Selection（例如 `Scr_RM_grp_<N>`），供後續 Mechanical 建立 Remote Point、Joint、Beam 或 Spring 連接使用。

### 1. 標準流程
1. **API 版本動態偵測**：依序嘗試載入 `SpaceClaim.Api.<ver>` 與 `SpaceClaim.Api.<ver>.Scripting`，並匯入 `DesignFaceExtensions`、`DesignEdgeExtensions`、`DesignBodyExtensions`、`ComponentExtensions`、`DocObjectExtensions`。
2. **選取範圍與孔邊偵測（`FindCircles`）**：
   - **Mode 0（僅圓孔邊）**：透過 `ConvertByShape(GeometryType.Circle)` 與 `FilterByRadius(D_min/2, D_max/2)` 篩選完整圓（`Cmode=0`）、半圓（`Cmode=1`）或小於半圓（`Cmode=2`），同時補充檢查 `NurbsCurve` 與 `ProceduralCurve`（起終點距離為 0 視為完整圓，否則以弦長估算直徑）。
   - **Mode 1（任意邊）**：直接以使用者選取的邊集合進行配對。
   - 對於零體積薄殼件（`Volume == 0`），當 `Fmode=1` 時僅保留自由邊（`Faces.Count == 1`）。
3. **排除清單與階層配對策略**：
   - 讀取排除群組（例如 `Scr_NOTGoConnections`），先移除不參與配對的邊。
   - 提供兩種階層過濾策略：
     - **Ignore Component**：跨元件全域配對（實體件仍排除同一 Body 自身配對）。
     - **Within Component**：僅允許同一 Component（Part）內部配對。
4. **空間候選篩選與幾何度量**：
   - 以邊中點建立搜尋球（`FilterByBoundingSphere`），縮減 O(n^2) 配對檢查成本。
   - 檢查條件：最小距離落在 `[D_min_check, D_max_check]`、兩邊不共享同一個面、軸線平行且軸間距 `< Holes_axis_dist_max`（曲線邊則檢查法向夾角 `< Deg_max_circles`）。
5. **命名去重與距離分級**：
   - 支援選用距離分級後綴（`_Near` / `_Medium` / `_Far`）。
   - 以遞增索引產生唯一名稱，若候選邊已存在於既有 RM 群組則執行合併而非重複建立。
   - 執行完畢後可彙總更新總群組（例如 `Scr_RMgrp_ALL`）供網格 Washer 或批次工具直接消費。

對應通用模板：[`../scripts/sc_rm_group_template.py`](../scripts/sc_rm_group_template.py)（全英文 ASCII、無 `execfile`/`__file__`）。

---

## 二、幾何 Defeature 簡化流程

針對網格劃分前的小圓角、微小圓柱面與極短邊進行批次清理：

1. **保護清單優先**：建立排除群組（如 `Scr_UserInput_DONT_DEFEATURE_GRP`），任何位於該群組內的面或邊一律跳過。
2. **兩階段簡化順序**：
   - **Step 1：面簡化（Defeature Faces）**：依最大圓柱半徑（`R_max_cylinder`）與面積門檻（`fs_grp_sizefilter`）篩選目標面，先建立 Named Selection（如 `Scr_fs_def_<N>` 與 `Scr_fs_def_ALL`）再視開關決定是否執行 `Fill()`。
   - **Step 2：邊簡化（Defeature Edges）**：依半徑區間（`R_min_circle` ~ `R_max_circle`）篩選邊，分批執行（`maxdedgesatonce`）避免單次交易過大導致 UI 凍結。
3. **Rollback 保護與逐件執行**：
   - 記錄簡化前後面積差或失敗項目（如 `Fill()` 後殘留邊），必要時復原保護面。
   - 若處於 ACT 環境且多元件同時建立 Named Selection 易異常，建議改為逐個 Part 執行 Defeature。
   - 嚴禁未經幾何掃描與使用者授權就對全模型施加高容差全域簡化。

---

## 三、Share Topology 與 Imprint Named Selection 原則

適用於裝配體需要共節點網格或建立緊密接觸邊界的前處理步驟：

1. **執行順序**：先執行 `FixImprint.FindAndFix(options)`（`SearchFaces = True`, `SearchEdges = True`, `SearchCurves = True`），再執行 `ShareTopologyNamedSelection.FindAndFix(options)`。
2. **容差管理**：`FixImprintOptions.Tolerance` 與 `ShareTopologyNamedSelectionOptions.Tolerance` 皆須透過 `MM(val)` 明確換算為 SpaceClaim 內部公尺單位。
3. **先決檢查**：若目前選取為空（`Selection.GetActive().Items` 長度為 0），應立即提示並中止，避免誤掃全裝配體。
4. **獨立體例外**：落摔地面板、剛體衝擊塊等不應共節點的幾何體，建立後必須明確關閉 Shared Topology。

---

## 四、落摔大地平面建立原則（Ground Plane Creation）

1. **尺寸與方向**：
   - 以待測裝配體包絡框（Bounding Box）中心為基準，沿水平兩軸乘以縮放係數（如 `scale_factor = 2.5`）產生寬幅平板。
   - 依據落摔方向（`X+` / `X-` / `Y+` / `Y-` / `Z+` / `Z-`）於對應極值面外側偏移 `offset` 距離並拉伸厚度 `thickness`（最小值建議保護為 `>= 1 mm`，即 `0.001 m`）。
2. **座標正規化**：使用 `BlockBody.Create(min_corner, max_corner)` 前，務必以 `min()` / `max()` 確保兩個角點滿足最小/最大角排序，防止負體積錯誤。
3. **強制隔離拓撲**：
   - 建立後立即關閉共享拓撲（`SetSharedTopology(False)` 或 `IsSharedTopologyEnabled = False`）。
   - 若工具版本仍自動黏合相鄰面，可採微位移來回復位或獨立 Component 隔離。
4. **穩定命名與 Named Selection**：
   - 先用 `RenameObject.Execute(Selection.Create(body), name)` 重新命名（失敗再 fallback 至 `body.Name = name`）。
   - 建立同名 Named Selection 時，優先以 Body 建立；若 API 回傳 `None`，再 fallback 至 `body.Faces`。
