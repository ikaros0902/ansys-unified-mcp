"""Workbench product facade (PyWorkbench / ansys-workbench-core).

Official client/server transport for Ansys Workbench. Intended to supersede the
hand-rolled file-IPC bridge (``bridges/workbench_filequeue.py``) and the
batch-journal job launcher (``bridges/workbench_batch.py``) for real Workbench
project orchestration: create/link systems, drive Engineering Data / Geometry /
Model cells, and hand a cell off to a solver-specific PyAnsys server
(Mechanical / Fluent / Sherlock).

Core primitive (aligns with the project's thin script-runner design):
``run_script(script)`` sends a Workbench journal (Python) command string to the
server via ``WorkbenchClient.run_script_string`` and returns the journal's
``wb_script_result`` value.

Sessions live in the shared ``SessionRegistry``, keyed by port (or ``"launched"``),
consistent with ``MechanicalController``.

STATUS: VERIFIED @2026-10-07 (Phase 1, option B). Validated against a live
Workbench server (v261): launch -> run_script (template probe) -> exit round-trip
succeeded (``wb_script_result`` returned '/Schematic/Template:Static Structural
(ANSYS)'). Note: cold launch took ~192s, which exceeds the default per-call
script timeout; keep that in mind for long-running journals. The legacy file-IPC
bridge and batch job launcher remain in place as fallback until Phase 1 cleanup.
"""

from __future__ import annotations

import itertools
import os
import posixpath
import threading
import time
from pathlib import Path, PurePath
from typing import Optional

from ansys_unified_mcp.core.script_guard import check_script
from ansys_unified_mcp.core.security_middleware import (
    SecurityGatePermissionError,
    SessionZeroExecutionError,
    security_middleware,
)
from ansys_unified_mcp.core.sessions import registry
from ansys_unified_mcp.core.timeout import BlockingCallTimeout, run_with_timeout

PRODUCT = "workbench"

# Module-level probe cache and TTL (shared with controller class), guarded by _PROBE_LOCK.
_PROBE_CACHE: dict[tuple[int, int], float] = {}
_PROBE_LOCK = threading.Lock()
_PROBE_TOKEN_SEQ = itertools.count(1)
_PROBE_TTL = 10.0

# Default budget for a single run_script()/run_script_file() call (see
# core/timeout.py caveat: this bounds the caller's wait, not the server call).
# Workbench journal 可能長時間執行（實機驗證：冷啟動耗時約 192 秒），60 秒的舊預設
# 容易在尚未真正失敗時就被誤殺，因此拉高到 300 秒以涵蓋常見的冷啟動與長批次腳本情境。
DEFAULT_SCRIPT_TIMEOUT = 300.0
_LAUNCH_TIMEOUT = DEFAULT_SCRIPT_TIMEOUT
_CONNECT_TIMEOUT = 15.0


def _normalize_workdir(client_workdir):
    import os

    return os.path.normcase(os.path.abspath(os.path.expanduser(client_workdir))) if client_workdir else None


def _endpoint_key(port, host, security, client_workdir):
    import hashlib
    import json

    normalized_host = (host or "localhost").strip().lower().rstrip(".")
    if normalized_host in ("localhost", "127.0.0.1"):
        normalized_host = "localhost"
    import tempfile

    workdir = _normalize_workdir(client_workdir or tempfile.gettempdir())
    default_workdir = _normalize_workdir(tempfile.gettempdir())
    if normalized_host == "localhost" and security == "mtls" and workdir == default_workdir:
        return str(port)
    profile = json.dumps([normalized_host, port, security, workdir], ensure_ascii=True)
    return f"{port}:{hashlib.sha256(profile.encode()).hexdigest()}"


def _server_version(client):
    try:
        return getattr(client, "server_version", "unknown")
    except Exception:  # noqa: BLE001
        return "unknown"


_CONNECT_LOCK = threading.RLock()


class WorkbenchScriptResult(str):
    """String-compatible journal result with explicit outcome metadata."""

    def __new__(cls, value: str, status: str):
        result = super().__new__(cls, value)
        result.status = status
        return result


_PROBE_SCRIPT = "import json\nwb_script_result = json.dumps('ansys_mcp_probe_ok')"
_PROBE_RESULT = "ansys_mcp_probe_ok"


def _check_workbench_source(source: str, context: str) -> str | None:
    import re

    if re.search(r"\$\$\w+%%(((?!%%).)*)%%", source):
        return "Error: Workbench SDK template syntax is not supported."
    is_safe, warnings = security_middleware.guard_script(
        source,
        context=context,
        checker=check_script,
    )
    if not is_safe:
        return "Error: Script blocked by security guard: " + "; ".join(warnings)
    return None


def _validate_relative_name(relative_path: str) -> None:
    """Reject empty, NUL-containing, absolute, drive-qualified, or escaping relative paths."""
    if not isinstance(relative_path, str) or not relative_path.strip() or "\x00" in relative_path:
        raise ValueError("Invalid relative path within Workbench workdir.")
    normalized_slashes = relative_path.replace("\\", "/")
    pure = PurePath(relative_path)
    has_windows_drive = len(relative_path) >= 2 and relative_path[1] == ":" and relative_path[0].isalpha()
    if (
        pure.is_absolute()
        or bool(pure.anchor)
        or bool(pure.drive)
        or has_windows_drive
        or normalized_slashes.startswith("/")
    ):
        raise ValueError("Absolute path is not allowed outside Workbench workdir.")
    normed = posixpath.normpath(normalized_slashes)
    if normed in (".", "..") or normed.startswith("../"):
        raise ValueError(f"Path escapes Workbench workdir: {relative_path}")


def _resolve_within_workdir(workdir: str | Path, relative_path: str, *, allow_dir: bool = False) -> Path:
    """Resolve relative_path inside workdir and block directory traversal or symlink escape."""
    _validate_relative_name(relative_path)
    root = Path(workdir).resolve()
    resolved = (root / relative_path).resolve()
    if not resolved.is_relative_to(root) or (not allow_dir and resolved == root):
        raise ValueError(f"Path escapes Workbench workdir: {relative_path}")
    return resolved


class WorkbenchController:
    """Owns Workbench (PyWorkbench) client sessions via the shared SessionRegistry."""

    _PROBE_CACHE = _PROBE_CACHE
    _PROBE_TTL = _PROBE_TTL

    @staticmethod
    def _probe_cache_key(client) -> tuple[int, int]:
        """以 (id(client), record_token) 組合鍵避免 CPython 記憶體位址重用造成誤快取。"""
        token = 0
        with registry._lock:
            for scope, sessions in registry._sessions.items():
                if scope == PRODUCT or scope.endswith(f"::{PRODUCT}"):
                    for rec in sessions.values():
                        if rec.instance is client:
                            tok = rec.cache.get("_probe_token")
                            if tok is None:
                                tok = next(_PROBE_TOKEN_SEQ)
                                rec.cache["_probe_token"] = tok
                            token = tok
                            break
                    if token:
                        break
        return (id(client), token)

    def _invalidate_probe_cache(self, client, record=None) -> None:
        client_id = id(client)
        tok = record.cache.get("_probe_token") if record is not None else None
        with _PROBE_LOCK:
            if tok is not None:
                self._PROBE_CACHE.pop((client_id, tok), None)
            stale_keys = [k for k in self._PROBE_CACHE if isinstance(k, tuple) and len(k) == 2 and k[0] == client_id]
            for k in stale_keys:
                self._PROBE_CACHE.pop(k, None)

    def _probe_session(self, client) -> bool:
        """Lightweight liveness check, cached for ``_PROBE_TTL`` seconds per client.

        Mirrors ``MechanicalController._probe_session``: a cheap no-op journal
        call surfaces a dead/unresponsive gRPC channel without
        paying the cost on every single tool invocation.
        """
        key = self._probe_cache_key(client)
        now = time.monotonic()
        with _PROBE_LOCK:
            cached_ts = self._PROBE_CACHE.get(key)
            if cached_ts is not None and (now - cached_ts) < self._PROBE_TTL:
                return True
        try:
            ok = client.run_script_string(_PROBE_SCRIPT) == _PROBE_RESULT
        except Exception:
            ok = False
        with _PROBE_LOCK:
            if ok:
                self._PROBE_CACHE[key] = now
            else:
                self._PROBE_CACHE.pop(key, None)
        return ok

    def _acquire_for_script(self, key, deadline):
        record, reason = registry.acquire_live(PRODUCT, key)
        if record is None:
            return None, reason
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            record.lock.release()
            return None, "timeout"
        try:
            alive = run_with_timeout(self._probe_session, record.instance, timeout=remaining, pool="probe")
        except BlockingCallTimeout as exc:
            if exc.future is None:
                record.lock.release()
            else:
                def finish_probe(_future):
                    registry.drop_if_record(PRODUCT, key, record)
                    self._invalidate_probe_cache(record.instance, record)
                    record.lock.release()
                exc.future.add_done_callback(finish_probe)
            return None, "timeout"
        except Exception:
            alive = False
        if not alive:
            registry.drop_if_record(PRODUCT, key, record)
            self._invalidate_probe_cache(record.instance, record)
            record.lock.release()
            return None, "dead"
        return record, None

    def _client(self, key: Optional[str] = None):
        record, _reason = registry.acquire_live(PRODUCT, key, probe_fn=self._probe_session)
        if record is None:
            return None
        try:
            return record.instance
        finally:
            record.lock.release()

    def launch(
        self,
        show_gui: bool = True,
        version: Optional[str] = None,
        port: int = -1,
        use_insecure_connection: bool = False,
        host: Optional[str] = None,
        server_workdir: Optional[str] = None,
        client_workdir: Optional[str] = None,
    ) -> dict:
        """Launch a new Workbench server and connect a client (PyWorkbench)."""
        import tempfile

        client_workdir = _normalize_workdir(client_workdir or tempfile.gettempdir())
        try:
            if client_workdir:
                security_middleware.guard_path(client_workdir, access_type="write")
            if server_workdir:
                security_middleware.guard_path(server_workdir, access_type="write")
            security_middleware.guard_binary_launch(
                "runwb2.exe",
                requires_gui=show_gui,
                has_headless_flags=not show_gui,
            )
        except (SecurityGatePermissionError, SessionZeroExecutionError) as exc:
            return security_middleware.format_security_error(exc)

        try:
            from ansys.workbench.core import launch_workbench
        except ImportError:
            return {"ok": False, "error": "ansys-workbench-core not installed."}

        def _cleanup_late_launch(fut) -> None:
            if fut.cancelled() or fut.exception() is not None:
                return
            try:
                late_client = fut.result()
            except Exception:
                return
            exit_fn = getattr(late_client, "exit", None)
            if callable(exit_fn):
                try:
                    exit_fn()
                except Exception:
                    pass

        with _CONNECT_LOCK:
            try:
                client = run_with_timeout(
                    launch_workbench,
                    show_gui=show_gui,
                    version=version,
                    client_workdir=client_workdir,
                    server_workdir=server_workdir,
                    port=port,
                    use_insecure_connection=use_insecure_connection,
                    host=host,
                    timeout=_LAUNCH_TIMEOUT,
                    pool="solve",
                )
            except BlockingCallTimeout as exc:
                if exc.future is not None:
                    exc.future.add_done_callback(_cleanup_late_launch)
                return {"ok": False, "error": str(exc)}
            except Exception:  # noqa: BLE001
                return {"ok": False, "error": "Workbench operation failed."}

            import uuid

            resolved_port = getattr(client, "_server_port", None) or getattr(client, "_port", None)
            resolved_port = resolved_port or (port if port and port > 0 else None)
            if resolved_port:
                resolved_host = getattr(client, "_server_host", None) or host
                security = getattr(client, "_server_security", None) or (
                    "insecure" if use_insecure_connection else "mtls"
                )
                key = _endpoint_key(resolved_port, resolved_host, security, client_workdir)
            else:
                key = f"launched:{uuid.uuid4().hex}"
            try:
                registry.put(PRODUCT, key, client)
            except ValueError as exc:
                return {"ok": False, "error": str(exc)}
        return {"ok": True, "key": key, "server_version": _server_version(client)}

    def connect(
        self,
        port: int,
        host: Optional[str] = None,
        client_workdir: Optional[str] = None,
        security: str = "mtls",
    ) -> dict:
        import tempfile

        client_workdir = _normalize_workdir(client_workdir or tempfile.gettempdir())
        key = _endpoint_key(port, host, security, client_workdir)
        with _CONNECT_LOCK:
            record, reason = registry.acquire_live(PRODUCT, key)
            if reason == "busy":
                return {"ok": False, "error": "Workbench session is busy."}
            if record is not None:
                try:
                    if registry.set_current(PRODUCT, key) and registry.record(PRODUCT, key) is record:
                        return {"ok": True, "port": port, "key": key, "note": "Reused existing session."}
                finally:
                    record.lock.release()

            try:
                from ansys.workbench.core import connect_workbench
            except ImportError:
                return {"ok": False, "error": "ansys-workbench-core not installed."}
            try:
                client = run_with_timeout(
                    connect_workbench,
                    port=port,
                    client_workdir=client_workdir,
                    host=host,
                    security=security,
                    timeout=_CONNECT_TIMEOUT,
                    pool="probe",
                )
            except BlockingCallTimeout as exc:
                return {"ok": False, "error": str(exc)}
            except Exception:  # noqa: BLE001
                return {"ok": False, "error": "Workbench operation failed."}

            try:
                registry.put(PRODUCT, key, client)
            except ValueError as exc:
                return {"ok": False, "error": str(exc)}
            return {"ok": True, "port": port, "key": key, "server_version": _server_version(client)}

    def run_script(
        self,
        script: str,
        key: Optional[str] = None,
        log_level: str = "error",
        timeout: float = DEFAULT_SCRIPT_TIMEOUT,
    ) -> str:
        """Send a Workbench journal (Python) command string to the server.

        Returns the journal's ``wb_script_result`` value when the script sets it,
        otherwise a status string. Bounded by ``timeout`` seconds via a worker
        thread (see core/timeout.py) since the underlying call has no native
        timeout.
        """
        error = _check_workbench_source(script, context="workbench.run_script")
        if error:
            return error

        # acquire_live() 把「探活 + 搶鎖」收斂為單一原子操作，補齊本方法先前
        # 缺失的序列化保護（_client()/get_live() 只探活不加鎖）。reason=
        # "dead"/"not_connected" 統一映射回既有測試鎖定的文字；reason="busy"
        # 為新文字，由新增的並發搶鎖測試明確斷言。
        target_key = key if key is not None else registry.current_key(PRODUCT)
        if target_key is None:
            return "Error: Not connected to Workbench."
        deadline = time.monotonic() + timeout
        record, reason = self._acquire_for_script(target_key, deadline)
        if record is None:
            if reason == "busy":
                return "Error: Workbench session is busy."
            if reason == "timeout":
                return "Error: Workbench session timed out during probe."
            return "Error: Not connected to Workbench."
        client = record.instance
        lease_transferred = False
        try:
            try:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return "Error: Workbench session timed out before script execution."
                result = run_with_timeout(
                    client.run_script_string, script, log_level=log_level, timeout=remaining
                )
            except BlockingCallTimeout as exc:
                if exc.future is not None:
                    lease_transferred = True
                    def finish_journal(_future):
                        registry.drop_if_record(PRODUCT, target_key, record)
                        self._invalidate_probe_cache(client, record)
                        record.lock.release()
                    exc.future.add_done_callback(finish_journal)
                return "Error: " + str(exc)
            except Exception:  # noqa: BLE001
                return "Error: Workbench operation failed."
            if isinstance(result, WorkbenchScriptResult):
                return result
            if result is None:
                return WorkbenchScriptResult("Error: Workbench did not confirm the journal result.", "unknown")
            return WorkbenchScriptResult(str(result), "success")
        finally:
            if not lease_transferred:
                record.lock.release()

    def run_script_file(
        self,
        script_file_name: str,
        key: Optional[str] = None,
        log_level: str = "error",
        timeout: float = DEFAULT_SCRIPT_TIMEOUT,
    ) -> str:
        """Read and check the exact journal before any backend call."""
        try:
            _validate_relative_name(script_file_name)
        except ValueError:
            return WorkbenchScriptResult(
                "Error: Script file path must stay within Workbench workdir.",
                "error",
            )
        target_key = key if key is not None else registry.current_key(PRODUCT)
        if target_key is None:
            return "Error: Not connected to Workbench."
        deadline = time.monotonic() + timeout
        record, reason = registry.acquire_live(PRODUCT, target_key)
        if record is None:
            return "Error: Workbench session is busy." if reason == "busy" else "Error: Not connected to Workbench."
        client = record.instance
        lease_transferred = False
        try:
            def execute_checked_file():
                workdir = getattr(client, "workdir", None)
                if not workdir:
                    return WorkbenchScriptResult(
                        "Error: Workbench client workdir is not configured.",
                        "error",
                    )
                try:
                    script_path = _resolve_within_workdir(workdir, script_file_name)
                except ValueError:
                    return WorkbenchScriptResult(
                        "Error: Script file path must stay within Workbench workdir.",
                        "error",
                    )
                source = script_path.read_text(encoding="utf-8-sig")
                error = _check_workbench_source(source, context="workbench.run_script_file")
                if error:
                    return WorkbenchScriptResult(error, "error")
                if time.monotonic() >= deadline:
                    return WorkbenchScriptResult("Error: Workbench session timed out before probe.", "error")
                if not self._probe_session(client):
                    registry.drop_if_record(PRODUCT, target_key, record)
                    return WorkbenchScriptResult("Error: Not connected to Workbench.", "error")
                if time.monotonic() >= deadline:
                    return WorkbenchScriptResult("Error: Workbench session timed out before script execution.", "error")
                return client.run_script_string(source, log_level=log_level)

            try:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return "Error: Workbench session timed out before script execution."
                result = run_with_timeout(execute_checked_file, timeout=remaining)
            except BlockingCallTimeout as exc:
                if exc.future is not None:
                    lease_transferred = True
                    def finish_journal(_future):
                        registry.drop_if_record(PRODUCT, target_key, record)
                        self._invalidate_probe_cache(client, record)
                        record.lock.release()
                    exc.future.add_done_callback(finish_journal)
                return "Error: " + str(exc)
            except Exception:  # noqa: BLE001
                return "Error: Workbench operation failed."
            if isinstance(result, WorkbenchScriptResult):
                return result
            if result is None:
                return WorkbenchScriptResult("Error: Workbench did not confirm the journal result.", "unknown")
            return WorkbenchScriptResult(str(result), "success")
        finally:
            if not lease_transferred:
                record.lock.release()

    def start_mechanical_server(self, system_name: str, port: int = 0, key: Optional[str] = None) -> dict:
        """Start a Mechanical server for a Workbench system."""
        import re

        if not isinstance(system_name, str) or re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", system_name) is None:
            return {"ok": False, "error": "Invalid Workbench system identifier."}
        if type(port) is not int or not 0 <= port <= 65535:
            return {"ok": False, "error": "Invalid Mechanical server port."}
        record, reason = registry.acquire_live(PRODUCT, key, probe_fn=self._probe_session)
        if record is None:
            return {"ok": False, "error": "Workbench session is busy." if reason == "busy" else "Not connected to Workbench."}
        try:
            grpc_port = record.instance.start_mechanical_server(system_name=system_name, port=port)
            if type(grpc_port) is not int or not 1 <= grpc_port <= 65535:
                return {"ok": False, "status": "unknown", "error": "Mechanical server port was not confirmed."}
            return {"ok": True, "system_name": system_name, "grpc_port": grpc_port}
        except Exception:  # noqa: BLE001
            return {"ok": False, "error": "Workbench operation failed."}
        finally:
            record.lock.release()

    def upload_file(self, *file_list: str, key: Optional[str] = None) -> dict:
        """Upload local files to the Workbench server working directory."""
        try:
            for file_path in file_list:
                security_middleware.guard_path(os.path.abspath(file_path), access_type="read")
        except SecurityGatePermissionError as exc:
            return security_middleware.format_security_error(exc)
        record, reason = registry.acquire_live(PRODUCT, key, probe_fn=self._probe_session)
        if record is None:
            return {"ok": False, "error": "Workbench session is busy." if reason == "busy" else "Not connected to Workbench."}
        try:
            record.instance.upload_file(*file_list)
            return {"ok": True, "uploaded": list(file_list)}
        except Exception:  # noqa: BLE001
            return {"ok": False, "error": "Workbench operation failed."}
        finally:
            record.lock.release()

    def download_project_archive(self, archive_name: str, key: Optional[str] = None) -> dict:
        """Download the current Workbench project as an archive from the server."""
        try:
            _validate_relative_name(archive_name)
            _validate_relative_name(f"{archive_name}.wbpz")
        except ValueError:
            return {
                "ok": False,
                "error": "Invalid archive name: path must stay within Workbench workdir.",
            }

        record, reason = registry.acquire_live(PRODUCT, key, probe_fn=self._probe_session)
        if record is None:
            return {"ok": False, "error": "Workbench session is busy." if reason == "busy" else "Not connected to Workbench."}
        try:
            workdir = getattr(record.instance, "workdir", None)
            if workdir:
                try:
                    _resolve_within_workdir(workdir, archive_name)
                    _resolve_within_workdir(workdir, f"{archive_name}.wbpz")
                except ValueError:
                    return {"ok": False, "error": "Archive path escapes Workbench workdir."}
            path = record.instance.download_project_archive(archive_name)
            if path:
                return {"ok": True, "archive": str(path)}
            if workdir:
                try:
                    candidate = _resolve_within_workdir(workdir, f"{archive_name}.wbpz")
                except ValueError:
                    return {"ok": False, "error": "Archive path escapes Workbench workdir."}
                if candidate.is_file():
                    return {"ok": True, "archive": str(candidate)}
            return {"ok": False, "error": "Archive download failed or produced no archive file."}
        except Exception:  # noqa: BLE001
            return {"ok": False, "error": "Workbench operation failed."}
        finally:
            record.lock.release()

    def disconnect(self, key: Optional[str] = None) -> dict:
        """Drop a session from the registry (does not shut the server down)."""
        with _CONNECT_LOCK:
            target_key = key if key is not None else registry.current_key(PRODUCT)
            if target_key is None:
                return {"ok": True, "note": "No such session."}
            record = registry.record(PRODUCT, target_key)
            if record is None:
                return {"ok": True, "note": "No such session."}
            if not record.lock.acquire(blocking=False):
                return {"ok": False, "error": "Workbench session is busy."}
            try:
                if not registry.drop_if_record(PRODUCT, target_key, record):
                    return {"ok": False, "error": "Workbench session was replaced."}
            finally:
                record.lock.release()
        return {"ok": True, "message": "Disconnected (Workbench server left running)."}

    def is_connected(self, key: Optional[str] = None) -> bool:
        return self._client(key) is not None

    def status(self) -> dict:
        keys = registry.keys(PRODUCT)
        return {
            "connected": bool(keys),
            "sessions": keys,
            "current": registry.current_key(PRODUCT),
        }


controller = WorkbenchController()
