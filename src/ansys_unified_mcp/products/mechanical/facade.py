"""Mechanical product facade.

Single owner of all Mechanical gRPC sessions. Replaces the three previously
independent Mechanical paths (drivers/sim_impl, tools/mechanical, and the
file-queue/socket bridges), each of which held its own global session.

Transports:
- gRPC (PyMechanical) as the primary bidirectional transport, both
  "connect to an existing instance" and "launch a new headless instance".
- Batch subprocess and Workbench-journal live SendCommand remain available
  via the workbench facade for license-blocked or headless scenarios.

Sessions are stored in the shared SessionRegistry keyed by gRPC port (or the
sentinel "embedded" for an embedded App), enabling multiple concurrent
connections (Requirement: true multi-instance).
"""

from __future__ import annotations

import json
import os
import threading
import uuid
from typing import Any, Optional

from ansys_unified_mcp.core.security_middleware import (
    SecurityGatePermissionError,
    SessionZeroExecutionError,
    security_middleware,
)
from ansys_unified_mcp.core.sessions import registry
from ansys_unified_mcp.core.timeout import BlockingCallTimeout, run_with_timeout

PRODUCT = "mechanical"
_RESERVATIONS_LOCK = threading.Lock()
_RESERVATIONS: dict[str, threading.Lock] = {}
_CONNECT_PROBE_TIMEOUT = 5.0
_LAUNCH_TIMEOUT = 130.0


def _close_orphan_session(session: Any) -> None:
    """關閉逾時或註冊失敗而孤立的 Mechanical 會話，避免殘留 AnsysWBU.exe。"""
    if session is None:
        return
    for method_name in ("exit", "close", "dispose", "disconnect", "shutdown"):
        fn = getattr(session, method_name, None)
        if callable(fn):
            try:
                fn()
            except Exception:
                pass
            return

# Default budget for a single run_script() call. The underlying gRPC call has
# no native timeout, so this only bounds how long the *caller* waits before
# getting an error back (see core/timeout.py for the caveat on cancellation).
DEFAULT_SCRIPT_TIMEOUT = 60.0


def _remote_builtins() -> str:
    """取得遠端執行環境的內建函式表，不修改持久名稱空間。"""
    return "(lambda b: b if b.__class__ is {}.__class__ else b.__dict__)(__builtins__)"


def _esc(s: str) -> str:
    """Escape a user string for safe embedding in an IronPython double-quoted literal."""
    return s.replace("\\", "\\\\").replace('"', '\\"')


class MechanicalScriptResult(str):
    """保留字串介面，另行傳遞執行狀態。"""

    def __new__(cls, value: str, status: str):
        result = super().__new__(cls, value)
        result.status = status
        return result


class MechanicalController:
    """Owns Mechanical gRPC sessions via the shared SessionRegistry."""

    def _resolve_target_port(self, port: Optional[int], pid: Optional[int]) -> tuple[Optional[int], Optional[str]]:
        """Resolve a target, requiring live listener evidence for an explicit PID."""
        if port is not None and (type(port) is not int or not 1 <= port <= 65535):
            return None, "Port must be an integer between 1 and 65535."
        if pid is not None and (type(pid) is not int or not 1 <= pid <= 4294967295):
            return None, "PID must be an integer between 1 and 4294967295."
        if pid is not None:
            try:
                import psutil
                process = psutil.Process(pid)
                connections = process.net_connections(kind="tcp")
                ports = {int(c.laddr.port) for c in connections
                         if c.status == psutil.CONN_LISTEN and c.laddr}
            except Exception as exc:
                return None, f"Cannot inspect PID {pid}: {exc}"
            if port is not None:
                if int(port) not in ports:
                    return None, f"PID {pid} does not listen on port {port}."
                return int(port), None
            if len(ports) != 1:
                return None, f"PID {pid} has {len(ports)} listening ports; specify an unambiguous port."
            return next(iter(ports)), None
        if port is not None:
            return int(port), None
        from ansys_unified_mcp.bridges.connection_manager import connection_manager

        instances = connection_manager.get_registered_instances()
        mech = [i for i in instances if i.get("app_name") == "AnsysWBU" and "grpc_port" in i]
        if mech:
            return int(mech[0]["grpc_port"]), None
        scanned = connection_manager.scan_for_mechanical_grpc()
        if scanned is None:
            return None, "No running Mechanical instance registered or detected."
        return scanned, None

    @staticmethod
    def _pid_has_ipv4_listener(pid: int, port: int) -> bool:
        """Verify that the reported process owns the local IPv4 endpoint."""
        try:
            import socket

            import psutil

            return any(
                conn.family == socket.AF_INET
                and conn.status == psutil.CONN_LISTEN
                and conn.laddr
                and conn.laddr.port == port
                and conn.laddr.ip in ("127.0.0.1", "0.0.0.0")
                for conn in psutil.Process(pid).net_connections(kind="tcp")
            )
        except Exception:
            return False

    def connect(self, port: Optional[int] = None, pid: Optional[int] = None) -> dict:
        """Verify a fresh RPC before publishing a connection."""
        target_port, err = self._resolve_target_port(port, pid)
        if err:
            return {"ok": False, "error": err}
        try:
            import ansys.mechanical.core as mech
        except ImportError:
            return {"ok": False, "error": "ansys-mechanical-core not installed."}

        host = "127.0.0.1" if pid is not None else (os.environ.get("PYMECHANICAL_IP") or "127.0.0.1")
        local_ipv4 = host.lower() in ("localhost", "127.0.0.1")
        key = str(target_port) if local_ipv4 else f"{host}:{target_port}"
        legacy_key = f"localhost:{target_port}" if local_ipv4 else key
        with _RESERVATIONS_LOCK:
            reservation = _RESERVATIONS.setdefault(key, threading.Lock())
            if not reservation.acquire(blocking=False):
                return {"ok": False, "error": "Mechanical endpoint is busy."}
        record = None
        deferred = False

        def release(_future=None):
            if record is not None:
                record.lock.release()
            with _RESERVATIONS_LOCK:
                reservation.release()
                if _RESERVATIONS.get(key) is reservation:
                    del _RESERVATIONS[key]

        def identity(session):
            return run_with_timeout(
                session.run_python_script,
                "(lambda b: b['str'](b['__import__']('System').Diagnostics.Process.GetCurrentProcess().Id))("
                + _remote_builtins() + ")",
                timeout=_CONNECT_PROBE_TIMEOUT,
                pool="probe",
            )

        try:
            with registry._lock:
                canonical_record = registry.record(PRODUCT, key)
                legacy_keys = [candidate for candidate in registry.keys(PRODUCT)
                               if candidate != key and candidate.lower() == legacy_key.lower()] if local_ipv4 else []
                if len(legacy_keys) > 1 or (canonical_record is not None and legacy_keys):
                    return {"ok": False, "error": "Conflicting local endpoint records; disconnect one explicitly."}
                existing_key = legacy_keys[0] if legacy_keys else key
            record, reason = registry.acquire_live(PRODUCT, existing_key)
            if reason == "busy":
                return {"ok": False, "error": "Mechanical session is busy."}
            session = record.instance if record else None
            dead = False
            if session is not None:
                try:
                    result = identity(session)
                except BlockingCallTimeout:
                    raise
                except Exception:
                    if record.owned:
                        return {"ok": False, "error": "Owned Mechanical session probe failed; retry later."}
                    dead = True
                else:
                    try:
                        actual_pid = int(str(result).strip())
                    except (ValueError, TypeError):
                        return {"ok": False, "error": "Mechanical identity probe returned an invalid PID."}
                    if pid is not None and actual_pid != pid:
                        return {"ok": False, "error": f"Connected PID {actual_pid} does not match requested PID {pid}."}
                    if existing_key != key and not self._pid_has_ipv4_listener(actual_pid, target_port):
                        return {"ok": False, "error": "Cannot verify legacy localhost session as the IPv4 endpoint."}
                    with registry._lock:
                        if registry.record(PRODUCT, existing_key) is not record:
                            return {"ok": False, "error": "Session was replaced."}
                        if existing_key != key:
                            if registry.record(PRODUCT, key) is not None:
                                return {"ok": False, "error": "Conflicting local endpoint records."}
                            scope = registry._scope(PRODUCT, None)
                            registry._sessions[scope][key] = registry._sessions[scope].pop(existing_key)
                        registry.set_current(PRODUCT, key)
                    return {"ok": True, "port": target_port, "pid": actual_pid,
                            "key": key, "note": "Reused existing session."}

            kwargs = {"port": target_port, "connect_timeout": _CONNECT_PROBE_TIMEOUT}
            if pid is not None or host.lower() == "localhost":
                kwargs["ip"] = "127.0.0.1"
            connector = mech.connect_to_mechanical
            if getattr(connector, '__module__', '').startswith('ansys.mechanical.'):
                from ansys.mechanical.core import mechanical as sdk_mechanical
                if getattr(sdk_mechanical, '_HAS_ANSYS_PIM', False) and sdk_mechanical.pypim.is_configured():
                    return {"ok": False, "error": "Cannot safely connect while PyPIM is configured."}
            session = run_with_timeout(connector, timeout=_CONNECT_PROBE_TIMEOUT, pool="probe", **kwargs)
            result = identity(session)
            try:
                actual_pid = int(str(result).strip())
            except (ValueError, TypeError):
                return {"ok": False, "error": "Mechanical identity probe returned an invalid PID."}
            if pid is not None and actual_pid != pid:
                return {"ok": False, "error": f"Connected PID {actual_pid} does not match requested PID {pid}."}
            info = run_with_timeout(
                session.run_python_script,
                '(lambda b, analyses: "Connected! Analyses: " + b["str"](b["len"](analyses)) + "\\n" + '
                '"\\n".join(["  [" + b["str"](i) + "] " + b["str"](a.Name) + " (" + '
                'b["str"](a.AnalysisType) + ")" for i, a in b["enumerate"](analyses)]))('
                + _remote_builtins() + ', ExtAPI.DataModel.Project.Model.Analyses)',
                timeout=_CONNECT_PROBE_TIMEOUT,
                pool="probe",
            )
            if not isinstance(info, str) or not info.startswith("Connected! Analyses: "):
                return {"ok": False, "error": "Mechanical analysis information probe failed."}
            with registry._lock:
                if dead:
                    if not registry.drop_if_record(PRODUCT, existing_key, record):
                        return {"ok": False, "error": "Session was replaced."}
                try:
                    registry.put(PRODUCT, key, session)
                except ValueError:
                    return {"ok": False, "error": "Session was registered concurrently."}
            return {"ok": True, "port": target_port, "pid": actual_pid, "key": key, "info": info}
        except BlockingCallTimeout as exc:
            if exc.future is not None:
                deferred = True
                exc.future.add_done_callback(release)
            return {"ok": False, "error": str(exc)}
        except Exception as exc:
            return {"ok": False, "error": f"Mechanical connection failed: {exc}"}
        finally:
            if not deferred:
                release()

    def launch(self, batch: bool = True, version: Optional[str] = None) -> dict:
        """Launch a new headless Mechanical instance via PyMechanical."""
        try:
            security_middleware.guard_binary_launch(
                "mechanical.exe",
                requires_gui=not batch,
                has_headless_flags=bool(batch),
            )
        except (SecurityGatePermissionError, SessionZeroExecutionError) as exc:
            return security_middleware.format_security_error(exc)

        try:
            import ansys.mechanical.core as mech
        except ImportError:
            return {"ok": False, "error": "ansys-mechanical-core not installed."}

        reservation_key = "launch"
        with _RESERVATIONS_LOCK:
            reservation = _RESERVATIONS.setdefault(reservation_key, threading.Lock())
            if not reservation.acquire(blocking=False):
                return {"ok": False, "error": "Mechanical launch is already in progress."}
        deferred = False

        def release(_future=None):
            with _RESERVATIONS_LOCK:
                reservation.release()
                if _RESERVATIONS.get(reservation_key) is reservation:
                    del _RESERVATIONS[reservation_key]

        def on_late_launch(fut) -> None:
            try:
                if not fut.cancelled() and fut.exception() is None:
                    _close_orphan_session(fut.result())
            except Exception:
                pass
            finally:
                release()

        session = None
        registered = False
        try:
            from ansys_unified_mcp.config import config

            launch_kwargs: dict[str, Any] = {
                "batch": batch,
                "start_timeout": 120,
                "start_instance": True,
                "loglevel": "ERROR",
            }
            if version:
                ver_clean = str(version).strip().lstrip("v")
                if ver_clean.isdigit():
                    launch_kwargs["version"] = int(ver_clean)
            elif config.available:
                if config.mechanical_exe.exists():
                    launch_kwargs["exec_file"] = str(config.mechanical_exe)
                elif config.version.isdigit():
                    launch_kwargs["version"] = int(config.version)

            session = run_with_timeout(
                mech.launch_mechanical,
                timeout=_LAUNCH_TIMEOUT,
                pool="solve",
                **launch_kwargs,
            )

            launched_port = getattr(session, "_port", None)
            key = str(launched_port or "launched")
            with registry._lock:
                existing = registry.record(PRODUCT, key)
                if existing is not None:
                    if existing.instance is session:
                        registered = True
                        return {"ok": False, "error": "Launch returned an already registered session.", "key": key}
                    recovery_key = f"launch-conflict:{uuid.uuid4().hex}"
                    while registry.record(PRODUCT, recovery_key) is not None:
                        recovery_key = f"launch-conflict:{uuid.uuid4().hex}"
                    registry.put(PRODUCT, recovery_key, session, make_current=False, owned=True)
                    registered = True
                    return {
                        "ok": False,
                        "error": "Launch endpoint already registered; new session retained for recovery.",
                        "key": recovery_key,
                        "port": launched_port,
                    }
                registry.put(PRODUCT, key, session, owned=True)
                registered = True
            try:
                pid = self._find_pid(launched_port) if launched_port else None
            except Exception:
                pid = None
            return {
                "ok": True,
                "key": key,
                "port": launched_port,
                "pid": pid,
                "version": getattr(session, "version", "unknown"),
            }
        except BlockingCallTimeout as exc:
            if exc.future is not None:
                deferred = True
                exc.future.add_done_callback(on_late_launch)
            return {"ok": False, "error": str(exc)}
        except Exception as exc:  # noqa: BLE001
            if session is not None and not registered:
                _close_orphan_session(session)
            return {"ok": False, "error": str(exc)}
        finally:
            if not deferred:
                release()

    def _find_pid(self, port: Optional[int]) -> Optional[int]:
        """以埠號反查監聽進程 PID，供回傳信封顯示（Port 可視化，杜絕黑盒子）。"""
        if port is None:
            return None
        from ansys_unified_mcp.bridges.connection_manager import connection_manager
        return connection_manager.find_pid_by_port(int(port))

    def _probe_session(self, session) -> bool:
        """Perform a fresh RPC health check."""
        try:
            session.run_python_script("pass")
            return True
        except Exception:
            return False


    def _acquire_probed(self, key: Optional[str] = None):
        """Bound probing while keeping the record lease until its worker finishes."""
        with registry._lock:
            target_key = key if key is not None else registry.current_key(PRODUCT)
            record, reason = registry.acquire_live(PRODUCT, target_key)
        if record is None:
            return None, reason
        try:
            alive = run_with_timeout(
                self._probe_session, record.instance, timeout=_CONNECT_PROBE_TIMEOUT, pool="probe"
            )
        except BlockingCallTimeout as exc:
            if exc.future is not None:
                exc.future.add_done_callback(lambda _: record.lock.release())
            else:
                record.lock.release()
            return None, "busy"
        except Exception:
            alive = False
        if not alive:
            if target_key is not None and not record.owned:
                registry.drop_if_record(PRODUCT, target_key, record)
            record.lock.release()
            return None, "dead"
        return record, None

    def run_script(self, script: str, key: Optional[str] = None, timeout: Optional[float] = DEFAULT_SCRIPT_TIMEOUT, *, _record=None) -> str:
        """Execute a Python script string in the connected Mechanical session."""
        from ansys_unified_mcp.core.timeout import validate_timeout

        try:
            validate_timeout(timeout, allow_none=True, allow_zero=True)
        except ValueError as exc:
            if _record is not None:
                _record.lock.release()
            return MechanicalScriptResult("Error: " + str(exc), "error")

        is_safe, warnings = security_middleware.guard_script(
            script,
            context="mechanical.run_script",
        )
        if not is_safe:
            if _record is not None:
                _record.lock.release()
            return MechanicalScriptResult("Error: Script blocked by security guard: " + "; ".join(warnings), "error")

        record, reason = (_record, None) if _record is not None else self._acquire_probed(key)
        if record is None:
            if reason == "busy":
                return MechanicalScriptResult("Error: Mechanical session is busy.", "error")
            return MechanicalScriptResult("Error: Not connected to Mechanical (session lost or closed).", "error")
        deferred_cleanup = False

        def cleanup(_future=None):
            record.lock.release()

        try:
            import base64

            encoded = base64.b64encode(script.encode("utf-8")).decode("ascii")
            wrapper = (
                "def _mcp_execute_script(user_globals):\n"
                "    import sys, json, base64\n"
                "    class Capture(object):\n"
                "        def __init__(self): self.parts = []\n"
                "        def write(self, value):\n"
                "            if isinstance(value, bytes): value = value.decode('utf-8', 'replace')\n"
                "            self.parts.append(value)\n"
                "        def flush(self): pass\n"
                "    capture = Capture()\n"
                "    original = sys.stdout\n"
                "    status = 'success'\n"
                "    try:\n"
                "        sys.stdout = capture\n"
                "        source = base64.b64decode('" + encoded + "').decode('utf-8')\n"
                "        eval(compile(source, '<mechanical-script>', 'exec'), user_globals)\n"
                "    except BaseException as error:\n"
                "        status = 'error'\n"
                "        try: message = unicode(error)\n"
                "        except NameError: message = str(error)\n"
                "        except Exception: message = repr(error)\n"
                "        capture.write('Script error: ' + message + '\\n')\n"
                "    finally:\n"
                "        sys.stdout = original\n"
                "    return json.dumps({'status': status, 'output': ''.join(capture.parts)}, ensure_ascii=True)\n"
            )
            wrapper = (
                "(lambda b, ns, user: (b['eval'](b['compile'](" + repr(wrapper)
                + ", '<mechanical-wrapper>', 'exec'), ns), ns['_mcp_execute_script'](user))[1])"
                "(" + _remote_builtins() + ", {}, " + _remote_builtins() + "['globals']())"
            )
            try:
                if timeout is not None and timeout > 0:
                    raw = run_with_timeout(record.instance.run_python_script, wrapper, timeout=timeout)
                else:
                    raw = record.instance.run_python_script(wrapper)
            except BlockingCallTimeout as exc:
                if exc.future is not None:
                    deferred_cleanup = True
                    exc.future.add_done_callback(cleanup)
                return MechanicalScriptResult("Error: " + str(exc), "unknown")

            try:
                result = json.loads(raw)
                if not isinstance(result, dict) or result.get("status") not in ("success", "error") or not isinstance(result.get("output"), str):
                    raise ValueError("invalid result format")
            except (TypeError, ValueError) as exc:
                return MechanicalScriptResult("Error: Mechanical script result unavailable: " + str(exc), "unknown")
            return MechanicalScriptResult(result["output"], result["status"])
        except Exception as exc:  # noqa: BLE001
            return MechanicalScriptResult("Error: " + str(exc), "unknown")
        finally:
            if not deferred_cleanup:
                cleanup()

    def disconnect(self, key: Optional[str] = None) -> dict:
        """Drop an idle session without closing its process."""
        target_key = key or registry.current_key(PRODUCT)
        if target_key is None:
            return {"ok": True, "note": "No such session."}
        record, reason = registry.acquire_live(PRODUCT, target_key)
        if record is None:
            if reason == "busy":
                return {"ok": False, "error": "Mechanical session is busy."}
            return {"ok": True, "note": "No such session."}
        try:
            if record.owned:
                return {"ok": False, "error": "Owned Mechanical session cannot be disconnected safely; explicit close is required, but no close tool is available."}
            if not registry.drop_if_record(PRODUCT, target_key, record):
                return {"ok": False, "error": "Session was replaced."}
            return {"ok": True, "message": "Disconnected."}
        finally:
            record.lock.release()

    def is_connected(self, key: Optional[str] = None, *, probe: bool = True) -> bool:
        if not probe:
            return registry.record(PRODUCT, key) is not None
        record, _ = self._acquire_probed(key)
        if record is None:
            return False
        record.lock.release()
        return True

    def status(self) -> dict:
        keys = registry.keys(PRODUCT)
        current = registry.current_key(PRODUCT)
        connected = False
        if current is not None:
            record, reason = registry.acquire_live(PRODUCT, current)
            if record is None:
                connected = None if reason == 'busy' else False
            else:
                try:
                    connected = run_with_timeout(
                        self._probe_session, record.instance, timeout=_CONNECT_PROBE_TIMEOUT, pool="probe"
                    )
                except BlockingCallTimeout as exc:
                    connected = None
                    if exc.future is not None:
                        exc.future.add_done_callback(lambda _, held=record: held.lock.release())
                        record = None
                except Exception:
                    connected = None
                finally:
                    if record is not None:
                        record.lock.release()
        return {'connected': connected, 'sessions': keys, 'current': current}


_UNPATCHED_IS_CONNECTED = MechanicalController.is_connected
controller = MechanicalController()
