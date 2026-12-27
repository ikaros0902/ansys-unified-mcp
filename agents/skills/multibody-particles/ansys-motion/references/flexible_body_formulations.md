# ANSYS Motion 柔性體配方與模態應力恢復參考

本手冊說明 ANSYS Motion 中的剛體、模態柔性體（Modal Flex / CMS）與完整有限元素柔性體（FFlex）之選擇原則、縮減設定、阻尼參數與動態應力恢復檢核。

## 1. 體模型類型選擇比較

| 類型 | 物理假設 | 計算成本 | 適用場景 |
| :--- | :--- | :--- | :--- |
| **Rigid Body** | 零變形，僅 6-DOF 剛體運動 | 極低 | 連桿初步運動學、質量慣性平衡、機構干擾檢查 |
| **Modal Flex (CMS)** | 小變形線性彈性 + 大範圍剛體運動 | 中 | 傳動箱殼體、擺臂、連桿之動態應力與 NVH 分析 |
| **FFlex (Full Flexible)** | 直接求解完整 FE 節點自由度，支援幾何/材料非線性 | 高 | 橡膠襯套、薄壁沖壓件大變形、局部接觸應力演化 |

## 2. CMS 模態柔性體建立流程

1. **介面節點（Attachment / Interface Nodes）**：所有鉸鏈、軸承、襯套與外力作用點必須建立剛性區域（RBE2）或分配區域（RBE3）作為邊界節點。
2. **Craig-Bampton 縮減**：保留所有邊界自由度（Constraint Modes）加上一定數量的固定介面正常模態（Normal Modes）。
3. **截斷頻率原則**：最高保留模態頻率建議達激勵頻率（如齒輪嚙合頻率或轉速倍頻）的 `2–3` 倍。
4. **剛體模態正交性檢查**：確認前 6 個剛體模態在自由狀態下接近 `0 Hz`，且模態有效質量分率符合預期。

## 3. 阻尼設定與數值穩定性

- **模態阻尼比（Modal Damping Ratio `zeta`）**：金屬結構常見經驗範圍為 `0.005–0.02`（視連接介面與塗層調整），高頻未解析模態可適度提高阻尼以抑制寄生振盪。
- **Rayleigh 阻尼**：`C = alpha * M + beta * K`，需明確標定目標頻帶 `[f1, f2]`，避免低頻過阻尼或高頻剛性過大。
- **Generalized-alpha / Implicit 積分**：控制高頻數值耗散參數與局部截斷誤差（LTE），確保能量守恆檢核通過。

## 4. ANSYS Motion ACT 腳本骨架（註解須全英文 ASCII）

```python
# Check active Mechanical/Motion analysis systems and joints
analysis = ExtAPI.DataModel.Project.Model.Analyses[0]
connections = ExtAPI.DataModel.Project.Model.Connections
print("Analysis type:", analysis.AnalysisType)
print("Connection groups:", len(connections.Children))
```

## 5. 動態應力恢復與驗收清單

- **時間解析度**：輸出採樣頻率應滿足奈奎斯特準則，建議為最高關心模態頻率的 `>= 10` 倍。
- **應力熱點驗證**：對柔性體恢復之最大 von Mises 應力，須抽檢接觸邊界附近是否存在 RBE2 剛性約束引發的局部應力集中奇異點。
- **質量與慣性守恆**：匯入 CMS 縮減檔案後，比對柔性體與原始 FE 網格之總質量誤差（應 `< 0.5%`）。
