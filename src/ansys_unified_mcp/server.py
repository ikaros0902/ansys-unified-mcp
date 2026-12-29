# -*- coding: utf-8 -*-
"""FastMCP Main Server Entrypoint Alias.

Provides standard server aliases for FastMCP CLI and external runners:
- fastmcp run ansys_unified_mcp.server:mcp
- python -m ansys_unified_mcp.server

All comments and docstrings in this module strictly use ASCII English.
"""

from __future__ import annotations

import os

# Trigger entrypoint initialization and tool registration
import ansys_unified_mcp.__main__ as _entrypoint
from ansys_unified_mcp.shared import mcp

DEFAULT_PROFILE: str = _entrypoint.DEFAULT_PROFILE

_active_profile = os.environ.get("ANSYS_MCP_PROFILE", DEFAULT_PROFILE).strip().lower() or DEFAULT_PROFILE
_entrypoint._load_server_modules(_active_profile)

# Main execution callable alias
main = _entrypoint.main

__all__ = ["DEFAULT_PROFILE", "mcp", "main"]

if __name__ == "__main__":
    main()
