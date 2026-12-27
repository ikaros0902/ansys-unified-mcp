# CFX CCL 腳本撰寫與自動化指南 (CCL Scripting Guide)

本手冊涵蓋 ANSYS CFX Command Language（CCL）語法結構、變數與表達式（CEL）、`cfx5pre` 批次注入與 `cfx5solve` 命令列求解自動化。

## 1. CCL 階層結構與單位語法

CCL 使用縮排與 `END` 關鍵字定義階層物件，**所有物理量必須附帶方括號 SI 單位**：

```ccl
FLOW: Flow Analysis 1
  DOMAIN: Default Domain
    Domain Type = Fluid
    FLUID DEFINITION: Fluid 1
      Material = Air Ideal Gas
      Option = Material Library
    END
    DOMAIN MODELS:
      REFERENCE PRESSURE:
        Reference Pressure = 1 [atm]
      END
    END
    FLUID MODELS:
      HEAT TRANSFER MODEL:
        Option = Total Energy
      END
      TURBULENCE MODEL:
        Option = Shear Stress Transport
      END
    END
    BOUNDARY: Inlet
      Boundary Type = INLET
      Location = INLET_FACE
      BOUNDARY CONDITIONS:
        MASS AND MOMENTUM:
          Option = Normal Speed
          Normal Speed = 15 [m s^-1]
        END
        HEAT TRANSFER:
          Option = Static Temperature
          Static Temperature = 300 [K]
        END
      END
    END
  END
END
```

## 2. CEL (CFX Expression Language) 常用表達式

- **條件式速度剖面**：`U_profile = 10 [m s^-1] * (1 - (r / R_max)^2)`。
- **品質流率監測點**：`mdot_out = massFlow()@Outlet`。
- **總壓比（渦輪機械）**：`PR_total = massFlowAve(Total Pressure)@Outlet / massFlowAve(Total Pressure)@Inlet`。
- **等熵效率（壓縮機）**：`eta_is = ((PR_total^((gamma - 1)/gamma)) - 1) / (TR_total - 1)`。

## 3. 批次覆蓋 CCL 與求解命令

透過 `cfx5solve -ccl` 覆蓋 `.def` 內的邊界條件或求解控制參數，無須重新開啟 CFX-Pre：

```bash
# Single-precision serial run with CCL override
cfx5solve -def pump.def -ccl override.ccl -name pump_run1

# Double-precision MPI parallel run (8 partitions)
cfx5solve -def pump.def -double -par-local -partition 8 -start-method "Intel MPI Local Parallel"
```

## 4. 常見 CCL 錯誤排查

1. **Missing units error**：數值未帶 `[m s^-1]`、`[Pa]` 或 `[K]`；無因次量需以 `1` 或明確標註避免量綱衝突。
2. **Boundary location mismatch**：CCL 中的 `Location` 名稱必須與網格（`.gtm` / `.msh` / `.def`）內之 Named Selection / Region 完全一致（區分大小寫）。
3. **Override order**：透過 `-ccl` 傳入之參數僅覆蓋指定欄位，其餘設定仍沿用 `.def` 原值；修改 `Domain Type` 或拓撲連線需回到 CFX-Pre 重新匯出 `.def`。
