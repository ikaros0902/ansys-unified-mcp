# 官方 Scade One 與 PyTwin 範例指南 (Official Verified Examples)

> [!NOTE]
> 本參考手冊彙整官方 PyAnsys Scade One 與 Twin Builder / PyTwin 文件與典型驗證範例。
> 由於無授權環境無法執行商業授權產品，請依本機安裝之 PyAnsys 版本搭配雙軌數值檢查執行。

## 範例 1：Scade One 位元欄位操作庫 (`bitfield`)

- **官方文檔來源**：[PyAnsys Scade One Documentation](https://scadeone.docs.pyansys.com/)
- **開源倉庫與授權**：`https://github.com/ansys/pyscadeone`（授權：`MIT`）
- **適用主題**：位元遮罩（`bitsmask`）、位元清除（`clrbit`）等安全關鍵底層運算元驗證。

### 核心實施步驟

1. 確認本機環境已安裝 `ansys-scadeone-core` 與相容的 ANSYS Scade One 執行環境。
2. 透過 `ScadeOne().load_project()` 載入含有 `bitfield` 運算元之 `.sproj` 專案。
3. 檢視 `bitsmask` 與 `clrbit` 模組的輸入/輸出資料型別（如 `uint8` / `uint16` / `uint32`）與邊界索引條件。
4. 針對邊界輸入（索引 `0`、最高位元、`mask = 0` 與全 `1` 遮罩）執行單元測試案例並比對預期輸出。
5. 產出合格化 C 程式碼前確認無靜態型別警告與未覆蓋分支。

### 客觀驗收條件 (Verification Condition)

- **功能與邊界驗證**：所有位元遮罩與清除測試向量之輸出與理論真值表 100% 一致，且無索引越界風險。

## 範例 2：Scade One 模型瀏覽與結構檢查 (`model_inspection`)

- **官方文檔來源**：[PyAnsys Scade One API Reference](https://scadeone.docs.pyansys.com/version/stable/api/index.html)
- **開源倉庫與授權**：`https://github.com/ansys/pyscadeone`（授權：`MIT`）

### 核心實施步驟

1. 初始化 `ScadeOne()` 客戶端並載入目標專案檔案。
2. 走訪 `project.model.modules` 列舉所有模組與 Operator 宣告。
3. 檢查各 Operator 介面訊號命名、單位與型別是否符合團隊設計規範。
4. 將檢查結果匯出為 JSON 清單供 CI / 需求追溯系統歸檔。

### 客觀驗收條件 (Verification Condition)

- **結構完整性**：可無錯誤走訪所有模組與 Operator，且無孤立或未連結之安全關鍵訊號。

## 範例 3：PyTwin / TwinAI 1D 狀態空間 ROM 步階響應

- **官方文檔來源**：[PyTwin Documentation](https://twin.docs.pyansys.com/)
- **開源倉庫與授權**：`https://github.com/ansys/pytwin`（授權：`MIT`）

### 核心實施步驟

1. 呼叫 `systems_check_connection()` 確認本機 TwinAI / System Coupling 連線狀態。
2. 呼叫 `systems_run_twin_rom(time_steps=50, dt_s=0.1, input_magnitude=1.0, damping_ratio=0.15, natural_frequency_rad_s=5.0)` 執行步階激勵響應。
3. 若具備 `.fmu` 打包檔案，執行 `scripts/fmu_export_tester.py --fmu-file <path>` 驗證 `modelDescription.xml` 結構。
4. 比對超調量（Overshoot）與穩態終值與二階阻尼振盪理論公式之偏差。

### 客觀驗收條件 (Verification Condition)

- **收斂與精度驗證**：步階響應穩態值與解析目標誤差 `< 5%`，且 FMU 驗證腳本回傳 `status: "PASSED"`。

## 取得紀錄與版本控管說明

1. **官方來源原則**：範例資源優先透過官方 PyAnsys 文件與套件取得，不將二進位檔案硬編碼塞入技能庫。
2. **雜湊校驗**：下載之模型或 FMU 檔案應以 `SHA-256` 進行完整性驗證。
3. **授權分離**：程式碼範例依 MIT 授權參考，商業軟體執行須具備合法授權；無授權環境自動使用 `ansys-unified-mcp` 解析降級引擎驗證。
