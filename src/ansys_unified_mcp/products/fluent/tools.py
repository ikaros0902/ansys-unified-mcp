# -*- coding: utf-8 -*-
import os
from ansys_unified_mcp.shared import mcp, as_envelope as _envelope
from ansys_unified_mcp.schemas import FluentSetBoundaryInput, validate_flat_pydantic
from ansys_unified_mcp.products.fluent import call_dispatch as sim_impl
from typing import Any, List, Dict
import functools

def tool_fluent(name=None):
    def decorator(fn):
        @functools.wraps(fn)
        async def wrapper(*args, **kwargs):
            try:
                res = await fn(*args, **kwargs)
                return _envelope(res)
            except Exception as exc:
                return _envelope({"ok": False, "error": str(exc)})
        return mcp.tool(name=name)(wrapper) if name else mcp.tool()(wrapper)
    return decorator

@tool_fluent(name='fluent_launch')
async def fluent_launch(processors: int = 4, cwd: str = None, port: int = None, ip: str = '127.0.0.1', password: str = None, connect_timeout: int = 30, insecure_mode: bool = False, certificates_folder: str = None) -> dict:
    """Start a Fluent solver or connect to an existing instance.

    Args:
        processors: Number of processor cores for a new solver instance.
        cwd: Working directory for a new solver instance.
        port: Port of an existing Fluent instance (omit to start a new instance).
        ip: Host IP address of an existing Fluent instance.
        password: gRPC connection password for remote connections.
        connect_timeout: Connection timeout in seconds (default 30).
        insecure_mode: If True, disable TLS encryption.
        certificates_folder: Path to the TLS certificates directory.
    """
    args = {}
    if processors is not None:
        args['processors'] = processors
    if cwd is not None:
        args['cwd'] = cwd
    if port is not None:
        args['port'] = port
    if ip is not None:
        args['ip'] = ip
    if password is not None:
        args['password'] = password
    if connect_timeout is not None:
        args['connect_timeout'] = connect_timeout
    args['insecure_mode'] = insecure_mode
    if certificates_folder is not None:
        args['certificates_folder'] = certificates_folder
    res = await sim_impl.call_tool('fluent_launch', args)
    return "\n".join([c.text for c in res])

@tool_fluent(name='fluent_read_case')
async def fluent_read_case(file_path: str) -> dict:
    """Read a Fluent .cas case file.

    Args:
        file_path: Path to the .cas case file.
    """
    args = {}
    if file_path is not None:
        args['file_path'] = file_path
    res = await sim_impl.call_tool('fluent_read_case', args)
    return "\n".join([c.text for c in res])

@tool_fluent(name='fluent_read_mesh')
async def fluent_read_mesh(file_path: str) -> dict:
    """Read a Fluent .msh mesh file.

    Args:
        file_path: Path to the .msh mesh file.
    """
    args = {}
    if file_path is not None:
        args['file_path'] = file_path
    res = await sim_impl.call_tool('fluent_read_mesh', args)
    return "\n".join([c.text for c in res])

@tool_fluent(name='fluent_set_solver')
async def fluent_set_solver(viscous_model: str = None, energy: bool = None, transient: bool = None) -> dict:
    """Configure Fluent turbulence, energy, and transient solver settings.

    Args:
        viscous_model: Viscous or turbulence model name.
        energy: If True, enable the energy equation.
        transient: If True, enable transient time-stepping mode.
    """
    args = {}
    if viscous_model is not None:
        args['viscous_model'] = viscous_model
    if energy is not None:
        args['energy'] = energy
    if transient is not None:
        args['transient'] = transient
    res = await sim_impl.call_tool('fluent_set_solver', args)
    return "\n".join([c.text for c in res])

@tool_fluent(name='fluent_set_boundary')
@validate_flat_pydantic(FluentSetBoundaryInput)
async def fluent_set_boundary(zone: str, bc_type: str, params: dict = None) -> dict:
    """Set boundary conditions for a Fluent zone.

    Args:
        zone: Target boundary zone name.
        bc_type: Boundary condition type.
        params: Dictionary of boundary condition parameters.
    """
    args = {}
    if zone is not None:
        args['zone'] = zone
    if bc_type is not None:
        args['bc_type'] = bc_type
    if params is not None:
        args['params'] = params
    res = await sim_impl.call_tool('fluent_set_boundary', args)
    return "\n".join([c.text for c in res])

@tool_fluent(name='fluent_set_material')
async def fluent_set_material(zone: str, material: str) -> dict:
    """Assign a material to a Fluent cell zone.

    Args:
        zone: Target cell zone name.
        material: Material name to assign.
    """
    args = {}
    if zone is not None:
        args['zone'] = zone
    if material is not None:
        args['material'] = material
    res = await sim_impl.call_tool('fluent_set_material', args)
    return "\n".join([c.text for c in res])

@tool_fluent(name='fluent_initialize')
async def fluent_initialize(method: str = 'hybrid') -> dict:
    """Initialize the Fluent flow field.

    Args:
        method: Initialization method ('hybrid' or 'standard').
    """
    args = {}
    if method is not None:
        args['method'] = method
    res = await sim_impl.call_tool('fluent_initialize', args)
    return "\n".join([c.text for c in res])

@tool_fluent(name='fluent_iterate')
async def fluent_iterate(iterations: int) -> dict:
    """Run Fluent solver iterations.

    Args:
        iterations: Number of solver iterations to run.
    """
    args = {}
    if iterations is not None:
        args['iterations'] = iterations
    res = await sim_impl.call_tool('fluent_iterate', args)
    return "\n".join([c.text for c in res])

@tool_fluent(name='fluent_get_residuals')
async def fluent_get_residuals() -> dict:
    """Get current Fluent solver residual values."""
    args = {}
    res = await sim_impl.call_tool('fluent_get_residuals', args)
    return "\n".join([c.text for c in res])

@tool_fluent(name='fluent_save')
async def fluent_save(prefix: str) -> dict:
    """Save Fluent case and data files.

    Args:
        prefix: Output file prefix for .cas and .dat files.
    """
    args = {}
    if prefix is not None:
        args['prefix'] = prefix
    res = await sim_impl.call_tool('fluent_save', args)
    return "\n".join([c.text for c in res])

@tool_fluent(name='fluent_tui')
async def fluent_tui(command: str) -> dict:
    """Run a Fluent TUI command.

    Args:
        command: Fluent Text User Interface command string.
    """
    args = {}
    if command is not None:
        args['command'] = command
    res = await sim_impl.call_tool('fluent_tui', args)
    return "\n".join([c.text for c in res])

@tool_fluent(name='fluent_status')
async def fluent_status() -> dict:
    """Check the Fluent solver connection status."""
    args = {}
    res = await sim_impl.call_tool('fluent_status', args)
    return "\n".join([c.text for c in res])

@tool_fluent(name='fluent_load_udf')
async def fluent_load_udf(source_file: str, compile: bool = False) -> dict:
    """Load a Fluent user-defined function source file.

    Args:
        source_file: Absolute path to the UDF C source file.
        compile: If True, compile the UDF instead of interpreting it.
    """
    args = {}
    if source_file is not None:
        args['source_file'] = source_file
    if compile is not None:
        args['compile'] = compile
    res = await sim_impl.call_tool('fluent_load_udf', args)
    return "\n".join([c.text for c in res])

@tool_fluent(name='fluent_hook_udf')
async def fluent_hook_udf(zone_name: str, profile_name: str, phase_name: str = 'water', momentum_field: str = 'mass_flux') -> dict:
    """Hook a loaded UDF profile to a Fluent boundary zone.

    Args:
        zone_name: Target boundary zone name.
        profile_name: Loaded UDF profile function name.
        phase_name: Multiphase phase name (default 'water').
        momentum_field: Momentum field type ('mass_flux' or 'mass_flow_rate').
    """
    args = {}
    if zone_name is not None:
        args['zone_name'] = zone_name
    if profile_name is not None:
        args['profile_name'] = profile_name
    if phase_name is not None:
        args['phase_name'] = phase_name
    if momentum_field is not None:
        args['momentum_field'] = momentum_field
    res = await sim_impl.call_tool('fluent_hook_udf', args)
    return "\n".join([c.text for c in res])

@tool_fluent(name='fluent_list_udfs')
async def fluent_list_udfs(zone_name: str = None) -> dict:
    """List loaded UDFs and boundary zone hook states.

    Args:
        zone_name: Optional zone name to filter UDF hook inspection.
    """
    args = {}
    if zone_name is not None:
        args['zone_name'] = zone_name
    res = await sim_impl.call_tool('fluent_list_udfs', args)
    return "\n".join([c.text for c in res])

@tool_fluent(name='fluent_exit')
async def fluent_exit() -> dict:
    """Close the active Fluent solver session."""
    args = {}
    res = await sim_impl.call_tool('fluent_exit', args)
    return "\n".join([c.text for c in res])

@tool_fluent(name='fluent_get_script')
async def fluent_get_script() -> dict:
    """Get the Fluent .jou journal script for recorded MCP actions."""
    args = {}
    res = await sim_impl.call_tool('fluent_get_script', args)
    return "\n".join([c.text for c in res])

@tool_fluent(name='fluent_get_mapping_report')
async def fluent_get_mapping_report() -> dict:
    """Get the complete MCP-to-TUI command mapping report."""
    args = {}
    res = await sim_impl.call_tool('fluent_get_mapping_report', args)
    return "\n".join([c.text for c in res])

@tool_fluent(name='fluent_reset_mapper')
async def fluent_reset_mapper() -> dict:
    """Reset the Fluent TUI command mapper history."""
    args = {}
    res = await sim_impl.call_tool('fluent_reset_mapper', args)
    return "\n".join([c.text for c in res])


@tool_fluent(name='fluent_screenshot')
async def fluent_screenshot(
    file_path: str = "fluent_screenshot.png",
    view: str = "iso",
    width: int = 1920,
    height: int = 1080,
    return_image: bool = True,
) -> dict:
    """Capture a PNG screenshot of the connected ANSYS Fluent window.

    Args:
        file_path: Output PNG file path (relative paths use .runtime/screenshots).
        view: Camera view name ('iso', 'front', 'top', or 'current').
        width: Image width in pixels.
        height: Image height in pixels.
        return_image: If True, check local image file presence and return status.
    """
    from ansys_unified_mcp.core.screenshot_helper import finalize_screenshot_response

    args = {
        "file_path": file_path,
        "view": view,
        "width": width,
        "height": height,
    }
    res = await sim_impl.call_tool("fluent_screenshot", args)
    env = _envelope("\n".join([c.text for c in res]))
    return finalize_screenshot_response(env, return_image=return_image, as_tool_result=False)

