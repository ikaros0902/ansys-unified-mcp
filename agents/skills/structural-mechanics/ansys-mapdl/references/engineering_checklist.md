# Ansys MAPDL / PyMAPDL 工程實戰檢核清單

## 1. 一致性單位制速查

MAPDL 無內建單位系統，建模前必須於腳本頂部鎖定單一單位制：

| 物理量 | SI (m-kg-s) | mm-t-s |
| :--- | :--- | :--- |
| 長度 | m | mm |
| 力 | N | N |
| 質量 | kg | tonne (`1e3 kg`) |
| 彈性模數 / 應力 | Pa (`N/m^2`) | MPa (`N/mm^2`) |
| 密度（鋼材參考） | `7850 kg/m^3` | `7.85e-9 t/mm^3` |

## 2. APDL / PyMAPDL 關鍵流程與指令

1. `/PREP7`：定義單元類型（如 `SOLID185`/`SOLID186`/`BEAM188`）、材料常數（`MP,EX`、`MP,PRXY`）與網格控制（`ESIZE`/`LESIZE`）。
2. `/SOLU`：指定分析類型（`ANTYPE,STATIC` 或 `MODAL`），施加速度/位移約束（`D`）與載荷（`F`/`SF`）。
3. **非線性收斂控制**：啟用大變形（`NLGEOM,ON`）、自動時間步（`AUTOTS,ON`），必要時調整 `CNVTOL,F` 與 `NEQIT`。
4. `/POST1` 或 DPF：以 `SET,LAST`、`PRNSOL,U,COMP` 檢查位移，或呼叫 `dpf_extract_structural_results` 讀取 `.rst`。

## 3. 常見求解錯誤排查

| 錯誤訊息 | 常見原因 | 排查方式 |
| :--- | :--- | :--- |
| `Zero Pivot` / 奇異矩陣 | 缺少剛體位移約束或接觸分離 | 檢查約束自由度與未連接部件 |
| `Excessive element distortion` | 大變形或接觸剛度過高、子步過大 | 加密接觸區域、增加最小子步數 |
| `Unit mismatch` 量級異常 | `E` 與幾何尺度混用 | 全域重查 `MP,EX` 與節點座標範圍 |

- **註解規範**：送入 `mapdl_run_apdl` 的 APDL 腳本註解（`!`）一律採全英文 ASCII。
- **解析基準界線**：歐拉-伯努利梁公式 $\delta = FL^3/(3EI)$ 僅適用細長梁（$L/h \ge 10$）與小變形線彈性假設。
