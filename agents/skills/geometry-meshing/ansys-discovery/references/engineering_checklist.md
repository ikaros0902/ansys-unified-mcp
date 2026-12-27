# Ansys Discovery 工程實戰檢核表

本文件涵蓋 Discovery / SpaceClaim 幾何前處理、物件模型階層、座標空間轉換與 Add-In Manifest 檢查項目。

## 1. 單位制與幾何精度判等

- **內部核心強制 SI 制**：長度為公尺 (`m`)、質量為公斤 (`kg`)、時間為秒 (`s`)。
- **幾何判等**：XYZ 點座標可直接使用 `==`（套用 `Accuracy.LinearResolution`）；UV 參數曲面或曲線重合判斷須使用 `Geometry.IsCoincident`。
- **邊界框檢查**：確認 `xmax >= xmin`、`ymax >= ymin`、`zmax >= zmin`，避免負向或退化體積。

## 2. 物件階層與座標轉換

| 層級 | 類型 | 特性 |
| :--- | :--- | :--- |
| Document | 根容器 | 含 `MainPart`、圖層、材料庫、視窗 |
| Component | 裝配實例 (Occurrence) | 參考 Template Part，含 `Placement` 變換矩陣 |
| DesignBody / DesignFace | DocObject | 具 Moniker 與 UpdateState，會顯示於視窗 |
| Body / Face / Edge | ModelerObject | 純記憶體拓撲數學實體，不具 Moniker |

- 將裝配座標轉回部件主空間時，必須使用 `TransformToMaster`。
- `UpdateState` 只反映物件自身變更，子 `DesignBody` 變更不會自動更新父 `Part` 的 `UpdateState`。

## 3. C# Add-In Manifest 與 API 版本檢核

- `assembly` 與 `typename` 須指向實作 `IExtensibility` (`Connect()` / `Disconnect()`) 的完整類別名稱。
- 屬性規格書標示 Discovery 僅支援 `host="SameAppDomain"`；切勿盲目套用 `NewAppDomain`。
- 命名空間沿用 `SpaceClaim.Api.V22` / `Discovery.Api.V22`，不存在 `Discovery.Api.V261`。
- 確認 Manifest 位於 `%ProgramData%\Discovery\AddIns\`、`<InstallDir>\AddIns\` 或透過 `/AddInManifestFile` 明確指定。
