# Ansys optiSLang 優化工作坊 (Optimization Workshop) 詳細教學指南

本指南基於 Ansys optiSLang 官方優化工作坊 (Optimization Workshop) 與實務工程案例整理，旨在引導工程師掌握模擬驅動優化 (Simulation-Driven Optimization, SDO) 的核心工作流。本指南將探討如何利用 optiSLang 整合模擬工具、評估參數敏感度、建立元模型、執行多目標優化，以及進行魯棒性評估。

---

## 1. optiSLang 核心優化工作流 (Optimization Workflow)

在現代工程模擬中，optiSLang 的核心價值在於將傳統「試錯法 (Trial-and-Error)」轉化為系統化的參數設計探索。一個標準的 optiSLang 優化專案包含以下四個遞進階段：

```mermaid
graph TD
    A["[1] Process Integration<br>自動化流程整合"] --> B["[2] Sensitivity Analysis<br>設計空間理解 & 敏感度分析"]
    B --> C["[3] Optimization<br>基於元模型或直接優化"]
    C --> D["[4] Robustness & Reliability<br>魯棒性與可靠性評估"]
```

---

## 2. 第一階段：Process Integration (自動化流程整合)

流程整合是所有優化分析的起點，其目標是將手動的、易出錯的模擬步驟轉化為可自動執行且參數化的「求解器鏈 (Solver Chain)」。

### 2.1 求解器鏈與節點連接 (Solver Chain & Nodes)
optiSLang 採用圖形化工作流。常見的整合節點包括：
- **Workbench / Mechanical 節點**: 自動讀取與變更 Mechanical 中的 CAD 參數、網格尺寸（如 `Sizing`）與分析設定，並提取探針 (Probe) 結果作為響應。
- **Python / Text Integration 節點**: 當使用非標準的後處理或自訂外部程式時，透過 Python 節點（例如讀取與分析 LS-DYNA 求解輸出）來自動讀寫參數。可與本地專案中的 `optislang_wrapper.py` 相呼應。
- **CAD/CAE 連接**: 如 SpaceClaim 節點，可直接驅動幾何變更（如變更 BGA 錫球 pitch 或板厚度）。

### 2.2 輸入參數 (Parameters) 與輸出響應 (Responses)
- **參數 (Inputs, $X$)**: 具有上下限值的設計變量（例如：結構厚度、圓孔半徑、材料彈性模數、落下測試高度 $H$）。
- **響應 (Outputs, $Y$)**: 模擬求解出的性能指標（例如：最大等效塑性應變 EPS、最大應力、結構總重量、求解時步 CFL $dt$）。

> [!NOTE]
> 流程整合成功的標誌是：optiSLang 可以自動修改一組輸入變數數值，背景靜默驅動幾何、網格、求解、後處理，並準確收回一組輸出響應值。

---

## 3. 第二階段：Design Understanding & Sensitivity Analysis (敏感度分析與元模型)

獲得自動化流程後，**切勿直接進行優化**。必須先進行敏感度分析，以理解設計空間並過濾無效維度。

### 3.1 實驗設計法 (Design of Experiments, DoE)
DoE 的目的是在整個設計空間中均勻地撒下採樣點。
- optiSLang 預設採用 **拉丁超立方抽樣 (Latin Hypercube Sampling, LHS)**。LHS 能夠在多維參數空間中保持各維度投影的均勻性，避免採樣點重疊。

### 3.2 元模型 MOP (Metamodel of Optimal Prognosis)
MOP 是 optiSLang 的專利核心技術。它會基於 DoE 的採樣點數據，自動為每個輸出響應尋找最佳的數學近似模型（如多項式、克里金法 Kriging 或徑向基函數 RBF）。

MOP 的預測品質使用 **預測係數 (Coefficient of Prognosis, CoP)** 進行嚴格評估：
\[\text{CoP} = 1 - \frac{\sum (Y_{\text{actual}} - Y_{\text{predicted}})^2}{\sum (Y_{\text{actual}} - \bar{Y})^2}\]

- **$\text{CoP} \approx 1.0$**: 表示元模型預測極其精確。
- **$\text{CoP} < 0.5$**: 表示預測品質不佳，此時需要啟用 **AMOP (Adaptive MOP)**，讓系統自動在預測誤差大的區域追加採樣點以提高高非線性區域的預測精度。

### 3.3 參數敏感度過濾 (Sensitivity Filtering)
利用 **總 CoP (Total CoP)** 和 **單一參數 CoP (Individual CoP)**，optiSLang 會生成參數敏感度長條圖：
- **識別主導參數 (Dominant Parameters)**: 例如，最大等效塑性應變可能 $85\%$ 受「落下高度」影響，而僅 $2\%$ 受「螺栓接頭預載」影響。
- **過濾不顯著參數 (Dimensionality Reduction)**: 在後續優化中，可將敏感度極低的參數固定為常數，將多維優化簡化為低維優化，計算效率可提升數倍至數十倍。

---

## 4. 第三階段：Optimization (優化演算法與多目標決策)

在完成敏感度分析、確定主導參數並建立高精度 MOP 元模型後，即可啟動優化任務。

### 4.1 兩種優化路徑的選擇
optiSLang 提供了兩種優化路徑，其適用場景如下：

| 優化路徑 | 工作原理 | 計算成本 | 適用場景 |
| :--- | :--- | :--- | :--- |
| **MOP-based Optimization**<br>(基於元模型的優化) | 直接在已訓練好的 MOP 數學公式上執行演算法尋優，不需調用真正的 FEA 求解器。 | 極低（數秒內即可完成數萬次迭代） | 適合 MOP 預測精度高（$\text{CoP} > 0.7$）、分析時間長的大型有限元素模型。 |
| **Direct Optimization**<br>(直接/實時優化) | 每次迭代都需調用幾何、網格與 FEA 求解器計算出真實響應。 | 極高（受單次模擬時間限制） | 適用於高非線性、難以建立全域元模型，或是 MOP 精度不足的複雜場景。 |

### 4.2 演算法選擇指南 (Algorithm Selection)
- **局部/梯度優化法 (Gradient-based / NLPQL)**: 適用於參數連續、響應光滑、起點靠近最優解的單目標快速尋優。
- **全域/啟發式演算法 (Genetic Algorithm / Particle Swarm)**: 適用於多極值、不連續、包含離散變數的複雜多目標尋優。
- **單目標優化 (Single-Objective)**: 追求單一性能最優（例如結構質量最輕）。
- **多目標優化 (Multi-Objective)**: 當存在多個相互衝突的目標時（例如：在減輕重量的同時，要使疲勞壽命最大化）。

### 4.3 柏拉圖最優解與前沿面 (Pareto Front)
在多目標優化中，通常不存在單一的「完美設計」，而是存在一組無法在不犧牲一個目標的前提下優化另一個目標的解集，稱為 **Pareto Front (柏拉圖前沿)**。
- optiSLang 提供強大的互動式 Pareto 散佈圖，協助工程師在重量與應力等衝突指標間尋找最佳折衷點 (Trade-off Decision)。

---

## 5. 第四階段：Robustness & Reliability (魯棒性與可靠性評估)

即使找到了理論上的最優設計，在實際製造中也可能因為材料波動、幾何公差或邊界不確定性而導致產品失效。

### 5.1 魯棒性評估的核心概念
- **確定性優化 (Deterministic Optimization)** 往往會將設計推向約束的極限邊界。此時，微小的製造偏差（分佈干擾）就可能導致高達 $50\%$ 的產品不合格。
- **可靠性設計 (Design for Reliability)** 會將參數設為具有統計分佈的隨機變數 (Scatter/Random Variables)，評估輸出響應的變異數 (Variance) 與超標概率。

### 5.2 蒙地卡羅抽樣 (Monte Carlo Sampling)
- 設定輸入參數的概率分佈（如正態分佈 Normal Distribution、均勻分佈 Uniform Distribution）。
- 通過蒙地卡羅法進行成百上千次抽樣，評估響應分佈的平均值 ($\mu$)、標準差 ($\sigma$) 以及失效概率 (Probability of Failure)：
  \[P_f = P(Y > Y_{\text{criterion}})\]
- optiSLang 會提供直方圖與正態分佈擬合曲線，評估良率（如達 $99.73\%$ 的 $3\sigma$ 品質水準），確保設計方案在量產時具有足夠的容錯能力與魯棒性。

---

## 6. 知識庫與相關連結

本教學與您的底層技術開發規範 (ACT_SKILL) 及專案成果有緊密關聯，建議交互參閱：

- **優化與後處理數據提取**: `ANSYS Mechanical 結果提取與後處理` —— 用於定義 optiSLang 中的輸出響應 (Responses)。
- **SpaceClaim 幾何參數驅動**: `SpaceClaim 幾何拓撲開發` 與 `實體建模 API` —— 在流程整合中，用於定義 SpaceClaim 幾何輸入參數 (Parameters) 的底層 API。
- **自動化網格 CFL 時步限制**: `大裝配體群組網格 CFL 時步自動優化器` —— 在優化顯式動力學 (LS-DYNA) 工作流時，網格時步 $dt$ 是最關鍵的物理約束響應。
- **返回專案首頁索引**: `返回 ACT 專案開發知識庫索引`。
