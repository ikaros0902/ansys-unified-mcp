# -*- coding: utf-8 -*-
"""DPF MCP 工具層：向 FastMCP 暴露 DPF 結果檔解析工具。

僅處理 Mechanical 隱式結構/模態/隨機振動/熱分析之 .rst 結果檔，
不涉及 LS-DYNA 顯式 d3plot/glstat 管線。
"""

from __future__ import annotations

from ansys_unified_mcp.shared import mcp, as_envelope as _envelope
from ansys_unified_mcp.products.dpf import controller


@mcp.tool()
def dpf_extract_structural_results(rst_path: str, copy_to_sandbox: bool = True) -> dict:
    """Extract key structural metrics and step lists from a Mechanical RST result file.

    Args:
        rst_path: Absolute path to the .rst result file.
        copy_to_sandbox: If True, copy the file to a temporary directory before reading.
    """
    result = controller.extract_structural_results(rst_path, copy_to_sandbox=copy_to_sandbox)
    return _envelope(result)


@mcp.tool()
def dpf_get_model_summary(rst_path: str) -> dict:
    """Get node counts, element counts, and available results from an RST file.

    Args:
        rst_path: Absolute path to the .rst result file.
    """
    result = controller.get_model_summary(rst_path)
    return _envelope(result)


@mcp.tool()
def dpf_screenshot(
    rst_path: str,
    file_path: str = "dpf_screenshot.png",
    result_type: str = "stress",
    copy_to_sandbox: bool = True,
    return_image: bool = True,
) -> dict:
    """Render a contour PNG screenshot of an RST result field via DPF.

    Args:
        rst_path: Absolute path to the .rst result file.
        file_path: Output PNG file path.
        result_type: Result field type ('stress' or 'deformation').
        copy_to_sandbox: If True, copy the file to a temporary directory before reading.
        return_image: If True, check local image file presence and return status.
    """
    from ansys_unified_mcp.core.screenshot_helper import finalize_screenshot_response

    env = _envelope(
        controller.capture_result_screenshot(
            rst_path=rst_path,
            file_path=file_path,
            result_type=result_type,
            copy_to_sandbox=copy_to_sandbox,
        )
    )
    return finalize_screenshot_response(env, return_image=return_image, as_tool_result=False)
