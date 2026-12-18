"""
ANSYS API 知識庫查詢引擎 (Query Engine)
提供 FTS5 全文檢索、單一 API 詳細符號調用、以及型別物件導航鏈搜尋 (Pathfinding)。
"""
import atexit
import json
import os
import re
import sqlite3
import stat as stat_mod
import threading
from functools import lru_cache
from pathlib import Path
from typing import Optional, Any
from collections import defaultdict, deque

from ansys_unified_mcp.analytics.apikb import config as cfg
from ansys_unified_mcp.analytics.apikb.build import _schema_is_current

def _source_fingerprint() -> tuple:
    # 等長覆寫並還原 mtime 的變更無法由檔案中繼資料指紋偵測。
    parent_cache: dict[Path, str] = {}
    rows = []
    for product, path in cfg.source_snapshots():
        lst = os.lstat(path)
        if stat_mod.S_ISLNK(lst.st_mode):
            resolved = path.resolve(strict=True).as_posix()
            st = path.stat()
        else:
            parent = path.parent
            resolved_parent = parent_cache.get(parent)
            if resolved_parent is None:
                resolved_parent = parent.resolve(strict=True).as_posix()
                parent_cache[parent] = resolved_parent
            resolved = f"{resolved_parent}/{path.name}" if resolved_parent != "/" else f"/{path.name}"
            st = lst
        rows.append(
            (
                product,
                path.as_posix(),
                resolved,
                st.st_dev,
                st.st_ino,
                st.st_mtime_ns,
                st.st_size,
                cfg.INTERFACES.get(product, "unknown"),
            )
        )
    return tuple(rows)




@lru_cache(maxsize=4)
def _fast_sources_current_check(db_path_str: str, db_identity: tuple, fingerprint: tuple) -> bool:
    if not _schema_is_current(Path(db_path_str)):
        return False
    source_keys = ("product", "release", "interface", "source_path", "sdk_version", "sha256", "artifact_sha256", "rea_evidence_id")
    expected = [tuple(source[key] for key in source_keys) for source in _source_metadata(fingerprint)]
    conn = sqlite3.connect(Path(db_path_str).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        actual = conn.execute(
            "SELECT product, release, interface, source_path, sdk_version, sha256, "
            "artifact_sha256, rea_evidence_id FROM api_sources"
        ).fetchall()
    finally:
        conn.close()
    return sorted(actual) == sorted(expected)


def _source_metadata(fingerprint: tuple) -> tuple[dict, ...]:
    return tuple(cfg.source_metadata(row[0], Path(row[1])) for row in fingerprint)


def clear_freshness_cache() -> None:
    """清除 API KB 來源新鮮度驗證快取。"""
    _fast_sources_current_check.cache_clear()


def _sources_are_current() -> bool:
    db_path = cfg.DB_PATH.resolve(strict=True)
    db_stat = db_path.stat()
    identity = (db_path.as_posix(), db_stat.st_dev, db_stat.st_ino, db_stat.st_mtime_ns, db_stat.st_size)
    fingerprint = _source_fingerprint()
    hits_before = _fast_sources_current_check.cache_info().hits
    current = _fast_sources_current_check(str(db_path), identity, fingerprint)
    hits_after = _fast_sources_current_check.cache_info().hits
    after_stat = cfg.DB_PATH.stat()
    after_identity = (cfg.DB_PATH.resolve(strict=True).as_posix(), after_stat.st_dev, after_stat.st_ino, after_stat.st_mtime_ns, after_stat.st_size)
    # 僅在實際掃描磁碟（快取未命中）時重掃來源指紋以攔截掃描期間競態異動
    if identity != after_identity or (hits_after == hits_before and fingerprint != _source_fingerprint()):
        _fast_sources_current_check.cache_clear()
        raise RuntimeError("API KB freshness check failed: sources or database changed during scan")
    return current


_thread_local = threading.local()
_cached_conns_lock = threading.Lock()
_cached_conns: set[sqlite3.Connection] = set()


def _discard_cached_connection(conn: sqlite3.Connection) -> None:
    with _cached_conns_lock:
        _cached_conns.discard(conn)
    try:
        conn.close()
    except Exception:
        pass


def _close_cached_connections() -> None:
    clear_freshness_cache()
    with _cached_conns_lock:
        conns = list(_cached_conns)
        _cached_conns.clear()
    for conn in conns:
        try:
            conn.close()
        except Exception:
            pass


atexit.register(_close_cached_connections)


def _get_connection() -> sqlite3.Connection:
    if not _sources_are_current():
        raise RuntimeError(
            "API KB sources are stale; the existing database is preserved. "
            "There is currently no safe disk build or update method available."
        )
    db_path = cfg.DB_PATH.resolve(strict=True)
    db_stat = db_path.stat()
    cache_key = (str(db_path), db_stat.st_ino, db_stat.st_mtime_ns)
    cached_conn: Optional[sqlite3.Connection] = getattr(_thread_local, "conn", None)
    cached_key = getattr(_thread_local, "key", None)
    cached_dv = getattr(_thread_local, "data_version", None)
    if cached_conn is not None and cached_key == cache_key:
        try:
            dv = cached_conn.execute("PRAGMA data_version").fetchone()[0]
            if dv == cached_dv:
                return cached_conn
        except sqlite3.Error:
            pass
    if cached_conn is not None:
        _discard_cached_connection(cached_conn)
        _thread_local.conn = None
        _thread_local.key = None
        _thread_local.data_version = None
    conn = sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    dv = conn.execute("PRAGMA data_version").fetchone()[0]
    _thread_local.conn = conn
    _thread_local.key = cache_key
    _thread_local.data_version = dv
    with _cached_conns_lock:
        _cached_conns.add(conn)
    return conn

def _api_status(interface: str, doc: str) -> tuple[str, str]:
    if "REA" in interface.upper():
        match = re.search(r"\baccess=([A-Za-z-]+)", doc)
        if not match:
            match = re.search(r"\bvisibility=([A-Za-z-]+)", doc)
        public_status = match.group(1).lower() if match else "not_recorded"
        return public_status, "static_metadata_only; runtime_unverified"
    return "not_classified", "snapshot_only; runtime_unverified"


def search(
    query: str,
    product: Optional[str] = None,
    kind: Optional[str] = None,
    top_k: int = 8,
    release: Optional[str] = None,
    interface: Optional[str] = None,
) -> list[dict]:
    """檢索 API 符號與成員 (FTS5 trigram 匹配)"""
    if not query or not query.strip():
        return []

    # 去除特殊符號避免語法錯誤
    clean_q = re.sub(r'["\';]', "", query.strip())
    if not clean_q:
        return []

    conn = _get_connection()
    cur = conn.cursor()
    try:
        words = clean_q.split()
        query_variants = [f'"{clean_q}"']
        if len(words) > 1:
            query_variants.append(" AND ".join(f'"{w}"' for w in words))
            query_variants.append(" OR ".join(f'"{w}"' for w in words))

        rows = []
        base_sql = """
            SELECT f.item_type, f.ref_id, f.product, f.fqname, f.name, f.signature, f.doc,
                   f.release, f.interface, a.source_path, a.sha256, a.sdk_version,
                   a.artifact_sha256, a.rea_evidence_id, bm25(search_fts) as rank
            FROM search_fts AS f
            LEFT JOIN api_sources AS a ON a.id = CAST(f.source_id AS INTEGER)
            WHERE search_fts MATCH ?
        """
        if product:
            base_sql += " AND f.product = ?"
        if release:
            base_sql += " AND f.release = ?"
        if interface:
            base_sql += " AND f.interface = ?"
        base_sql += " ORDER BY rank LIMIT ?"

        for fts_expr in query_variants:
            params = [fts_expr]
            if product:
                params.append(product.lower())
            if release:
                params.append(release)
            if interface:
                params.append(interface)
            params.append(top_k * 3)

            try:
                cur.execute(base_sql, params)
                rows = cur.fetchall()
                if rows:
                    break
            except Exception:
                continue

        results = []
        seen = set()

        for r in rows:
            fqname = r["fqname"]
            version_key = (r["product"], r["release"], r["interface"], fqname)
            if version_key in seen:
                continue
            seen.add(version_key)

            doc_snippet = (r["doc"] or "").strip().replace("\n", " ")
            if len(doc_snippet) > 160:
                doc_snippet = doc_snippet[:157] + "..."
            public_status, validation_status = _api_status(r["interface"], r["doc"] or "")

            results.append({
                "item_type": r["item_type"],
                "product": r["product"],
                "fqname": fqname,
                "name": r["name"],
                "signature": r["signature"] or "",
                "doc": doc_snippet,
                "public_status": public_status,
                "validation_status": validation_status,
                "score": round(-float(r["rank"]), 3),
                "release": r["release"],
                "interface": r["interface"],
                "source": {
                    "path": r["source_path"], "sha256": r["sha256"],
                    "sdk_version": r["sdk_version"],
                    "artifact_sha256": r["artifact_sha256"],
                    "rea_evidence_id": r["rea_evidence_id"],
                },
            })

            if len(results) >= top_k:
                break

        return results
    finally:
        cur.close()

def get(
    fqname: str,
    include: tuple[str, ...] = ("members", "edges"),
    limit: int = 50,
    product: Optional[str] = None,
    release: Optional[str] = None,
    interface: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Optional[dict]:
    """獲取特定符號 (Symbol) 之詳細定義、所屬成員與相連型別"""
    conn = conn or _get_connection()
    cur = conn.cursor()
    try:
        # 先以完全限定名稱查詢，若無則以簡稱查詢
        clauses = ["(fqname = ? OR name = ?)"]
        params: list = [fqname, fqname]
        for column, value in (("product", product), ("release", release), ("interface", interface)):
            if value:
                clauses.append(f"{column} = ?")
                params.append(value.lower() if column == "product" else value)
        rows = cur.execute(
            "SELECT id, product, kind, fqname, name, doc, release, interface, source_id "
            "FROM symbols WHERE " + " AND ".join(clauses) + " ORDER BY product, release, interface",
            params,
        ).fetchall()

        if not rows:
            return None

        versions = {(row["product"], row["release"], row["interface"]) for row in rows}
        if len(versions) > 1:
            candidates = [
                {"product": p, "release": r, "interface": i}
                for p, r, i in sorted(versions)
            ]
            return {"ambiguous": True, "candidates": candidates}
        row = rows[0]

        sym_id = row["id"]
        symbol_info = {
            "id": sym_id,
            "product": row["product"],
            "kind": row["kind"],
            "fqname": row["fqname"],
            "name": row["name"],
            "doc": row["doc"] or "",
            "release": row["release"],
            "interface": row["interface"],
            "public_status": _api_status(row["interface"], row["doc"] or "")[0],
            "validation_status": _api_status(row["interface"], row["doc"] or "")[1],
            "members": [],
            "edges_out": [],
            "edges_in": []
        }
        source = cur.execute(
            "SELECT source_path, sha256, sdk_version, artifact_sha256, rea_evidence_id "
            "FROM api_sources WHERE id = ?",
            (row["source_id"],),
        ).fetchone()
        symbol_info["source"] = dict(source) if source else {}

        if "members" in include:
            cur.execute("""
                SELECT m.kind, m.name, m.signature, m.return_type, m.doc, sm.is_inherited
                FROM members m
                JOIN symbol_members sm ON m.id = sm.member_id
                WHERE sm.symbol_id = ?
                ORDER BY sm.is_inherited ASC, m.name ASC
                LIMIT ?
            """, (sym_id, limit))
            for m in cur.fetchall():
                member_doc = (m["doc"] or "").strip()
                public_status, validation_status = _api_status(row["interface"], member_doc)
                symbol_info["members"].append({
                    "kind": m["kind"],
                    "name": m["name"],
                    "signature": m["signature"] or "",
                    "return_type": m["return_type"] or "",
                    "is_inherited": bool(m["is_inherited"]),
                    "doc": member_doc,
                    "public_status": public_status,
                    "validation_status": validation_status
                })

        if "edges" in include:
            # 出邊 (此型別返回或擁有哪些型別)
            cur.execute("""
                SELECT e.rel, s.fqname as target_fqname, s.name as target_name, m.name as via_member
                FROM edges e
                JOIN symbols s ON e.dst_symbol_id = s.id
                LEFT JOIN members m ON e.via_member_id = m.id
                WHERE e.src_symbol_id = ?
                LIMIT ?
            """, (sym_id, limit))
            for e in cur.fetchall():
                symbol_info["edges_out"].append({
                    "rel": e["rel"],
                    "target": e["target_fqname"],
                    "target_name": e["target_name"],
                    "via": e["via_member"] or ""
                })

            # 入邊 (哪些型別可以導向此型別)
            cur.execute("""
                SELECT e.rel, s.fqname as source_fqname, s.name as source_name, m.name as via_member
                FROM edges e
                JOIN symbols s ON e.src_symbol_id = s.id
                LEFT JOIN members m ON e.via_member_id = m.id
                WHERE e.dst_symbol_id = ?
                LIMIT ?
            """, (sym_id, limit))
            for e in cur.fetchall():
                symbol_info["edges_in"].append({
                    "rel": e["rel"],
                    "source": e["source_fqname"],
                    "source_name": e["source_name"],
                    "via": e["via_member"] or ""
                })

        return symbol_info
    finally:
        cur.close()

def path(
    from_type: str,
    to_type: str,
    product: Optional[str] = None,
    max_depth: int = 4,
    release: Optional[str] = None,
    interface: Optional[str] = None,
    report_ambiguity: bool = False,
) -> list[dict] | dict:
    """在型別關係圖上進行 BFS 搜尋，找出物件存取路徑"""
    conn = _get_connection()
    start = get(from_type, include=(), limit=0, product=product,
                release=release, interface=interface, conn=conn)
    target = get(to_type, include=(), limit=0, product=product,
                 release=release, interface=interface, conn=conn)
    if (start or {}).get("ambiguous") or (target or {}).get("ambiguous"):
        if report_ambiguity:
            return {
                "ambiguous": True,
                "from_candidates": (start or {}).get("candidates", []),
                "to_candidates": (target or {}).get("candidates", []),
            }
        return []
    if not start or not target:
        return []

    cur = conn.cursor()
    cur.row_factory = None
    try:
        start_row = cur.execute(
            "SELECT id, fqname, name, release, interface FROM symbols WHERE id = ?",
            (start["id"],),
        ).fetchone()
        target_row = cur.execute(
            "SELECT id, fqname, name FROM symbols WHERE id = ?", (target["id"],)
        ).fetchone()
        start_id, start_name, target_release, target_interface = (
            start_row[0],
            start_row[2],
            start_row[3],
            start_row[4],
        )
        target_id = target_row[0]

        if start_id == target_id:
            return [{"path": [start_name], "steps": [],
                     "release": target_release, "interface": target_interface}]

        target_name = target_row[2]

        # 1. 優先查詢預計算轉移閉包表 (api_navigation_closure / idx_closure_lookup)
        try:
            closure_sql = """
                SELECT path_display, path_nodes, path_steps
                FROM api_navigation_closure
                WHERE from_name = ? AND to_name = ? AND depth <= ?
            """
            closure_params: list[Any] = [start_name, target_name, max_depth]
            if product:
                closure_sql += " AND product = ?"
                closure_params.append(product)
            closure_sql += " ORDER BY depth ASC LIMIT 3"
            closure_rows = cur.execute(closure_sql, closure_params).fetchall()
            if closure_rows:
                return [
                    {
                        "path_display": row[0],
                        "nodes": json.loads(row[1]),
                        "steps": json.loads(row[2]),
                        "release": target_release,
                        "interface": target_interface,
                    }
                    for row in closure_rows
                ]
        except sqlite3.Error:
            pass

        # 2. 雙向整數 ID BFS：每次擴展較小的前沿 (frontier)，避免中間層級爆炸與 JOIN 文字欄位
        fwd_level: list[int] = [start_id]
        bwd_level: list[int] = [target_id]
        fwd_visited: set[int] = {start_id}
        bwd_visited: set[int] = {target_id}
        fwd_parent: dict[int, tuple[int, str, Optional[int]]] = {}
        bwd_child: dict[int, tuple[int, str, Optional[int]]] = {}
        fwd_depth = 0
        bwd_depth = 0
        meeting_edges: list[tuple[int, int, str, Optional[int]]] = []
        seen_meeting_pairs: set[tuple[int, int]] = set()
        chunk_size = 500

        while fwd_level and bwd_level and (fwd_depth + bwd_depth) < max_depth and not meeting_edges:
            expand_forward = len(fwd_level) <= len(bwd_level)
            if expand_forward:
                unique_ids = list(dict.fromkeys(fwd_level))
                adj_fwd: dict[int, list[tuple[int, str, Optional[int]]]] = defaultdict(list)
                for idx in range(0, len(unique_ids), chunk_size):
                    chunk = unique_ids[idx : idx + chunk_size]
                    placeholders = ",".join("?" for _ in chunk)
                    cur.execute(
                        f"""
                        SELECT src_symbol_id, dst_symbol_id, rel, via_member_id
                        FROM edges
                        WHERE src_symbol_id IN ({placeholders})
                        ORDER BY id
                        """,
                        chunk,
                    )
                    for src_sym_id, dst_sym_id, rel, via_member_id in cur.fetchall():
                        adj_fwd[src_sym_id].append((dst_sym_id, rel, via_member_id))

                next_fwd: list[int] = []
                for curr_id in fwd_level:
                    if len(meeting_edges) >= 3:
                        break
                    for nxt_id, rel, via_member_id in adj_fwd.get(curr_id, ()):
                        if nxt_id in bwd_visited:
                            if (curr_id, nxt_id) not in seen_meeting_pairs:
                                seen_meeting_pairs.add((curr_id, nxt_id))
                                meeting_edges.append((curr_id, nxt_id, rel, via_member_id))
                                if len(meeting_edges) >= 3:
                                    break
                        elif nxt_id not in fwd_visited:
                            fwd_visited.add(nxt_id)
                            fwd_parent[nxt_id] = (curr_id, rel, via_member_id)
                            next_fwd.append(nxt_id)
                fwd_level = next_fwd
                fwd_depth += 1
            else:
                unique_ids = list(dict.fromkeys(bwd_level))
                adj_bwd: dict[int, list[tuple[int, str, Optional[int]]]] = defaultdict(list)
                for idx in range(0, len(unique_ids), chunk_size):
                    chunk = unique_ids[idx : idx + chunk_size]
                    placeholders = ",".join("?" for _ in chunk)
                    cur.execute(
                        f"""
                        SELECT src_symbol_id, dst_symbol_id, rel, via_member_id
                        FROM edges
                        WHERE dst_symbol_id IN ({placeholders})
                        ORDER BY id
                        """,
                        chunk,
                    )
                    for src_sym_id, dst_sym_id, rel, via_member_id in cur.fetchall():
                        adj_bwd[dst_sym_id].append((src_sym_id, rel, via_member_id))

                next_bwd: list[int] = []
                for curr_id in bwd_level:
                    if len(meeting_edges) >= 3:
                        break
                    for prev_id, rel, via_member_id in adj_bwd.get(curr_id, ()):
                        if prev_id in fwd_visited:
                            if (prev_id, curr_id) not in seen_meeting_pairs:
                                seen_meeting_pairs.add((prev_id, curr_id))
                                meeting_edges.append((prev_id, curr_id, rel, via_member_id))
                                if len(meeting_edges) >= 3:
                                    break
                        elif prev_id not in bwd_visited:
                            bwd_visited.add(prev_id)
                            bwd_child[prev_id] = (curr_id, rel, via_member_id)
                            next_bwd.append(prev_id)
                bwd_level = next_bwd
                bwd_depth += 1

        if not meeting_edges:
            return []

        # 3. 僅為最終勝出的路徑節點 (<= max_depth) 批次查詢 symbols/members 名稱
        raw_paths: list[tuple[list[int], list[tuple[str, Optional[int]]]]] = []
        needed_sym_ids: set[int] = {start_id, target_id}
        needed_member_ids: set[int] = set()

        for u_id, v_id, mid_rel, mid_member_id in meeting_edges:
            left_nodes: list[int] = []
            left_edges: list[tuple[str, Optional[int]]] = []
            curr = u_id
            while curr != start_id:
                left_nodes.append(curr)
                needed_sym_ids.add(curr)
                p_id, p_rel, p_mid = fwd_parent[curr]
                left_edges.append((p_rel, p_mid))
                if p_mid is not None:
                    needed_member_ids.add(p_mid)
                curr = p_id
            left_nodes.append(start_id)
            left_nodes.reverse()
            left_edges.reverse()

            if mid_member_id is not None:
                needed_member_ids.add(mid_member_id)

            right_nodes: list[int] = [v_id]
            right_edges: list[tuple[str, Optional[int]]] = []
            needed_sym_ids.add(v_id)
            curr = v_id
            while curr != target_id:
                c_id, c_rel, c_mid = bwd_child[curr]
                right_edges.append((c_rel, c_mid))
                if c_mid is not None:
                    needed_member_ids.add(c_mid)
                right_nodes.append(c_id)
                needed_sym_ids.add(c_id)
                curr = c_id

            node_ids = left_nodes + right_nodes
            edge_infos = left_edges + [(mid_rel, mid_member_id)] + right_edges
            raw_paths.append((node_ids, edge_infos))

        sym_placeholders = ",".join("?" for _ in needed_sym_ids)
        sym_rows = cur.execute(
            f"SELECT id, name, release, interface FROM symbols WHERE id IN ({sym_placeholders})",
            tuple(needed_sym_ids),
        ).fetchall()
        sym_info: dict[int, tuple[str, str, str]] = {
            row[0]: (row[1], row[2], row[3]) for row in sym_rows
        }

        member_names: dict[int, str] = {}
        if needed_member_ids:
            mem_placeholders = ",".join("?" for _ in needed_member_ids)
            mem_rows = cur.execute(
                f"SELECT id, name FROM members WHERE id IN ({mem_placeholders})",
                tuple(needed_member_ids),
            ).fetchall()
            member_names = {row[0]: row[1] for row in mem_rows}

        found_paths = []
        for node_ids, edge_infos in raw_paths:
            if any(
                sym_info.get(nid, ("", "", ""))[1:] != (target_release, target_interface)
                for nid in node_ids
            ):
                continue
            nodes = [sym_info[nid][0] for nid in node_ids]
            steps = []
            for idx, (rel, mid) in enumerate(edge_infos):
                via = member_names.get(mid) or "get()" if mid is not None else "get()"
                steps.append({
                    "from": nodes[idx],
                    "to": nodes[idx + 1],
                    "via": via,
                    "rel": rel,
                })
            found_paths.append({
                "path_display": " -> ".join(nodes[:-1] + [f"{steps[-1]['via']} -> {nodes[-1]}"]),
                "nodes": nodes,
                "steps": steps,
                "release": target_release,
                "interface": target_interface,
            })

        return found_paths
    finally:
        cur.close()
