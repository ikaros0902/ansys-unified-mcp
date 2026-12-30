# 整機幾何特徵定量決策矩陣與顯式網格收斂手冊

本手冊定義已進入 ANSYS Mechanical 之整機模型（Full-Chassis / Assembly）在尊重當下幾何激活狀態下的幾何拓撲量化公式、初始 `Mesh Method` 與 `Mesh Size` 決策矩陣、顯式分析（LS-DYNA）通用護欄、$L_c$ / CFL 估算公式、`N_bad` 收斂 SOP 與極短邊熔斷標準。

---

## 一、客觀幾何拓撲特徵提取公式

設待評估之未抑制實體（Unsuppressed Body）的軸對齊包圍盒（Bounding Box）三軸尺寸由大至小排序為：
$$D_{\text{max}} \ge D_{\text{mid}} \ge D_{\text{min}}$$
實體體積為 $V$，總表面積為 $A_{\text{surf}}$，總面數為 $N_{\text{faces}}$，特徵尺度為 $L_{\text{char}} = (D_{\text{max}} D_{\text{mid}} D_{\text{min}})^{1/3}$。

1. **等效特徵壁厚 ($t_{\text{eq}}$)**：
   $$t_{\text{eq}} = \frac{2 \cdot V}{A_{\text{surf}}}$$
   針對折彎鈑金、支架、散熱鰭片或中空框體，包圍盒 $D_{\text{min}}$ 易因跨距失真；$t_{\text{eq}}$ 反映法向真實平均肉厚。
2. **薄壁展弦比 ($R_{\text{slender}}$)**：
   $$R_{\text{slender}} = \frac{D_{\text{mid}}}{t_{\text{eq}}}$$
   $R_{\text{slender}} \ge 10$（即 $t_{\text{eq}} \le 0.1 \cdot D_{\text{mid}}$）判定為 3D 薄壁實體件；否則為厚實塊體件。
3. **平面面積佔比 ($\rho_{\text{planar}}$)**：
   $$\rho_{\text{planar}} = \frac{\sum A_{\text{plane}}}{A_{\text{surf}}}$$
   $\rho_{\text{planar}} \ge 0.70$ 具備高度正交平面特徵，優先導入 `MultiZone` 或 `Sweep`。

---

## 二、統一拓撲決策矩陣（Initial Mesh Method & Size）

整合 V6 拓撲規則與 `ansys-mesh` 定量邊界，依序套用下列路由：

| 優先級與幾何條件 | 判定類別 | 指派 Method | 初始 Element Size 與關鍵設定 |
| :--- | :--- | :--- | :--- |
| `BodyType == GeoBodySheet` | **2D 薄殼件 (`Sheet`)** | **`QuadDominant`** | Prime `AutoRepair = No`；$S = \text{clamp}(D_{\text{mid}} / 20,\ 2.0\text{ mm},\ 8.0\text{ mm})$ |
| 治具／非關鍵外框方塊 (`Fixture / Non-critical Box`) | **非關鍵塊體** | **`MultiZone`** | `MappedMeshType = Hexa`；$S = \text{clamp}(L_{\text{char}} / 10,\ 8.0\text{ mm},\ 12.0\text{ mm})$ |
| `Solid` 且 ($N_{\text{faces}} \le 50$ 或 $t_{\text{eq}} \le 0.1 \cdot D_{\text{mid}}$) 且 $\rho_{\text{planar}} \ge 0.70$ | **規則實體 (`Regular Solid`)** | **`MultiZone` / `Sweep`** | 薄壁 Sweep：`SweepNumberDivisions = 2 ~ 3`、面內 $\min(D_{\text{mid}}/15,\ 4 t_{\text{eq}})$；正交塊體 MultiZone：$\text{clamp}(L_{\text{char}}/10,\ 1.5\text{ mm},\ 12.0\text{ mm})$ |
| 其餘曲面多或異形實體 ($N_{\text{faces}} > 50$ 且不適合 Sweep/MultiZone) | **複雜異形實體 (`Complex Solid`)** | **`PatchConformingTet`** | 薄壁不可 Sweep：$\text{clamp}(1.2 t_{\text{eq}},\ 0.8\text{ mm},\ 4.0\text{ mm})$；一般異形件：`GrowthRate = 1.25 ~ 1.30`、`CurvatureNormalAngle = 24° ~ 30°` |
| 圓孔與連接特徵 (`Hole / Fastener`) | **局部強化特徵** | **Edge Sizing + Washer** | $S_{\text{hole}} = \pi d_{\text{hole}} / (8 \sim 12)$，圓周 8~12 等份 + 1~2 層四邊形 Washer |

---

## 三、顯式分析（LS-DYNA）通用護欄

1. **禁止金字塔單元（NO Pyramid）**：顯式分析中應禁用或避免 Hex-to-Tet 金字塔過渡單元（`AllowPyramids = False`），防止極小時間步長與零能量模式。
2. **強制線性階次（Linear Order）**：預設採用一階線性單元（`ElementOrder = Linear`；`Tri3`, `Quad4`, `Tet4`, `Hex8`, `Wedge6`）；僅在明確驗證需求下評估高階單元。
3. **總單元數上限（`MAX_EST_ELEMENTS = 2,000,000`）**：劃分前先以體積/面積比例預估單元總量；若預估值超過 $2{,}000{,}000$，先依維度縮放公式 $N_{\text{est}} = N_0 (S_0 / S_{\text{new}})^d$（殼 $d=2$、實體 $d=3$）反推放大尺寸，再執行劃分。
4. **薄壁解析保護（`size <= t_eq / 3`）**：針對承受彎曲或挫屈的關鍵薄壁實體，若未採 `Sweep` 分層控制，應檢核局部尺寸是否滿足 $S \le t_{\text{eq}} / 3$ 或改採殼模型／Sweep 2~3 層，並與目標 CFL 步長權衡。
5. **局部去特徵升級（`DefeatureSize = 0.25 * size`）**：僅在單一核准 Body 上局部啟用去特徵容差，建議基準為該 Body 目標尺寸的 $25\%$；嚴禁未經掃描即開啟全域 Defeature。
6. **`GlobalTargetSkewness` 單位陷阱**：Mechanical API 的 `GlobalTargetSkewness` 為**正規化無因次 `0–1` 區間**（如 `0.85–0.90`），**絕非角度值（不可填 `45`）**。
7. **`GenerateMesh()` 前清除 `UnderDefined` `AutomaticMethod`**：劃分前必須掃描並清除／修復狀態為 `UnderDefined` 的 `AutomaticMethod`，否則 Mechanical 會中止生成或留下未劃分體。
8. **`TimeStepCalc` 單例重用（不可刪除）**：`ExtAPI.DataModel.CreateObject("TimeStepCalc", "LSDYNA")` 一旦建立即**無法透過 `DataModel.Remove()` 刪除**，必須偵測並重用既有單例物件，禁止在迴圈中反覆建立／嘗試刪除。

---

## 四、V6 `DT_ENGINE="mesh"` 單元特徵長度 $L_c$ 與 CFL 公式

顯式臨界時間步長由最小特徵長度 $L_c$ 與材料波速 $c$ 決定：
$$\Delta t = \text{TSSFAC} \cdot \frac{L_c}{c}, \quad \text{TSSFAC} = 0.90\text{ (預設)}$$
$$c_{\text{shell}} = \sqrt{\frac{E}{\rho (1 - \nu^2)}}, \qquad c_{\text{solid}} = \sqrt{\frac{E (1 - \nu)}{\rho (1 + \nu)(1 - 2\nu)}}$$

| 單元型別 | $L_c$ 計算公式 (`DT_ENGINE="mesh"`) | 幾何變數定義 |
| :--- | :--- | :--- |
| **`Tri3`** | $$L_c = \frac{2 A}{L_{\max}}$$ | $A$：三角形面積，$L_{\max}$：最長邊長 |
| **`Quad4`** | $$L_c = \frac{A}{L_{\max}}$$ | $A$：四邊形面積，$L_{\max}$：最長邊長 |
| **`Tet4`** | $$L_c = \frac{3 V}{A_{\max}}$$ | $V$：四面體體積，$A_{\max}$：最大面積之三角形面 |
| **`Tet10`** | $$L_c = 0.5 \cdot \frac{3 V}{A_{\max}}$$ | 中間節點使有效步長減半（為同幾何 `Tet4` 之 0.5 倍） |
| **`Hex8`** | $$L_c = \frac{V}{A_{\max}}$$ | $V$：六面體體積，$A_{\max}$：六面中最大面積 |
| **`Wedge6`** | $$L_c = \frac{V}{A_{\max}}$$ | $V$：五面體／楔形體積，$A_{\max}$：五面中最大面積 |

> [!WARNING]
> **Mechanical 指標差異提醒**：Mechanical 內建的 `MeshMetricType.CharacteristicLength` 在 `Quad` 與 `Hex` 單元上的幾何定義與 LS-DYNA 的 `CharacteristicLengthLSD`（上述 $A/L_{\max}$ 與 $V/A_{\max}$）不同。判讀顯式 CFL 瓶頸時，務必以 `CharacteristicLengthLSD` 或 `TimeStepCalc` 實算結果為準。

---

## 五、`N_bad` 收斂決策 SOP 與核心品質指標白話定義

### 1. `N_bad` 收斂決策流程
設 `N_bad` 為未達目標品質門檻或低於目標 CFL 步長的劣質單元數：
- **`N_bad == 0`**：**收斂完成** — 鎖定當前 Mesh 設定並輸出稽核報告。
- **`N_bad >= 50`**：**全域／策略層級調整** — 問題屬系統性，直接調整該 Body/全域 Sizing 或切換 `Mesh Method`（如 Tet 改 Sweep/MultiZone），切勿逐點局部微調。
- **`0 < N_bad < 50`**：**局部修復收斂** — 針對熱點區域執行局部平滑（Smoothing）、節點合併（Pinch / Node Merge）、局部 `DefeatureSize = 0.25 * size` 或局部 Virtual Topology / Edge Sizing。

### 2. 五大核心指標＋顯式指標白話意義

| 指標名稱 | 數值方向 | 白話工程意義 |
| :--- | :--- | :--- |
| **Element Quality** | `0–1`，越接近 `1` 越好 | 單元形狀飽滿度（體積/面積相對於邊長的比例）；`1.0` 代表正多邊形或正立方體。 |
| **Aspect Ratio** | $\ge 1$，越接近 `1` 越好 | 單元最長邊與最短邊的拉伸比；過高代表細長扁平，易造成應力梯度失真。 |
| **Skewness** | `0–1`，越接近 `0` 越好 | 單元角度與理想等邊形狀的偏斜程度；`0` 最理想，`1` 代表完全壓扁退化。 |
| **Orthogonal Quality / Angle** | Quality `0–1` 越大越好；Angle 越接近 `90°` 越好 | 相鄰面法向量與單元中心連線的垂直程度；注意不同 Mechanical 版本 API 枚舉名稱可能為 `OrthogonalQuality` 或 `OrthogonalAngle`。 |
| **Jacobian Ratio** | 接近 `1` 最佳；負值必敗 | 理想參考單元映射至實體空間的扭曲倍率；負值代表單元翻轉，求解器將直接報錯。 |
| **Explicit (`CharacteristicLengthLSD` / CFL $\Delta t$)** | 越大求解越快 | 應力波穿越單一單元所需的最短有效距離與臨界時間步長；全模型最差的一顆單元決定整體計算速度。 |

---

## 六、極短邊預檢熔斷與視覺隔離 SOP

1. **預檢執行**：在正式劃分前調用 `chassis_mesh_gatekeeper.py`。
2. **熔斷判定**：若偵測到任何邊長 $L_{\text{edge}} < \tau_{\text{short}}$（預設 $0.25\text{ mm}$）：
   - 立即拋出熔斷例外，終止 `GenerateMesh`。
   - **視覺隔離**：僅將問題 Body 設為 `Visible = True`，其餘正常 Body 設為 `Visible = False`。
   - **自動建立 NS**：建立 `NS_ShortEdges_ALL`（全機極短邊總集）與 `NS_Short_<BodyName>`（各問題零件專屬集）。
3. **使用者確認決策**：終端印出問題清單、短邊數與最短邊長；由使用者檢視後決定是否授權加入 `approved_defeature_bodies`（並以局部 `DefeatureSize = 0.25 * size` 處理）。
