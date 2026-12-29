"""Geometry shared connection identity, transport security validation, and runtime state."""

import concurrent.futures
import logging
import math
import os
import re
import sys
from contextvars import ContextVar
from functools import wraps
from pathlib import Path
from threading import TIMEOUT_MAX, Event, Lock, Thread, local
from typing import Any, Optional

from ansys_unified_mcp.core.pyansys_guardrails import (
    evaluate_sdk_compatibility,
    is_legacy_insecure_only_ansys,
)
from ansys_unified_mcp.core.sessions import registry

PRODUCT = "geometry"
LOCAL_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1"})
DEFAULT_HOST = "127.0.0.1"
DEFAULT_CONNECT_TIMEOUT = 30
VALID_TRANSPORT_MODES: frozenset[str] = frozenset({"wnua", "uds", "mtls", "insecure"})

active_record = ContextVar("geometry_active_record", default=None)
launch_lock = Lock()
_launch_state = local()
_CLOSE_CLEANUP_TIMEOUT_S = 5.0
_PORT_ERROR_MSG = "port must be an integer between 1 and 65535"
logger = logging.getLogger(__name__)


def _parse_port(port: Any) -> int:
    """Parse TCP port from a non-bool int or pure ASCII decimal string in 1..65535."""
    if isinstance(port, bool):
        raise ValueError(_PORT_ERROR_MSG)
    if isinstance(port, int):
        parsed_port = port
    elif isinstance(port, str):
        text = port.strip()
        if not re.fullmatch(r"[0-9]+", text):
            raise ValueError(_PORT_ERROR_MSG)
        parsed_port = int(text)
    else:
        raise ValueError(_PORT_ERROR_MSG)
    if not 1 <= parsed_port <= 65535:
        raise ValueError(_PORT_ERROR_MSG)
    return parsed_port


def _is_docker_env() -> bool:
    return Path("/.dockerenv").exists() or os.environ.get("ANSYS_DOCKER", "").strip() == "1"


def _resolve_is_windows(platform: Optional[str] = None, is_docker: Optional[bool] = None) -> bool:
    if platform is not None:
        plat = platform.strip().lower()
        docker_flag = is_docker if is_docker is not None else ("docker" in plat)
        return plat.startswith("win") and not docker_flag
    docker_flag = bool(is_docker) if is_docker is not None else _is_docker_env()
    return sys.platform == "win32" and not docker_flag


def default_local_transport_mode(
    platform: Optional[str] = None,
    *,
    is_docker: Optional[bool] = None,
) -> str:
    """Return the default secure local gRPC transport mode for the host platform."""
    return "wnua" if _resolve_is_windows(platform=platform, is_docker=is_docker) else "uds"


def resolve_target_ansys_version(ansys_version: Optional[str] = None) -> str:
    """Resolve target ANSYS version: explicit arg > ANSYS_VERSION env > resolve_ansys_version()."""
    if ansys_version is not None and str(ansys_version).strip():
        return str(ansys_version).strip()
    env_ver = os.environ.get("ANSYS_VERSION", "").strip()
    if env_ver:
        return env_ver
    try:
        from ansys_unified_mcp.core.jobs.models import resolve_ansys_version

        return resolve_ansys_version()
    except Exception:
        return "unavailable"


def _read_windows_cert_env() -> tuple[Optional[str], Optional[str]]:
    """Read ANSYS_GRPC_CERTIFICATES from Windows User (HKCU) and System (HKLM) registry hives."""
    if sys.platform != "win32":
        return None, None
    try:
        import winreg
    except ImportError:
        return None, None

    def _query(root: Any, subkey: str) -> Optional[str]:
        try:
            with winreg.OpenKey(root, subkey) as key:
                val, _ = winreg.QueryValueEx(key, "ANSYS_GRPC_CERTIFICATES")
                text = str(val).strip()
                return text or None
        except OSError:
            return None

    user_val = _query(winreg.HKEY_CURRENT_USER, r"Environment")
    sys_val = _query(
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment",
    )
    return user_val, sys_val


def validate_grpc_certificates(*, is_windows: Optional[bool] = None) -> dict[str, Any]:
    """Validate ANSYS_GRPC_CERTIFICATES for mTLS across Windows and Linux/Docker."""
    win_flag = sys.platform == "win32" if is_windows is None else bool(is_windows)
    proc_val = os.environ.get("ANSYS_GRPC_CERTIFICATES", "").strip()

    if win_flag:
        user_val, sys_val = _read_windows_cert_env()
        if sys_val and not user_val and (not proc_val or proc_val == sys_val):
            return {
                "ok": False,
                "error_code": "MISSING_GRPC_CERTIFICATES",
                "error": (
                    "ANSYS_GRPC_CERTIFICATES is set only at Windows System level; "
                    "configure it in User-level environment variables."
                ),
                "recovery_action": (
                    "Set ANSYS_GRPC_CERTIFICATES as a Windows User-level environment "
                    "variable pointing to a readable certificate directory."
                ),
            }
        effective_path = proc_val or user_val or ""
    else:
        effective_path = proc_val

    if not effective_path:
        return {
            "ok": False,
            "error_code": "MISSING_GRPC_CERTIFICATES",
            "error": "ANSYS_GRPC_CERTIFICATES must be set for mTLS transport.",
            "recovery_action": "Set ANSYS_GRPC_CERTIFICATES to a readable certificate directory.",
        }

    cert_path = Path(effective_path)
    if not cert_path.exists() or not os.access(cert_path, os.R_OK):
        return {
            "ok": False,
            "error_code": "MISSING_GRPC_CERTIFICATES",
            "error": f"ANSYS_GRPC_CERTIFICATES path does not exist or is not readable: {effective_path}",
            "recovery_action": "Ensure ANSYS_GRPC_CERTIFICATES points to an existing readable path.",
        }

    try:
        if cert_path.is_dir():
            os.listdir(cert_path)
        else:
            with cert_path.open("rb"):
                pass
    except OSError as exc:
        return {
            "ok": False,
            "error_code": "MISSING_GRPC_CERTIFICATES",
            "error": f"ANSYS_GRPC_CERTIFICATES path is unreadable ({exc}): {effective_path}",
            "recovery_action": "Grant read access to the ANSYS_GRPC_CERTIFICATES directory.",
        }

    return {"ok": True, "certificates_path": str(cert_path)}


def endpoint_key(
    host: Optional[str],
    port: Optional[int],
    transport_mode: Optional[str],
    *,
    platform: Optional[str] = None,
    is_docker: Optional[bool] = None,
) -> str:
    """Keep short port key for default local secure mode; otherwise return host:port:mode."""
    raw_host = (host if host is not None else DEFAULT_HOST).strip().lower()
    if not raw_host:
        raise ValueError("host must be a non-empty string")
    is_local = raw_host in LOCAL_HOSTS
    default_local_mode = default_local_transport_mode(platform=platform, is_docker=is_docker)
    if transport_mode is None or str(transport_mode).strip().lower() in ("", "default"):
        mode = default_local_mode if is_local else "mtls"
    else:
        mode = str(transport_mode).strip().lower()

    port_val = port if port is not None else os.environ.get("ANSRV_GEO_PORT", "50051")
    parsed_port = _parse_port(port_val)

    if is_local and mode == default_local_mode:
        return str(parsed_port)

    key_host = "localhost" if raw_host in {"localhost", "127.0.0.1"} else raw_host
    return f"{key_host}:{parsed_port}:{mode}"


def resolve_endpoint_key(
    host: Optional[str],
    port: Optional[int],
    transport_mode: Optional[str],
    *,
    platform: Optional[str] = None,
    is_docker: Optional[bool] = None,
) -> str:
    """Reuse an existing endpoint record key or keep legacy 'default' when port is omitted."""
    endpoint = endpoint_key(host, port, transport_mode, platform=platform, is_docker=is_docker)
    if registry.record(PRODUCT, endpoint) is not None:
        return endpoint
    legacy = registry.record(PRODUCT, "default")
    if legacy is not None and legacy.cache.get("endpoint") == endpoint:
        return "default"
    return "default" if port is None and legacy is None else endpoint


def resolve_and_validate_geometry_transport(
    host: Optional[str] = None,
    port: Optional[int] = None,
    transport_mode: Optional[str] = None,
    connect_timeout: Optional[int | float] = None,
    ansys_version: Optional[str] = None,
    *,
    platform: Optional[str] = None,
    is_docker: Optional[bool] = None,
) -> dict[str, Any]:
    """Resolve and validate Geometry gRPC host, port, timeout, transport_mode, and certificates."""
    effective_host = DEFAULT_HOST if host is None else host
    if not isinstance(effective_host, str) or not effective_host.strip():
        return {
            "ok": False,
            "error_code": "INVALID_ARGUMENTS",
            "error": "host must be a non-empty string.",
        }
    clean_host = effective_host.strip()
    is_local = clean_host.lower() in LOCAL_HOSTS

    raw_port = port if port is not None else os.environ.get("ANSRV_GEO_PORT", "50051")
    try:
        parsed_port = _parse_port(raw_port)
    except ValueError as exc:
        return {
            "ok": False,
            "error_code": "INVALID_ARGUMENTS",
            "error": str(exc),
        }

    effective_timeout: int | float
    if connect_timeout is None:
        effective_timeout = DEFAULT_CONNECT_TIMEOUT
    else:
        if isinstance(connect_timeout, bool):
            return {
                "ok": False,
                "error_code": "INVALID_ARGUMENTS",
                "error": "connect_timeout must be a positive number.",
            }
        try:
            numeric_timeout = float(connect_timeout)
        except (TypeError, ValueError, OverflowError):
            return {
                "ok": False,
                "error_code": "INVALID_ARGUMENTS",
                "error": "connect_timeout must be a positive number.",
            }
        if not math.isfinite(numeric_timeout) or numeric_timeout <= 0:
            return {
                "ok": False,
                "error_code": "INVALID_ARGUMENTS",
                "error": "connect_timeout must be greater than 0.",
            }
        if numeric_timeout > TIMEOUT_MAX:
            return {
                "ok": False,
                "error_code": "INVALID_ARGUMENTS",
                "error": f"connect_timeout must be <= {TIMEOUT_MAX}.",
            }
        effective_timeout = connect_timeout if isinstance(connect_timeout, int) else numeric_timeout

    is_win = _resolve_is_windows(platform=platform, is_docker=is_docker)
    default_local_mode = "wnua" if is_win else "uds"
    default_mode = default_local_mode if is_local else "mtls"

    if transport_mode is None or (isinstance(transport_mode, str) and transport_mode.strip().lower() in ("", "default")):
        requested_mode: Optional[str] = None
    elif isinstance(transport_mode, str):
        requested_mode = transport_mode.strip().lower()
    else:
        return {
            "ok": False,
            "error_code": "INVALID_TRANSPORT_MODE",
            "error": f"Invalid transport_mode: {transport_mode!r}.",
        }

    if requested_mode is not None and requested_mode not in VALID_TRANSPORT_MODES:
        return {
            "ok": False,
            "error_code": "INVALID_TRANSPORT_MODE",
            "error": f"Unsupported transport_mode '{requested_mode}'. Allowed: {sorted(VALID_TRANSPORT_MODES)}.",
        }

    if requested_mode in ("wnua", "uds"):
        if not is_local:
            return {
                "ok": False,
                "error_code": "INVALID_TRANSPORT_MODE",
                "error": f"Transport mode '{requested_mode}' is restricted to local hosts; use 'mtls' for '{clean_host}'.",
            }
        if requested_mode == "wnua" and not is_win:
            return {
                "ok": False,
                "error_code": "INVALID_TRANSPORT_MODE",
                "error": "Transport mode 'wnua' is only supported on Windows local hosts; use 'uds' on Linux/Docker.",
            }
        if requested_mode == "uds" and is_win:
            return {
                "ok": False,
                "error_code": "INVALID_TRANSPORT_MODE",
                "error": "Transport mode 'uds' is not supported on Windows local runtime; use 'wnua'.",
            }

    target_version = resolve_target_ansys_version(ansys_version)
    if is_legacy_insecure_only_ansys(target_version) and requested_mode != "insecure":
        return {
            "ok": False,
            "error_code": "UNSUPPORTED_SECURE_TRANSPORT",
            "error": (
                f"ANSYS release '{target_version}' (< 2024 R2 SP05) does not support default secure "
                "gRPC transport; pass transport_mode='insecure' explicitly."
            ),
            "recovery_action": "Pass transport_mode='insecure' explicitly or upgrade to ANSYS 2024 R2 SP05+.",
            "ansys_version": target_version,
        }

    resolved_mode = requested_mode if requested_mode is not None else default_mode
    if resolved_mode == "mtls":
        cert_check = validate_grpc_certificates(is_windows=is_win)
        if not cert_check["ok"]:
            return cert_check

    compat = evaluate_sdk_compatibility("geometry", ansys_version=target_version)
    ep_key = endpoint_key(clean_host, parsed_port, resolved_mode, platform=platform, is_docker=is_docker)
    return {
        "ok": True,
        "host": clean_host,
        "port": parsed_port,
        "transport_mode": resolved_mode,
        "connect_timeout": effective_timeout,
        "ansys_version": target_version,
        "is_local": is_local,
        "endpoint_key": ep_key,
        "guardrail_warnings": compat["guardrail_warnings"],
    }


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
