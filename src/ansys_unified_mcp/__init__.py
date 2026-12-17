"""ANSYS Unified MCP Server Package."""

from importlib.metadata import PackageNotFoundError, version as _pkg_version

_FALLBACK_VERSION = "3.0.0"


def get_version() -> str:
    """Return the installed package version with a safe fallback."""
    try:
        return _pkg_version("ansys-unified-mcp")
    except PackageNotFoundError:
        return _FALLBACK_VERSION


__version__ = get_version()

# Note: `config` is intentionally NOT imported here. Importing the instance at
# package level would shadow the `ansys_unified_mcp.config` submodule and force
# eager ANSYS detection on every package import. Import it explicitly where
# needed: `from ansys_unified_mcp.config import config`.

__all__ = ["__version__", "get_version"]
