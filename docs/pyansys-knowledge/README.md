# PyAnsys Phase 2–3 全量結構化知識庫索引（48 / 48 專案）

- **建置日期**：2026-12-28
- **上游索引**：[PYANSYS_PROJECTS_PHASE1_INDEX.md](../architecture/PYANSYS_PROJECTS_PHASE1_INDEX.md)（48 個官方專案）
- **涵蓋範圍**：**48 / 48** 個 PyAnsys 官方子專案（9 大目錄分類全量完備）
- **本地交叉來源**：`D:\ANSYS_DOC`（`API reference — PyDYNA.html`、`Ansys_Scripting_in_Mechanical_Guide.md`、`Ansys_Mechanical_Users_Guide.md`、`LS-DYNA_Users_Guide.md`、`SpaceClaim_Documentation.md`、`Ansys_Mesh_課程心得.docx`、`optiSLang_Customization_API_and_Remote_Control.md`、`optiSLang_Whats_New.md`、`optiSLang_Users_Guide.md`）
- **品質邊界**：每檔嚴格包含 6 節結構（版本相容性、依賴與安裝指令、MWE、常見 API 呼叫鏈、限制/坑點/與 IronPython/ACT 差異、`[已讀]`/`[略過-非核心]`/`[讀取失敗]` 狀態表），全數透過 Windows `curl.exe -sL` / `Invoke-WebRequest`（Schannel 系統憑證庫）實抓核實，零腦補。

---

## 全量覆蓋與稽核統計（48 / 48 清零完成）

| 目錄分類 | 檔案數 | `[已讀]` | `[略過-非核心]` | `[讀取失敗]` | 殘留 `[待爬]` URL |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `mechanical-structural/` | 11 | 216 | 21 | 0 | **0** |
| `electronics-em/` | 11 | 119 | 18 | 0 | **0** |
| `fluids-cfd/` | 8 | 94 | 20 | 0 | **0** |
| `system-optimization-multiphysics/` | 5 | 101 | 14 | 0 | **0** |
| `core-platform/` | 5 | 86 | 7 | 0 | **0** |
| `materials-acoustics-embedded/` | 3 | 39 | 5 | 0 | **0** |
| `geometry-meshing/` | 2 | 48 | 14 | 1¹ | **0** |
| `optics-photonics/` | 2 | 26 | 5 | 0 | **0** |
| `ai/` | 1 | 16 | 9 | 0 | **0** |
| **總計** | **48 / 48** | **745** | **113** | **1** | **0** |

> ¹ 唯一 `[讀取失敗]` 為 `PyAnsys Geometry` `examples/05_tools/` 目錄頁本身 HTTP 404，已改讀其底下 4 個實際工具頁並全數 `[已讀]`。  
> 既有程式碼零改動驗證：`git diff --exit-code` = `0`、`git diff --cached --exit-code` = `0`。

---

## 全部 48 個子專案索引

### 1. Mechanical / Structural（11 項）
- [pymechanical.md](mechanical-structural/pymechanical.md) (`✨ MCP`)、[pymapdl.md](mechanical-structural/pymapdl.md) (`✨ MCP`)、[pydyna.md](mechanical-structural/pydyna.md)、[pydpf-core.md](mechanical-structural/pydpf-core.md)、[pydpf-post.md](mechanical-structural/pydpf-post.md)、[pydpf-composites.md](mechanical-structural/pydpf-composites.md)
- [pyacp.md](mechanical-structural/pyacp.md)、[pyadditive.md](mechanical-structural/pyadditive.md)、[pyansys-math.md](mechanical-structural/pyansys-math.md)、[pymapdl-reader.md](mechanical-structural/pymapdl-reader.md)、[pyresultexplorer.md](mechanical-structural/pyresultexplorer.md)

### 2. Electronics / EM（11 項）
- [pyaedt.md](electronics-em/pyaedt.md) (`✨ MCP`)、[pymotorcad.md](electronics-em/pymotorcad.md)、[pyedb.md](electronics-em/pyedb.md)、[pyedb-core.md](electronics-em/pyedb-core.md)（另納入獨立文件站 `edb.core.docs.pyansys.com`）、[pysherlock.md](electronics-em/pysherlock.md)、[pyconceptev.md](electronics-em/pyconceptev.md)
- Toolkits：[pyaedt-antenna-toolkit.md](electronics-em/pyaedt-antenna-toolkit.md)、[pyaedt-common-toolkit.md](electronics-em/pyaedt-common-toolkit.md)、[magnet-segmentation-toolkit.md](electronics-em/magnet-segmentation-toolkit.md)、[electronic-transformer-toolkit.md](electronics-em/electronic-transformer-toolkit.md)、[radar-explorer-toolkit.md](electronics-em/radar-explorer-toolkit.md)

### 3. Fluids / CFD（8 項）
- [pyfluent.md](fluids-cfd/pyfluent.md) (`✨ MCP`)、[pyfluent-visualization.md](fluids-cfd/pyfluent-visualization.md)、[pycfx.md](fluids-cfd/pycfx.md)、[pyrocky.md](fluids-cfd/pyrocky.md)
- [pyturbogrid.md](fluids-cfd/pyturbogrid.md)、[pychemkin.md](fluids-cfd/pychemkin.md)、[pyensight.md](fluids-cfd/pyensight.md)、[pydynamicreporting.md](fluids-cfd/pydynamicreporting.md)

### 4. Geometry & Meshing（2 項）
- [pyansys-geometry.md](geometry-meshing/pyansys-geometry.md) (`✨ MCP`)、[pyprimemesh.md](geometry-meshing/pyprimemesh.md)

### 5. Core / Platform Infrastructure（5 項）
- [pyworkbench.md](core-platform/pyworkbench.md)、[pyhps.md](core-platform/pyhps.md) (`✨ MCP`)、[pyhps-data-transfer.md](core-platform/pyhps-data-transfer.md)、[pypim.md](core-platform/pypim.md)、[pysam-sysml2.md](core-platform/pysam-sysml2.md)

### 6. System / Optimization & Multiphysics（5 項）
- [pyoptislang.md](system-optimization-multiphysics/pyoptislang.md)、[pymodelcenter.md](system-optimization-multiphysics/pymodelcenter.md)、[pysystemcoupling.md](system-optimization-multiphysics/pysystemcoupling.md)、[pytwin.md](system-optimization-multiphysics/pytwin.md)、[pystk.md](system-optimization-multiphysics/pystk.md)

### 7. Optics / Photonics（2 項）
- [pylumerical.md](optics-photonics/pylumerical.md) (`✨ MCP`)、[pyspeos.md](optics-photonics/pyspeos.md)

### 8. Materials / Acoustics / Embedded（3 項）
- [pygranta.md](materials-acoustics-embedded/pygranta.md)、[pyansys-sound.md](materials-acoustics-embedded/pyansys-sound.md)、[pyscadeone.md](materials-acoustics-embedded/pyscadeone.md)

### 9. AI（1 項）
- [pysimai.md](ai/pysimai.md)
