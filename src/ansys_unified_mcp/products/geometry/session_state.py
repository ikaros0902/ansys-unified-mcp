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
                    if modeler is not None:
                        modeler.close(close_design=False)
                except Exception:
                    logger.exception("逾時連線的 Modeler 清理失敗")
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
