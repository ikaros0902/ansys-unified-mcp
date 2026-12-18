import psutil
import socket
import logging
import threading
import time
import json
from pathlib import Path
from typing import Optional, List, Dict, Any

logger = logging.getLogger(__name__)

_REPO_ROOT = Path(__file__).resolve().parents[3]
_LEGACY_REGISTRY_DIR = _REPO_ROOT / "workbench_queue" / "registry"
_UNSET = object()
_INITIAL_DEFAULT_REGISTRY_DIR: Optional[Path] = None


def get_shared_registry_dir() -> Path:
    """於執行期延遲解析共享註冊目錄，避免匯入時觸發磁碟建立。"""
    from ansys_unified_mcp.core.paths import resolve_shared_registry_dir

    return resolve_shared_registry_dir()


def get_runtime_registry_dir() -> Path:
    """於執行期延遲解析本機執行期註冊目錄。"""
    from ansys_unified_mcp.core.paths import resolve_runtime_dir

    return resolve_runtime_dir() / "queue" / "registry"


def _get_default_registry_dir(shared_dir: Path) -> Path:
    override = globals().get("_DEFAULT_REGISTRY_DIR", _UNSET)
    if override is not _UNSET and override != _INITIAL_DEFAULT_REGISTRY_DIR:
        return override
    return shared_dir


def __getattr__(name: str) -> Any:
    global _INITIAL_DEFAULT_REGISTRY_DIR
    if name == "_SHARED_REGISTRY_DIR":
        return get_shared_registry_dir()
    if name == "_RUNTIME_REGISTRY_DIR":
        return get_runtime_registry_dir()
    if name == "_DEFAULT_REGISTRY_DIR":
        shared = get_shared_registry_dir()
        if _INITIAL_DEFAULT_REGISTRY_DIR is None:
            _INITIAL_DEFAULT_REGISTRY_DIR = shared
        return shared
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


class ConnectionManager:
    """自動連線管理器：負責掃描、探測與附加至正在執行的 ANSYS 實例。"""

    def __init__(self):
        from ansys_unified_mcp.config import config

        self.config = config
        
    def _is_port_open(self, port: int, host: str = "127.0.0.1") -> bool:
        """測試特定的 TCP port 是否在監聽中。

        Windows 上被拒絕的連線可能丟 ConnectionRefusedError、ConnectionResetError
        或一般 OSError；一律視為未開啟，避免例外外溢。
        """
        if not isinstance(port, int) or isinstance(port, bool) or not (0 <= port <= 65535):
            return False

        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.2)
                try:
                    s.connect((host, port))
                    return True
                except (OSError, OverflowError, TypeError, ValueError):
                    return False
        except (OSError, OverflowError, TypeError, ValueError):
            return False

    def find_pid_by_port(self, port: int) -> Optional[int]:
        """查詢本機哪個進程正在監聽指定 TCP port，回傳其 PID。

        供 Port/PID 回顯使用：各產品 facade 的 connect/launch 成功後，可用連線到的
        埠號反查 PID 放進回傳信封，不需仰賴僅 Mechanical/Workbench 有寫入的
        workbench_queue/registry/。任何權限不足或查詢失敗的情況皆回傳 None，不拋出例外。
        """
        if not isinstance(port, int) or isinstance(port, bool) or not (0 <= port <= 65535):
            return None
        try:
            for conn in psutil.net_connections(kind="tcp"):
                if (
                    conn.status == psutil.CONN_LISTEN
                    and conn.laddr
                    and conn.laddr.port == port
                    and conn.pid is not None
                ):
                    return conn.pid
        except (psutil.Error, PermissionError, OSError):
            return None
        return None

    def _find_port_by_process(
        self,
        process_key: str,
        start_port: int,
        end_port: int,
        label: str,
    ) -> Optional[int]:
        """透過 psutil.net_connections(kind="tcp") 依目標 EXE PID 與埠號範圍反查最低監聽埠。"""
        if (
            isinstance(start_port, bool)
            or isinstance(end_port, bool)
            or not isinstance(start_port, int)
            or not isinstance(end_port, int)
            or start_port > end_port
        ):
            return None
        lo = max(1, start_port)
        hi = min(65535, end_port)
        if lo > hi:
            return None

        procs = self.find_running_ansys_processes().get(process_key, [])
        target_pids: set[int] = set()
        for p in procs:
            if p is None:
                continue
            pid = getattr(p, "pid", None)
            if pid is None and hasattr(p, "info") and isinstance(p.info, dict):
                pid = p.info.get("pid")
            if isinstance(pid, int) and not isinstance(pid, bool):
                target_pids.add(pid)
        if not target_pids:
            return None

        candidate_ports: list[int] = []
        try:
            for conn in psutil.net_connections(kind="tcp"):
                if (
                    conn.status == psutil.CONN_LISTEN
                    and conn.laddr
                    and lo <= conn.laddr.port <= hi
                    and conn.pid in target_pids
                ):
                    candidate_ports.append(int(conn.laddr.port))
        except (psutil.AccessDenied, psutil.Error, PermissionError, OSError) as exc:
            logger.debug("psutil.net_connections 查詢 %s 埠失敗: %s", label, exc)
            for p in procs:
                if p is None or not hasattr(p, "net_connections"):
                    continue
                try:
                    for conn in p.net_connections(kind="tcp"):
                        if (
                            conn.status == psutil.CONN_LISTEN
                            and conn.laddr
                            and lo <= conn.laddr.port <= hi
                        ):
                            candidate_ports.append(int(conn.laddr.port))
                except (
                    psutil.AccessDenied,
                    psutil.NoSuchProcess,
                    psutil.ZombieProcess,
                    psutil.Error,
                    PermissionError,
                    OSError,
                ):
                    continue

        if not candidate_ports:
            return None
        selected = min(candidate_ports)
        logger.info(f"偵測到可能的 {label} gRPC 服務於 Port {selected}")
        return selected

    def scan_for_mechanical_grpc(self, start_port: int = 10000, end_port: int = 10050) -> Optional[int]:
        """
        透過 AnsysWBU.exe PID 查詢本地開放的 Mechanical gRPC port (通常 10000+)。
        當 ACT 外掛自動執行 StartGrpcServer() 後，此函數能抓到該 Port。
        """
        return self._find_port_by_process("mechanical", start_port, end_port, "Mechanical")

    def scan_for_spaceclaim_grpc(self, start_port: int = 50051, end_port: int = 50070) -> Optional[int]:
        """
        透過 SpaceClaim.exe PID 查詢 SpaceClaim gRPC (預設 50051 起)。
        SpaceClaim 的 Python Add-in 啟動時會綁定至該 Port。
        """
        return self._find_port_by_process("spaceclaim", start_port, end_port, "SpaceClaim")

    def cleanup_zombie_spaceclaim(self, active_port: int = 50051) -> List[int]:
        """清理未監聽任何作用通訊埠的 SpaceClaim.exe 殭屍進程。

        保護正在監聽 active_port 或其他合法通訊埠的多實例 SpaceClaim 進程；
        若 psutil.net_connections 遭遇權限不足 (AccessDenied) 則安全略過以免誤殺。
        """
        cleaned_pids: List[int] = []
        try:
            procs = self.find_running_ansys_processes().get("spaceclaim", [])
            if not procs:
                return cleaned_pids
            try:
                conns = psutil.net_connections(kind="tcp")
            except (psutil.AccessDenied, psutil.Error, PermissionError, OSError) as exc:
                logger.warning(f"無法查詢 TCP 監聽連線 ({exc})，跳過 SpaceClaim 殭屍清理以避免誤殺")
                return cleaned_pids

            protected_pids: set[int] = set()
            valid_active_port = (
                isinstance(active_port, int)
                and not isinstance(active_port, bool)
                and 0 <= active_port <= 65535
            )
            for conn in conns:
                if conn.status == psutil.CONN_LISTEN and conn.laddr and conn.pid is not None:
                    protected_pids.add(conn.pid)
                    if valid_active_port and conn.laddr.port == active_port:
                        protected_pids.add(conn.pid)

            for p in procs:
                try:
                    pid = p.pid
                    if pid in protected_pids:
                        continue
                    logger.info(f"發現未監聽任何埠的殘留 SpaceClaim 進程 (PID: {pid})，執行清理")
                    p.terminate()
                    try:
                        p.wait(timeout=2)
                    except psutil.TimeoutExpired:
                        p.kill()
                    cleaned_pids.append(pid)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
        except Exception as e:
            logger.warning(f"清理 SpaceClaim 殭屍進程時發生例外: {e}")
        return cleaned_pids

    def find_mechanical_instances(self) -> List[Dict[str, Any]]:
        """尋找所有運行中的 Mechanical 實例（包含 PID 與 gRPC Port）。"""
        procs = self.find_running_ansys_processes().get("mechanical", [])
        if not procs:
            return []
        port = self.scan_for_mechanical_grpc()
        results = []
        for p in procs:
            try:
                results.append({
                    "pid": p.pid,
                    "name": p.name(),
                    "grpc_port": port,
                    "status": p.status()
                })
            except Exception:
                pass
        return results

    def find_all_instances(self) -> Dict[str, Any]:
        """統一回傳所有 ANSYS 產品進程與偵測到的通訊埠。"""
        procs = self.find_running_ansys_processes()

        def _get_proc_summary(p: Optional[psutil.Process]) -> Dict[str, Any]:
            if p is None:
                return {"pid": None, "name": ""}
            try:
                name = p.name()
            except Exception:
                name = p.info.get("name", "") if hasattr(p, "info") and isinstance(p.info, dict) else ""
            return {"pid": getattr(p, "pid", None), "name": name}

        return {
            "mechanical": [_get_proc_summary(p) for p in procs.get("mechanical", [])],
            "workbench": [_get_proc_summary(p) for p in procs.get("workbench", [])],
            "fluent": [_get_proc_summary(p) for p in procs.get("fluent", [])],
            "spaceclaim": [_get_proc_summary(p) for p in procs.get("spaceclaim", [])],
            "optislang": [_get_proc_summary(p) for p in procs.get("optislang", [])],
            "detected_ports": {
                "mechanical_grpc": self.scan_for_mechanical_grpc(),
                "spaceclaim_grpc": self.scan_for_spaceclaim_grpc(),
                "fluent_grpc": self.scan_for_fluent_grpc()
            }
        }

    def find_running_ansys_processes(self) -> Dict[str, List[psutil.Process]]:
        """
        利用 psutil 尋找當前正在執行的 ANSYS 相關進程。
        """
        processes = {
            "workbench": [],
            "mechanical": [],
            "fluent": [],
            "spaceclaim": [],
            "optislang": []
        }
        
        try:
            for proc in psutil.process_iter(['name', 'exe', 'pid']):
                if proc is None:
                    continue
                try:
                    info = getattr(proc, "info", None)
                    if not isinstance(info, dict):
                        continue
                    raw_name = info.get("name")
                    name = raw_name.lower() if raw_name else ""
                    
                    if name == "runwb2.exe":
                        processes["workbench"].append(proc)
                    elif name == "ansyswbu.exe":
                        processes["mechanical"].append(proc)
                    elif name == "fluent.exe":
                        processes["fluent"].append(proc)
                    elif name == "spaceclaim.exe":
                        processes["spaceclaim"].append(proc)
                    elif name == "optislang.exe":
                        processes["optislang"].append(proc)
                except (psutil.Error, Exception):
                    pass

        except (psutil.Error, RuntimeError, Exception):
            pass
                
        return processes

    def attach_to_workbench(self) -> bool:
        """
        嘗試檢查 Workbench 是否在執行中，並確認通訊是否暢通。
        由於 Workbench 採用 File-Queue IPC，此處主要確認進程存在。
        """
        procs = self.find_running_ansys_processes().get("workbench", [])
        if procs:
            pid = procs[0].info["pid"] if (hasattr(procs[0], "info") and isinstance(procs[0].info, dict) and "pid" in procs[0].info) else getattr(procs[0], "pid", None)
            logger.info(f"發現執行中的 Workbench (PID: {pid})")
            return True
        return False
        
    def scan_for_fluent_grpc(self, start_port: int = 50052, end_port: int = 50070) -> Optional[int]:
        """透過 fluent.exe PID 查詢 Fluent gRPC server 埠（Fluent 以 -sgui/server 模式開啟時綁定的埠）。"""
        return self._find_port_by_process("fluent", start_port, end_port, "Fluent")

    def attach_to_fluent(self) -> Optional[int]:
        """偵測執行中的 Fluent，並掃描其 gRPC 埠範圍（不再寫死單一埠）。"""
        procs = self.find_running_ansys_processes().get("fluent", [])
        if not procs:
            return None
        pid = procs[0].info["pid"] if (hasattr(procs[0], "info") and isinstance(procs[0].info, dict) and "pid" in procs[0].info) else getattr(procs[0], "pid", None)
        logger.info(f"發現執行中的 Fluent (PID: {pid})")
        return self.scan_for_fluent_grpc()

    def get_registered_instances(self, registry_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
        """讀取 registry 目錄，獲取所有運行中的 ANSYS 實例，過濾已關閉的 PID 並視情境清理失效檔案。"""
        if registry_dir is not None:
            candidate_dirs = [registry_dir]
            cleanup_dead = True
        else:
            cleanup_dead = False
            shared_dir = get_shared_registry_dir()
            default_dir = _get_default_registry_dir(shared_dir)
            if default_dir != shared_dir:
                candidate_dirs = [default_dir]
            else:
                candidate_dirs = [default_dir, get_runtime_registry_dir(), _LEGACY_REGISTRY_DIR]

        seen_pids = set()
        instances = []

        for reg_dir in candidate_dirs:
            if not reg_dir or not reg_dir.exists():
                continue

            for f in reg_dir.glob("*.json"):
                try:
                    pid = int(f.stem)
                    if pid in seen_pids:
                        continue

                    # 檢查進程是否仍然存在，不存在則過濾（僅顯式指定 registry_dir 時清理檔案）
                    if not psutil.pid_exists(pid):
                        if cleanup_dead:
                            try:
                                f.unlink()
                            except OSError:
                                pass
                        continue

                    with open(f, "r", encoding="utf-8") as fp:
                        data = json.load(fp)
                        if isinstance(data, dict):
                            seen_pids.add(pid)
                            # 補齊可識別的 ANSYS 版本
                            if "ansys_version" not in data:
                                try:
                                    proc = psutil.Process(pid)
                                    exe_path = proc.exe()
                                    data["exe_path"] = exe_path
                                    # 嘗試從路徑判斷版本 (e.g. v251 -> 251)
                                    import re
                                    m = re.search(r"[\\/]v(\d{3})[\\/]", exe_path)
                                    if m:
                                        data["ansys_version"] = m.group(1)
                                except Exception:
                                    pass
                            instances.append(data)
                except Exception as e:
                    logger.warning(f"無法讀取註冊檔案 {f}: {e}")

        return instances

_connection_manager_instance: Optional[ConnectionManager] = None
_connection_manager_lock = threading.Lock()


def get_connection_manager() -> ConnectionManager:
    """延遲取得全域 ConnectionManager 單例，避免匯入模組時即觸發設定與 I/O 初始化。"""
    global _connection_manager_instance
    if _connection_manager_instance is None:
        with _connection_manager_lock:
            if _connection_manager_instance is None:
                _connection_manager_instance = ConnectionManager()
    return _connection_manager_instance


class _ConnectionManagerProxy:
    """向後相容的延遲代理物件，支援 ``isinstance(connection_manager, ConnectionManager)``。"""

    @property
    def __class__(self) -> type[ConnectionManager]:
        return ConnectionManager

    def __getattr__(self, name: str) -> Any:
        return getattr(get_connection_manager(), name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(get_connection_manager(), name, value)

    def __delattr__(self, name: str) -> None:
        delattr(get_connection_manager(), name)

    def __repr__(self) -> str:
        if _connection_manager_instance is None:
            return "<LazyConnectionManagerProxy (uninitialized)>"
        return repr(_connection_manager_instance)


# 全域連線管理器延遲代理（保持既有匯入路徑與 isinstance 契約相容）
connection_manager: ConnectionManager = _ConnectionManagerProxy()  # type: ignore[assignment]

