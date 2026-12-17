"""Unit tests for RotatingFileHandler logging setup and version single source of truth."""

from __future__ import annotations

import importlib.metadata
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sys

import ansys_unified_mcp
from ansys_unified_mcp import __main__ as mcp_main
from ansys_unified_mcp.bridges import workbench_filequeue


def _close_root_file_handlers() -> None:
    """Close and detach any RotatingFileHandler on the root logger (Windows file-lock hygiene)."""
    root = logging.getLogger()
    for handler in list(root.handlers):
        if isinstance(handler, RotatingFileHandler):
            handler.close()
            root.removeHandler(handler)


def test_get_version_uses_package_metadata(monkeypatch):
    """get_version() reads importlib.metadata.version('ansys-unified-mcp')."""
    monkeypatch.setattr(importlib.metadata, "version", lambda name: "9.8.7")
    # Also patch the bound reference in ansys_unified_mcp
    monkeypatch.setattr(ansys_unified_mcp, "_pkg_version", lambda name: "9.8.7")
    assert ansys_unified_mcp.get_version() == "9.8.7"


def test_get_version_fallback_on_missing_metadata(monkeypatch):
    """get_version() falls back to '3.0.0' when package metadata is absent."""

    def _raise_not_found(_name: str) -> str:
        raise importlib.metadata.PackageNotFoundError(_name)

    monkeypatch.setattr(ansys_unified_mcp, "_pkg_version", _raise_not_found)
    assert ansys_unified_mcp.get_version() == "3.0.0"


def test_workbench_filequeue_version_aligned():
    """workbench_filequeue.__version__ must match package __version__ (no stale 0.2.0)."""
    assert workbench_filequeue.__version__ == ansys_unified_mcp.__version__
    assert workbench_filequeue.__version__ != "0.2.0"


def test_configure_logging_creates_rotating_file_handler(tmp_path: Path, monkeypatch):
    """configure_logging() configures stderr + RotatingFileHandler from LOG_* env vars."""
    log_dir = tmp_path / "custom_logs"
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("LOG_DIR", str(log_dir))
    monkeypatch.setenv("LOG_MAX_BYTES", "2048")

    try:
        app_logger = mcp_main.configure_logging()
        app_logger.info("hello rotating log")

        root_handlers = logging.getLogger().handlers
        stream_handlers = [
            h
            for h in root_handlers
            if type(h) is logging.StreamHandler and h.stream is sys.stderr
        ]
        file_handlers = [h for h in root_handlers if isinstance(h, RotatingFileHandler)]

        assert len(stream_handlers) == 1
        assert len(file_handlers) == 1
        assert file_handlers[0].maxBytes == 2048
        assert Path(file_handlers[0].baseFilename) == log_dir / "ansys_mcp.log"
        assert app_logger.level == logging.DEBUG
        assert (log_dir / "ansys_mcp.log").exists()
        assert "hello rotating log" in (log_dir / "ansys_mcp.log").read_text(encoding="utf-8")
    finally:
        _close_root_file_handlers()
        mcp_main.configure_logging(log_level="INFO", log_dir=tmp_path / "reset_logs")
        _close_root_file_handlers()


def test_configure_logging_skips_unwritable_dir(tmp_path: Path, monkeypatch):
    """configure_logging() skips RotatingFileHandler cleanly when LOG_DIR is unwritable."""
    bad_dir = tmp_path / "blocked_logs"

    def _deny_mkdir(self, *args, **kwargs):
        raise PermissionError("read-only filesystem")

    monkeypatch.setattr(Path, "mkdir", _deny_mkdir)
    try:
        app_logger = mcp_main.configure_logging(log_level="WARNING", log_dir=bad_dir)
        root_handlers = logging.getLogger().handlers
        file_handlers = [h for h in root_handlers if isinstance(h, RotatingFileHandler)]
        stream_handlers = [
            h
            for h in root_handlers
            if type(h) is logging.StreamHandler and h.stream is sys.stderr
        ]

        assert file_handlers == []
        assert len(stream_handlers) == 1
        assert app_logger.level == logging.WARNING
    finally:
        monkeypatch.undo()
        _close_root_file_handlers()
