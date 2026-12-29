# PyAnsys Math (`ansys-math-core`)

> 來源：`https://math.docs.pyansys.com/version/stable/`

## 1. 專案名稱與適用 ANSYS 版本 / Python 版本相容性

- **專案名稱**：PyAnsys Math（套件名稱 `ansys-math-core`，核心模組 `ansys.math.core.math`）
- **定位**：透過類似 NumPy / SciPy 的介面，在背景呼叫 Ansys Mechanical APDL (MAPDL) 的高效能稀疏線性代數與特徵值求解器（可擴展至數億 DOF，遠超一般 LAPACK 的 ~100,000 DOF 量級）。
- **底層架構**：基於 PyMAPDL 的 `ansys-mapdl-core` (`launch_mapdl()`) 與 gRPC / HTTP/2 連線，支援本機或遠端 MAPDL 實例。
- **適用 ANSYS 版本**：**Ansys 2021 R1 或以上**（不支援 2021 R1 以前版本）。
- **Python 版本相容性**：Python `3.10` 至 `3.13`（Windows、macOS、Linux）。

## 2. 核心依賴套件與安裝指令

- **使用者安裝**：
  ```bash
  pip install ansys-math-core
  ```
- **從 GitHub 安裝**：
  ```bash
  pip install git+https://github.com/ansys/pyansys-math.git
  ```
- **開發者安裝**：
  ```bash
  git clone https://github.com/ansys/pyansys-math.git
  cd pyansys-math
  pip install -e .
  ```
- **核心依賴**：`ansys-mapdl-core`（gRPC 後端）、`numpy`、`scipy`（與 CSR/sparse 矩陣互通）。

## 3. 最小可行程式碼範例 (MWE)

以下範例萃取自官方 Examples（`solve_sparse_matrix.html`）與 User Guide（`arrays.html`）：

```python
import numpy as np
import ansys.math.core.math as pymath
from ansys.mapdl.core.examples import vmfiles

# 啟動 PyAnsys Math（底層自動啟動 MAPDL gRPC server）
mm = pymath.AnsMath()

# 1. NumPy 陣列與 AnsMath 矩陣雙向轉換
a = np.random.random((2, 3))
a_pymath = mm.matrix(a, name="A")
a_python = a_pymath.asarray()
assert (a == a_python).all()

# 2. 從 MAPDL FULL 檔讀取剛性矩陣 K 與負載向量 B 並求解
mm._mapdl.input(vmfiles["vm152"])
fullfile = mm._mapdl.jobname + ".full"

k = mm.stiff(fname=fullfile, name="K")   # AnsMath sparse matrix
b = mm.rhs(fname=fullfile, name="B")     # Load vector

# 轉為 SciPy CSR 稀疏矩陣（可選）
k_scipy = k.asarray()

# 分解與求解 K * x = b
solver = mm.factorize(k)
x = solver.solve(b)

# 驗證殘差 ||K*x - b|| / ||b||
kx = k.dot(x)
kx -= b
print("Residual error:", kx.norm() / b.norm())

# 查看記憶體狀態並釋放物件
mm.status()
mm.free()
mm._mapdl.exit()
```

## 4. 常見 API 呼叫鏈（Class → Method → Input/Output）

| 類別 | 核心方法 / 屬性 | 說明與輸入/輸出 |
| :--- | :--- | :--- |
| `AnsMath(mapdl=None, **kwargs)` | `stiff([dtype, name, fname, asarray])` / `mass(...)` / `damp(...)` / `rhs(...)` | 從 `.full` 檔載入剛性/質量/阻尼矩陣或負載向量 |
| `AnsMath` | `load_matrix_from_file(...)` / `get_vec(...)` | 從既有 `.full` 檔匯入矩陣或向量 |
| `AnsMath` | `matrix(matrix[, name, triu])` / `set_vec(data[, name])` | 將 SciPy 矩陣 / NumPy 陣列 / Python list 傳入 MAPDL 記憶體工作區 |
| `AnsMath` | `ones(...)` / `zeros(...)` / `rand(...)` / `vec(...)` / `mat(...)` | 建立向量或矩陣 |
| `AnsMath` | `add(obj1, obj2)` / `subtract(obj1, obj2)` / `dot(vec_a, vec_b)` / `norm(obj[, order])` | 基本向量與矩陣運算 |
| `AnsMath` | `eigs(nev, k[, m, c, phi, algo, ...])` | 呼叫 MAPDL 特徵值求解器 |
| `AnsMath` | `factorize(mat[, algo, inplace])` | 分解矩陣並回傳 `AnsSolver` |
| `AnsMath` | `mgs(mat[, thresh])` / `svd(mat[, thresh, sig, v])` / `sparse(mat[, thresh])` | Modified Gram-Schmidt、SVD 與稀疏化 |
| `AnsMath` | `status()` / `free([mat])` | 檢視 APDLMATH 參數與記憶體狀態 / 釋放物件 |
| `AnsMathObj(id_, mapdl=None, dtype=ObjType.GEN)` | `axpy(obj, val1, val2)`, `const(value)`, `copy()`, `kron(obj)`, `norm([nrmtype])`, `ones()`, `rand()`, `zeros()` | 所有 AnsMath 物件共用基底類別（`axpy` 執行 `self = val1*obj + val2*self`；`norm` 支援 `'nrm1'` / `'nrm2'` / `'nrminf'`） |
| `AnsMat(id_, mapdl, type_=ObjType.DMAT)` | `asarray([dtype])`, `dot(obj)`, `axpy(obj, val1, val2)`, `kron(obj)`, `norm([nrmtype])`, `sym()`, `copy()`, `T`, `nrow`, `ncol`, `shape`, `size` | 矩陣物件操作（`asarray()` 轉 NumPy / SciPy CSR；支援 `+`, `-`, `+=`, `-=`, `*=`, `/=`） |
| `AnsVec(id_, mapdl, dtype=np.float64, init=None)` | `asarray([dtype])`, `dot(vec)`, `axpy(...)`, `kron(...)`, `norm(...)`, `copy()`, `size` | 向量物件操作（支援 `+`, `-`, `+=`, `-=`, `*=`, `/=` in-place 運算） |
| `AnsSolver(id_, mapdl=None, dtype=ObjType.GEN)` | `factorize(mat[, algo, inplace])`, `solve(b[, x])` | 稀疏/稠密線性系統分解與求解器 |

## 5. 限制、已知坑點或與 IronPython/ACT 的差異

- **安全連線警告**：官方範例執行輸出顯示 `UserWarning: Starting gRPC client without TLS on 127.0.0.1:21000. This is INSECURE. Consider using a secure connection.`。生產或遠端環境需注意 TLS 配置。
- **文件註記的未支援操作**：`AnsMath` docstring 明確寫著 `Multiply matrices (not yet available)`（部分矩陣乘法 API 尚未全面實作）。
- **SciPy CSR 雙向互通細節**：`k.asarray()` 回傳 SciPy CSR 矩陣（可存取 `.data`, `.indices`, `.indptr`）；透過 `mm.matrix(pk, "my_mat", triu=True)` 傳回 MAPDL 時，會建立 `SMAT` 指標與三個獨立 `VEC`（`MY_MAT_DATA`、`MY_MAT_IND`、`MY_MAT_PTR`），且 Python 物件 `.id` 對應 APDLMATH 內部參數名。
- **直接套用 NumPy 函式的效能成本**：如 `np.max(apdl_mat)` 雖可執行，但底層會先將矩陣複製回本機 Python 記憶體；官方建議優先使用 PyAnsys Math 內建運算（如 `+`, `*`, `dot`, in-place `+=`, `*=`）。
- **手動記憶體管理**：APDLMATH 物件駐留於 MAPDL 記憶體工作區（`mm.status()` 可檢視），迴圈批次運算後建議顯式呼叫 `mm.free()` 避免記憶體累積。
- **屬性文件細節差異**：在官方 `AnsMat` API 頁面中，`ncol` 說明文字寫成 "Number of rows in the matrix"、`nrow` 寫成 "Number of columns in the matrix"（疑似官方 docstring 對調筆誤，實務上建議以 `shape` 確認維度）。
- **官方範例實測要點**（`ansys-math_vs_scipy.html` / `eigen_solve.html` / `solve_dense_matrix.html` / `use_numpy_arrays.html`）：
  - **特徵值問題殘差與效能（wing model，10 modes）**：PyAnsys Math `mm.eigs(nev, k, M, phi=A, fmin=1.0)` 耗時 `0.48s`、殘差 `7.1e-9–2.1e-7`；SciPy `eigsh(A=pK, M=pm, k=10, sigma=1, which="LA")`（須先以 `pK = pk + pk.T - diags(pk.diagonal())` 補對稱）耗時 `2.22s`，PyAnsys Math **快 4.63×** 且精度高數個數量級。`vm153`（63×63）`mm.eigs` 僅需 `0.039s`，殘差達 `2.4e-11–2.5e-9`。
  - **稠密矩陣線性系統（1000×1000）**：`mm.factorize(a)` 會 **in-place 修改矩陣**，若後續要給 NumPy 對比須先呼叫 `a.asarray()` 複製；實測小規模稠密解 `PyAnsys Math` `0.047s` vs `NumPy npl.solve` `0.025s`（小型稠密矩陣因 gRPC/通訊開銷反而不如本機 NumPy）。
  - **NumPy 陣列雙向交換**（需 **Ansys 2021 R2+**）：`apdl_vec.asarray()` 回傳**獨立複本**（修改不回寫）；`mm.set_vec(pv, "NewVec")` + `mm.vec(name="NewVec")` 推回向量；`mm.matrix(np_rand)` 回傳隨機命名矩陣（可用 `.id` 查詢名稱）。
- **與 IronPython/ACT 的差異**：PyAnsys Math 依賴 `ansys-mapdl-core`、NumPy、SciPy 與 gRPC，只能運行於 CPython `3.10–3.13`；無法直接在 Mechanical IronPython 2.7 / ACT 內部匯入。

## 6. 尚未深入的子連結清單（`[待爬]`）與已追蹤連結狀態表

### 已追蹤連結狀態表

| URL | 標籤 | 狀態 |
| :--- | :--- | :--- |
| `https://math.docs.pyansys.com/version/stable/` | Home (PyAnsys Math) | `[已讀]` |
| `https://math.docs.pyansys.com/version/stable/getting_started/index.html` | Getting started | `[已讀]` |
| `https://math.docs.pyansys.com/version/stable/user_guide/index.html` | User guide | `[已讀]` |
| `https://math.docs.pyansys.com/version/stable/user_guide/arrays.html` | Handling arrays between PyAnsys Math and Python | `[已讀]` |
| `https://math.docs.pyansys.com/version/stable/api/index.html` | API reference | `[已讀]` |
| `https://math.docs.pyansys.com/version/stable/api/_autosummary/ansys.math.core.math.AnsMath.html` | API: `AnsMath` | `[已讀]` |
| `https://math.docs.pyansys.com/version/stable/api/_autosummary/ansys.math.core.math.AnsMat.html` | API: `AnsMat` | `[已讀]` |
| `https://math.docs.pyansys.com/version/stable/api/_autosummary/ansys.math.core.math.AnsVec.html` | API: `AnsVec` | `[已讀]` |
| `https://math.docs.pyansys.com/version/stable/api/_autosummary/ansys.math.core.math.AnsSolver.html` | API: `AnsSolver` | `[已讀]` |
| `https://math.docs.pyansys.com/version/stable/examples/index.html` | Examples | `[已讀]` |
| `https://math.docs.pyansys.com/version/stable/examples/solve_sparse_matrix.html` | Example: Perform sparse factorization and solve operations | `[已讀]` |
| `https://math.docs.pyansys.com/version/stable/api/_autosummary/ansys.math.core.math.AnsMathObj.html` | API: `AnsMathObj` | `[已讀]` |
| `https://math.docs.pyansys.com/version/stable/examples/basic_operations.html` | Example: PyAnsys Math basic operations | `[已讀]` |
| `https://math.docs.pyansys.com/version/stable/examples/scipy_sparse_matrix.html` | Example: AnsMath sparse matrices and SciPy sparse matrices | `[已讀]` |
| `https://math.docs.pyansys.com/version/stable/examples/ansys-math_vs_scipy.html` | Example: Compute Eigenvalues using PyAnsys Math and SciPy | `[已讀]` |
| `https://math.docs.pyansys.com/version/stable/examples/eigen_solve.html` | Example: Use PyAnsys Math to solve eigenproblems | `[已讀]` |
| `https://math.docs.pyansys.com/version/stable/examples/solve_dense_matrix.html` | Example: Use PyAnsys Math to solve a dense matrix linear system | `[已讀]` |
| `https://math.docs.pyansys.com/version/stable/examples/use_numpy_arrays.html` | Example: Manipulate AnsMath vectors or dense matrices as NumPy arrays | `[已讀]` |
| `https://math.docs.pyansys.com/version/stable/contributing.html` | Contribute | `[略過-非核心]` |
| `https://math.docs.pyansys.com/version/stable/changelog.html` | Release notes | `[略過-非核心]` |
| `https://github.com/ansys/pyansys-math` | GitHub | `[略過-非核心]` |

### 尚未深入的子連結清單

- （已全部清零，無剩餘 `[待爬]` 項目）
