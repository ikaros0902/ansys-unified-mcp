"""Shared timeout wrapper for blocking calls into external ANSYS sessions.

Some product controllers (Mechanical, optiSLang, Workbench) call directly into
PyAnsys client objects whose underlying gRPC/IPC calls have no built-in
timeout. If the target application hangs (e.g. blocked by a modal dialog, a
deadlocked CAD operation, or a lost network peer), the call blocks the
calling thread indefinitely and the MCP tool invocation never returns to the
client.

This module is a best-effort mitigation: run the blocking call in a worker
thread and give up waiting after ``timeout`` seconds, raising
``BlockingCallTimeout`` so the caller can surface a prompt error instead of
hanging forever. This does NOT cancel the underlying call — Python has no
safe way to force-kill a thread — so the worker keeps running in the
background until the call itself returns or errors. The guarantee is only
that the *caller* (the MCP tool response) gets control back promptly; it is
not true cancellation.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as _FutureTimeoutError
from typing import Callable, TypeVar
import threading
import logging
import math
import numbers

logger = logging.getLogger(__name__)

T = TypeVar("T")

# One shared, bounded pool for the whole process.
_MAX_WORKERS = 8
_pending_count = 0
_pending_lock = threading.Lock()

_executor = ThreadPoolExecutor(max_workers=_MAX_WORKERS, thread_name_prefix="ansys-blocking-call")

def pool_status() -> dict:
    """Return thread pool status for diagnostics."""
    with _pending_lock:
        return {
            "max_workers": _MAX_WORKERS,
            "pending": _pending_count,
            "available": _MAX_WORKERS - _pending_count,
        }

class BlockingCallTimeout(Exception):
    """等待逾時；future 供呼叫端延後清理仍在使用的資源。"""

    def __init__(self, message: str, future=None) -> None:
        super().__init__(message)
        self.future = future


def validate_timeout(timeout, *, allow_none=False, allow_zero=False):
    """在提交工作前拒絕無法安全等待的逾時值。"""
    if timeout is None and allow_none:
        return
    if (isinstance(timeout, bool) or not isinstance(timeout, numbers.Real)
            or timeout > threading.TIMEOUT_MAX or timeout < 0
            or not math.isfinite(timeout) or (timeout == 0 and not allow_zero)):
        raise ValueError("timeout must be a finite nonnegative number within threading.TIMEOUT_MAX")


def run_with_timeout(fn: Callable[..., T], *args, timeout: float, **kwargs) -> T:
    """有界等待；已開始的宿主操作須真正完成才釋放名額。"""
    global _pending_count
    validate_timeout(timeout)
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    with _pending_lock:
        if _pending_count >= _MAX_WORKERS:
            raise BlockingCallTimeout(
                f"Thread pool exhausted ({_pending_count}/{_MAX_WORKERS} workers busy). "
                "Some ANSYS sessions may be unresponsive."
            )
        _pending_count += 1

    def completed(_future=None):
        global _pending_count
        with _pending_lock:
            _pending_count -= 1

    try:
        future = _executor.submit(fn, *args, **kwargs)
    except BaseException:
        completed()
        raise
    future.add_done_callback(completed)
    try:
        return future.result(timeout=timeout)
    except _FutureTimeoutError as exc:
        # 工作本身拋出的 TimeoutError 仍須原樣傳回。
        if future.done():
            return future.result()
        cancelled = future.cancel()
        logger.warning("Timeout after %.1fs; queued operation cancelled=%s.", timeout, cancelled)
        raise BlockingCallTimeout(
            f"Operation exceeded {timeout}s timeout; "
            + ("queued operation cancelled." if cancelled else "operation is still running."),
            future=future,
        ) from exc
