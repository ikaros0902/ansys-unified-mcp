# -*- coding: utf-8 -*-
"""ANSYS Unified MCP 輕量離線 CLI 子命令入口。

設計原則：
- 僅依賴 Python 標準庫 argparse，不觸發 MCP stdio 伺服器初始化或 .runtime/logs 副作用。
- 直接呼叫底層既有的 service / analytics 函式，不與 MCP 工具層重複實作。
- 所有子命令支援 `--json` 標準信封輸出 `{"ok": bool, ...}`。
- 缺少預建 SQLite 索引時回傳確定性 Exit Code `3` 與 `error_code: "INDEX_NOT_BUILT"`。
- 無效子命令或參數錯誤回傳 Exit Code `2`。
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys
from typing import Any, Sequence

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_INVALID_ARGS = 2
EXIT_INDEX_NOT_BUILT = 3


class _StructuredArgumentParser(argparse.ArgumentParser):
    """將 argparse 參數錯誤轉為可攔截的例外，便於 --json 模式輸出結構化錯誤。"""

    def __init__(self, *args: Any, json_mode: bool = False, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._json_mode = json_mode

    def error(self, message: str) -> None:  # type: ignore[override]
        if self._json_mode:
            raise _CLIArgumentError(message)
        super().error(message)


class _CLIArgumentError(Exception):
    """結構化 CLI 參數錯誤。"""


def _emit(payload: dict[str, Any], *, json_mode: bool) -> None:
    if json_mode:
        sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    else:
        if payload.get("ok"):
            sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
        else:
            err = payload.get("error") or payload.get("error_code") or "Command failed"
            sys.stderr.write(f"ERROR: {err}\n")


def _handle_serve(args: argparse.Namespace) -> int:
    from ansys_unified_mcp.__main__ import run_mcp_server

    run_mcp_server(profile=args.profile)
    return EXIT_OK


def _handle_docs_index(args: argparse.Namespace) -> int:
    from ansys_unified_mcp.analytics.docsearch import config as doc_cfg

    index_path = Path(doc_cfg.INDEX_PATH)

    if args.rebuild:
        from ansys_unified_mcp.analytics.docsearch import index as docs_idx

        result = docs_idx.build_index()
        payload = {"ok": True, "action": "rebuild", **result}
        _emit(payload, json_mode=args.json)
        return EXIT_OK

    if args.query is not None:
        if not index_path.is_file():
            _emit(
                {
                    "ok": False,
                    "error_code": "INDEX_NOT_BUILT",
                    "error": f"Docs index not found: {index_path}",
                    "index_path": str(index_path),
                },
                json_mode=args.json,
            )
            return EXIT_INDEX_NOT_BUILT

        from ansys_unified_mcp.analytics.docsearch import index as docs_idx

        result = docs_idx.search(
            args.query,
            product=args.product or None,
        )
        ok = bool(result.get("ok", True))
        payload = {"ok": ok, "action": "query", **result}
        _emit(payload, json_mode=args.json)
        return EXIT_OK if ok else EXIT_ERROR

    # 預設或明確 --check：僅檢查索引檔是否存在
    if not index_path.is_file():
        _emit(
            {
                "ok": False,
                "error_code": "INDEX_NOT_BUILT",
                "error": f"Docs index not found: {index_path}",
                "index_path": str(index_path),
            },
            json_mode=args.json,
        )
        return EXIT_INDEX_NOT_BUILT

    _emit(
        {
            "ok": True,
            "action": "check",
            "index_path": str(index_path),
            "size_bytes": index_path.stat().st_size,
        },
        json_mode=args.json,
    )
    return EXIT_OK


def _has_federated_subgraphs() -> bool:
    from ansys_unified_mcp.analytics.apikb import federated_pool

    sub_dir = Path(federated_pool.DEFAULT_SUBGRAPHS_DIR)
    return sub_dir.is_dir() and any(sub_dir.glob("*.sqlite"))


def _handle_apikb_query(args: argparse.Namespace) -> int:
    from ansys_unified_mcp.analytics.apikb import config as apikb_cfg

    if args.symbol is not None:
        db_path = Path(apikb_cfg.DB_PATH)
        if not db_path.is_file():
            _emit(
                {
                    "ok": False,
                    "error_code": "INDEX_NOT_BUILT",
                    "error": f"API KB index not found: {db_path}",
                    "index_path": str(db_path),
                },
                json_mode=args.json,
            )
            return EXIT_INDEX_NOT_BUILT

        from ansys_unified_mcp.analytics.apikb import query as kb_query

        detail = kb_query.get(
            fqname=args.symbol,
            product=args.domain or None,
        )
        if detail:
            _emit(
                {"ok": True, "mode": "symbol", "symbol": detail},
                json_mode=args.json,
            )
            return EXIT_OK

        hits = kb_query.search(
            query=args.symbol,
            product=args.domain or None,
        )
        _emit(
            {
                "ok": True,
                "mode": "symbol_search",
                "query": args.symbol,
                "count": len(hits),
                "results": hits,
            },
            json_mode=args.json,
        )
        return EXIT_OK

    # --path <from_uid>:<to_uid>
    raw_path = str(args.path or "").strip()
    parts = raw_path.split(":")
    if len(parts) != 2:
        _emit(
            {
                "ok": False,
                "error_code": "INVALID_ARGUMENTS",
                "error": f"Invalid --path format '{raw_path}'. Expected '<from_uid>:<to_uid>'.",
            },
            json_mode=args.json,
        )
        return EXIT_INVALID_ARGS

    try:
        from_uid = int(parts[0].strip())
        to_uid = int(parts[1].strip())
    except ValueError:
        _emit(
            {
                "ok": False,
                "error_code": "INVALID_ARGUMENTS",
                "error": f"Invalid UID integers in --path '{raw_path}'.",
            },
            json_mode=args.json,
        )
        return EXIT_INVALID_ARGS

    if not _has_federated_subgraphs():
        from ansys_unified_mcp.analytics.apikb import federated_pool

        sub_dir = Path(federated_pool.DEFAULT_SUBGRAPHS_DIR)
        _emit(
            {
                "ok": False,
                "error_code": "INDEX_NOT_BUILT",
                "error": f"Federated API subgraphs not found: {sub_dir}",
                "index_path": str(sub_dir),
            },
            json_mode=args.json,
        )
        return EXIT_INDEX_NOT_BUILT

    from ansys_unified_mcp.analytics.apikb import federated_query as fed_query

    paths = fed_query.query_api_path(from_uid=from_uid, to_uid=to_uid)
    _emit(
        {
            "ok": True,
            "mode": "path",
            "from_uid": from_uid,
            "to_uid": to_uid,
            "count": len(paths),
            "paths": paths,
        },
        json_mode=args.json,
    )
    return EXIT_OK


def _handle_batch_wb(args: argparse.Namespace) -> int:
    spec_path = Path(args.spec)
    if not spec_path.is_file():
        _emit(
            {
                "ok": False,
                "error_code": "SPEC_NOT_FOUND",
                "error": f"Spec file not found: {spec_path}",
            },
            json_mode=args.json,
        )
        return EXIT_ERROR

    try:
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
    except Exception as exc:
        _emit(
            {
                "ok": False,
                "error_code": "INVALID_SPEC",
                "error": f"Failed to parse spec JSON: {exc}",
            },
            json_mode=args.json,
        )
        return EXIT_INVALID_ARGS

    if not isinstance(spec, dict):
        _emit(
            {
                "ok": False,
                "error_code": "INVALID_SPEC",
                "error": "Spec JSON root must be an object.",
            },
            json_mode=args.json,
        )
        return EXIT_INVALID_ARGS

    from ansys_unified_mcp.bridges import transport as _transport
    from ansys_unified_mcp.products.workbench import journal_templates

    if args.action == "generate-wbjn":
        analysis_type = str(spec.get("analysis_type") or "static_structural")
        project_dir = Path(str(spec.get("project_dir") or spec_path.parent))
        project_name = str(
            spec.get("project_name") or _transport.default_project_name(analysis_type)
        )
        geometry_file = str(spec.get("geometry_file") or "")
        refresh_model = bool(spec.get("refresh_model", False))
        template_name = str(spec.get("template_name") or "")
        solver = str(spec.get("solver") or "")

        try:
            candidates = _transport.analysis_candidates(
                analysis_type, template_name, solver
            )
        except ValueError as exc:
            _emit(
                {
                    "ok": False,
                    "error_code": "INVALID_SPEC",
                    "error": str(exc),
                },
                json_mode=args.json,
            )
            return EXIT_INVALID_ARGS

        key = _transport.analysis_key(analysis_type)
        project_file = project_dir / f"{project_name}.wbpj"
        log_file = project_dir / f"{project_name}_create_{key}.log"
        marker = str(spec.get("marker") or "ANSYS_WORKBENCH_MCP_DONE")

        wbjn_text = journal_templates.build_create_analysis_system_journal(
            analysis_key=key,
            candidates=candidates,
            geometry_file=geometry_file,
            refresh_model=refresh_model,
            project_file=project_file,
            log_file=log_file,
            marker=marker,
        )

        out_path_str: str | None = None
        if args.out:
            out_path = Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(wbjn_text, encoding="utf-8")
            out_path_str = str(out_path)

        payload: dict[str, Any] = {
            "ok": True,
            "action": "generate-wbjn",
            "analysis_type": key,
            "project_file": str(project_file),
            "out_path": out_path_str,
            "journal_chars": len(wbjn_text),
        }
        if not out_path_str:
            payload["journal"] = wbjn_text
        _emit(payload, json_mode=args.json)
        return EXIT_OK

    # validate-wbjn
    journal_path_raw = spec.get("journal_path") or args.out
    errors: list[str] = []
    if journal_path_raw:
        jp = Path(str(journal_path_raw))
        if not jp.is_file():
            errors.append(f"Journal file not found: {jp}")
            text = ""
        else:
            text = jp.read_text(encoding="utf-8", errors="replace")
    else:
        text = str(spec.get("journal") or "")

    if not text.strip():
        errors.append("Journal content is empty.")
    else:
        try:
            compile(text, "<wbjn>", "exec")
        except SyntaxError as exc:
            errors.append(f"Python syntax error at line {exc.lineno}: {exc.msg}")
        if any(ord(ch) > 127 for ch in text):
            errors.append("Journal contains non-ASCII characters.")

    ok = not errors
    _emit(
        {
            "ok": ok,
            "action": "validate-wbjn",
            "valid": ok,
            "errors": errors,
        },
        json_mode=args.json,
    )
    return EXIT_OK if ok else EXIT_ERROR


def _load_sound_input(input_path: Path) -> dict[str, Any]:
    suffix = input_path.suffix.lower()
    if suffix == ".json":
        data = json.loads(input_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Sound input JSON root must be an object.")
        return data

    if suffix == ".csv":
        samples: list[float] = []
        sampling_rate = 48000.0
        field_type = "free"
        with input_path.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames:
                for row in reader:
                    val = (
                        row.get("pressure")
                        or row.get("sample")
                        or row.get("value")
                        or row.get("pa")
                    )
                    if val is not None and str(val).strip() != "":
                        samples.append(float(val))
                    if row.get("sampling_rate"):
                        sampling_rate = float(row["sampling_rate"])
                    if row.get("field_type"):
                        field_type = str(row["field_type"]).strip().lower()
            else:
                fh.seek(0)
                for line in fh:
                    stripped = line.strip()
                    if stripped:
                        samples.append(float(stripped.split(",")[0]))
        return {
            "signal": samples,
            "sampling_rate": sampling_rate,
            "field_type": field_type,
        }

    raise ValueError(f"Unsupported input format '{suffix}'. Use .json or .csv.")


def _handle_sound_calc(args: argparse.Namespace) -> int:
    input_path = Path(args.input)
    if not input_path.is_file():
        _emit(
            {
                "ok": False,
                "error_code": "INPUT_NOT_FOUND",
                "error": f"Input file not found: {input_path}",
            },
            json_mode=args.json,
        )
        return EXIT_ERROR

    try:
        data = _load_sound_input(input_path)
    except Exception as exc:
        _emit(
            {
                "ok": False,
                "error_code": "INVALID_INPUT",
                "error": str(exc),
            },
            json_mode=args.json,
        )
        return EXIT_INVALID_ARGS

    field_type = str(data.get("field_type", "free")).strip().lower()
    if field_type not in ("free", "diffuse"):
        _emit(
            {
                "ok": False,
                "error_code": "INVALID_INPUT",
                "error": "field_type must be 'free' or 'diffuse'.",
            },
            json_mode=args.json,
        )
        return EXIT_INVALID_ARGS

    from ansys_unified_mcp.benchmarks.sound_acoustics_engine import (
        DIN45692SharpnessEngine,
        ZwickerLoudnessEngine,
    )

    frequency = data.get("frequency")
    spl_db = data.get("spl_db")
    signal = data.get("signal")
    sampling_rate = float(data.get("sampling_rate", 48000.0))

    if args.metric == "zwicker-loudness":
        if frequency is not None:
            if spl_db is None:
                _emit(
                    {
                        "ok": False,
                        "error_code": "INVALID_INPUT",
                        "error": "Provide spl_db when frequency is specified.",
                    },
                    json_mode=args.json,
                )
                return EXIT_INVALID_ARGS
            res = ZwickerLoudnessEngine.compute_pure_tone_loudness(
                frequency=float(frequency),
                spl_db=float(spl_db),
                field_type=field_type,
            )
        elif signal:
            res = ZwickerLoudnessEngine.compute_signal_loudness(
                signal_data=signal,
                fs=sampling_rate,
                field_type=field_type,
            )
        else:
            _emit(
                {
                    "ok": False,
                    "error_code": "INVALID_INPUT",
                    "error": "Provide either frequency/spl_db or signal.",
                },
                json_mode=args.json,
            )
            return EXIT_INVALID_ARGS

        _emit(
            {
                "ok": True,
                "metric": args.metric,
                "loudness_sone": res.loudness_sone,
                "loudness_level_phon": res.loudness_level_phon,
                "field_type": res.field_type,
                "execution_mode": "benchmark_fallback",
            },
            json_mode=args.json,
        )
        return EXIT_OK

    # sharpness
    if frequency is not None:
        if spl_db is None:
            _emit(
                {
                    "ok": False,
                    "error_code": "INVALID_INPUT",
                    "error": "Provide spl_db when frequency is specified.",
                },
                json_mode=args.json,
            )
            return EXIT_INVALID_ARGS
        res = DIN45692SharpnessEngine.compute_from_pure_tone(
            frequency=float(frequency),
            spl_db=float(spl_db),
            field_type=field_type,
        )
    elif signal:
        res = DIN45692SharpnessEngine.compute_from_signal(
            signal_data=signal,
            fs=sampling_rate,
            field_type=field_type,
        )
    else:
        _emit(
            {
                "ok": False,
                "error_code": "INVALID_INPUT",
                "error": "Provide either frequency/spl_db or signal.",
            },
            json_mode=args.json,
        )
        return EXIT_INVALID_ARGS

    _emit(
        {
            "ok": True,
            "metric": args.metric,
            "sharpness_acum": res.sharpness_acum,
            "loudness_sone": res.loudness_sone,
            "method": res.method,
            "execution_mode": "benchmark_fallback",
        },
        json_mode=args.json,
    )
    return EXIT_OK


EXIT_PARAMS_ERROR = 4

_DETERMINISTIC_WORKFLOWS = ("box-array",)


def _det_fail(args: argparse.Namespace, code: str, message: str, exit_code: int) -> int:
    _emit({"ok": False, "error_code": code, "error": message}, json_mode=args.json)
    return exit_code


def _handle_run_deterministic(args: argparse.Namespace) -> int:
    """Run a pre-validated deterministic workflow. No FastMCP, no LLM call."""
    workflow = str(args.workflow or "").strip()
    if workflow not in _DETERMINISTIC_WORKFLOWS:
        return _det_fail(
            args, "UNKNOWN_WORKFLOW",
            f"Unknown workflow '{workflow}'. Available: {', '.join(_DETERMINISTIC_WORKFLOWS)}",
            EXIT_INVALID_ARGS,
        )
    params_path = Path(args.params_json)
    if not params_path.is_file():
        return _det_fail(
            args, "PARAMS_FILE_NOT_FOUND",
            f"Params file not found: {params_path}", EXIT_PARAMS_ERROR,
        )
    try:
        params = json.loads(params_path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        return _det_fail(
            args, "PARAMS_NOT_JSON", f"Params file is not valid JSON: {exc}", EXIT_PARAMS_ERROR,
        )
    if not isinstance(params, dict):
        return _det_fail(
            args, "PARAMS_NOT_JSON", "Params JSON root must be an object.", EXIT_PARAMS_ERROR,
        )

    def _num(key: str, default: float | None = None) -> float:
        raw = params.get(key, default)
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            raise ValueError(f"'{key}' must be a number")
        return float(raw)

    try:
        m_raw, n_raw = params.get("M"), params.get("N")
        for name, raw in (("M", m_raw), ("N", n_raw)):
            if isinstance(raw, bool) or not isinstance(raw, int) or raw <= 0:
                raise ValueError(f"'{name}' must be an integer > 0")
        size_x, size_y = _num("size_x", 1.0), _num("size_y", 1.0)
        pitch_x, pitch_y = _num("pitch_x", size_x), _num("pitch_y", size_y)
        if min(size_x, size_y, pitch_x, pitch_y) <= 0:
            raise ValueError("size and pitch values must be > 0")
    except ValueError as exc:
        return _det_fail(args, "INVALID_PARAMETER", str(exc), EXIT_PARAMS_ERROR)

    m_count, n_count = int(m_raw), int(n_raw)
    result = {
        "ok": True,
        "workflow": workflow,
        "llm_tokens": 0,
        "count": m_count * n_count,
        "extent_x": (m_count - 1) * pitch_x + size_x,
        "extent_y": (n_count - 1) * pitch_y + size_y,
    }
    out_dir = params.get("output_dir")
    if out_dir:
        try:
            out_path = Path(str(out_dir))
            out_path.mkdir(parents=True, exist_ok=True)
            (out_path / "run_result.json").write_text(
                json.dumps(result, ensure_ascii=True, indent=2), encoding="utf-8"
            )
            result["manifest"] = str(out_path / "run_result.json")
        except OSError as exc:
            return _det_fail(args, "OUTPUT_WRITE_FAILED", str(exc), EXIT_ERROR)
    _emit(result, json_mode=args.json)
    return EXIT_OK


def build_parser(*, json_mode: bool = False) -> _StructuredArgumentParser:
    parser = _StructuredArgumentParser(
        prog="ansys-unified-mcp",
        description="Unified ANSYS MCP server and offline utility CLI.",
        json_mode=json_mode,
    )
    parser.add_argument(
        "--json",
        action="store_true",
        default=False,
        help="Emit structured JSON envelope output.",
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
        parser_class=lambda **kw: _StructuredArgumentParser(json_mode=json_mode, **kw),
    )

    # 1. serve
    p_serve = subparsers.add_parser("serve", help="Run the MCP stdio server.")
    p_serve.add_argument(
        "--profile",
        default=None,
        help="Optional ANSYS_MCP_PROFILE override.",
    )
    p_serve.add_argument(
        "--json",
        action="store_true",
        default=False,
        help="Emit structured JSON envelope output.",
    )
    p_serve.set_defaults(handler=_handle_serve)

    # 2. docs-index
    p_docs = subparsers.add_parser(
        "docs-index",
        help="Check, rebuild, or query the local docs FTS5 SQLite index.",
    )
    docs_mode = p_docs.add_mutually_exclusive_group()
    docs_mode.add_argument("--rebuild", action="store_true", help="Rebuild the docs index.")
    docs_mode.add_argument("--check", action="store_true", help="Check whether docs index exists.")
    p_docs.add_argument("--query", default=None, help="Search query text.")
    p_docs.add_argument("--product", default=None, help="Optional product filter.")
    p_docs.add_argument("--json", action="store_true", default=False, help="Emit JSON envelope.")
    p_docs.set_defaults(handler=_handle_docs_index)

    # 3. apikb-query
    p_apikb = subparsers.add_parser(
        "apikb-query",
        help="Query symbols or federated navigation paths from the API KB SQLite index.",
    )
    apikb_mode = p_apikb.add_mutually_exclusive_group(required=True)
    apikb_mode.add_argument("--symbol", default=None, help="Symbol URI or name to query.")
    apikb_mode.add_argument(
        "--path",
        default=None,
        help="Navigation path query formatted as <from_uid>:<to_uid>.",
    )
    p_apikb.add_argument("--domain", default=None, help="Optional product/domain filter.")
    p_apikb.add_argument("--json", action="store_true", default=False, help="Emit JSON envelope.")
    p_apikb.set_defaults(handler=_handle_apikb_query)

    # 4. batch-wb
    p_wb = subparsers.add_parser(
        "batch-wb",
        help="Generate or validate Workbench journal (.wbjn) files offline.",
    )
    p_wb.add_argument(
        "--action",
        required=True,
        choices=("generate-wbjn", "validate-wbjn"),
        help="Workbench offline action.",
    )
    p_wb.add_argument("--spec", required=True, help="Path to JSON spec file.")
    p_wb.add_argument("--out", default=None, help="Optional output/target .wbjn file path.")
    p_wb.add_argument("--json", action="store_true", default=False, help="Emit JSON envelope.")
    p_wb.set_defaults(handler=_handle_batch_wb)

    # 5. sound-calc
    p_sound = subparsers.add_parser(
        "sound-calc",
        help="Compute psychoacoustic benchmark metrics from CSV or JSON input.",
    )
    p_sound.add_argument(
        "--metric",
        required=True,
        choices=("zwicker-loudness", "sharpness"),
        help="Acoustic metric to compute.",
    )
    p_sound.add_argument("--input", required=True, help="Path to CSV or JSON input file.")
    p_sound.add_argument("--json", action="store_true", default=False, help="Emit JSON envelope.")
    p_sound.set_defaults(handler=_handle_sound_calc)

    # 6. run-deterministic (zero-token delivery layer)
    p_det = subparsers.add_parser(
        "run-deterministic",
        help="Run a validated deterministic workflow (no MCP server, no LLM).",
    )
    p_det.add_argument("--workflow", required=True, help="Workflow name, e.g. box-array.")
    p_det.add_argument("--params-json", required=True, help="Path to JSON params file.")
    p_det.add_argument("--json", action="store_true", default=False, help="Emit JSON envelope.")
    p_det.set_defaults(handler=_handle_run_deterministic)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    raw_args = list(sys.argv[1:] if argv is None else argv)
    json_mode = "--json" in raw_args
    parser = build_parser(json_mode=json_mode)

    try:
        args = parser.parse_args(raw_args)
    except _CLIArgumentError as exc:
        _emit(
            {
                "ok": False,
                "error_code": "INVALID_ARGUMENTS",
                "error": str(exc),
            },
            json_mode=True,
        )
        return EXIT_INVALID_ARGS
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else EXIT_ERROR
        return code

    # 確保前置與後置 --json 都能生效
    args.json = bool(getattr(args, "json", False) or json_mode)
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
