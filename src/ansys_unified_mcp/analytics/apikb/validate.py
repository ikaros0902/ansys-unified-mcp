"""
ANSYS 腳本 API 校驗器 (Script API Validator)
靜態分析 Mechanical ACT 與 SpaceClaim / PyAnsys 腳本，支援複合產品符號快取、
AST import 別名過濾、以及型別圖邊 (returns / prop_type / inherits) 鏈式推導。
"""

from __future__ import annotations

import ast
import difflib
import io
import threading
import tokenize
from dataclasses import dataclass
from typing import Any, Optional

from ansys_unified_mcp.analytics.apikb import config as cfg
from ansys_unified_mcp.analytics.apikb.query import _get_connection

# 常見 Python / IronPython 內建模組或語言關鍵成員，予以忽略
BUILTIN_ATTRIBUTES = {
    "append", "extend", "insert", "pop", "clear", "index", "count", "sort", "reverse", "copy",
    "keys", "values", "items", "get", "update", "split", "join", "strip", "replace", "format",
    "lower", "upper", "startswith", "endswith", "find", "rfind", "encode", "decode",
    "read", "write", "close", "seek", "tell", "flush", "open",
    "path", "exists", "join", "dirname", "basename", "abspath", "resolve",
    "DataModel", "Project", "Model", "ExtAPI", "SelectionManager", "Tree", "Graphics",
    "Point", "Direction", "Plane", "Matrix", "Vector", "Quantity",
}

COMPOSITE_PRODUCTS: dict[str, tuple[str, ...]] = {
    "pymechanical": ("mechanical_core", "mechanical"),
    "pyfluent": ("fluent", "fluent_protocol"),
    "pymapdl": ("mapdl", "mapdl_protocol"),
    "pygeometry": ("geometry_core", "geometry_protocol"),
    "pyoptislang": ("optislang_core", "optislang"),
    "pyprimemesh": ("primemesh", "primemesh_protocol"),
    "pyworkbench": ("workbench", "workbench_protocol"),
    "pyspeos": ("speos", "speos_protocol"),
}

_ANSYS_TOP_MODULES = {
    "ansys",
    "spaceclaim",
    "act",
    "extapi",
    "pyansys",
    "system",
    "clr",
    "microsoft",
}

_KNOWN_ROOT_ALIASES: dict[str, tuple[str, ...]] = {
    "ExtAPI": ("IMechanicalExtAPI", "CustomAppExtAPI", "ExtAPI"),
    "DataModel": ("MechanicalDataModel", "IMechanicalDataModel", "DataModel"),
    "Model": ("Model",),
    "Project": ("Project",),
    "Tree": ("Tree",),
    "Graphics": ("MechanicalGraphicsWrapper", "Graphics"),
    "SelectionManager": ("ISelectionManager", "SelectionManager"),
}

_POLYMORPHIC_INTERFACE_NAMES = {
    "IDataModelObject",
    "IResultReader",
    "IDisposable",
    "IEnumerable",
    "IEnumerator",
    "object",
    "Any",
}


@dataclass(frozen=True)
class _ProductValidationIndex:
    all_valid_pool: frozenset[str]
    symbol_name_to_ids: dict[str, tuple[int, ...]]
    symbol_id_to_name: dict[int, str]
    symbol_members: dict[int, frozenset[str]]
    edge_map: dict[tuple[int, str], frozenset[int]]
    inherits_map: dict[int, frozenset[int]]


_CACHE_LOCK = threading.Lock()
_VALIDATION_CACHE: dict[tuple, _ProductValidationIndex] = {}


def clear_validation_cache() -> None:
    """清除 validate_script 的記憶體產品符號快取。"""
    with _CACHE_LOCK:
        _VALIDATION_CACHE.clear()


def _resolve_target_products(product: str) -> tuple[str, ...]:
    prod_lower = (product or "").strip().lower()
    if prod_lower in COMPOSITE_PRODUCTS:
        return COMPOSITE_PRODUCTS[prod_lower]
    return (prod_lower,)


def _get_product_index(
    product: str, release: Optional[str], interface: Optional[str]
) -> Optional[_ProductValidationIndex]:
    db_path = cfg.DB_PATH.resolve(strict=True)
    db_stat = db_path.stat()
    target_products = _resolve_target_products(product)
    cache_key = (
        db_path.as_posix(),
        db_stat.st_dev,
        db_stat.st_ino,
        db_stat.st_mtime_ns,
        db_stat.st_size,
        target_products,
        release,
        interface,
    )
    with _CACHE_LOCK:
        cached = _VALIDATION_CACHE.get(cache_key)
        if cached is not None:
            return cached

    conn = _get_connection()
    cur = conn.cursor()
    try:
        prod_placeholders = ",".join("?" for _ in target_products)
        if release or interface:
            cur.execute(
                f"SELECT 1 FROM api_sources WHERE product IN ({prod_placeholders}) "
                "AND (? IS NULL OR release = ?) AND (? IS NULL OR interface = ?) LIMIT 1",
                [*target_products, release, release, interface, interface],
            )
            if cur.fetchone() is None:
                return None

        clauses = [f"s.product IN ({prod_placeholders})"]
        params: list[Any] = [*target_products]
        if release:
            clauses.append("s.release = ?")
            params.append(release)
        if interface:
            clauses.append("s.interface = ?")
            params.append(interface)
        where = " AND ".join(clauses)

        cur.execute(
            f"""
            SELECT DISTINCT m.name
            FROM members m
            JOIN symbol_members sm ON m.id = sm.member_id
            JOIN symbols s ON sm.symbol_id = s.id
            WHERE {where}
            """,
            params,
        )
        valid_names = {row[0] for row in cur.fetchall()}

        cur.execute(f"SELECT id, name FROM symbols s WHERE {where}", params)
        sym_rows = cur.fetchall()
        valid_symbols = {row[1] for row in sym_rows}
        symbol_id_to_name = {int(row[0]): row[1] for row in sym_rows}
        tmp_name_to_ids: dict[str, list[int]] = {}
        for sid, sname in symbol_id_to_name.items():
            tmp_name_to_ids.setdefault(sname, []).append(sid)
        symbol_name_to_ids = {k: tuple(v) for k, v in tmp_name_to_ids.items()}

        cur.execute(
            f"""
            SELECT sm.symbol_id, m.name
            FROM symbol_members sm
            JOIN members m ON m.id = sm.member_id
            JOIN symbols s ON s.id = sm.symbol_id
            WHERE {where}
            """,
            params,
        )
        tmp_sym_members: dict[int, set[str]] = {}
        for sid, mname in cur.fetchall():
            tmp_sym_members.setdefault(int(sid), set()).add(mname)
        symbol_members = {k: frozenset(v) for k, v in tmp_sym_members.items()}

        cur.execute(
            f"""
            SELECT e.src_symbol_id, e.dst_symbol_id, e.rel, m.name
            FROM edges e
            JOIN symbols s ON e.src_symbol_id = s.id
            LEFT JOIN members m ON e.via_member_id = m.id
            WHERE {where} AND e.rel IN ('returns', 'prop_type', 'inherits')
            """,
            params,
        )
        tmp_edges: dict[tuple[int, str], set[int]] = {}
        tmp_inherits: dict[int, set[int]] = {}
        for src_id, dst_id, rel, via_name in cur.fetchall():
            src_i, dst_i = int(src_id), int(dst_id)
            if rel == "inherits":
                tmp_inherits.setdefault(src_i, set()).add(dst_i)
            elif via_name:
                tmp_edges.setdefault((src_i, via_name), set()).add(dst_i)

        index = _ProductValidationIndex(
            all_valid_pool=frozenset(valid_names | valid_symbols),
            symbol_name_to_ids=symbol_name_to_ids,
            symbol_id_to_name=symbol_id_to_name,
            symbol_members=symbol_members,
            edge_map={k: frozenset(v) for k, v in tmp_edges.items()},
            inherits_map={k: frozenset(v) for k, v in tmp_inherits.items()},
        )
    finally:
        cur.close()

    with _CACHE_LOCK:
        _VALIDATION_CACHE[cache_key] = index
    return index


def _extract_attributes(code: str) -> tuple[set[str], dict, Optional[ast.AST]]:
    """提取屬性、AST 樹並回報解析器是否能完整檢查名稱。"""
    try:
        tree = ast.parse(code)
        compile(tree, "<script>", "exec")
    except UnicodeEncodeError:
        return (
            set(),
            {
                "syntax_status": "unverified",
                "syntax_diagnostic": {
                    "parser": "CPython",
                    "message": "Source contains an unpaired Unicode surrogate.",
                    "line": None,
                    "offset": None,
                },
                "name_check_complete": False,
            },
            None,
        )
    except SyntaxError as exc:
        attrs: set[str] = set()
        complete = True
        previous_dot = False
        try:
            for token in tokenize.generate_tokens(io.StringIO(code).readline):
                if token.type in (tokenize.NL, tokenize.COMMENT):
                    continue
                if previous_dot and token.type == tokenize.NAME:
                    attrs.add(token.string)
                previous_dot = token.type == tokenize.OP and token.string == "."
                if token.type == tokenize.ERRORTOKEN and not token.string.isspace():
                    complete = False
                    break
        except (tokenize.TokenError, IndentationError):
            complete = False
        return (
            attrs,
            {
                "syntax_status": "unverified",
                "syntax_diagnostic": {
                    "parser": "CPython",
                    "message": exc.msg,
                    "line": exc.lineno,
                    "offset": exc.offset,
                },
                "name_check_complete": complete,
            },
            None,
        )
    return (
        {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)},
        {
            "syntax_status": "verified",
            "name_check_complete": True,
        },
        tree,
    )


def extract_accessed_attributes(code: str) -> set[str]:
    """從程式碼提取屬性名稱；解析狀態由 validate_script 回報。"""
    return _extract_attributes(code)[0]


def _is_ansys_module(module_name: Optional[str]) -> bool:
    if not module_name:
        return False
    top = module_name.split(".", 1)[0].strip().lower()
    return top in _ANSYS_TOP_MODULES


def _expand_inherited(idx: _ProductValidationIndex, sym_ids: frozenset[int]) -> list[int]:
    visited: set[int] = set()
    queue: list[int] = list(sym_ids)
    ordered: list[int] = []
    while queue:
        sid = queue.pop(0)
        if sid in visited:
            continue
        visited.add(sid)
        ordered.append(sid)
        for parent_id in idx.inherits_map.get(sid, ()):
            if parent_id not in visited:
                queue.append(parent_id)
    return ordered


def _has_member(idx: _ProductValidationIndex, sym_ids: frozenset[int], attr: str) -> bool:
    for sid in _expand_inherited(idx, sym_ids):
        if attr in idx.symbol_members.get(sid, ()):
            return True
    return False


def _resolve_edge(idx: _ProductValidationIndex, sym_ids: frozenset[int], attr: str) -> frozenset[int]:
    targets: set[int] = set()
    for sid in _expand_inherited(idx, sym_ids):
        targets.update(idx.edge_map.get((sid, attr), ()))
    return frozenset(targets)


def _is_polymorphic_interface(idx: _ProductValidationIndex, sym_ids: frozenset[int]) -> bool:
    for sid in _expand_inherited(idx, sym_ids):
        if idx.symbol_id_to_name.get(sid) in _POLYMORPHIC_INTERFACE_NAMES:
            return True
    return False


def _collect_ast_findings(
    tree: ast.AST, idx: _ProductValidationIndex
) -> tuple[int, list[str], list[dict[str, str]]]:
    """在 AST 上追蹤 import 別名、已知根型別鏈與動態未驗證鏈。"""
    external_names: set[str] = set()
    var_types: dict[str, tuple[str, Optional[frozenset[int]], str]] = {}

    for root_var, candidates in _KNOWN_ROOT_ALIASES.items():
        found_ids: list[int] = []
        for cand in candidates:
            found_ids.extend(idx.symbol_name_to_ids.get(cand, ()))
        if found_ids:
            var_types[root_var] = ("resolved", frozenset(found_ids), root_var)

    checked_count = 0
    error_attrs: list[str] = []
    seen_errors: set[str] = set()
    dynamic_unverified: list[dict[str, str]] = []
    seen_dynamic: set[tuple[str, str]] = set()

    def _record_error(attr: str) -> None:
        if attr not in seen_errors:
            seen_errors.add(attr)
            error_attrs.append(attr)

    def _record_dynamic(attr: str, chain: str) -> None:
        key = (attr, chain)
        if key not in seen_dynamic:
            seen_dynamic.add(key)
            dynamic_unverified.append(
                {
                    "attribute": attr,
                    "chain": chain,
                    "status": "dynamic_unverified",
                }
            )

    def _bind_target(target: ast.AST, state: tuple[str, Optional[frozenset[int]], str]) -> None:
        if isinstance(target, ast.Name):
            if state[0] == "external":
                external_names.add(target.id)
                var_types.pop(target.id, None)
            elif state[0] in ("resolved", "dynamic"):
                external_names.discard(target.id)
                var_types[target.id] = state
            else:
                external_names.discard(target.id)
                var_types.pop(target.id, None)
        elif isinstance(target, (ast.Tuple, ast.List)):
            for elt in target.elts:
                _bind_target(elt, ("unknown", None, ""))

    def _eval_expr(node: ast.AST) -> tuple[str, Optional[frozenset[int]], str]:
        nonlocal checked_count

        if isinstance(node, ast.Name):
            if node.id in external_names:
                return ("external", None, node.id)
            if node.id in var_types:
                return var_types[node.id]
            return ("unknown", None, node.id)

        if isinstance(node, ast.Subscript):
            _eval_expr(node.slice)
            return _eval_expr(node.value)

        if isinstance(node, ast.Call):
            for arg in node.args:
                _eval_expr(arg)
            for kw in node.keywords:
                _eval_expr(kw.value)
            if isinstance(node.func, ast.Name):
                fname = node.func.id
                if fname in external_names:
                    return ("external", None, fname)
                if fname in var_types:
                    return var_types[fname]
                if fname in idx.symbol_name_to_ids:
                    return ("resolved", frozenset(idx.symbol_name_to_ids[fname]), fname)
                return ("unknown", None, fname)
            return _eval_expr(node.func)

        if isinstance(node, ast.Attribute):
            recv_kind, recv_ids, recv_chain = _eval_expr(node.value)
            attr = node.attr
            if recv_kind == "external":
                return ("external", None, f"{recv_chain}.{attr}")

            is_ignored = attr in BUILTIN_ATTRIBUTES or attr.startswith("_")
            if not is_ignored:
                checked_count += 1

            if recv_kind == "resolved" and recv_ids is not None:
                next_chain = f"{recv_chain}.{attr}" if recv_chain else attr
                if _has_member(idx, recv_ids, attr):
                    next_ids = _resolve_edge(idx, recv_ids, attr)
                    if next_ids:
                        return ("resolved", next_ids, next_chain)
                    return ("dynamic", None, next_chain)
                if _is_polymorphic_interface(idx, recv_ids):
                    if not is_ignored and attr not in idx.all_valid_pool:
                        _record_dynamic(attr, next_chain)
                    return ("dynamic", None, next_chain)
                if not is_ignored and attr not in idx.all_valid_pool:
                    _record_error(attr)
                return ("unknown", None, next_chain)

            if recv_kind == "dynamic":
                next_chain = f"{recv_chain}.{attr}" if recv_chain else attr
                if not is_ignored and attr not in idx.all_valid_pool:
                    _record_dynamic(attr, next_chain)
                return ("dynamic", None, next_chain)

            if not is_ignored and attr not in idx.all_valid_pool:
                _record_error(attr)
            return ("unknown", None, "")

        for child in ast.iter_child_nodes(node):
            _eval_expr(child)
        return ("unknown", None, "")

    def _visit_stmt(stmt: ast.AST) -> None:
        if isinstance(stmt, ast.Import):
            for alias in stmt.names:
                bound = alias.asname or alias.name.split(".", 1)[0]
                if not _is_ansys_module(alias.name):
                    external_names.add(bound)
                    var_types.pop(bound, None)
            return

        if isinstance(stmt, ast.ImportFrom):
            if stmt.level == 0 and not _is_ansys_module(stmt.module):
                for alias in stmt.names:
                    if alias.name == "*":
                        continue
                    bound = alias.asname or alias.name
                    external_names.add(bound)
                    var_types.pop(bound, None)
            return

        if isinstance(stmt, ast.Assign):
            rhs_state = _eval_expr(stmt.value)
            for tgt in stmt.targets:
                if isinstance(tgt, (ast.Attribute, ast.Subscript)):
                    _eval_expr(tgt)
                else:
                    _bind_target(tgt, rhs_state)
            return

        if isinstance(stmt, ast.AnnAssign):
            rhs_state = _eval_expr(stmt.value) if stmt.value is not None else ("unknown", None, "")
            if isinstance(stmt.target, (ast.Attribute, ast.Subscript)):
                _eval_expr(stmt.target)
            else:
                _bind_target(stmt.target, rhs_state)
            return

        if isinstance(stmt, ast.AugAssign):
            _eval_expr(stmt.target)
            _eval_expr(stmt.value)
            return

        if isinstance(stmt, ast.For):
            iter_state = _eval_expr(stmt.iter)
            _bind_target(stmt.target, iter_state)
            for child in stmt.body:
                _visit_stmt(child)
            for child in stmt.orelse:
                _visit_stmt(child)
            return

        if isinstance(stmt, ast.With):
            for item in stmt.items:
                ctx_state = _eval_expr(item.context_expr)
                if item.optional_vars is not None:
                    _bind_target(item.optional_vars, ctx_state)
            for child in stmt.body:
                _visit_stmt(child)
            return

        if isinstance(stmt, (ast.If, ast.While)):
            _eval_expr(stmt.test)
            for child in stmt.body:
                _visit_stmt(child)
            for child in stmt.orelse:
                _visit_stmt(child)
            return

        if isinstance(stmt, ast.Try):
            for child in stmt.body:
                _visit_stmt(child)
            for handler in stmt.handlers:
                for child in handler.body:
                    _visit_stmt(child)
            for child in stmt.orelse:
                _visit_stmt(child)
            for child in stmt.finalbody:
                _visit_stmt(child)
            return

        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            for dec in stmt.decorator_list:
                _eval_expr(dec)
            for child in stmt.body:
                _visit_stmt(child)
            return

        if isinstance(stmt, ast.Expr):
            _eval_expr(stmt.value)
            return

        for child in ast.iter_child_nodes(stmt):
            if isinstance(child, ast.stmt):
                _visit_stmt(child)
            elif isinstance(child, ast.expr):
                _eval_expr(child)

    if isinstance(tree, ast.Module):
        for s in tree.body:
            _visit_stmt(s)
    else:
        _visit_stmt(tree)

    return checked_count, error_attrs, dynamic_unverified


def validate_script(
    code: str,
    product: str,
    release: Optional[str] = None,
    interface: Optional[str] = None,
) -> dict:
    """以 API 名稱清單與型別邊圖進行靜態校驗。

    語法未確認時，已擷取的未知名稱可使 valid 為 False；否則為 None。
    無指定來源覆蓋時優先回傳 None，不推論名稱是否存在。
    """
    base = {
        "validation_level": "name_only",
        "verification_status": "partial",
        "unverified": ["type", "signature", "runtime behavior"],
    }
    accessed_attrs, parser_status, tree = _extract_attributes(code or "")
    base.update(parser_status)
    syntax_verified = parser_status["syntax_status"] == "verified"
    if not code or not code.strip():
        return {**base, "valid": True, "checked_count": 0, "errors": [], "dynamic_unverified": []}

    raw_target_attrs = [
        a for a in accessed_attrs if a not in BUILTIN_ATTRIBUTES and not a.startswith("_")
    ]
    if not raw_target_attrs and tree is None:
        return {
            **base,
            "valid": True if syntax_verified else None,
            "checked_count": 0,
            "errors": [],
            "dynamic_unverified": [],
        }

    # 若整個 AST 只包含內建/外部模組呼叫且無需驗證屬性，先檢查 AST 再決定是否查庫
    if tree is not None and not raw_target_attrs:
        return {
            **base,
            "valid": True if syntax_verified else None,
            "checked_count": 0,
            "errors": [],
            "dynamic_unverified": [],
        }

    idx = _get_product_index(product, release, interface)
    if idx is None:
        return {
            **base,
            "verification_status": "coverage_unavailable",
            "coverage_available": False,
            "valid": None,
            "product": product,
            "release": release,
            "interface": interface,
            "checked_count": len(raw_target_attrs),
            "error_count": 0,
            "errors": [],
            "dynamic_unverified": [],
            "message": "API 字典沒有此產品／版本／介面的來源快照；無法判定名稱是否存在。",
        }

    if tree is not None:
        checked_count, bad_attrs, dynamic_unverified = _collect_ast_findings(tree, idx)
    else:
        checked_count = len(raw_target_attrs)
        bad_attrs = [attr for attr in raw_target_attrs if attr not in idx.all_valid_pool]
        dynamic_unverified = []

    errors = []
    for attr in bad_attrs:
        suggestions = difflib.get_close_matches(attr, idx.all_valid_pool, n=3, cutoff=0.6)
        errors.append(
            {
                "attribute": attr,
                "suggestions": suggestions,
                "message": f"'{attr}' 未在 {product} API 字典中找到"
                + (f"，您是否想調用: {', '.join(suggestions)}？" if suggestions else ""),
            }
        )

    return {
        **base,
        "valid": False if errors else (True if syntax_verified else None),
        "product": product,
        "release": release,
        "interface": interface,
        "checked_count": checked_count,
        "error_count": len(errors),
        "errors": errors,
        "dynamic_unverified": dynamic_unverified,
    }
