# Changelog

All notable changes to the **ANSYS Unified MCP Server** project are documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased] - 2026-12-18

### Added
- Session safety: per-endpoint leases, `validate_timeout()`, split thread pools (`probe` 4 workers, `solve` 8 workers), and `SentinelQueue` job persistence in SQLite (`core/sentinel/job_store.py`).
- Runtime guards: `ScriptGuard` (AST checks), `PermissionGate` (read-only `lmutil lmstat` allowlist, `.env` block), `DataSanitizer` wired into the response envelope, and `validate_cae_path()`.
- Deployment: `scripts/deploy/build_wheelhouse.ps1`, `setup.ps1 -OfflineWheelDir`, rotating file log (`LOG_LEVEL`, `LOG_DIR`, `LOG_MAX_BYTES`), single-source version via `importlib.metadata`.
- Quality gates: executable BDD specs (`tests/features/`), `.github/workflows/ci.yml` (`uv lock --check`), `.pre-commit-config.yaml`, `pyright` (basic mode), fresh-clone readiness tests.
- RAG: `api_get(include_docs=False)`, synonym table, short-token prefix search, `validate_script` composite products and stdlib exclusion.

### Changed
- Python requirement is now `>=3.12` (was `>=3.10`). `uv.lock` regenerated; `sklearn` excluded through `[tool.uv]`.
- Tool count: 223 canonical tools, 288 with legacy aliases (was 216 / 279).
- `api_path` warm query: about 4-10 ms (was about 1,137 ms) after B-tree indexes and bidirectional integer BFS. `APIKB_INDEX_VERSION` is now `"3"`; the database rebuilds on first use.
- Dual-track results state `execution_mode` and `result_source`; `force_benchmark` defaults to `False`.
- Split large modules (`geometry/call_dispatch.py`, `workbench/tools.py`, `mechanical/solution_ops.py`, `data_sanitizer.py`, and others); no source file exceeds 850 lines.
- `shared.py` uses `ToolCatalog` and `AliasRoutingMiddleware` instead of patching FastMCP methods.
- All 186 tool docstrings follow ASD-STE100 with Google-style `Args:`.

### Fixed
- `geometry_status` no longer takes the session lock; `geometry_launch` handshake uses `connect_timeout`; `geometry_run_script` returns the SpaceClaim traceback.
- `icepak_solve` argument mismatch, ACT plugin UTF-8 writes, `fluent_load_udf` false success, and hardcoded Fluent metrics.
- `uv sync --frozen --extra standard` failure on a fresh clone.

### Security & Privacy
- `docs/api_inventory/` is no longer tracked (local copies stay on disk, ignored by Git). Internal UNC paths removed from plugin scripts.

---

## [3.0.0] - 2026-11-10

### 🚀 Added
- **Multi-Version ANSYS Detection & Dynamic Switching**:
  - `discover_installed_versions()` in `config.py` scans 5 sources (environment variables `AWP_ROOT*`, registry, install parents, standard disk locations) across v202 to v261+.
  - `set_active_version(version)` function and MCP tool `ans_set_active_version(version)` to dynamically switch active ANSYS releases at runtime without restarting the MCP server.
  - `ans_list_installed_versions()` MCP tool to list all detected releases and component executables on the host.
- **Cross-Process Shared Registry**:
  - `resolve_shared_registry_dir()` in `core/paths.py` unifying IPC queue to `%LOCALAPPDATA%\ansys-unified-mcp\queue\registry`, solving the registration disconnect when Mechanical/Workbench is launched from the Windows Start menu.
- **Resident Core Diagnostics**:
  - Registered `check_ansys_installation`, `ans_list_installed_versions`, and `ans_set_active_version` as common tools in `visibility.py`, keeping them accessible across all domain profiles.
- **BDD & Canary Test Guardrails**:
  - Added Rule M01, M02, and M03 to `docs/testing/BUSINESS_RULES.md`.
  - Added automated test suite `tests/unit/test_multi_version_and_readiness.py` covering multi-version switching, ASD-STE100 instruction constraints, and clean environment rules.
- **One-Click Setup Profile Parameter**:
  - Added `-InstallProfile standard/all/minimal` and `-AnsysVersion` parameters to `scripts/maintenance/setup.ps1`.
  - Added automatic `.env` creation, ACT extension deployment, and end-of-setup Doctor self-test.
  - Added portable client config template `mcp_config.example.json`.

### ⚡ Changed
- **ASD-STE100 Server Instructions**:
  - Rewrote FastMCP `INSTRUCTIONS` in `src/ansys_unified_mcp/shared.py` according to ASD-STE100 strict rules (active voice, sentences <= 20 words, zero semicolons, explicit modality).
- **PyAnsys Launcher Version Binding**:
  - Updated `MechanicalController.launch()` and `FluentController.launch()` to strictly bind to the active version's executable, preventing PyAnsys from defaulting to the highest installed release when multiple versions are present.
- **Python Compatibility**:
  - Relaxed Python requirement in `pyproject.toml` from `>=3.12` to `>=3.10` to align with official PyAnsys support (3.10 ~ 3.13) and deployment documentation.
- **ISO 24495-1 Documentation Overhaul**:
  - Completely restructured `README.md`, `DEPLOYMENT_SOP.md`, `MCP_TOOL_SCOPING_GUIDE.md`, and `.env.example` using ISO 24495-1 plain language principles (conclusion first, action-oriented instructions, updated tool counts).

### 🔒 Security & Privacy
- **Local Path Sanitization**:
  - Removed all hardcoded absolute local paths (`F:/Ming_python/...`) across 38 tracked files in `docs/api_inventory/`, `docs/knowledge_dictionary/`, and skill documentation.
- **ACT Extension Compatibility**:
  - Normalized `WorkbenchMCP.xml` version attribute to `version="1" minorversion="0"` for cross-release compatibility.
