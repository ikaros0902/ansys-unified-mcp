"""Geometry product facade.

Single owner of all Geometry (PyAnsys Geometry / SpaceClaim) sessions via SessionRegistry.
Transports:
- ansys-geometry-core (PyAnsys Geometry) gRPC.
Sessions are stored in the shared SessionRegistry keyed by gRPC port or 'default'.
"""

from __future__ import annotations

import base64
import logging
import os
import tempfile
from pathlib import Path
from typing import Any, Optional


from ansys_unified_mcp.core.security_middleware import (
    SecurityGatePermissionError,
    SessionZeroExecutionError,
    security_middleware,
)
from ansys_unified_mcp.core.sessions import registry
from ansys_unified_mcp.products.geometry.session_state import (
    DEFAULT_CONNECT_TIMEOUT, DEFAULT_HOST, LOCAL_HOSTS, active_record,
    apply_rpc_timeout, cleanup_late_modeler, construct_modeler, endpoint_key,
    launch_lock, leased_script, resolve_and_validate_geometry_transport,
    resolve_endpoint_key, serialized_launch,
)

PRODUCT = "geometry"
DEFAULT_KEY = "default"
_ALLOWED_SCRIPT_EXTENSIONS = {".py", ".scscript"}
_MAX_SCRIPT_SIZE_BYTES = 2 * 1024 * 1024
logger = logging.getLogger("ansys-unified-mcp.geometry")


def _build_script_wrapper(user_code: str, orig_name: str) -> str:
    """將使用者腳本封裝為可在 IronPython 2.7 / CPython 3 安全回傳 traceback 的純 ASCII 包裝器。"""
    encoded_code = base64.b64encode(user_code.lstrip("\ufeff").encode("utf-8")).decode("ascii")
    safe_name = (orig_name or "<mcp_script>").encode("ascii", "backslashreplace").decode("ascii")
    return (
        "import base64 as _mcp_base64\n"
        "import sys as _mcp_sys\n"
        "import traceback as _mcp_traceback\n"
        "_mcp_BaseException = BaseException\n"
        "_mcp_type = type\n"
        "_mcp_str = str\n"
        "_mcp_repr = repr\n"
        "_mcp_isinstance = isinstance\n"
        "try:\n"
        "    _mcp_unicode = unicode\n"
        "except NameError:\n"
        "    _mcp_unicode = str\n"
        "_mcp_text_type = _mcp_type(u'')\n"
        "def _mcp_to_ascii(_val):\n"
        "    if _val is None:\n"
        "        return ''\n"
        "    if _mcp_isinstance(_val, _mcp_text_type):\n"
        "        _u = _val\n"
        "    else:\n"
        "        _u = None\n"
        "        try:\n"
        "            _u = _mcp_unicode(_val)\n"
        "        except Exception:\n"
        "            try:\n"
        "                _u = _mcp_str(_val).decode('utf-8', 'replace')\n"
        "            except Exception:\n"
        "                _u = None\n"
        "        if _u is None:\n"
        "            try:\n"
        "                _u = _mcp_repr(_val)\n"
        "            except Exception:\n"
        "                return '<unprintable>'\n"
        "    try:\n"
        "        return _u.encode('ascii', 'backslashreplace').decode('ascii')\n"
        "    except Exception:\n"
        "        try:\n"
        "            return _mcp_repr(_u)\n"
        "        except Exception:\n"
        "            return '<unprintable>'\n"
        "def _mcp_format_failure(_exc, _exc_info):\n"
        "    _exc_type = _mcp_to_ascii(_mcp_type(_exc).__name__)\n"
        "    _exc_msg = _mcp_to_ascii(_exc)\n"
        "    _err = _exc_type + (': ' + _exc_msg if _exc_msg else '')\n"
        "    try:\n"
        "        _tb = ''.join(_mcp_traceback.format_exception(*_exc_info))\n"
        "    except Exception:\n"
        "        try:\n"
        "            _tb = ''.join(_mcp_traceback.format_list(_mcp_traceback.extract_tb(_exc_info[2]))) + _err\n"
        "        except Exception:\n"
        "            _tb = _err\n"
        "    return _err, _mcp_to_ascii(_tb)\n"
        "_mcp_user_code = _mcp_base64.b64decode(" + repr(encoded_code) + ").decode('utf-8')\n"
        "_mcp_orig_name = " + repr(safe_name) + "\n"
        "try:\n"
        "    exec(compile(_mcp_user_code, _mcp_orig_name, 'exec'), globals())\n"
        "except _mcp_BaseException as _mcp_exc:\n"
        "    _mcp_err_text, _mcp_tb_text = _mcp_format_failure(_mcp_exc, _mcp_sys.exc_info())\n"
        "    try:\n"
        "        result['__mcp_error__'] = _mcp_err_text\n"
        "        result['__mcp_traceback__'] = _mcp_tb_text\n"
        "    except Exception:\n"
        "        result = {'__mcp_error__': _mcp_err_text, '__mcp_traceback__': _mcp_tb_text}\n"
    )


class GeometryController:
    """Owns Geometry (PyAnsys Geometry Modeler) sessions via the shared SessionRegistry."""

    def _modeler(self, key: Optional[str] = None):
        return registry.get(PRODUCT, key)

    def is_connected(self, key: Optional[str] = None) -> bool:
        return self._modeler(key) is not None

    @serialized_launch
    def launch(
        self,
        port: Optional[int] = None,
        host: str = DEFAULT_HOST,
        transport_mode: Optional[str] = None,
        connect_timeout: Optional[int] = DEFAULT_CONNECT_TIMEOUT,
        rpc_timeout: Optional[int] = 180,
        ansys_version: Optional[str] = None,
    ) -> dict:
        """Launch or connect to SpaceClaim/Discovery via PyAnsys Geometry."""
        resolved = resolve_and_validate_geometry_transport(
            host=host,
            port=port,
            transport_mode=transport_mode,
            connect_timeout=connect_timeout,
            ansys_version=ansys_version,
        )
        if not resolved["ok"]:
            err_payload = {
                "ok": False,
                "error_code": resolved["error_code"],
                "error": resolved["error"],
            }
            if resolved.get("recovery_action"):
                err_payload["recovery_action"] = resolved["recovery_action"]
            return err_payload

        eff_host = resolved["host"]
        eff_mode = resolved["transport_mode"]
        timeout = resolved["connect_timeout"]
        eff_port = resolved["port"]

        try:
            key = resolve_endpoint_key(eff_host, port, eff_mode)
        except ValueError as exc:
            return {"ok": False, "error_code": "INVALID_ARGUMENTS", "error": str(exc)}
        if registry.record(PRODUCT, key) is not None:
            record, reason = registry.acquire_live(PRODUCT, key)
            if record is None:
                return {"ok": False, "error": f"Session {reason}."}
            try:
                registry.set_current(PRODUCT, key)
                return {
                    "ok": True,
                    "key": key,
                    "port": port,
                    "transport_mode": eff_mode,
                    "pid": self._local_pid(eff_host, port),
                    "note": "Reused existing Geometry session.",
                }
            finally:
                record.lock.release()

        try:
            from ansys.geometry.core import Modeler
        except ImportError:
            return {"ok": False, "error": "ansys-geometry-core not installed."}

        try:
            # Use connect_timeout only for handshake so wait_until_healthy does not hang;
            # restore rpc_timeout after connecting.
            effective_rpc_timeout = 180 if rpc_timeout is None else int(rpc_timeout)
            options = {
                "host": eff_host,
                "port": eff_port,
                "timeout": timeout,
                "transport_mode": eff_mode,
            }
            modeler = construct_modeler(lambda: Modeler(**options), timeout)
            apply_rpc_timeout(modeler, effective_rpc_timeout)
            try:
                registry.put(PRODUCT, key, modeler, cache={"endpoint": resolved["endpoint_key"]})
            except Exception:
                cleanup_late_modeler(modeler)
                raise
            return {
                "ok": True,
                "key": key,
                "port": port,
                "transport_mode": eff_mode,
                "pid": self._local_pid(eff_host, port),
                "message": "Connected to Geometry Modeler.",
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def _local_pid(self, host: str, port: Optional[int]) -> Optional[int]:
        if host.lower() not in LOCAL_HOSTS:
            return None
        try:
            return self._find_pid(port)
        except Exception:
            logger.warning("Geometry PID lookup failed", exc_info=True)
            return None

    def _find_pid(self, port: Optional[int]) -> Optional[int]:
        """以埠號反查監聽進程 PID，供回傳信封顯示（Port 可視化，杜絕黑盒子）。"""
        if port is None:
            return None
        from ansys_unified_mcp.bridges.connection_manager import connection_manager
        return connection_manager.find_pid_by_port(int(port))

    def status(self, key: Optional[str] = None) -> dict:
        record = registry.record(PRODUCT, key)
        launching = launch_lock.locked()
        snapshot = registry.snapshot().get(PRODUCT, {})
        current_key = registry.current_key(PRODUCT)
        keys = registry.keys(PRODUCT)
        if record is None:
            payload: dict[str, Any] = {
                "ok": False,
                "connected": False,
                "launching": launching,
                "launch_in_progress": launching,
                "keys": keys,
                "error": (
                    "Geometry connection/launch is in progress."
                    if launching
                    else "No active Geometry modeler session."
                ),
            }
            if snapshot:
                payload["sessions"] = snapshot
            return payload
        return {
            "ok": True,
            "connected": True,
            "busy": record.lock.locked(),
            "launching": launching,
            "launch_in_progress": launching,
            "current_key": current_key,
            "keys": keys,
            "sessions": snapshot,
        }

    def close(self, key: Optional[str] = None) -> dict:
        key = key if key is not None else registry.current_key(PRODUCT)
        if key is None:
            return {"ok": True, "message": "No active session."}
        record, reason = registry.acquire_live(PRODUCT, key)
        if record is None:
            return {"ok": reason == "not_connected", "error": f"Session {reason}."}
        try:
            record.instance.close()
            if not registry.drop_if_record(PRODUCT, key, record):
                return {"ok": False, "error": "Session changed during close."}
            return {"ok": True, "message": "Session closed."}
        except Exception as exc:
            record.close_error = str(exc)
            return {"ok": False, "error": str(exc)}
        finally:
            record.lock.release()

    def disconnect(self, key: Optional[str] = None) -> dict:
        key = key if key is not None else registry.current_key(PRODUCT)
        if key is None:
            return {"ok": True, "message": "No active session."}
        record, reason = registry.acquire_live(PRODUCT, key)
        if record is None:
            return {"ok": reason == "not_connected", "error": f"Session {reason}."}
        try:
            record.instance.close(close_design=False)
            if not registry.drop_if_record(PRODUCT, key, record):
                return {"ok": False, "error": "Session changed during disconnect."}
            return {"ok": True, "message": "Disconnected."}
        except Exception as exc:
            record.close_error = str(exc)
            return {"ok": False, "error": str(exc)}
        finally:
            record.lock.release()

    @leased_script
    def run_script(
        self,
        script_content: str = "",
        script_path: str = "",
        script_args: Optional[dict[str, str]] = None,
        import_design: bool = True,
        api_version: Optional[int | str] = None,
        key: Optional[str] = None,
    ) -> dict:
        """透過當前已連線的 Geometry (PyAnsys Geometry) gRPC Session 執行腳本。

        直接在當前作用中的 SpaceClaim / Discovery 視窗執行 Python / Discovery 腳本，
        不另開無頭進程。
        """
        modeler = active_record.get().instance

        if script_content:
            user_code = script_content
            orig_name = "<mcp_script>"
        elif script_path:
            try:
                security_middleware.guard_path(script_path, access_type="read")
            except SecurityGatePermissionError as exc:
                return security_middleware.format_security_error(exc)
            path_obj = Path(script_path)
            if path_obj.suffix.lower() not in _ALLOWED_SCRIPT_EXTENSIONS:
                return {
                    "ok": False,
                    "error": (
                        f"gRPC 腳本執行失敗: 不支援的腳本副檔名 "
                        f"({path_obj.suffix or '<none>'})，僅允許 .py 或 .scscript。"
                    ),
                }
            if not path_obj.is_file():
                return {"ok": False, "error": f"gRPC 腳本執行失敗: 找不到腳本檔案: {script_path}"}
            if path_obj.resolve().suffix.lower() not in _ALLOWED_SCRIPT_EXTENSIONS:
                return {
                    "ok": False,
                    "error": (
                        f"gRPC 腳本執行失敗: 不支援的腳本副檔名 "
                        f"({path_obj.resolve().suffix or '<none>'})，僅允許 .py 或 .scscript。"
                    ),
                }
            try:
                file_size = path_obj.stat().st_size
            except OSError as exc:
                return {"ok": False, "error": f"gRPC 腳本執行失敗: 無法讀取腳本檔案資訊: {exc}"}
            if file_size > _MAX_SCRIPT_SIZE_BYTES:
                return {
                    "ok": False,
                    "error": (
                        f"gRPC 腳本執行失敗: 腳本檔案過大 ({file_size} bytes > "
                        f"{_MAX_SCRIPT_SIZE_BYTES} bytes 上限)。"
                    ),
                }
            raw_bytes = path_obj.read_bytes()
            try:
                user_code = raw_bytes.decode("utf-8-sig")
            except UnicodeDecodeError:
                user_code = raw_bytes.decode("cp950", errors="replace")
            orig_name = path_obj.name
        else:
            return {"ok": False, "error": "必須指定 script_content 或 script_path。"}

        is_safe, warnings = security_middleware.guard_script(
            user_code,
            context="geometry.run_script",
        )
        if not is_safe:
            return {
                "ok": False,
                "error": "Script blocked by security guard: " + "; ".join(warnings),
            }

        wrapped_script = _build_script_wrapper(user_code, orig_name)
        tf = None
        actual_path = None
        try:
            tf = tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="ascii")
            actual_path = tf.name
            tf.write(wrapped_script)
            tf.close()
            res_values, design = modeler.run_script_file(
                file_path=actual_path,
                script_args=script_args,
                import_design=import_design,
                api_version=api_version,
            )
            if import_design and design is not None:
                active_record.get().cache["design"] = design
            if isinstance(res_values, dict) and (
                "__mcp_error__" in res_values or "__mcp_traceback__" in res_values
            ):
                err_msg = res_values.pop("__mcp_error__", None) or "Script execution failed."
                tb_text = res_values.pop("__mcp_traceback__", "")
                return {
                    "ok": False,
                    "error": f"gRPC 腳本執行失敗: {err_msg}",
                    "traceback": tb_text,
                    "values": res_values,
                }
            return {
                "ok": True,
                "values": res_values,
                "message": "腳本已成功透過 PyAnsys Geometry gRPC 在 SpaceClaim 執行完成。",
            }
        except Exception as exc:
            return {"ok": False, "error": f"gRPC 腳本執行失敗: {exc}"}
        finally:
            if tf is not None:
                try:
                    tf.close()
                except Exception:
                    pass
            if actual_path:
                try:
                    os.remove(actual_path)
                except OSError:
                    pass


    @staticmethod
    def find_spaceclaim_exe() -> Optional[Path]:
        """自動偵測本機 SpaceClaim.exe 執行檔。"""
        import os
        from pathlib import Path

        # 1. 明確環境變數優先
        override = os.environ.get("ANSYS_SPACECLAIM_EXE")
        if override and Path(override).is_file():
            return Path(override)

        # 2. 透過系統全域設定解析
        try:
            from ansys_unified_mcp.config import config
            if hasattr(config, "spaceclaim_exe") and config.spaceclaim_exe.is_file():
                return config.spaceclaim_exe
        except Exception:
            pass

        # 3. 掃描 AWP_ROOT 環境變數
        for env_var in sorted([k for k in os.environ if k.startswith("AWP_ROOT")], reverse=True):
            cand = Path(os.environ[env_var]) / "scdm" / "SpaceClaim.exe"
            if cand.is_file():
                return cand

        # 4. 常見磁碟機與安裝路徑掃描 (包含 D: 與最新 v261)
        for drive in ["D:", "C:", "E:"]:
            for ver in ["v261", "v252", "v251", "v242", "v241", "v232"]:
                for base in [f"{drive}/ANSYS Inc/{ver}", f"{drive}/Program Files/ANSYS Inc/{ver}"]:
                    cand = Path(base) / "scdm" / "SpaceClaim.exe"
                    if cand.is_file():
                        return cand
        return None

    def run_spaceclaim_headless(
        self,
        script_content: str = "",
        script_path: str = "",
        working_dir: str = "",
        dry_run: bool = False,
        timeout: float = 120.0,
    ) -> dict:
        """以無頭 (Headless) 批次模式啟動 SpaceClaim.exe 執行自動化 IronPython 腳本。"""
        import subprocess
        import tempfile
        from pathlib import Path

        scdm_exe = self.find_spaceclaim_exe()
        if not dry_run and scdm_exe is None:
            return {"ok": False, "error": "未偵測到本機 SpaceClaim.exe 執行檔。"}

        try:
            if working_dir:
                security_middleware.guard_path(working_dir, access_type="write")
            if script_path:
                security_middleware.guard_path(script_path, access_type="read")
        except SecurityGatePermissionError as exc:
            return security_middleware.format_security_error(exc)

        code_to_guard = script_content
        if not code_to_guard and script_path and Path(script_path).is_file():
            try:
                code_to_guard = Path(script_path).read_text(encoding="utf-8-sig")
            except Exception:
                code_to_guard = ""
        if code_to_guard:
            is_safe, warnings = security_middleware.guard_script(
                code_to_guard,
                context="geometry.run_spaceclaim_headless",
                block_gui_popups=True,
            )
            if not is_safe:
                return {
                    "ok": False,
                    "error": "Script blocked by security guard: " + "; ".join(warnings),
                }

        actual_script = None
        temp_created = False
        if script_content:
            tf = tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8")
            tf.write(script_content)
            tf.close()
            actual_script = tf.name
            temp_created = True
        elif script_path:
            actual_script = script_path

        if not actual_script and not dry_run:
            return {"ok": False, "error": "必須指定 script_content 或 script_path。"}

        cmd = [
            str(scdm_exe) if scdm_exe else "SpaceClaim.exe",
            f"/RunScript={actual_script or 'script.py'}",
            "/Headless=True",
            "/Splash=False",
            "/ExitAfter=True",
        ]

        try:
            prepared_cmd, prepared_env = security_middleware.guard_command(
                cmd,
                check_session=not dry_run,
                inject_headless=False,
            )
        except (SecurityGatePermissionError, SessionZeroExecutionError) as exc:
            if temp_created and actual_script:
                try:
                    os.remove(actual_script)
                except OSError:
                    pass
            return security_middleware.format_security_error(exc)

        if dry_run:
            if temp_created and actual_script:
                try:
                    os.remove(actual_script)
                except OSError:
                    pass
            return {
                "ok": True,
                "dry_run": True,
                "command": prepared_cmd,
                "executable": str(scdm_exe) if scdm_exe else "SpaceClaim.exe",
                "script": actual_script,
            }

        work_dir = Path(working_dir) if working_dir else Path.cwd()
        try:
            proc = subprocess.run(
                prepared_cmd,
                cwd=str(work_dir),
                env=prepared_env,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            return {
                "ok": proc.returncode == 0,
                "return_code": proc.returncode,
                "stdout": proc.stdout[-2000:] if proc.stdout else "",
                "stderr": proc.stderr[-2000:] if proc.stderr else "",
                "script": actual_script,
                "command": prepared_cmd,
            }
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": f"SpaceClaim 腳本執行超時 ({timeout} 秒)"}
        except Exception as exc:
            return {"ok": False, "error": f"執行 SpaceClaim 失敗: {exc}"}
        finally:
            if temp_created and actual_script:
                try:
                    os.remove(actual_script)
                except OSError:
                    pass


controller = GeometryController()

