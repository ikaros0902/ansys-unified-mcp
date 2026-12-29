# -*- coding: utf-8 -*-
import asyncio
import itertools
import os
from fastmcp.server.dependencies import get_context
from ansys_unified_mcp.core.security_middleware import (
    SecurityGatePermissionError,
    security_middleware,
)
from ansys_unified_mcp.shared import as_envelope as _envelope, mcp, register_tool
from ansys_unified_mcp.schemas import (
    GeometryExecuteBatchInput,
    GeometrySimplifyHeatsinkInput,
    validate_flat_pydantic,
)
from ansys_unified_mcp.products.geometry import call_dispatch as sim_impl
from typing import Any, List, Dict
import functools


def _progress_notifier():
    """回傳可於工作執行緒呼叫的 progress(msg)：轉送為 MCP progress notification。

    無 MCP request context（例如直接以 Python 呼叫）時回傳 None。
    """
    try:
        ctx = get_context()
    except RuntimeError:
        return None
    loop = asyncio.get_running_loop()
    step = itertools.count(1)

    def notify(msg: str) -> None:
        asyncio.run_coroutine_threadsafe(ctx.report_progress(next(step), None, msg), loop)
    return notify

@register_tool(wrap_envelope=True, name='geometry_launch')
async def geometry_launch(
    port: int = None,
    host: str = "127.0.0.1",
    transport_mode: str = None,
    connect_timeout: int = 30,
    ansys_version: str = None,
) -> dict:
    """Start SpaceClaim or Discovery, or connect to a running instance.

    Args:
        port: gRPC port of an existing SpaceClaim instance (omit to auto-detect or start).
        host: SpaceClaim host address (default '127.0.0.1').
        transport_mode: gRPC transport mode ('wnua', 'uds', 'mtls', or 'insecure'; omit for secure default).
        connect_timeout: Connection timeout in seconds (default 30).
        ansys_version: Optional target ANSYS release string for transport compatibility check.
    """
    args = {}
    if port is not None:
        args['port'] = port
    if host is not None:
        args['host'] = host
    if transport_mode is not None:
        args['transport_mode'] = transport_mode
    if connect_timeout is not None:
        args['connect_timeout'] = connect_timeout
    if ansys_version is not None:
        args['ansys_version'] = ansys_version
    res = await sim_impl.call_tool('geometry_launch', args)
    return "\n".join([c.text for c in res])


@register_tool(wrap_envelope=True, name='geometry_create_design')
async def geometry_create_design(name: str) -> dict:
    """Create a new geometry design in SpaceClaim.

    Args:
        name: Design name (omit calling this if a design is already open).
    """
    args = {}
    if name is not None:
        args['name'] = name
    res = await sim_impl.call_tool('geometry_create_design', args)
    return "\n".join([c.text for c in res])

@register_tool(wrap_envelope=True, name='geometry_create_block')
async def geometry_create_block(name: str, length: float = 0.01, width: float = 0.01, height: float = 0.01, center_x: float = 0, center_y: float = 0, center_z: float = 0) -> dict:
    """Create a rectangular block using meter dimensions.

    Args:
        name: Block body name.
        length: Length in m (convert mm by dividing by 1000).
        width: Width in m.
        height: Height in m.
        center_x: Center X coordinate in m.
        center_y: Center Y coordinate in m.
        center_z: Center Z coordinate in m.
    """
    args = {}
    if name is not None:
        args['name'] = name
    if length is not None:
        args['length'] = length
    if width is not None:
        args['width'] = width
    if height is not None:
        args['height'] = height
    if center_x is not None:
        args['center_x'] = center_x
    if center_y is not None:
        args['center_y'] = center_y
    if center_z is not None:
        args['center_z'] = center_z
    res = await sim_impl.call_tool('geometry_create_block', args)
    return "\n".join([c.text for c in res])

@register_tool(wrap_envelope=True, name='geometry_create_cylinder')
async def geometry_create_cylinder(name: str, radius: float = 0.005, height: float = 0.01, center_x: float = 0, center_y: float = 0, center_z: float = 0) -> dict:
    """Create a cylinder using meter dimensions.

    Args:
        name: Cylinder body name.
        radius: Radius in m (convert mm by dividing by 1000).
        height: Height in m.
        center_x: Center X coordinate in m.
        center_y: Center Y coordinate in m.
        center_z: Center Z coordinate in m.
    """
    args = {}
    if name is not None:
        args['name'] = name
    if radius is not None:
        args['radius'] = radius
    if height is not None:
        args['height'] = height
    if center_x is not None:
        args['center_x'] = center_x
    if center_y is not None:
        args['center_y'] = center_y
    if center_z is not None:
        args['center_z'] = center_z
    res = await sim_impl.call_tool('geometry_create_cylinder', args)
    return "\n".join([c.text for c in res])

@register_tool(wrap_envelope=True, name='geometry_create_sphere')
async def geometry_create_sphere(name: str, radius: float = 0.005, center_x: float = 0, center_y: float = 0, center_z: float = 0) -> dict:
    """Create a sphere using meter dimensions.

    Args:
        name: Sphere body name.
        radius: Radius in m (convert mm by dividing by 1000).
        center_x: Center X coordinate in m.
        center_y: Center Y coordinate in m.
        center_z: Center Z coordinate in m.
    """
    args = {}
    if name is not None:
        args['name'] = name
    if radius is not None:
        args['radius'] = radius
    if center_x is not None:
        args['center_x'] = center_x
    if center_y is not None:
        args['center_y'] = center_y
    if center_z is not None:
        args['center_z'] = center_z
    res = await sim_impl.call_tool('geometry_create_sphere', args)
    return "\n".join([c.text for c in res])

@register_tool(wrap_envelope=True, name='geometry_sketch_and_extrude')
async def geometry_sketch_and_extrude(name: str, points: list[list[float]], plane: str = 'XY', curve_type: str = 'spline', distance: float = 0.01, is_closed: bool = True, extrude_direction: str = '+') -> dict:
    """Sketch a 2D point profile and extrude it into a 3D body in meters.

    Args:
        name: Output body name.
        points: List of 2D point pairs [[x1, y1], ...] in m.
        plane: Sketch plane ('XY', 'XZ', or 'YZ').
        curve_type: Curve type ('spline' or 'polyline').
        distance: Extrusion distance along plane normal in m.
        is_closed: If True, close the profile between the last and first point.
        extrude_direction: Extrusion direction along the plane normal ('+' or '-').
    """
    args = {}
    if name is not None:
        args['name'] = name
    if points is not None:
        args['points'] = points
    if plane is not None:
        args['plane'] = plane
    if curve_type is not None:
        args['curve_type'] = curve_type
    if distance is not None:
        args['distance'] = distance
    if is_closed is not None:
        args['is_closed'] = is_closed
    if extrude_direction is not None:
        args['extrude_direction'] = extrude_direction
    res = await sim_impl.call_tool('geometry_sketch_and_extrude', args)
    return "\n".join([c.text for c in res])

@register_tool(wrap_envelope=True, name='geometry_create_enclosure')
async def geometry_create_enclosure(target_body_name: str, enclosure_name: str = 'FluidDomain', shape: str = 'box', cushion_x_neg: float = 0.05, cushion_x_pos: float = 0.1, cushion_y_neg: float = 0.05, cushion_y_pos: float = 0.05, cushion_z_neg: float = 0.05, cushion_z_pos: float = 0.05, keep_target_body: bool = False) -> dict:
    """Create an external fluid enclosure around a solid body using Boolean subtraction.

    Args:
        target_body_name: Target solid body name.
        enclosure_name: Generated fluid enclosure body name.
        shape: Enclosure shape ('box' or 'cylinder').
        cushion_x_neg: Negative X cushion distance in m.
        cushion_x_pos: Positive X cushion distance in m.
        cushion_y_neg: Negative Y cushion distance in m.
        cushion_y_pos: Positive Y cushion distance in m.
        cushion_z_neg: Negative Z cushion distance in m.
        cushion_z_pos: Positive Z cushion distance in m.
        keep_target_body: If True, keep the target solid body after subtraction.
    """
    args = {}
    if target_body_name is not None:
        args['target_body_name'] = target_body_name
    if enclosure_name is not None:
        args['enclosure_name'] = enclosure_name
    if shape is not None:
        args['shape'] = shape
    if cushion_x_neg is not None:
        args['cushion_x_neg'] = cushion_x_neg
    if cushion_x_pos is not None:
        args['cushion_x_pos'] = cushion_x_pos
    if cushion_y_neg is not None:
        args['cushion_y_neg'] = cushion_y_neg
    if cushion_y_pos is not None:
        args['cushion_y_pos'] = cushion_y_pos
    if cushion_z_neg is not None:
        args['cushion_z_neg'] = cushion_z_neg
    if cushion_z_pos is not None:
        args['cushion_z_pos'] = cushion_z_pos
    if keep_target_body is not None:
        args['keep_target_body'] = keep_target_body
    res = await sim_impl.call_tool('geometry_create_enclosure', args)
    return "\n".join([c.text for c in res])

@register_tool(wrap_envelope=True, name='geometry_simplify_ram')
async def geometry_simplify_ram(ram: str, socket: str, motherboard: str = "", result_name: str = 'RAM_simplified', named_selection: str = 'ram_bottom', move_to_component: bool = True, component_name: str = 'RAM_simplified', hide_source: bool = True) -> dict:
    """Simplify a single RAM stick and socket into a stepped block.

    Args:
        ram: RAM body name.
        socket: Socket body name.
        motherboard: Motherboard body name (uses socket base if empty).
        result_name: Output simplified body name.
        named_selection: Bottom mating face named selection name.
        move_to_component: If True, move the simplified body into a new component.
        component_name: Target component name when move_to_component is True.
        hide_source: If True, suppress source bodies when placement succeeds.
    """
    args = {}
    for key, val in (('motherboard', motherboard), ('ram', ram), ('socket', socket),
                     ('result_name', result_name), ('named_selection', named_selection),
                     ('move_to_component', move_to_component), ('component_name', component_name),
                     ('hide_source', hide_source)):
        if val is not None:
            args[key] = val
    res = await sim_impl.call_tool('geometry_simplify_ram', args)
    return "\n".join([c.text for c in res])

@register_tool(wrap_envelope=True, name='geometry_simplify_ram_batch')
async def geometry_simplify_ram_batch(ram: str, socket: str, motherboard: str = "", result_prefix: str = 'RAM_simplified', ns_prefix: str = 'ram_bottom', tol_mm: float = 2.0, move_to_component: bool = True, component_name: str = 'RAM_simplified', hide_source: bool = True) -> dict:
    """Simplify all matching RAM and socket pairs in batch by X center position.

    Args:
        ram: Repeated RAM body name in the array.
        socket: Repeated socket body name in the array.
        motherboard: Motherboard body name (uses each socket base if empty).
        result_prefix: Prefix for numbered simplified body names.
        ns_prefix: Prefix for numbered bottom named selections.
        tol_mm: Maximum X-center distance in mm to pair a RAM and socket.
        move_to_component: If True, move all simplified bodies into one component.
        component_name: Target component name when move_to_component is True.
        hide_source: If True, suppress source bodies when placement succeeds.
    """
    args = {}
    for key, val in (('motherboard', motherboard), ('ram', ram), ('socket', socket),
                     ('result_prefix', result_prefix), ('ns_prefix', ns_prefix), ('tol_mm', tol_mm),
                     ('move_to_component', move_to_component), ('component_name', component_name),
                     ('hide_source', hide_source)):
        if val is not None:
            args[key] = val
    res = await sim_impl.call_tool('geometry_simplify_ram_batch', args)
    return "\n".join([c.text for c in res])

@register_tool(wrap_envelope=True, name='geometry_simplify_heatsink')
@validate_flat_pydantic(GeometrySimplifyHeatsinkInput)
async def geometry_simplify_heatsink(source: str, result_name: str = None, density: float = None, material: str = 'aluminum', keep_source: bool = True, named_selection: str = 'hs_bottom', name_density_suffix: bool = True, hole_min_dia_mm: float = 2.5, extra_sources: List[str] = None, body_densities: Dict[str, Any] = None, all_instances: bool = False, contact_body: str = None, fin_box: str = 'largest', hole_select: str = 'screw', timeout_s: float = 600, diagnose_only: bool = False) -> dict:
    """Simplify a heatsink into a block assembly with equivalent density.

    Args:
        source: Primary heatsink body name.
        result_name: Simplified body name (defaults to <source>_sim).
        density: Material density in kg/m^3 (overrides material default).
        material: Default material key ('aluminum' or 'copper').
        keep_source: If True, keep the original heatsink bodies.
        named_selection: Named selection name for the bottom mating face.
        name_density_suffix: If True, append equivalent density suffix to body name.
        hole_min_dia_mm: Minimum mounting hole throat diameter in mm (default 2.5).
        extra_sources: Additional body names or glob patterns in the same component.
        body_densities: Per-body density map {name_or_glob: kg_m3_or_material}.
        all_instances: If True, process all component instances containing source.
        contact_body: Contact base body name or glob pattern.
        fin_box: Fin bounding mode ('largest' or 'all').
        hole_select: Hole filter mode ('screw', 'outer', or 'all').
        timeout_s: Overall timeout in seconds (default 600).
        diagnose_only: If True, detect geometry and holes without building solids.
    """
    args = {}
    for key, val in (('source', source), ('result_name', result_name), ('density', density),
                     ('material', material), ('keep_source', keep_source),
                     ('named_selection', named_selection), ('name_density_suffix', name_density_suffix),
                     ('hole_min_dia_mm', hole_min_dia_mm), ('extra_sources', extra_sources),
                     ('body_densities', body_densities), ('all_instances', all_instances),
                     ('contact_body', contact_body), ('fin_box', fin_box), ('hole_select', hole_select),
                     ('timeout_s', timeout_s), ('diagnose_only', diagnose_only)):
        if val is not None:
            args[key] = list(val) if key == 'extra_sources' else val
    res = await sim_impl.call_tool('geometry_simplify_heatsink', args, progress=_progress_notifier())
    return "\n".join([c.text for c in res])

@register_tool(wrap_envelope=True, name='geometry_midsurface')
async def geometry_midsurface(max_thickness_mm: float = 6.0, main_surface_ratio: float = 0.7,
                              area_difference_ratio: float = 0.1, complex_area_diff: float = 0.05,
                              enable_sheet_metal_check: bool = True,
                              hide_source_bodies: bool = True,
                              min_thickness_mm: float = 0.300) -> dict:
    """Extract midsurfaces from currently selected sheet-metal bodies in SpaceClaim.

    Args:
        max_thickness_mm: Maximum thickness in mm for opposing face pairing.
        main_surface_ratio: Minimum main-surface area ratio for sheet-metal check.
        area_difference_ratio: Maximum relative area difference ratio between paired faces.
        complex_area_diff: Area difference threshold to force tangent-chain mode.
        enable_sheet_metal_check: If True, skip bodies that fail sheet-metal validation.
        hide_source_bodies: If True, hide source solid bodies after extraction.
        min_thickness_mm: Minimum thickness in mm to process (0 disables lower limit).
    """
    args = {}
    for key, val in (('max_thickness_mm', max_thickness_mm),
                     ('main_surface_ratio', main_surface_ratio),
                     ('area_difference_ratio', area_difference_ratio),
                     ('complex_area_diff', complex_area_diff),
                     ('enable_sheet_metal_check', enable_sheet_metal_check),
                     ('hide_source_bodies', hide_source_bodies),
                     ('min_thickness_mm', min_thickness_mm)):
        if val is not None:
            args[key] = val
    res = await sim_impl.call_tool('geometry_midsurface', args)
    return "\n".join([c.text for c in res])

@register_tool(wrap_envelope=True, name='geometry_defeature_features')
async def geometry_defeature_features(defeature_face_exe: bool = True, defeature_edge_exe: bool = True,
                                      max_edges_at_once: int = 3000, r_max_cylinder: float = 3.5,
                                      r_min_circle: float = 0.0, r_max_circle: float = 3.5,
                                      fs_grp_sizefilter: float = 1.5,
                                      grp_dont_defeature: str = "Scr_UserInput_DONT_DEFEATURE_GRP",
                                      target_body_name: str = "") -> dict:
    """Delete minor cylinders, small circular edges, chamfers, and tiny faces in SpaceClaim.

    Args:
        defeature_face_exe: If True, delete small cylindrical faces.
        defeature_edge_exe: If True, delete small arc and chamfer edges.
        max_edges_at_once: Maximum number of edges to delete per batch.
        r_max_cylinder: Maximum cylinder radius in mm to delete.
        r_min_circle: Minimum circular edge radius in mm to delete.
        r_max_circle: Maximum circular edge radius in mm to delete.
        fs_grp_sizefilter: Maximum sliver face area in mm^2 to delete.
        grp_dont_defeature: Protected named selection group excluded from defeaturing.
        target_body_name: Target part name (empty uses active selection or full model).
    """
    args = {}
    for key, val in (('defeature_face_exe', defeature_face_exe),
                     ('defeature_edge_exe', defeature_edge_exe),
                     ('max_edges_at_once', max_edges_at_once),
                     ('r_max_cylinder', r_max_cylinder),
                     ('r_min_circle', r_min_circle),
                     ('r_max_circle', r_max_circle),
                     ('fs_grp_sizefilter', fs_grp_sizefilter),
                     ('grp_dont_defeature', grp_dont_defeature),
                     ('target_body_name', target_body_name)):
        if val is not None:
            args[key] = val
    res = await sim_impl.call_tool('geometry_defeature_features', args)
    return "\n".join([c.text for c in res])

@register_tool(wrap_envelope=True, name='geometry_create_bga_array')
async def geometry_create_bga_array(bga_diameter_mm: float = 0.65, bga_height_mm: float = 0.51,
                                    low_pad_d_mm: float = 0.50, low_pad_h_mm: float = 0.02,
                                    high_pad_d_mm: float = 0.50, high_pad_h_mm: float = 0.02,
                                    n_dir1: int = 10, n_dir2: int = 10,
                                    pitch_dir1_mm: float = 1.0, pitch_dir2_mm: float = 1.0,
                                    array_type: int = 0, mating_face: str = "bottom") -> dict:
    """Create a BGA solder ball and pad geometry array in SpaceClaim.

    Args:
        bga_diameter_mm: Free solder ball diameter in mm.
        bga_height_mm: Compressed solder ball height in mm.
        low_pad_d_mm: Bottom copper pad diameter in mm.
        low_pad_h_mm: Bottom copper pad height in mm.
        high_pad_d_mm: Top copper pad diameter in mm.
        high_pad_h_mm: Top copper pad height in mm.
        n_dir1: Ball count along the X axis.
        n_dir2: Ball count along the Y axis.
        pitch_dir1_mm: Pitch along the X axis in mm.
        pitch_dir2_mm: Pitch along the Y axis in mm.
        array_type: Array pattern (0 for rectangular, 2 for staggered).
        mating_face: Reference mating face ('bottom' or 'top').
    """
    args = {}
    for key, val in (('bga_diameter_mm', bga_diameter_mm),
                     ('bga_height_mm', bga_height_mm),
                     ('low_pad_d_mm', low_pad_d_mm),
                     ('low_pad_h_mm', low_pad_h_mm),
                     ('high_pad_d_mm', high_pad_d_mm),
                     ('high_pad_h_mm', high_pad_h_mm),
                     ('n_dir1', n_dir1),
                     ('n_dir2', n_dir2),
                     ('pitch_dir1_mm', pitch_dir1_mm),
                     ('pitch_dir2_mm', pitch_dir2_mm),
                     ('array_type', array_type),
                     ('mating_face', mating_face)):
        if val is not None:
            args[key] = val
    res = await sim_impl.call_tool('geometry_create_bga_array', args)
    return "\n".join([c.text for c in res])

@register_tool(wrap_envelope=True, name='geometry_imprint_contacts')
async def geometry_imprint_contacts(distance_range_mm: float = 0.51, imprint_curves: bool = True,
                                    imprint_distance_range_mm: float = 0.01) -> dict:
    """Imprint contact faces and detect conformal named selections in SpaceClaim.

    Args:
        distance_range_mm: Contact face detection distance tolerance in mm.
        imprint_curves: If True, imprint curve features onto faces.
        imprint_distance_range_mm: Feature search distance tolerance for imprinting in mm.
    """
    args = {}
    for key, val in (('distance_range_mm', distance_range_mm),
                     ('imprint_curves', imprint_curves),
                     ('imprint_distance_range_mm', imprint_distance_range_mm)):
        if val is not None:
            args[key] = val
    res = await sim_impl.call_tool('geometry_imprint_contacts', args)
    return "\n".join([c.text for c in res])

@register_tool(wrap_envelope=True, name='geometry_create_hole_groups')
async def geometry_create_hole_groups(diameter_min_mm: float = 2.0, diameter_max_mm: float = 20.0,
                                      mode: int = 0, pairing_strategy: str = "Ignore Component",
                                      distance_min_mm: float = 0.0, distance_max_mm: float = 10.0,
                                      holes_axis_dist_max_mm: float = 1.0, deg_max_circles: float = 10.0,
                                      grp_name_create: str = "Scr_AllHoles", index_grp_start: int = 1,
                                      rm_grp_create: bool = True, rm_grp_name_create: str = "Scr_RMgrp",
                                      index_rm_start: int = 1, grp_name_not_go: str = "NOTGoConnections",
                                      enable_distance_grouping: bool = False,
                                      distance_level1_mm: float = 5.0,
                                      distance_level2_mm: float = 20.0) -> dict:
    """Detect circular holes and pair coaxial holes into RM connection groups.

    Args:
        diameter_min_mm: Minimum circular hole diameter in mm.
        diameter_max_mm: Maximum circular hole diameter in mm.
        mode: Detection mode (0 for circular holes, 1 for selected edges).
        pairing_strategy: Pairing scope ('Ignore Component' or 'Within Component').
        distance_min_mm: Minimum spacing between paired holes in mm.
        distance_max_mm: Maximum spacing between paired holes in mm.
        holes_axis_dist_max_mm: Maximum axis offset in mm for coaxial pairing.
        deg_max_circles: Maximum normal angle in degrees for non-circular edge pairing.
        grp_name_create: Named selection prefix for detected hole groups.
        index_grp_start: Starting index for hole group names.
        rm_grp_create: If True, pair holes into RM connection groups.
        rm_grp_name_create: Named selection prefix for RM connection groups.
        index_rm_start: Starting index for RM group names.
        grp_name_not_go: Exclusion group name whose edges are skipped.
        enable_distance_grouping: If True, append Near/Medium/Far distance suffixes.
        distance_level1_mm: Upper distance threshold in mm for Near group.
        distance_level2_mm: Upper distance threshold in mm for Medium group.
    """
    args = {}
    for key, val in (('diameter_min_mm', diameter_min_mm), ('diameter_max_mm', diameter_max_mm),
                     ('mode', mode), ('pairing_strategy', pairing_strategy),
                     ('distance_min_mm', distance_min_mm), ('distance_max_mm', distance_max_mm),
                     ('holes_axis_dist_max_mm', holes_axis_dist_max_mm),
                     ('deg_max_circles', deg_max_circles),
                     ('grp_name_create', grp_name_create), ('index_grp_start', index_grp_start),
                     ('rm_grp_create', rm_grp_create), ('rm_grp_name_create', rm_grp_name_create),
                     ('index_rm_start', index_rm_start), ('grp_name_not_go', grp_name_not_go),
                     ('enable_distance_grouping', enable_distance_grouping),
                     ('distance_level1_mm', distance_level1_mm),
                     ('distance_level2_mm', distance_level2_mm)):
        if val is not None:
            args[key] = val
    res = await sim_impl.call_tool('geometry_create_hole_groups', args)
    return "\n".join([c.text for c in res])

# 回傳給模型的影像長邊上限（超過則縮圖；需 Pillow，缺少時回傳原圖）
_SCREENSHOT_MAX_EDGE = 1568


def _screenshot_image_content(path: str):
    """讀取本機截圖檔並轉為 MCP ImageContent；必要時縮圖。回傳 (content, note)。"""
    from fastmcp.utilities.types import Image
    try:
        from PIL import Image as PILImage
    except ImportError:
        PILImage = None

    if PILImage is None:
        ext = os.path.splitext(path)[1].lower().lstrip('.')
        if ext not in ('png', 'jpg', 'jpeg', 'gif'):
            return None, f"未安裝 Pillow，無法將 .{ext} 轉為可回傳的影像"
        return Image(path=path).to_image_content(), None

    import io
    with PILImage.open(path) as im:
        im.load()
        note = None
        if max(im.size) > _SCREENSHOT_MAX_EDGE:
            orig = im.size
            im.thumbnail((_SCREENSHOT_MAX_EDGE, _SCREENSHOT_MAX_EDGE))
            note = f"回傳影像已由 {orig[0]}x{orig[1]} 縮為 {im.size[0]}x{im.size[1]}（檔案為原尺寸）"
        buf = io.BytesIO()
        im.convert('RGB').save(buf, format='PNG')
    return Image(data=buf.getvalue(), format='png').to_image_content(), note


@register_tool(name='geometry_screenshot')
async def geometry_screenshot(file_path: str, image_format: str = None, fit: bool = True,
                              view: str = 'current', bodies: List[str] = None,
                              return_image: bool = True):
    """Capture an image file of the SpaceClaim 3D viewport.

    Args:
        file_path: Output image path (relative paths resolve automatically).
        image_format: Image format (png, jpg, jpeg, bmp, tif, tiff, or gif).
        fit: If True, zoom to fit all visible bodies before capturing.
        view: Camera view ('current', 'iso', 'front', 'back', 'top', 'bottom', 'left', or 'right').
        bodies: Optional body names to show exclusively during capture.
        return_image: If True, attach the image content when readable locally.
    """
    from fastmcp.tools.base import ToolResult
    from mcp.types import TextContent
    import json

    args = {'file_path': file_path, 'fit': fit, 'view': view}
    if image_format:
        args['image_format'] = image_format
    if bodies:
        args['bodies'] = list(bodies)
    try:
        res = await sim_impl.call_tool('geometry_screenshot', args)
        env = _envelope("\n".join([c.text for c in res]))
    except Exception as exc:
        env = _envelope({"ok": False, "error": str(exc)})

    content = []
    if env.get("ok") and return_image:
        path = env.get("file_path")
        if path and os.path.isfile(path):
            try:
                img, note = _screenshot_image_content(path)
                if img is not None:
                    content.append(img)
                    env["image_returned"] = True
                if note:
                    env.setdefault("warnings", []).append(note)
            except Exception as exc:
                env.setdefault("warnings", []).append(f"影像讀取失敗: {exc}")
        else:
            env.setdefault("warnings", []).append(
                "截圖檔不在本機（SpaceClaim 可能在遠端/容器執行），未回傳影像")
        env.setdefault("image_returned", False)

    content.insert(0, TextContent(type="text", text=json.dumps(env, ensure_ascii=False)))
    return ToolResult(content=content, structured_content=env, is_error=not env.get("ok"))

@register_tool(wrap_envelope=True, name='geometry_export')
async def geometry_export(file_path: str, format: str = 'step') -> dict:
    """Export geometry to a STEP or IGES file.

    Args:
        file_path: Output CAD file path.
        format: Export format ('step' or 'iges').
    """
    args = {}
    if file_path is not None:
        args['file_path'] = file_path
    if format is not None:
        args['format'] = format
    res = await sim_impl.call_tool('geometry_export', args)
    return "\n".join([c.text for c in res])

@register_tool(wrap_envelope=True, name='geometry_suppress_and_hide')
async def geometry_suppress_and_hide(patterns: List[str], exclude: List[str] = None,
                                     suppress: bool = True, hide: bool = True) -> dict:
    """Suppress and hide bodies matching name glob patterns in SpaceClaim.

    Args:
        patterns: Glob patterns of body names to suppress or hide.
        exclude: Glob patterns of body names to skip.
        suppress: If True, set Suppress for Physics.
        hide: If True, hide matching bodies in the viewport.
    """
    args = {'patterns': list(patterns or []), 'suppress': suppress, 'hide': hide}
    if exclude:
        args['exclude'] = list(exclude)
    res = await sim_impl.call_tool('geometry_suppress_and_hide', args)
    return "\n".join([c.text for c in res])

@register_tool(wrap_envelope=True, name='geometry_list_bodies')
async def geometry_list_bodies() -> dict:
    """List all bodies in the current geometry design."""
    args = {}
    res = await sim_impl.call_tool('geometry_list_bodies', args)
    return "\n".join([c.text for c in res])

@register_tool(wrap_envelope=True, name='geometry_get_bounding_box')
async def geometry_get_bounding_box(body_name: str = "") -> dict:
    """Get axis-aligned bounding boxes, sizes, and centers for bodies.

    Args:
        body_name: Target body name (empty lists all bodies in the design).
    """
    res = await sim_impl.call_tool('geometry_get_bounding_box', {'body_name': body_name})
    return "\n".join([c.text for c in res])

@register_tool(wrap_envelope=True, name='geometry_run_script')
async def geometry_run_script(
    script_content: str = "",
    script_path: str = "",
    import_design: bool = True,
) -> dict:
    """Run a Python script in the active SpaceClaim or Discovery gRPC session.

    Args:
        script_content: Python script text to run.
        script_path: Path to an existing .py or .scscript file.
        import_design: If True, refresh the cached MCP design after script execution.
    """
    res = await sim_impl.call_tool('geometry_run_script', {
        'script_content': script_content,
        'script_path': script_path,
        'import_design': import_design,
    })
    return "\n".join([c.text for c in res])

@register_tool(wrap_envelope=True, name='geometry_list_named_selections')
async def geometry_list_named_selections() -> dict:
    """List all named selections in the current geometry design."""
    args = {}
    res = await sim_impl.call_tool('geometry_list_named_selections', args)
    return "\n".join([c.text for c in res])


@mcp.resource("ansys://geometry/model-tree")
async def geometry_model_tree_resource() -> str:
    """Read assemblies and bodies in the active geometry design.

    This resource delegates to geometry_list_bodies without using a tool call.
    """
    res = await sim_impl.call_tool('geometry_list_bodies', {})
    return "\n".join([c.text for c in res])

@mcp.resource("ansys://geometry/named-selections")
async def geometry_named_selections_resource() -> str:
    """Read named selections in the active geometry design.

    This resource delegates to geometry_list_named_selections without using a tool call.
    """
    res = await sim_impl.call_tool('geometry_list_named_selections', {})
    return "\n".join([c.text for c in res])

@register_tool(wrap_envelope=True, name='geometry_import_file')
async def geometry_import_file(file_path: str) -> dict:
    """Import a CAD file into the geometry modeler.

    Args:
        file_path: Path to the CAD file to import.
    """
    if not file_path or not str(file_path).strip():
        return {"ok": False, "error": "file_path 不得為空。"}
    try:
        guarded_path = security_middleware.guard_path(
            os.path.abspath(file_path), access_type="read"
        )
    except SecurityGatePermissionError as exc:
        return security_middleware.format_security_error(exc)
    args = {'file_path': str(guarded_path)}
    res = await sim_impl.call_tool('geometry_import_file', args)
    return "\n".join([c.text for c in res])

@register_tool(wrap_envelope=True, name='geometry_status')
async def geometry_status() -> dict:
    """Check the Geometry modeler connection status."""
    args = {}
    res = await sim_impl.call_tool('geometry_status', args)
    return "\n".join([c.text for c in res])

@register_tool(wrap_envelope=True, name='geometry_close')
async def geometry_close() -> dict:
    """Close the Geometry modeler session."""
    args = {}
    res = await sim_impl.call_tool('geometry_close', args)
    return "\n".join([c.text for c in res])


@register_tool(wrap_envelope=True, name='geometry_execute_batch')
@validate_flat_pydantic(GeometryExecuteBatchInput)
async def geometry_execute_batch(operations: List[Dict[str, Any]], stop_on_error: bool = False) -> dict:
    """Run a sequence of geometry operations in one batch call.

    Args:
        operations: List of {"operation": <geometry_* name>, "args": {...}} entries.
        stop_on_error: If True, stop immediately on the first failed step.
    """
    from ansys_unified_mcp.products.geometry.batch_executor import execute_batch
    return await execute_batch(operations=operations, stop_on_error=stop_on_error)


@register_tool(wrap_envelope=True, name='spaceclaim_run_script')
async def spaceclaim_run_script(
    script_content: str = "",
    script_path: str = "",
    working_dir: str = "",
    dry_run: bool = False,
    timeout: float = 120.0,
) -> dict:
    """Run an IronPython script in headless SpaceClaim batch mode.

    Args:
        script_content: Inline IronPython script text to write and run.
        script_path: Absolute path to an existing .py or .scscript file.
        working_dir: Working directory path.
        dry_run: If True, check inputs and return the command without starting SpaceClaim.
        timeout: Execution timeout in seconds (default 120).
    """
    import anyio
    from ansys_unified_mcp.products.geometry import controller

    return await anyio.to_thread.run_sync(
        functools.partial(
            controller.run_spaceclaim_headless,
            script_content=script_content,
            script_path=script_path,
            working_dir=working_dir,
            dry_run=dry_run,
            timeout=timeout,
        )
    )

