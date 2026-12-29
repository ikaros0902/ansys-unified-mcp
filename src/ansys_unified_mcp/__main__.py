#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unified ANSYS MCP Server - entry point and lazy CLI dispatcher."""

from __future__ import annotations

import atexit
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import signal
import sys
import threading
from typing import Sequence

DEFAULT_PROFILE: str = "core"
DEFAULT_LOG_DIR = ".runtime/logs"
DEFAULT_LOG_MAX_BYTES = 10 * 1024 * 1024
DEFAULT_LOG_BACKUP_COUNT = 5

logger = logging.getLogger("ansys-unified-mcp")

_CLI_SUBCOMMANDS = frozenset(
    {"serve", "docs-index", "apikb-query", "batch-wb", "sound-calc", "run-deterministic"}
)


def configure_logging(
    log_level: str | None = None,
    log_dir: str | os.PathLike[str] | None = None,
    max_bytes: int | str | None = None,
    backup_count: int = DEFAULT_LOG_BACKUP_COUNT,
) -> logging.Logger:
    """Configure stderr logging and optional RotatingFileHandler."""
    raw_level = (
        log_level if log_level is not None else os.environ.get("LOG_LEVEL", "INFO")
    )
    parsed_level = getattr(logging, str(raw_level).strip().upper(), logging.INFO)
    if not isinstance(parsed_level, int):
        parsed_level = logging.INFO

    raw_dir = (
        log_dir if log_dir is not None else os.environ.get("LOG_DIR", DEFAULT_LOG_DIR)
    )
    dir_str = str(raw_dir).strip() or DEFAULT_LOG_DIR

    raw_max_bytes = (
        max_bytes
        if max_bytes is not None
        else os.environ.get("LOG_MAX_BYTES", str(DEFAULT_LOG_MAX_BYTES))
    )
    try:
        parsed_max_bytes = int(raw_max_bytes)
        if parsed_max_bytes <= 0:
            parsed_max_bytes = DEFAULT_LOG_MAX_BYTES
    except (TypeError, ValueError):
        parsed_max_bytes = DEFAULT_LOG_MAX_BYTES

    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    stderr_handler = logging.StreamHandler(sys.stderr)
    stderr_handler.setFormatter(formatter)
    handlers: list[logging.Handler] = [stderr_handler]

    file_error: Exception | None = None
    log_path = Path(dir_str) / "ansys_mcp.log"
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_path,
            maxBytes=parsed_max_bytes,
            backupCount=backup_count,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        handlers.append(file_handler)
    except OSError as exc:
        file_error = exc

    logging.basicConfig(level=parsed_level, handlers=handlers, force=True)
    app_logger = logging.getLogger("ansys-unified-mcp")
    app_logger.setLevel(parsed_level)
    if file_error is not None:
        app_logger.warning(
            "RotatingFileHandler disabled (unwritable log path %s): %s",
            log_path,
            file_error,
        )
    return app_logger


_shutdown_lock = threading.Lock()
_shutdown_done = False


def _cleanup_on_shutdown() -> list[dict]:
    """Idempotent shutdown hook cleaning up owned ANSYS sessions and Sentinel."""
    global _shutdown_done
    with _shutdown_lock:
        if _shutdown_done:
            return []
        _shutdown_done = True

    results: list[dict] = []
    try:
        from ansys_unified_mcp.core.sessions import registry

        results = registry.cleanup_owned()
    except Exception as exc:
        logger.warning("SessionRegistry.cleanup_owned() failed during shutdown: %s", exc)

    try:
        from ansys_unified_mcp.core.sentinel.daemon import shutdown_sentinel

        shutdown_sentinel()
    except Exception as exc:
        logger.warning("shutdown_sentinel() failed during shutdown: %s", exc)

    return results


def _register_shutdown_hooks() -> None:
    """Register atexit and safe signal handlers for owned session cleanup."""
    atexit.register(_cleanup_on_shutdown)
    if threading.current_thread() is not threading.main_thread():
        return

    sig_names = ["SIGINT", "SIGTERM"]
    if hasattr(signal, "SIGBREAK"):
        sig_names.append("SIGBREAK")

    for name in sig_names:
        sig = getattr(signal, name, None)
        if sig is None:
            continue
        prev_handler = signal.getsignal(sig)

        def _handler(signum, frame, _prev=prev_handler):
            _cleanup_on_shutdown()
            if callable(_prev) and _prev not in (signal.SIG_DFL, signal.SIG_IGN):
                _prev(signum, frame)
            elif signum == signal.SIGINT:
                raise KeyboardInterrupt
            else:
                sys.exit(0)

        try:
            signal.signal(sig, _handler)
        except (ValueError, OSError):
            pass


def _load_server_modules(profile: str) -> None:
    """載入核心通用工具、依 profile 篩選的產品工具模組與 connection_manager。"""
    from ansys_unified_mcp.tools.visibility import set_active_profile

    profile = (profile or DEFAULT_PROFILE).strip().lower() or DEFAULT_PROFILE
    set_active_profile(profile)

    # 核心通用診斷、文件、非同步守護與高階意圖工況工具（一律載入）
    import ansys_unified_mcp.tools.connection_tools  # noqa: F401
    import ansys_unified_mcp.tools.docs_tools  # noqa: F401
    import ansys_unified_mcp.tools.apikb_tools  # noqa: F401
    import ansys_unified_mcp.tools.sentinel_tools  # noqa: F401
    import ansys_unified_mcp.tools.intent_tools  # noqa: F401
    import ansys_unified_mcp.tools.session_manager_tools  # noqa: F401
    import ansys_unified_mcp.tools.meta_router_tools  # noqa: F401
    import ansys_unified_mcp.tools.sound_tools  # noqa: F401

    if profile in ("all", "full", "core_cae", "workbench", "wb"):
        import ansys_unified_mcp.products.workbench.tools  # noqa: F401

    if profile in ("all", "full", "core_cae", "mechanical", "structural"):
        import ansys_unified_mcp.products.mechanical.tools  # noqa: F401

    if profile in ("all", "full", "core_cae", "mechanical", "structural", "dpf"):
        import ansys_unified_mcp.products.dpf.tools  # noqa: F401

    if profile in ("all", "full", "core_cae", "optislang"):
        import ansys_unified_mcp.products.optislang.tools  # noqa: F401

    if profile in ("all", "full", "core_cae", "fluent", "cfd"):
        import ansys_unified_mcp.products.fluent.tools  # noqa: F401

    if profile in ("all", "full", "core_cae", "geometry", "spaceclaim"):
        import ansys_unified_mcp.products.geometry.tools  # noqa: F401

    if profile in ("all", "full", "core_cae", "dyna", "lsdyna"):
        import ansys_unified_mcp.products.dyna.tools  # noqa: F401

    if profile in ("all", "full", "icepak", "thermal"):
        import ansys_unified_mcp.products.icepak.tools  # noqa: F401

    if profile in ("all", "full", "core_cae", "mapdl", "apdl"):
        import ansys_unified_mcp.products.mapdl.tools  # noqa: F401

    if profile in ("all", "full", "aedt", "em", "hfss", "maxwell"):
        import ansys_unified_mcp.products.aedt.tools  # noqa: F401

    if profile in ("all", "full", "optics", "lumerical", "zemax", "speos"):
        import ansys_unified_mcp.products.optics.tools  # noqa: F401

    if profile in ("all", "full", "systems", "coupling", "twin"):
        import ansys_unified_mcp.products.systems.tools  # noqa: F401

    if profile in ("all", "full", "rocky", "dem"):
        import ansys_unified_mcp.products.rocky.tools  # noqa: F401

    if profile in ("all", "full", "granta", "materials"):
        import ansys_unified_mcp.products.granta.tools  # noqa: F401

    if profile in ("all", "full", "sherlock", "reliability"):
        import ansys_unified_mcp.products.sherlock.tools  # noqa: F401

    if profile in ("all", "full", "motorcad", "motor"):
        import ansys_unified_mcp.products.motorcad.tools  # noqa: F401

    if profile in ("all", "full", "aqwa", "marine"):
        import ansys_unified_mcp.products.aqwa.tools  # noqa: F401

    if profile in ("all", "full", "chemkin", "reaction"):
        import ansys_unified_mcp.products.chemkin.tools  # noqa: F401

    # Import the auto connection manager only when running the MCP server
    from ansys_unified_mcp.bridges.connection_manager import connection_manager  # noqa: F401


def run_mcp_server(profile: str | None = None) -> None:
    """啟動 Unified ANSYS MCP stdio 伺服器（延遲執行所有伺服器副作用）。"""
    global logger
    from dotenv import load_dotenv

    load_dotenv()
    logger = configure_logging()

    from ansys_unified_mcp import get_version
    from ansys_unified_mcp.core.stdout_guard import install_stdio_stdout_guard
    from ansys_unified_mcp.shared import mcp

    active_profile = (
        profile if profile is not None else os.environ.get("ANSYS_MCP_PROFILE", DEFAULT_PROFILE)
    ).strip().lower() or DEFAULT_PROFILE
    logger.info("Dynamic Tool Routing active. Profile: '%s'", active_profile)

    _load_server_modules(active_profile)

    install_stdio_stdout_guard()
    _register_shutdown_hooks()
    logger.info("Starting Unified ANSYS MCP Server v%s...", get_version())
    mcp.run(transport="stdio", show_banner=False)


def main(argv: Sequence[str] | None = None) -> int:
    """主入口：無參數啟動 MCP stdio 伺服器；有子命令或旗標時分派給 cli.py。"""
    args = list(sys.argv[1:] if argv is None else argv)
    if args:
        from ansys_unified_mcp.cli import main as cli_main

        return cli_main(args)

    run_mcp_server()
    return 0


def __getattr__(name: str):
    if name == "mcp":
        from ansys_unified_mcp.shared import mcp

        return mcp
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


if __name__ == "__main__":
    raise SystemExit(main())
