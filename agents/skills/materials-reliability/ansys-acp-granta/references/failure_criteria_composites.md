# ANSYS ACP 複合材料失效準則與鋪層驗證參考

本手冊說明 ANSYS Composite PrepPost (ACP) 的正交異性層合板建模、覆蓋分析（Draping）與主要複合材料失效準則，供建立鋪層模型與判讀安全係數（Reserve Factor / Failure Index）使用。

## 1. 鋪層架構與經典層合板檢核 (CLT)

- **材料主軸定義**：`1` 為纖維縱向、`2` 為纖維橫向（面內）、`3` 為厚度方向。正交異性材料卡需完整定義 `E1, E2, E3`、`G12, G23, G13`、`nu12, nu23, nu13` 與強度極限 `Xt, Xc, Yt, Yc, Zt, Zc, S12, S23, S13`。
- **鋪層對稱性（Symmetric）**：相對於幾何中面鏡像對稱（如 `[0/45/-45/90]s`），使拉彎耦合剛度矩陣 `[B] = 0`，避免固化翹曲與額外彎矩。
- **鋪層平衡性（Balanced）**：除 `0°` 與 `90°` 外，每個 `+θ` 鋪層皆須有同厚度的 `-θ` 鋪層，使面內拉剪耦合項 `A16 = A26 = 0`。
- **10% 準則（航空常見實務）**：`0°`、`+45°`、`-45°`、`90°` 四個方向鋪層比例各自建議 `>= 10%`，防止次要載荷方向出現脆性基體開裂。
- **Draping 覆蓋檢查**：雙曲面零件應啟用 Draping，檢視纖維剪切角（Shear Angle）。一般織物鎖定角（Locking Angle）約 `35°–45°`，超限區域需分割鋪層（Darting / Splicing）。

## 2. 主要複合材料失效準則比較

| 失效準則 | 適用材料 | 能否區分失效模式 | 核心檢核指標與限制 |
| :--- | :--- | :--- | :--- |
| **Max Stress / Max Strain** | UD / 織物 | 可（纖維 / 基體 / 剪力） | 忽略應力分量耦合作用，適合初步篩選 |
| **Tsai-Wu** | UD / 織物 | 否（單一互動多項式） | 含拉壓非對稱項，交互係數 `F12*` 預設 `-0.5`；不適合單獨區分纖維與基體破壞 |
| **Tsai-Hill** | UD | 否 | 假設拉壓強度相同，纖維強化材通常不建議單獨使用 |
| **Hashin (2D/3D)** | UD 碳纖/玻纖 | 可（FT, FC, MT, MC, Delamination） | 常用於漸進損傷模擬（Progressive Damage），需確認基體剪切強度 `S23` |
| **Puck (Action Plane)** | UD 層合板 | 可（FF / IFF Mode A, B, C） | 考量斷裂面摩擦效應，對橫向壓縮與剪力耦合預測準確 |
| **LaRC03 / LaRC04** | 高性能航太 UD | 可（纖維扭曲 Kink Band / 基體） | 針對纖維壓縮微屈曲（Fiber Kinking）提供物理基礎判據 |
| **Face Sheet Wrinkling / Core Shear** | 蜂窩夾芯板 | 可 | 夾芯結構須額外評估面板皺摺與芯材剪切失效 |

## 3. PyAnsys ACP (`ansys.acp.core`) API 關鍵用法

```python
from ansys.acp.core import launch_acp

acp = launch_acp()
model = acp.import_model("plate_setup.acph5")

# 建立 Rosette 與 Oriented Selection Set
rosette = model.create_rosette(name="Rosette_Main", origin=(0.0, 0.0, 0.0))
oss = model.create_oriented_selection_set(
    name="OSS_Skin",
    rosettes=[rosette],
    orientation_point=(0.0, 0.0, 0.0),
    orientation_direction=(0.0, 0.0, 1.0),
)

# 定義 Modeling Group 與 Modeling Ply
mg = model.create_modeling_group(name="MG_Laminate")
for idx, angle in enumerate([0.0, 45.0, -45.0, 90.0]):
    mg.create_modeling_ply(
        name=f"Ply_{idx + 1}",
        ply_material=model.materials["Carbon_Epoxy_UD"],
        oriented_selection_sets=[oss],
        ply_angle=angle,
    )
```

> 註：實際版本屬性名稱請依本機安裝的 `ansys-acp-core` 版本核對。

## 4. 求解後驗收與常見陷阱

- **Inverse Reserve Factor (IRF)**：`IRF < 1.0` 代表未失效（安全係數 `RF = 1 / IRF > 1.0`）。注意區分軟體報表中的 `RF`、`SR` 與 `FI`。
- **層間剝離檢查**：殼單元忽略厚度方向法向應力 `sigma_33`，局部開孔、階梯鋪層（Ply Drop-off）或自由邊緣應轉為實體複材網格（Solid Model）或使用 Submodeling 檢核層間應力。
- **網格收斂**：在鋪層終止（Drop-off）與螺栓孔邊緣至少保留 `>= 2` 層周向加密元素，確認 `IRF` 變化 `< 5%`。
