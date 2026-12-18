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
from typing import Callable, Literal, TypeVar
import threading
import logging
import math
import numbers

logger = logging.getLogger(__name__)

T = TypeVar("T")

# Dual bounded thread pools: isolate fast health probes from slow solve/launch calls.
_PROBE_MAX_WORKERS = 4
_SOLVE_MAX_WORKERS = 8
_MAX_WORKERS = _SOLVE_MAX_WORKERS

probe_pool = ThreadPoolExecutor(max_workers=_PROBE_MAX_WORKERS, thread_name_prefix="ansys-probe-call")
solve_pool = ThreadPoolExecutor(max_workers=_SOLVE_MAX_WORKERS, thread_name_prefix="ansys-solve-call")
_executor = solve_pool


class _PoolState:
    """追蹤單一執行緒池的忙碌配額與對應 Executor。"""

    def __init__(self, max_workers: int, executor_getter: Callable[[], ThreadPoolExecutor]) -> None:
        self.max_workers = max_workers
        self._get_executor = executor_getter
        self.pending = 0
        self.lock = threading.Lock()

    @property
    def executor(self) -> ThreadPoolExecutor:
        return self._get_executor()

    def status(self) -> dict:
        with self.lock:
            return {
                "max_workers": self.max_workers,
                "pending": self.pending,
                "available": self.max_workers - self.pending,
            }


_POOLS: dict[str, _PoolState] = {
    "probe": _PoolState(_PROBE_MAX_WORKERS, lambda: probe_pool),
    "solve": _PoolState(_SOLVE_MAX_WORKERS, lambda: solve_pool),
}


def pool_status(pool: Literal["probe", "solve"] | None = None) -> dict:
    """Return thread pool status for diagnostics."""
    if pool is not None:
        state = _POOLS.get(pool)
        if state is None:
            raise ValueError(f"Unknown pool {pool!r}; expected 'probe' or 'solve'.")
        return state.status()
    probe_stat = _POOLS["probe"].status()
    solve_stat = _POOLS["solve"].status()
    total_max = probe_stat["max_workers"] + solve_stat["max_workers"]
    total_pending = probe_stat["pending"] + solve_stat["pending"]
    return {
        "max_workers": total_max,
        "pending": total_pending,
        "available": total_max - total_pending,
        "probe": probe_stat,
        "solve": solve_stat,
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


def run_with_timeout(
    fn: Callable[..., T],
    *args,
    timeout: float,
    pool: Literal["probe", "solve"] = "solve",
    on_timeout: Callable[[], None] | None = None,
    **kwargs,
) -> T:
    """有界等待；已開始的宿主操作須真正完成才釋放名額。"""
    validate_timeout(timeout)
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    state = _POOLS.get(pool)
    if state is None:
        raise ValueError(f"Unknown pool {pool!r}; expected 'probe' or 'solve'.")
    with state.lock:
        if state.pending >= state.max_workers:
            raise BlockingCallTimeout(
                f"Thread pool '{pool}' exhausted ({state.pending}/{state.max_workers} workers busy). "
                "Some ANSYS sessions may be unresponsive."
            )
        state.pending += 1

    def completed(_future=None):
        with state.lock:
            state.pending -= 1

    try:
        future = state.executor.submit(fn, *args, **kwargs)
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
        logger.warning("Timeout after %.1fs on '%s' pool; queued operation cancelled=%s.", timeout, pool, cancelled)
        if on_timeout is not None:
            try:
                on_timeout()
            except Exception:
                logger.warning("on_timeout callback failed after %.1fs timeout.", timeout, exc_info=True)
        raise BlockingCallTimeout(
            f"Operation exceeded {timeout}s timeout; "
            + ("queued operation cancelled." if cancelled else "operation is still running."),
            future=future,
        ) from exc
