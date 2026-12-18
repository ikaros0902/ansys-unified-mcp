"""Fluent product facade.

Single owner of all Fluent gRPC sessions via the shared SessionRegistry.
Transports:
- ansys-fluent-core (PyFluent) gRPC.
Sessions are stored in the shared SessionRegistry keyed by gRPC port or 'default'.
"""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import logging
import math
import os
import secrets
from pathlib import Path
import threading
import time
from typing import Any, Optional

from ansys_unified_mcp.core.security_middleware import (
    SecurityGatePermissionError,
    SessionZeroExecutionError,
    security_middleware,
)
from ansys_unified_mcp.core.sessions import registry

PRODUCT = "fluent"
DEFAULT_KEY = "default"
_PROBE_TIMEOUT = 3.0
logger = logging.getLogger("ansys-unified-mcp.fluent")


class FluentController:
    """以共用 registry 管理 Fluent 連線與操作租約。"""

    _pending: dict[tuple[str, str], object] = {}
    _pending_lock = threading.RLock()
    _inflight_attach: dict[tuple[str, int | None], int] = {}
    _certificate_secret = secrets.token_bytes(32)

    @staticmethod
    def _probe_raw(session: Any) -> bool:
        """透過 Scheme 或 health_check 探測 Fluent gRPC 通道存活狀態。"""
        scheme_eval = getattr(session, "scheme_eval", None)
        string_eval = getattr(scheme_eval, "string_eval", None) if scheme_eval is not None else None
        if callable(string_eval):
            string_eval("(cx-version)")
            return True
        health_check = getattr(session, "health_check", None)
        if callable(health_check):
            res = health_check()
            if res is False or getattr(res, "name", None) == "NOT_SERVING":
                return False
            return True
        if health_check is not None and hasattr(health_check, "is_serving"):
            return bool(health_check.is_serving)
        return False

    def _probe_session(self, session: Any) -> bool:
        """以 3 秒 probe_pool 上限探活；逾時或失敗回傳 False 以觸發過期 session 清理。"""
        from ansys_unified_mcp.core.timeout import BlockingCallTimeout, run_with_timeout

        try:
            return bool(
                run_with_timeout(
                    self._probe_raw,
                    session,
                    timeout=_PROBE_TIMEOUT,
                    pool="probe",
                )
            )
        except (BlockingCallTimeout, Exception):
            return False

    @classmethod
    def _certificate_identity(cls, folder: str) -> str:
        digest = hmac.new(cls._certificate_secret, digestmod=hashlib.sha256)
        path = Path(folder).resolve()
        digest.update(os.fsencode(str(path)))
        for name in ("ca.crt", "client.crt", "client.key"):
            digest.update(name.encode("ascii"))
            digest.update((path / name).read_bytes())
        return digest.hexdigest()

    def _session(self, key: Optional[str] = None, workspace: Optional[str] = None):
        return registry.get(PRODUCT, key, workspace)

    def is_connected(self, key: Optional[str] = None) -> bool:
        return self._session(key) is not None

    def launch(
        self,
        processors: int = 4,
        cwd: Optional[str] = None,
        port: Optional[int] = None,
        ip: str = "127.0.0.1",
        password: Optional[str] = None,
        connect_timeout: float = 30,
        host: Optional[str] = None,
        insecure_mode: bool = False,
        certificates_folder: Optional[str] = None,
        workspace: Optional[str] = None,
        _cancel: Optional[threading.Event] = None,
    ) -> dict:
        """啟動或附掛 Fluent；逾時後背景工作不可登錄 session。"""
        if port is not None and (isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535):
            return {"ok": False, "error": "Fluent port must be between 1 and 65535."}
        if (isinstance(connect_timeout, bool) or not isinstance(connect_timeout, (int, float))
                or connect_timeout <= 0 or connect_timeout > threading.TIMEOUT_MAX
                or not math.isfinite(connect_timeout)):
            return {"ok": False, "error": "connect_timeout must be a finite positive number within the platform limit."}
        if host is not None and (not isinstance(host, str) or not host.strip()):
            return {"ok": False, "error": "Fluent host is required."}
        if not isinstance(ip, str) or not ip.strip() or not isinstance(insecure_mode, bool):
            return {"ok": False, "error": "Invalid Fluent host or insecure_mode."}
        ip = (host if host is not None else ip).strip().lower()
        try:
            address = ipaddress.ip_address(ip)
            ip = str(address)
            local = address.is_loopback
        except ValueError:
            local = ip == "localhost"
        if certificates_folder is not None and (not isinstance(certificates_folder, str) or not certificates_folder.strip()):
            return {"ok": False, "error": "Invalid TLS certificates folder."}
        try:
            if cwd is not None:
                security_middleware.guard_path(cwd, access_type="write")
            if certificates_folder is not None:
                security_middleware.guard_path(certificates_folder, access_type="read")
            security_middleware.guard_binary_launch(
                "fluent.exe",
                requires_gui=False,
                has_headless_flags=True,
            )
        except (SecurityGatePermissionError, SessionZeroExecutionError) as exc:
            return security_middleware.format_security_error(exc)
        if insecure_mode and certificates_folder is not None:
            return {"ok": False, "error": "TLS certificates and insecure_mode cannot be combined."}
        certificate_identity = None
        if port is not None:
            if local and (insecure_mode or certificates_folder is not None):
                return {"ok": False, "error": "Local Fluent transport does not accept TLS or insecure_mode."}
            if not local and not insecure_mode:
                certificates_folder = certificates_folder or os.environ.get("ANSYS_GRPC_CERTIFICATES")
                if not certificates_folder:
                    return {"ok": False, "error": "Remote Fluent requires TLS certificates or explicit insecure_mode."}
                try:
                    certificates_folder = str(Path(certificates_folder).resolve())
                    certificate_identity = self._certificate_identity(certificates_folder)
                except OSError:
                    return {"ok": False, "error": "Cannot read Fluent TLS certificate files."}
        if password is not None and not isinstance(password, str):
            return {"ok": False, "error": "Invalid Fluent password."}
        security = "local" if local else ("insecure" if insecure_mode else f"tls:{certificate_identity}")
        credential = hmac.new(
            self._certificate_secret,
            b"password:none" if password is None else b"password:value:" + password.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        key = f"{ip}:{port}:{security}:{credential}" if port is not None else DEFAULT_KEY
        scope = (workspace or registry.DEFAULT_WORKSPACE, key)
        endpoint = (ip, port)
        with self._pending_lock:
            if scope in self._pending:
                return {"ok": False, "error": "Fluent connection is already in progress."}
            existing, reason = registry.acquire_live(
                PRODUCT, key, probe_fn=self._probe_session, workspace=workspace
            )
            if reason == "busy":
                return {"ok": False, "error": "Session is busy."}
            if existing is not None:
                try:
                    if not registry.set_current(PRODUCT, key, workspace):
                        return {"ok": False, "error": "Session was removed."}
                    return {"ok": True, "key": key, "port": port, "pid": None,
                            "note": "Reused existing Fluent session."}
                finally:
                    existing.lock.release()
            if port is not None and self._inflight_attach.get(endpoint, 0) >= 2:
                return {"ok": False, "error": "Two Fluent attach workers are still running; retry after one finishes."}
            reservation = object()
            self._pending[scope] = reservation
            if port is not None:
                self._inflight_attach[endpoint] = self._inflight_attach.get(endpoint, 0) + 1

        done = threading.Event()
        deadline = time.monotonic() + connect_timeout
        state: dict[str, Any] = {"expired": False}

        def worker() -> None:
            session = None
            try:
                import ansys.fluent.core as pyfluent
                from ansys_unified_mcp.config import config

                if port is not None:
                    session = pyfluent.connect_to_fluent(
                        ip=ip, port=port, password=password, cleanup_on_exit=False,
                        start_transcript=False, allow_remote_host=not local,
                        insecure_mode=insecure_mode, certificates_folder=certificates_folder,
                    )
                else:
                    launch_kwargs: dict[str, Any] = {
                        "precision": "double", "processor_count": processors,
                        "cwd": cwd, "start_timeout": connect_timeout,
                    }
                    if config.available and config.fluent_exe.exists():
                        launch_kwargs["fluent_path"] = str(config.fluent_exe)
                    elif config.available and len(config.version) == 3 and config.version.isdigit():
                        launch_kwargs["product_version"] = f"{config.version[0:2]}.{config.version[2]}.0"
                    session = pyfluent.launch_fluent(**launch_kwargs)
                if certificate_identity is not None and self._certificate_identity(certificates_folder) != certificate_identity:
                    raise RuntimeError("Fluent TLS certificates changed during connection.")
                with self._pending_lock:
                    if state["expired"] or time.monotonic() >= deadline or (_cancel is not None and _cancel.is_set()):
                        state["result"] = {"ok": False, "error": "Fluent connection timed out or was cancelled."}
                    else:
                        registry.put(PRODUCT, key, session, workspace=workspace, owned=port is None)
                        state["result"] = {"ok": True, "key": key, "port": port,
                                           "message": "Fluent session launched/connected."}
                        session = None
            except Exception:
                with self._pending_lock:
                    state["result"] = {"ok": False, "error": "Fluent connection failed."}
            finally:
                # 逾時的附掛連線不呼叫 exit，以免終止外部實例。
                if session is not None and port is None:
                    try:
                        session.exit()
                    except Exception:
                        logger.error("Failed to close late owned Fluent session")
                with self._pending_lock:
                    if self._pending.get(scope) is reservation:
                        del self._pending[scope]
                    if port is not None:
                        count = self._inflight_attach[endpoint] - 1
                        if count:
                            self._inflight_attach[endpoint] = count
                        else:
                            del self._inflight_attach[endpoint]
                    done.set()

        try:
            threading.Thread(target=worker, name="fluent-connect", daemon=True).start()
        except Exception:
            with self._pending_lock:
                if self._pending.get(scope) is reservation:
                    del self._pending[scope]
                if port is not None:
                    count = self._inflight_attach[endpoint] - 1
                    if count:
                        self._inflight_attach[endpoint] = count
                    else:
                        del self._inflight_attach[endpoint]
            return {"ok": False, "error": "Failed to start Fluent connection worker."}
        if not done.wait(connect_timeout):
            with self._pending_lock:
                if "result" not in state:
                    state["expired"] = True
                    if port is not None and self._pending.get(scope) is reservation:
                        del self._pending[scope]
                    return {"ok": False, "error": "Fluent connection timed out; the SDK worker may still be running."}
        result = state["result"]
        if result["ok"]:
            result["pid"] = self._find_pid(port) if ip in {"127.0.0.1", "localhost", "::1"} else None
        return result

    def _find_pid(self, port: Optional[int]) -> Optional[int]:
        """以埠號反查本機 PID；失敗不影響連線狀態。"""
        if port is None:
            return None
        from ansys_unified_mcp.bridges.connection_manager import connection_manager
        try:
            return connection_manager.find_pid_by_port(int(port))
        except Exception:
            logger.warning("Fluent PID lookup failed for port %s", port, exc_info=True)
            return None

    def status(self, key: Optional[str] = None, workspace: Optional[str] = None) -> dict:
        session = self._session(key, workspace)
        if session is None:
            return {"ok": False, "connected": False, "error": "No active Fluent session."}
        return {"ok": True, "connected": True,
                "current_key": registry.current_key(PRODUCT, workspace),
                "keys": registry.keys(PRODUCT, workspace)}

    def exit(self, key: Optional[str] = None, workspace: Optional[str] = None) -> dict:
        return self.disconnect(key, workspace)

    def disconnect(self, key: Optional[str] = None, workspace: Optional[str] = None) -> dict:
        resolved = key if key is not None else registry.current_key(PRODUCT, workspace)
        if resolved is None:
            return {"ok": True, "message": "No active session."}
        record, reason = registry.acquire_live(PRODUCT, resolved, workspace=workspace)
        if record is None:
            if reason == "not_connected":
                return {"ok": True, "message": "No active session."}
            return {"ok": False, "error": "Session is busy."}
        try:
            if record.owned:
                record.instance.exit()
            registry.drop_if_record(PRODUCT, resolved, record, workspace)
            return {"ok": True, "message": "Session closed." if record.owned else "Session detached."}
        except Exception as exc:
            record.close_error = str(exc)
            return {"ok": False, "error": str(exc)}
        finally:
            record.lock.release()


controller = FluentController()
