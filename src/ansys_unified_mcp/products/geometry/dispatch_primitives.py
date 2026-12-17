"""Geometry 基礎建模、草圖拉伸、流體包覆域、設計查詢與檔案 I/O 分派操作。"""

import json
import logging
import os
import sys
from typing import Any

from ansys_unified_mcp.core.security_middleware import (
    SecurityGatePermissionError,
    security_middleware,
)
from ansys_unified_mcp.core.sessions import registry
from ansys_unified_mcp.products.geometry.session_state import active_record

from ._geom_shared import _bbox_m, _make_box_from_bbox

logger = logging.getLogger("ansys-mcp")


def _cd_resolve(name: str, local_val: Any, default_val: Any) -> Any:
    """Resolve symbol through call_dispatch facade when monkeypatched in tests."""
    if local_val is not default_val:
        return local_val
    mod = sys.modules.get("ansys_unified_mcp.products.geometry.call_dispatch")
    if mod is not None:
        return getattr(mod, name, local_val)
    return local_val


def _geom_get_design():
    """取得目前操作所固定連線的設計，快取不得跨連線共用。"""
    record = active_record.get()
    if record is None:
        raise RuntimeError("Geometry 未連線，請先執行 geometry_launch")
    design = record.cache.get("design")
    if design is None:
        try:
            design = record.instance.read_existing_design()
        except Exception as exc:
            logger.warning("自動讀取現有設計失敗: %s", exc)
            try:
                design = record.instance.get_active_design()
            except Exception:
                pass
        if design is not None:
            record.cache["design"] = design
    if design is None:
        raise RuntimeError("無法取得 SpaceClaim 當前作用中設計，請確認 SpaceClaim 視窗中已開啟設計。")
    return design


def _geom_get_bounding_box(body_name: str = "") -> str:
    """查詢指定 Body 或設計中所有 Body 的軸對齊包圍盒 (Bounding Box) 與尺寸。"""
    get_design = _cd_resolve("_geom_get_design", _geom_get_design, _DEFAULT_GET_DESIGN)
    bbox_m = _cd_resolve("_bbox_m", _bbox_m, _DEFAULT_BBOX_M)

    d = get_design()
    body_entries = []

    def _walk(comp, path):
        here = path + ("/" if path else "") + getattr(comp, "name", "")
        for b in getattr(comp, "bodies", []) or []:
            body_entries.append((b, here))
        for sub in getattr(comp, "components", []) or []:
            _walk(sub, here)

    try:
        _walk(d, "")
    except Exception:
        body_entries = [(b, "") for b in getattr(d, "bodies", []) or []]

    if not body_entries:
        return "當前設計無任何實體 (Body)。"

    def _format_entry(b, path):
        try:
            lo, hi = bbox_m(b)
            dx = hi[0] - lo[0]
            dy = hi[1] - lo[1]
            dz = hi[2] - lo[2]
            cx = (lo[0] + hi[0]) / 2.0
            cy = (lo[1] + hi[1]) / 2.0
            cz = (lo[2] + hi[2]) / 2.0
            return {
                "name": b.name,
                "id": getattr(b, "id", ""),
                "path": path,
                "min_m": [round(v, 6) for v in lo],
                "max_m": [round(v, 6) for v in hi],
                "size_m": [round(dx, 6), round(dy, 6), round(dz, 6)],
                "center_m": [round(cx, 6), round(cy, 6), round(cz, 6)],
                "min_mm": [round(v * 1000.0, 3) for v in lo],
                "max_mm": [round(v * 1000.0, 3) for v in hi],
                "size_mm": [round(dx * 1000.0, 3), round(dy * 1000.0, 3), round(dz * 1000.0, 3)],
                "center_mm": [round(cx * 1000.0, 3), round(cy * 1000.0, 3), round(cz * 1000.0, 3)],
            }
        except Exception as e:
            return {"name": b.name, "id": getattr(b, "id", ""), "path": path, "error": str(e)}

    if body_name:
        matches = [(b, p) for b, p in body_entries if b.name == body_name]
        if not matches:
            avail = [b.name for b, _ in body_entries]
            return f"找不到名為 '{body_name}' 的實體。當前設計中的實體有: {', '.join(avail[:25])}"

        lines = [f"實體 '{body_name}' 包圍盒與尺寸資訊 (共找到 {len(matches)} 處匹配):"]
        for b, p in matches:
            info = _format_entry(b, p)
            if "error" in info:
                lines.append(f"  - 路徑: {p or '(根目錄)'} -> 讀取失敗: {info['error']}")
            else:
                lines.append(f"  - 所屬組件路徑: {p or '(根目錄)'}")
                lines.append(f"  - 尺寸 (mm): X={info['size_mm'][0]}, Y={info['size_mm'][1]}, Z={info['size_mm'][2]}")
                lines.append(f"  - 最小座標 min (mm): [{info['min_mm'][0]}, {info['min_mm'][1]}, {info['min_mm'][2]}]")
                lines.append(f"  - 最大座標 max (mm): [{info['max_mm'][0]}, {info['max_mm'][1]}, {info['max_mm'][2]}]")
                lines.append(f"  - 中心座標 center (mm): [{info['center_mm'][0]}, {info['center_mm'][1]}, {info['center_mm'][2]}]")
                lines.append(f"  - 尺寸 (m): X={info['size_m'][0]}, Y={info['size_m'][1]}, Z={info['size_m'][2]}")
                lines.append(f"  - 最小座標 min (m): [{info['min_m'][0]}, {info['min_m'][1]}, {info['min_m'][2]}]")
                lines.append(f"  - 最大座標 max (m): [{info['max_m'][0]}, {info['max_m'][1]}, {info['max_m'][2]}]")
        return "\n".join(lines)

    lines = [f"當前設計共有 {len(body_entries)} 個實體 (Body) 之包圍盒清單:"]
    for b, p in body_entries:
        info = _format_entry(b, p)
        if "error" in info:
            lines.append(f"  - {b.name} ({p or '/'}): 讀取失敗 ({info['error']})")
        else:
            lines.append(
                f"  - {b.name} [{p or '/'}]: size(mm)=[{info['size_mm'][0]}, {info['size_mm'][1]}, {info['size_mm'][2]}] "
                f"min(mm)=[{info['min_mm'][0]}, {info['min_mm'][1]}, {info['min_mm'][2]}] "
                f"max(mm)=[{info['max_mm'][0]}, {info['max_mm'][1]}, {info['max_mm'][2]}]"
            )
    return "\n".join(lines)


def _geom_run_script(script_content: str = "", script_path: str = "", import_design: bool = True) -> str:
    """透過當前連線的 gRPC 執行 SpaceClaim / Discovery Python 幾何腳本。"""
    from ansys_unified_mcp.products.geometry import controller

    res = controller.run_script(
        script_content=script_content,
        script_path=script_path,
        import_design=import_design,
    )
    if not res.get("ok"):
        payload: dict[str, Any] = {"ok": False, "error": res.get("error", "腳本執行失敗")}
        if res.get("traceback"):
            payload["traceback"] = res["traceback"]
        if res.get("values"):
            payload["values"] = res["values"]
        return json.dumps(payload, ensure_ascii=False)
    values = res.get("values")
    val_str = f"\n腳本回傳值 (result): {values}" if values else ""
    return f"✓ 腳本已成功透過 PyAnsys Geometry gRPC 在 SpaceClaim 執行完成。{val_str}"


def _geom_create_cylinder(name: str, radius: float, height: float,
                          cx: float = 0, cy: float = 0, cz: float = 0) -> str:
    from ansys.geometry.core.math import Plane, Point2D, Point3D
    from ansys.geometry.core.sketch import Sketch

    d = _cd_resolve("_geom_get_design", _geom_get_design, _DEFAULT_GET_DESIGN)()
    sketch = Sketch()
    if cx != 0 or cy != 0 or cz != 0:
        sketch.plane = Plane(Point3D([cx, cy, cz]))
    sketch.circle(Point2D([0, 0]), radius)
    d.extrude_sketch(name=name, sketch=sketch, distance=height)
    return f"圓柱體 '{name}' 已建立: r={radius}m, h={height}m @ ({cx}, {cy}, {cz})"


def _geom_create_block(name: str, length: float, width: float, height: float,
                       cx: float = 0, cy: float = 0, cz: float = 0) -> str:
    from ansys.geometry.core.math import Plane, Point2D, Point3D
    from ansys.geometry.core.sketch import Sketch

    d = _cd_resolve("_geom_get_design", _geom_get_design, _DEFAULT_GET_DESIGN)()
    sketch = Sketch()
    if cx != 0 or cy != 0 or cz != 0:
        sketch.plane = Plane(Point3D([cx, cy, cz]))
    sketch.box(Point2D([0, 0]), length, width)
    d.extrude_sketch(name=name, sketch=sketch, distance=height)
    return f"方塊 '{name}' 已建立: {length}x{width}x{height}m @ ({cx}, {cy}, {cz})"


def _geom_create_sphere(name: str, radius: float, cx: float = 0, cy: float = 0, cz: float = 0) -> str:
    """v242: create_sphere 需要 v25.1+, 用 revolve_sketch 半圓旋轉實現"""
    from ansys.geometry.core.math import Plane, Point2D, Point3D
    from ansys.geometry.core.sketch import Sketch

    d = _cd_resolve("_geom_get_design", _geom_get_design, _DEFAULT_GET_DESIGN)()
    sketch = Sketch()
    if cx != 0 or cy != 0 or cz != 0:
        sketch.plane = Plane(Point3D([cx, cy, cz]))
    sketch.arc(Point2D([0, radius]), Point2D([0, 0]), Point2D([0, 2 * radius]))
    d.revolve_sketch(name=name, sketch=sketch, axis="Y", angle=360)
    return f"球體 '{name}' 已建立: r={radius}m @ ({cx}, {cy}, {cz})"


def _geom_sketch_and_extrude(name: str, points: list[list[float]], plane: str = "XY",
                             curve_type: str = "spline", distance: float = 0.01,
                             is_closed: bool = True, extrude_direction: str = "+") -> str:
    from ansys.geometry.core.math import Plane, Point2D
    from ansys.geometry.core.sketch import Sketch

    d = _cd_resolve("_geom_get_design", _geom_get_design, _DEFAULT_GET_DESIGN)()
    plane_map = {
        "XY": Plane.xy(),
        "XZ": Plane.xz(),
        "YZ": Plane.yz(),
    }
    sketch_plane = plane_map.get(plane.upper(), Plane.xy())
    sketch = Sketch(plane=sketch_plane)

    pts_2d = [Point2D([p[0], p[1]]) for p in points]
    if len(pts_2d) < 2:
        return "錯誤：點陣列至少需包含 2 個點。"

    if curve_type.lower() == "spline":
        sketch.nurbs_from_2d_points(pts_2d, tag=f"{name}_spline")
        if is_closed:
            sketch.segment(pts_2d[-1], pts_2d[0])
    else:
        for i in range(len(pts_2d) - 1):
            sketch.segment(pts_2d[i], pts_2d[i + 1])
        if is_closed:
            sketch.segment(pts_2d[-1], pts_2d[0])

    d.extrude_sketch(name=name, sketch=sketch, distance=distance, direction=extrude_direction)
    return f"草圖實體 '{name}' 已成功拉伸建立: 點數={len(points)}, 曲線={curve_type}, 距離={distance}m, 基準面={plane}"


def _geom_create_enclosure(target_body_name: str, enclosure_name: str = "FluidDomain",
                           shape: str = "box", cushion_x_neg: float = 0.05,
                           cushion_x_pos: float = 0.1, cushion_y_neg: float = 0.05,
                           cushion_y_pos: float = 0.05, cushion_z_neg: float = 0.05,
                           cushion_z_pos: float = 0.05, keep_target_body: bool = False) -> str:
    d = _cd_resolve("_geom_get_design", _geom_get_design, _DEFAULT_GET_DESIGN)()
    make_box = _cd_resolve("_make_box_from_bbox", _make_box_from_bbox, _DEFAULT_MAKE_BOX)
    target_body = None
    for b in d.bodies:
        if b.name == target_body_name or b.id == target_body_name:
            target_body = b
            break

    if target_body is None:
        all_names = [b.name for b in d.bodies]
        return f"錯誤：找不到標的實體 '{target_body_name}'。當前設計實體清單: {all_names}"

    from ansys.geometry.core.misc import UNITS

    bbox = target_body.bounding_box
    mn, mx = bbox.min_corner, bbox.max_corner
    min_x, min_y, min_z = mn.x.m_as(UNITS.m), mn.y.m_as(UNITS.m), mn.z.m_as(UNITS.m)
    max_x, max_y, max_z = mx.x.m_as(UNITS.m), mx.y.m_as(UNITS.m), mx.z.m_as(UNITS.m)

    enc_min_x = min_x - cushion_x_neg
    enc_max_x = max_x + cushion_x_pos
    enc_min_y = min_y - cushion_y_neg
    enc_max_y = max_y + cushion_y_pos
    enc_min_z = min_z - cushion_z_neg
    enc_max_z = max_z + cushion_z_pos

    len_x = enc_max_x - enc_min_x
    len_y = enc_max_y - enc_min_y
    len_z = enc_max_z - enc_min_z

    enc_body = make_box(
        d,
        enclosure_name,
        (enc_min_x, enc_min_y, enc_min_z),
        (enc_max_x, enc_max_y, enc_max_z),
    )
    enc_body.subtract(target_body, keep_other=keep_target_body)
    return (f"流體外流域 '{enclosure_name}' 已建立並完成布林扣除: 尺寸={len_x:.4f}x{len_y:.4f}x{len_z:.4f}m, "
            f"扣除標的='{target_body_name}', 保留原固體={keep_target_body}")


def _handle_primitive_tool(name: str, arguments: dict[str, Any], active_key: str | None) -> str | None:
    """Dispatch primitive creation, design inspection, file I/O, and session lifecycle tools."""
    get_design = _cd_resolve("_geom_get_design", _geom_get_design, _DEFAULT_GET_DESIGN)

    if name == "geometry_create_design":
        design = active_record.get().instance.create_design(arguments["name"])
        active_record.get().cache["design"] = design
        return f"設計 '{design.name}' 已建立"
    if name == "geometry_create_cylinder":
        fn = _cd_resolve("_geom_create_cylinder", _geom_create_cylinder, _DEFAULT_CREATE_CYLINDER)
        return fn(
            name=arguments.get("name", "Cylinder"),
            radius=arguments.get("radius", 0.005),
            height=arguments.get("height", 0.01),
            cx=arguments.get("center_x", 0),
            cy=arguments.get("center_y", 0),
            cz=arguments.get("center_z", 0),
        )
    if name == "geometry_create_block":
        fn = _cd_resolve("_geom_create_block", _geom_create_block, _DEFAULT_CREATE_BLOCK)
        return fn(
            name=arguments.get("name", "Block"),
            length=arguments.get("length", 0.01),
            width=arguments.get("width", 0.01),
            height=arguments.get("height", 0.01),
            cx=arguments.get("center_x", 0),
            cy=arguments.get("center_y", 0),
            cz=arguments.get("center_z", 0),
        )
    if name == "geometry_create_sphere":
        fn = _cd_resolve("_geom_create_sphere", _geom_create_sphere, _DEFAULT_CREATE_SPHERE)
        return fn(
            name=arguments.get("name", "Sphere"),
            radius=arguments.get("radius", 0.005),
            cx=arguments.get("center_x", 0),
            cy=arguments.get("center_y", 0),
            cz=arguments.get("center_z", 0),
        )
    if name == "geometry_sketch_and_extrude":
        fn = _cd_resolve("_geom_sketch_and_extrude", _geom_sketch_and_extrude, _DEFAULT_SKETCH_AND_EXTRUDE)
        return fn(
            name=arguments.get("name", "ExtrudedBody"),
            points=arguments.get("points", []),
            plane=arguments.get("plane", "XY"),
            curve_type=arguments.get("curve_type", "spline"),
            distance=arguments.get("distance", 0.01),
            is_closed=arguments.get("is_closed", True),
            extrude_direction=arguments.get("extrude_direction", "+"),
        )
    if name == "geometry_create_enclosure":
        fn = _cd_resolve("_geom_create_enclosure", _geom_create_enclosure, _DEFAULT_CREATE_ENCLOSURE)
        return fn(
            target_body_name=arguments["target_body_name"],
            enclosure_name=arguments.get("enclosure_name", "FluidDomain"),
            shape=arguments.get("shape", "box"),
            cushion_x_neg=arguments.get("cushion_x_neg", 0.05),
            cushion_x_pos=arguments.get("cushion_x_pos", 0.1),
            cushion_y_neg=arguments.get("cushion_y_neg", 0.05),
            cushion_y_pos=arguments.get("cushion_y_pos", 0.05),
            cushion_z_neg=arguments.get("cushion_z_neg", 0.05),
            cushion_z_pos=arguments.get("cushion_z_pos", 0.05),
            keep_target_body=arguments.get("keep_target_body", False),
        )
    if name == "geometry_export":
        path = os.path.abspath(arguments["file_path"])
        fmt = arguments.get("format", "step")
        d = get_design()
        out_dir = os.path.dirname(path) or "."
        actual = d.export_to_step(out_dir) if fmt == "step" else d.export_to_iges(out_dir)
        return f"已匯出 ({fmt}): {actual}"
    if name == "geometry_list_bodies":
        d = get_design()
        rows = []

        def _walk(comp, path):
            here = path + ("/" if path else "") + getattr(comp, "name", "")
            for b in getattr(comp, "bodies", []) or []:
                rows.append((b.name, b.id, here))
            for sub in getattr(comp, "components", []) or []:
                _walk(sub, here)

        try:
            _walk(d, "")
        except Exception:
            try:
                flat = d.get_all_bodies()
            except Exception:
                flat = d.bodies
            rows = [(b.name, b.id, "") for b in flat]

        if rows:
            lines = [
                f"  [{i}] {nm} (id={bid})" + (f"  <component: {comp_path}>" if comp_path else "")
                for i, (nm, bid, comp_path) in enumerate(rows)
            ]
            return f"幾何體 ({len(rows)}):\n" + "\n".join(lines)
        return "當前設計無幾何體"
    if name == "geometry_get_bounding_box":
        fn = _cd_resolve("_geom_get_bounding_box", _geom_get_bounding_box, _DEFAULT_GET_BBOX)
        return fn(arguments.get("body_name", ""))
    if name == "geometry_run_script":
        fn = _cd_resolve("_geom_run_script", _geom_run_script, _DEFAULT_RUN_SCRIPT)
        return fn(
            script_content=arguments.get("script_content", ""),
            script_path=arguments.get("script_path", ""),
            import_design=arguments.get("import_design", True),
        )
    if name == "geometry_list_named_selections":
        d = get_design()
        named_selections = d.named_selections
        if named_selections:
            lines = [f"  [{i}] {ns.name} (id={ns.id})" for i, ns in enumerate(named_selections)]
            return f"具名選擇 ({len(named_selections)}):\n" + "\n".join(lines)
        return "當前設計無具名選擇"
    if name == "geometry_import_file":
        raw_path = arguments.get("file_path", "")
        if not raw_path or not str(raw_path).strip():
            return json.dumps({"ok": False, "error": "file_path 不得為空。"}, ensure_ascii=False)
        try:
            path = str(security_middleware.guard_path(os.path.abspath(raw_path), access_type="read"))
        except SecurityGatePermissionError as exc:
            return json.dumps(security_middleware.format_security_error(exc), ensure_ascii=False)
        if not os.path.exists(path):
            return f"檔案不存在: {path}"
        d = get_design()
        d.insert_file(path)
        return f"已匯入: {path}"
    if name == "geometry_status":
        from ansys_unified_mcp.products.geometry import controller

        return json.dumps(controller.status(), ensure_ascii=False)
    if name == "geometry_close":
        active_record.get().instance.close()
        if not registry.drop_if_record("geometry", active_key, active_record.get()):
            raise RuntimeError("Geometry session changed during close.")
        return "Geometry 建模器已關閉"
    return None


_DEFAULT_GET_DESIGN = _geom_get_design
_DEFAULT_BBOX_M = _bbox_m
_DEFAULT_MAKE_BOX = _make_box_from_bbox
_DEFAULT_CREATE_CYLINDER = _geom_create_cylinder
_DEFAULT_CREATE_BLOCK = _geom_create_block
_DEFAULT_CREATE_SPHERE = _geom_create_sphere
_DEFAULT_SKETCH_AND_EXTRUDE = _geom_sketch_and_extrude
_DEFAULT_CREATE_ENCLOSURE = _geom_create_enclosure
_DEFAULT_GET_BBOX = _geom_get_bounding_box
_DEFAULT_RUN_SCRIPT = _geom_run_script
