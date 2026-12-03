# PyOptiSLang 官方案例操作模式

先核對 PyOptiSLang、optiSLang 版本、授權與工作副本。啟動、建立工作流和儲存會產生或修改資料；`evaluate_design` 可能觸發外部求解，僅在本任務已授權求解時執行。下列流程未在此環境實際啟動。

## 根系統設計評估：逐點輸出

[官方設計評估文件](https://optislang.docs.pyansys.com/version/stable/user_guide/design_evaluation.html) 要求根系統已註冊參數及響應，並設定 Receive designs / Send back designs；此 API 不是用來監控內部 Sensitivity 或 Optimization 的所有設計。以下使用已備妥的 `calculator_with_params` 工作副本，且參數 `a` 必須存在：

```python
from pathlib import Path
from ansys.optislang.core import Optislang

project_copy = Path(r"C:/work/calculator_copy.opf")
if not project_copy.is_file():
    raise FileNotFoundError(project_copy)
osl = Optislang(project_path=project_copy)
try:
    root = osl.application.project.root_system
    for value in (3, 4):
        design = root.get_reference_design()
        design.set_parameter_by_name(name="a", value=value)
        print("missing", root.get_missing_parameters_names(design))
        print("undefined", root.get_undefined_parameters_names(design))
        # 僅在獲授權評估工作流程時執行。
        result = root.evaluate_design(design=design)
        print(value, [(response.name, response.value) for response in result.responses])
finally:
    osl.dispose()
```

官方指南的程式片段與其文字及 RootSystem API 名稱不一致；此處採用 [RootSystem API](https://optislang.docs.pyansys.com/version/stable/api/_autosummary/ansys.optislang.core.nodes.RootSystem.html) 的 `*_names` 方法，仍須核對安裝版本。實務上逐點儲存參數、狀態、響應和錯誤，因官方說明根系統只保留最後一次評估；不能以零值代替失敗點。範例中的兩點不構成有效 DoE，使用者須依目標規劃設計範圍及驗證。

## 建立 Sensitivity 系統與 Calculator 節點

[官方工作流建立文件](https://optislang.docs.pyansys.com/version/stable/user_guide/create_workflow.html) 使用 `create_node` 與 `DesignFlow.RECEIVE_SEND` 建立節點。這僅建立空流程，不註冊參數、不執行設計研究：

```python
from ansys.optislang.core import Optislang
from ansys.optislang.core.nodes import DesignFlow
import ansys.optislang.core.node_types as node_types

osl = Optislang()
try:
    root = osl.application.project.root_system
    sensitivity = root.create_node(type_=node_types.Sensitivity)
    calculator = sensitivity.create_node(
        type_=node_types.CalculatorSet,
        design_flow=DesignFlow.RECEIVE_SEND,
    )
    print(sensitivity.get_name(), calculator.get_name())
finally:
    osl.dispose()
```

再依模型註冊輸入、響應、連線與抽樣設定，先檢查節點和參數；另存到新路徑後才依授權啟動。`run_python_script()` 每次建立新 Python context，跨呼叫不要依賴前次變數；詳見[腳本執行文件](https://optislang.docs.pyansys.com/version/stable/user_guide/run_python.html)。[外部 ProxySolver Sensitivity 範例](https://optislang.docs.pyansys.com/version/dev/examples/gallery_examples/workflow_creation/03_1_proxy_solver_sensitivity.html) 明確要求 optiSLang 25R1 以上，屬 dev 文件，使用前須核對已安裝版本與對應 stable 文件。
