"""ANSYS 聯邦知識圖譜子圖路由與 SQLite 高性能連線池 (Subgraph Router & Connection Pool)."""
from __future__ import annotations

import sqlite3
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from ansys_unified_mcp.analytics.apikb.federated_schemas import (
    DOMAIN_SUBGRAPH_FILES,
    DomainID,
    extract_domain_id,
    get_subgraph_filename,
)

# 專案路徑設定
REPO_ROOT = Path(__file__).resolve().parents[4]
DOCS_CLEAN_DIR = REPO_ROOT / "docs" / "Documentation_clean"
DEFAULT_SUBGRAPHS_DIR = DOCS_CLEAN_DIR / "subgraphs"
BRIDGE_DB_FILENAME = DOMAIN_SUBGRAPH_FILES[DomainID.BRIDGE]  # multiphysics_bridge.sqlite


def route_symbol_subgraph(symbol_uid: int, subgraphs_dir: Optional[Path] = None) -> Path:
    """O(1) 零查找子圖路由：直接根據 symbol_uid 回傳對應 SQLite 資料庫檔案路徑。

    計算複雜度嚴格為 O(1)：
    domain_id = (symbol_uid >> 56) & 0x7F
    """
    domain_id = extract_domain_id(symbol_uid)
    filename = get_subgraph_filename(domain_id)
    base_dir = Path(subgraphs_dir) if subgraphs_dir else DEFAULT_SUBGRAPHS_DIR
    return base_dir / filename


class SubgraphConnectionPool:
    """SQLite 高性能連線池，專為 < 0.5 ms 查詢設計。"""

    def __init__(self, subgraphs_dir: Optional[Path] = None):
        self.subgraphs_dir = Path(subgraphs_dir) if subgraphs_dir else DEFAULT_SUBGRAPHS_DIR
        self._connections: Dict[str, sqlite3.Connection] = {}
        self._lock = threading.Lock()

    def get_connection(self, db_path: Path) -> Optional[sqlite3.Connection]:
        resolved = db_path.resolve()
        path_str = str(resolved)
        with self._lock:
            conn = self._connections.get(path_str)
            if conn is not None:
                return conn

            if not resolved.is_file():
                return None

            # 唯讀模式開啟既有資料庫，避免在無資料庫時建立空檔
            conn = sqlite3.connect(resolved.as_uri() + "?mode=ro", uri=True, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            try:
                conn.execute("PRAGMA cache_size = -64000;")  # 64MB 快取
                conn.execute("PRAGMA temp_store = MEMORY;")
            except sqlite3.OperationalError:
                pass

            self._connections[path_str] = conn
            return conn

    def get_domain_connection(self, domain_id: Union[int, DomainID]) -> Optional[sqlite3.Connection]:
        filename = get_subgraph_filename(domain_id)
        db_path = self.subgraphs_dir / filename
        return self.get_connection(db_path)

    def get_bridge_connection(self) -> Optional[sqlite3.Connection]:
        # 優先於 subgraphs_dir 尋找，其次於父目錄尋找；若皆不存在則回傳 None
        primary = self.subgraphs_dir / BRIDGE_DB_FILENAME
        if primary.is_file():
            return self.get_connection(primary)
        secondary = self.subgraphs_dir.parent / BRIDGE_DB_FILENAME
        if secondary.is_file():
            return self.get_connection(secondary)
        return None

    def close_all(self):
        with self._lock:
            for conn in self._connections.values():
                try:
                    conn.close()
                except Exception:
                    pass
            self._connections.clear()


# 全域單例連線池
_GLOBAL_POOL: Optional[SubgraphConnectionPool] = None
_POOL_LOCK = threading.Lock()


def get_global_pool(subgraphs_dir: Optional[Path] = None) -> SubgraphConnectionPool:
    global _GLOBAL_POOL
    with _POOL_LOCK:
        if _GLOBAL_POOL is None or (subgraphs_dir and _GLOBAL_POOL.subgraphs_dir != Path(subgraphs_dir)):
            if _GLOBAL_POOL is not None:
                _GLOBAL_POOL.close_all()
            _GLOBAL_POOL = SubgraphConnectionPool(subgraphs_dir)
        return _GLOBAL_POOL


@dataclass
class PathResult:
    from_uid: int
    to_uid: int
    hop_count: int
    path_semantics: str
    path_hash: int
    edge_chain: List[Dict[str, Any]]
    stage: str  # 'STAGE_A_DIRECT' | 'STAGE_B_HUB_JOIN' | 'CROSS_DOMAIN_BRIDGE'
    query_time_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "from_uid": self.from_uid,
            "to_uid": self.to_uid,
            "hop_count": self.hop_count,
            "path_semantics": self.path_semantics,
            "path_hash": self.path_hash,
            "edge_chain": self.edge_chain,
            "stage": self.stage,
            "query_time_ms": round(self.query_time_ms, 3),
        }
