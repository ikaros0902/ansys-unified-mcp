# ANSYS Rocky DEM 顆粒形狀、接觸力學與破碎模型參考

本手冊說明 ANSYS Rocky DEM 中真實顆粒形狀定義、粒徑分佈（PSD）、接觸力學參數與破碎 / 磨損模型之設定原則。

## 1. 顆粒形狀類型與適用場景

| 形狀類型 | 特徵與自由度 | 適用物料 |
| :--- | :--- | :--- |
| **Sphere（球體）** | 計算最快，需搭配滾動阻力模擬非球形效應 | 鋼珠、玻璃微珠、理想化初步驗證 |
| **Polyhedron（多面體）** | 捕捉真實稜角互鎖（Interlocking）與堆積角 | 礦石、碎石、煤炭、建築骨材、藥片 |
| **Cylinder / Spherocylinder** | 具長徑比（Aspect Ratio），支援方向排列 | 飼料顆粒、膠囊、短桿狀物料 |
| **Fiber（彈性/剛性纖維）** | 可彎曲多段元素，模擬纏繞與架橋 | 紙漿、玻纖、農作物秸稈、生物質 |
| **Custom Shell / Solid CAD** | 匯入 `.stl` 外部真實幾何 | 螺絲、塑膠件、特殊工業零件 |

## 2. 接觸力學與阻尼參數

- **法向力模型**：
  - **Hysteretic Linear Spring**：Rocky 預設高效線性彈簧模型，透過恢復係數 $e$ 控制能量耗散，適合大多數散體工業流程。
  - **Hertzian Spring-Dashpot**：非線性赫茲接觸模型，適合對精確接觸時間與應力峰值敏感之碰撞問題。
- **切向力模型**：`Linear Spring Coulomb Limit` 或 `Mindlin-Deresiewicz`，需區分靜摩擦係數 $\mu_s$ 與動摩擦係數 $\mu_d$（通常 $\mu_s \ge \mu_d$）。
- **黏結力模型（Cohesion）**：針對潮濕粉體或細微顆粒（`< 100 um`），啟用 Linear / JKR / Constant Adhesive Force 模型並透過休止角試驗標定。
- **滾動阻力（Rolling Resistance）**：若將稜角顆粒簡化為球體，建議配置 Type C / Type 3 滾動阻力以修正過度流動性。

## 3. 破碎與壁面磨損模型

- **Ab-T10 破碎模型**：依據比衝擊能量 $E_{\text{cs}}$ 與物料特性參數 $A, b, t_{10}$ 決定破碎機率與子顆粒粒徑分佈（適合顎式/圓錐破碎機、球磨機）。
- **Tavares 破碎模型**：考慮累積損傷（Incremental Breakage），可捕捉反覆低能衝擊造成的疲勞破碎。
- **Archard 磨損模型**：依據切向摩擦功計算邊界三角形網格之累計磨損體積與深度：

  $$V_{\text{wear}} = K \cdot \frac{F_t \cdot \Delta s}{H}$$

## 4. Rayleigh 時間步長估算與穩定性

$$\Delta t_R = \frac{\pi R \sqrt{\rho / G}}{0.1631 \nu + 0.8766}$$

- 其中 $R$ 為最小顆粒半徑、$\rho$ 為密度、$G$ 為剪力模數、$\nu$ 為柏松比。
- **工程縮放實務**：實務常將時間步長取 $\Delta t \le 0.2 \cdot \Delta t_R$；在準靜態堆積問題中，常將楊氏模數適當調降（Softening，如 `1e7–1e8 Pa`）以放大可允許步長，但必須驗證最大重疊量（Overlap）`< 1%` 顆粒直徑。

## 5. `ansys-unified-mcp` 快速驗證

```python
# 使用 MCP 工具進行快速 DEM 掉落堆積預檢
rocky_check_connection()
rocky_solve(
    particle_radius_mm=5.0,
    density_kg_m3=2500.0,
    restitution_coeff=0.5,
    num_particles=250,
    drop_height_m=0.5,
    sim_time_s=1.0,
    dt_s=0.001,
)
```
