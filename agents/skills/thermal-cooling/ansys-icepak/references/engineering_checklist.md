# Ansys Icepak 電子散熱與 CFD 工程檢核清單

## 1. 設計類型與 API 邊界

| 設計類型 | 主導物理 | 關鍵邊界 API |
| :--- | :--- | :--- |
| `Icepak`（標準 CFD/CHT） | Navier-Stokes + 能量方程 + 輻射 | `oBoundarySetup.AssignSourceBoundary`, `AssignOpeningBoundary` |
| `IcepakFEA - Thermal` | 固體純熱傳導（FEM） | `oBoundarySetup.AssignTemperature`（Faces scoping） |
| `IcepakFEA - Structural` | 熱應力與翹曲 | `oBoundarySetup.AssignThermalCondition`（Objects scoping） |

**注意**：編輯既有 `IcepakFEA - Thermal` 的 `AssignTemperature` 時，`Edit()` 無法變更 faces，需使用 `AddAssignmentTo`、`RemoveAssignmentFrom` 或 `Reassign`。

## 2. 關鍵物理模型設定

- **PCB 各向異性導熱**：依據銅層數量、厚度與覆蓋率（copper fraction）設定面內 $k_{xy}$ 與法向 $k_z$，避免以均質 FR-4 簡化。
- **自然對流**：確認重力方向正確，開啟浮力（Boussinesq 或理想氣體模型），必要時開啟輻射換熱（Surface-to-Surface 或 Discrete Ordinates）。
- **強迫風冷**：風扇 P-Q 曲線需核對單位（CFM/Pa 或 $\text{m}^3/\text{s}$ / Pa）與方向；格柵（Grille）確認開孔率與壓降係數。
- **局部網格細化（Mesh Region）**：在發熱晶片、散熱鰭片間隙與窄流道建立非共形或局部細化網格，確認鰭片通道內有足夠網格層數解析速度與溫度邊界層。

## 3. 收斂與 1D 熱阻快篩

- **能量守恆**：穩態收斂時，進出口熱量與輻射散熱總和應與總發熱功率平衡。
- **監視點**：建立關鍵晶片最高結溫（$T_j$）與風道壓降監視器，確認進入平台期。
- **1D 解析核對**：以 $T_j = T_{\text{amb}} + P \cdot (R_{jc} + R_{cs} + R_{sa})$ 快速檢驗 3D CFD 結果量級（`scripts/verify_icepak_baseline.py --dry-run`）。
