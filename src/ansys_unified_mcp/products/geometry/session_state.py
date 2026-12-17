"""Geometry 操作共用的連線識別與執行期間狀態。"""

import os
import concurrent.futures
import logging
from contextvars import ContextVar
from functools import wraps
from threading import Event, Lock, Thread, local

from ansys_unified_mcp.core.sessions import registry

PRODUCT = "geometry"
active_record = ContextVar("geometry_active_record", default=None)
launch_lock = Lock()
_launch_state = local()
_CLOSE_CLEANUP_TIMEOUT_S = 5.0
logger = logging.getLogger(__name__)


def endpoint_key(host, port, transport_mode):
    """保留預設端點的歷史鍵，其他端點使用完整身分。"""
    mode = transport_mode or "insecure"
    host = host.lower()
    if host in {"localhost", "127.0.0.1"}:
        host = "localhost"
    port = int(port if port is not None else os.environ.get("ANSRV_GEO_PORT", "50051"))
    if not 1 <= port <= 65535:
        raise ValueError("port must be between 1 and 65535")
    if host == "localhost" and mode == "insecure":
        return str(port)
    return f"{host}:{port}:{mode}"


def resolve_endpoint_key(host, port, transport_mode):
    """沿用既有記錄的鍵，未指定埠的新連線保留歷史 default 鍵。"""
    endpoint = endpoint_key(host, port, transport_mode)
    if registry.record(PRODUCT, endpoint) is not None:
        return endpoint
    legacy = registry.record(PRODUCT, "default")
    if legacy is not None and legacy.cache.get("endpoint") == endpoint:
        return "default"
    return "default" if port is None and legacy is None else endpoint


def acquire(key=None):
    """取得固定 record；內層操作重用外層已持有的 lease。"""
    current = active_record.get()
    if current is not None:
        if key is not None and registry.record(PRODUCT, key) is not current:
            return None, "different_session", False
        return current, None, False
    record, reason = registry.acquire_live(PRODUCT, key)
    return record, reason, record is not None


def serialized_launch(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not launch_lock.acquire(blocking=False):
            return {"ok": False, "error": "Geometry connection is busy."}
        _launch_state.handoff = False
        try:
            return fn(*args, **kwargs)
        finally:
            if not _launch_state.handoff:
                launch_lock.release()
    return wrapped


def apply_rpc_timeout(modeler, rpc_timeout):
    """於握手完成後回寫 client 的 `_grpc_health_timeout` 屬性。

    注意：在 `ansys-geometry-core 0.18.4` 中，`_grpc_health_timeout` 僅用於
    `GrpcClient.__init__` 呼叫 `wait_until_healthy` 的初始健康檢查階段，並不會強制
    設定連線後的 gRPC stub deadline（post-connect 長時間操作逾時仍依賴外層
    `_run_geom_long` 或各呼叫端執行預算控管）。此函式僅供在握手階段使用短
    `connect_timeout` 後，將該屬性還原為呼叫端設定的 `rpc_timeout`。
    """
    if modeler is None or rpc_timeout is None:
        return modeler
    grpc_client = getattr(modeler, "_grpc_client", None)
    if grpc_client is None:
        grpc_client = getattr(modeler, "client", None)
    if grpc_client is not None and hasattr(grpc_client, "_grpc_health_timeout"):
        # ansys-geometry-core 0.18.4 中 _grpc_health_timeout 僅影響 __init__ 的 wait_until_healthy，
        # 不具 post-connect gRPC stub deadline 效力；連線後長操作逾時由外層 _run_geom_long / 執行預算控制
        grpc_client._grpc_health_timeout = rpc_timeout
    return modeler


def cleanup_late_modeler(modeler, close_timeout=None):
    """以有上限的背景執行緒清理遲到的 Modeler，避免 close() 卡死永久鎖住 launch_lock。"""
    if modeler is None:
        return
    timeout = _CLOSE_CLEANUP_TIMEOUT_S if close_timeout is None else close_timeout
    done = Event()

    def _closer():
        try:
            modeler.close(close_design=False)
        except Exception:
            logger.exception("逾時連線的 Modeler 清理失敗")
        finally:
            done.set()

    Thread(target=_closer, daemon=True, name="geometry-late-close").start()
    if not done.wait(timeout=timeout):
        logger.warning("逾時連線的 Modeler close(close_design=False) 超過 %.1fs 未完成，提前釋放 launch_lock", timeout)


def construct_modeler(factory, timeout):
    """限制連線等待；逾時後由工作執行緒清理遲到的 Modeler。"""
    result = concurrent.futures.Future()
    decision = Event()
    accepted = [False]

    def worker():
        modeler = None
        try:
            modeler = factory()
            result.set_result(modeler)
        except BaseException as exc:
            result.set_exception(exc)
        finally:
            decision.wait()
            if not accepted[0]:
                try:
                    cleanup_late_modeler(modeler)
                finally:
                    launch_lock.release()

    Thread(target=worker, daemon=True, name="geometry-connect").start()
    try:
        modeler = result.result(timeout=timeout)
        accepted[0] = True
        return modeler
    except Exception as exc:
        if result.done() and result.exception() is not None:
            accepted[0] = True
            raise
        if isinstance(exc, concurrent.futures.TimeoutError):
            raise TimeoutError(f"Geometry connection timed out after {timeout} seconds.") from exc
        raise
    finally:
        if not accepted[0]:
            _launch_state.handoff = True
        decision.set()


def leased_script(fn):
    @wraps(fn)
    def wrapped(self, *args, **kwargs):
        key = kwargs.get("key")
        if key is None and len(args) >= 6:
            key = args[5]
        record, reason, owned = acquire(key)
        if record is None:
            return {"ok": False, "error": f"Geometry session unavailable: {reason}"}
        token = active_record.set(record)
        try:
            return fn(self, *args, **kwargs)
        finally:
            active_record.reset(token)
            if owned:
                record.lock.release()
    return wrapped
