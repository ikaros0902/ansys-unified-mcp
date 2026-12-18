#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""optiSLang MCP Tools - 讓 AI 代理透過 PyOptiSLang 驅動 optiSLang 專案。

設計沿用「thin generic script runner」模式：以 optiSLang 原生 Python API
(run_python_script) 為主要原語，避免綁死高階 API（各版本間 API 有變動），
25R1/25R2/26R1 皆可通用。

session 生命週期委派給 products/optislang.py 的 controller，統一走
SessionRegistry（與 Mechanical 一致），不再使用模組全域 session。
"""

from __future__ import annotations

from ansys_unified_mcp.shared import mcp, aliased_tool, as_envelope as _envelope
from ansys_unified_mcp.schemas import OptislangSetupMopInput, validate_flat_pydantic
from ansys_unified_mcp.products.optislang import controller


@aliased_tool(name="optislang_connect", alias="connect_optislang")
def connect_optislang(project_path: str = "", ini_timeout: float = 60.0) -> dict:
    """Start and connect to an optiSLang server.

    Args:
        project_path: Path to an existing .opf project file (creates new if empty).
        ini_timeout: Startup connection timeout in seconds (default 60).
    """
    return _envelope(controller.connect(project_path=project_path, ini_timeout=ini_timeout))


@aliased_tool(name="optislang_get_version", alias="optislang_version")
def optislang_version() -> dict:
    """Get the connected optiSLang server version string."""
    if not controller.is_connected():
        return _envelope({"ok": False, "error": "尚未連線 optiSLang，請先呼叫 connect_optislang。"})
    return _envelope({"ok": True, "version": controller.version_string()})


@aliased_tool(name="optislang_run_script", alias="run_optislang_script")
def run_optislang_script(script: str) -> dict:
    """Run an optiSLang native Python script on the connected server.

    Args:
        script: Native optiSLang Python script string.
    """
    return _envelope(controller.run_script(script))


@aliased_tool(name="optislang_start_project", alias="start_optislang_project")
def start_optislang_project() -> dict:
    """Run the active optiSLang project and wait until completion."""
    return _envelope(controller.start_project())


@aliased_tool(name="optislang_disconnect", alias="disconnect_optislang")
def disconnect_optislang(shutdown: bool = True) -> dict:
    """Disconnect from optiSLang and release session resources.

    Args:
        shutdown: If True, also shut down the optiSLang server process.
    """
    return _envelope(controller.disconnect(shutdown=shutdown))


@aliased_tool(name="optislang_setup_mop", alias="setup_optislang_mop")
@validate_flat_pydantic(OptislangSetupMopInput)
def optislang_setup_mop(
    input_parameters: list[dict],
    output_responses: list[str],
    samples: int = 100,
    execute_now: bool = False,
) -> dict:
    """Create an optiSLang MOP setup script for design exploration.

    Args:
        input_parameters: List of parameter dictionaries with name, min, max, and default.
        output_responses: List of response names to evaluate.
        samples: Number of DOE sample points (default 100).
        execute_now: If True and connected, run the generated script on the server.
    """
    return _envelope(
        controller.setup_mop(
            input_parameters=input_parameters,
            output_responses=output_responses,
            samples=samples,
            execute_now=execute_now,
        )
    )


