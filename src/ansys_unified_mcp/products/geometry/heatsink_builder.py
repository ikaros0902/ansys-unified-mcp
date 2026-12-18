"""散熱片簡化幾何建構、布林樹驗證、等效密度反推與報告格式化模組。"""

import fnmatch
import logging
import math

from ._geom_shared import (
    _bbox_m,
    _find_bodies_by_name,
    _make_box_from_bbox,
    _mm,
    _safe_delete,
)
from .heatsink_features import (
    HEATSINK_DENSITY_PRESETS,
    _HS_EPS,
    _detect_mount_holes,
    _diag_corner_cylinders,
    _fin_fill_rects,
    _fin_root_y,
    _horizontal_planes,
    _hs_resolve,
    _main_bottom_plane,
    _select_screw_holes,
    _simple_heatsink_boxes,
    _vertical_walls,
    _y_cylinders,
)

logger = logging.getLogger("ansys-mcp")


def _comp_bodies(design, comp_id):
    """重新從設計樹取得某 component 下的 body（布林運算後 Component 物件快取會過期）。"""
    return [b for b in design.get_all_bodies() if b.parent_component.id == comp_id]


def _verify_boolean_tree(design, consumed, required):
    """根據目前設計樹觀察工具消耗與必要 body；異常時保守中止。"""
    try:
        current = list(design.get_all_bodies())
        indexed = {}
        for body in current:
            key = (str(body.id), str(body.parent_component.id))
            indexed.setdefault(key[0], []).append((key, body))
        for body_id, parent_id in consumed:
            if indexed.get(body_id):
                raise RuntimeError(f"工具 body {body_id} 的狀態未知")
        result = {}
        for key in required:
            matches = indexed.get(key[0], [])
            if len(matches) != 1 or matches[0][0] != key or matches[0][1].is_alive is not True:
                raise RuntimeError(f"必要 body {key[0]} 的狀態未知")
            result[key] = matches[0][1]
        return result
    except Exception as exc:
        raise RuntimeError(f"布林後設計樹狀態未知: {exc}；已保留相關 body") from exc


def _master_key(component):
    """component 的 master 識別碼：同一 master 的多個 instance 只需簡化一次。"""
    master = getattr(component, "_master_component", None)
    return getattr(master, "id", None) or component.id


def _make_cylinder_body(design, name, cx, cz, radius, y_bottom, y_top):
    """於 (cx, cz) 建立沿 Y 軸、從 y_bottom 到 y_top 的實心圓柱 body（公尺）。用於扣孔。

    草圖平面取 X-Z 面但方向需使法向指向 +Y，才能沿 +Y 正確拉伸孔高。
    法向 = direction_x × direction_y，故取 direction_x=+Z、direction_y=+X →
    法向 = (0,0,1)×(1,0,0) = (0,1,0) = +Y。此時草圖 local 座標為 (u=Z, v=X)，
    圓心需以 Point2D([cz, cx]) 給定。
    """
    from ansys.geometry.core.math import Plane, Point2D, Point3D, UnitVector3D
    from ansys.geometry.core.misc import UNITS, Distance
    from ansys.geometry.core.sketch import Sketch

    plane = Plane(
        origin=Point3D([0, y_bottom, 0], UNITS.m),
        direction_x=UnitVector3D([0, 0, 1]),
        direction_y=UnitVector3D([1, 0, 0]),
    )
    sketch = Sketch(plane).circle(Point2D([cz, cx], UNITS.m), Distance(radius, UNITS.m))
    return design.extrude_sketch(name, sketch, Distance(y_top - y_bottom, UNITS.m))


def _resolve_heatsink_groups(design, source, extra_sources, all_instances):
    """解析要簡化的散熱片：回傳 list[list[Body]]，每個元素為「同一 component instance 內」的一組 body。"""
    find_bodies_by_name = _hs_resolve("_find_bodies_by_name", _find_bodies_by_name, _DEFAULT_FIND_BODIES)
    comp_bodies = _hs_resolve("_comp_bodies", _comp_bodies, _DEFAULT_COMP_BODIES)
    master_key = _hs_resolve("_master_key", _master_key, _DEFAULT_MASTER_KEY)

    matches = [b for b in find_bodies_by_name(source) if not b.is_surface]
    if not matches:
        return []
    groups, seen = [], set()
    for b in matches:
        comp = b.parent_component
        key = master_key(comp)
        if key in seen:
            continue
        seen.add(key)
        group = [b]
        if extra_sources:
            for o in comp_bodies(design, comp.id):
                if o.id == b.id or o.is_surface:
                    continue
                if any(fnmatch.fnmatchcase(o.name, pat) for pat in extra_sources):
                    group.append(o)
        groups.append(group)
        if not all_instances:
            break
    return groups


def _body_density(body, default_rho, body_densities):
    """逐 body 密度：先比對 body_densities（glob，依字典序）；未命中則回傳 default_rho。"""
    for pat, val in (body_densities or {}).items():
        if fnmatch.fnmatchcase(body.name, pat):
            if isinstance(val, str):
                return HEATSINK_DENSITY_PRESETS.get(val.lower(), default_rho)
            return float(val)
    return default_rho


class SourceDeletionUncertain(RuntimeError):
    """原始體刪除結果無法確認，替代幾何必須保留。"""


def _simplify_heatsink_group(design, bodies, base_name, default_rho, body_densities,
                             keep_source, named_selection, name_density_suffix, hole_min_dia_mm,
                             contact_body=None, fin_box="largest", hole_select="screw", progress=None,
                             diagnose_only=False, sync_design=None):
    """簡化一組散熱片 body（同一 component instance），回傳結果 dict；失敗時清除暫存並拋例外。"""
    from ansys.geometry.core.misc import UNITS

    body_density = _hs_resolve("_body_density", _body_density, _DEFAULT_BODY_DENSITY)
    safe_delete = _hs_resolve("_safe_delete", _safe_delete, _DEFAULT_SAFE_DELETE)
    bbox_m = _hs_resolve("_bbox_m", _bbox_m, _DEFAULT_BBOX_M)
    horizontal_planes = _hs_resolve("_horizontal_planes", _horizontal_planes, _DEFAULT_HORIZONTAL_PLANES)
    main_bottom_plane = _hs_resolve("_main_bottom_plane", _main_bottom_plane, _DEFAULT_MAIN_BOTTOM_PLANE)
    vertical_walls = _hs_resolve("_vertical_walls", _vertical_walls, _DEFAULT_VERTICAL_WALLS)
    fin_root_y = _hs_resolve("_fin_root_y", _fin_root_y, _DEFAULT_FIN_ROOT_Y)
    y_cylinders = _hs_resolve("_y_cylinders", _y_cylinders, _DEFAULT_Y_CYLINDERS)
    detect_mount_holes = _hs_resolve("_detect_mount_holes", _detect_mount_holes, _DEFAULT_DETECT_MOUNT_HOLES)
    select_screw_holes = _hs_resolve("_select_screw_holes", _select_screw_holes, _DEFAULT_SELECT_SCREW_HOLES)
    diag_corner_cylinders = _hs_resolve("_diag_corner_cylinders", _diag_corner_cylinders, _DEFAULT_DIAG_CORNER_CYLINDERS)
    fin_fill_rects = _hs_resolve("_fin_fill_rects", _fin_fill_rects, _DEFAULT_FIN_FILL_RECTS)
    simple_heatsink_boxes = _hs_resolve("_simple_heatsink_boxes", _simple_heatsink_boxes, _DEFAULT_SIMPLE_HEATSINK_BOXES)
    make_box_from_bbox = _hs_resolve("_make_box_from_bbox", _make_box_from_bbox, _DEFAULT_MAKE_BOX_FROM_BBOX)
    make_cylinder_body = _hs_resolve("_make_cylinder_body", _make_cylinder_body, _DEFAULT_MAKE_CYLINDER_BODY)
    verify_boolean_tree = _hs_resolve("_verify_boolean_tree", _verify_boolean_tree, _DEFAULT_VERIFY_BOOLEAN_TREE)

    _p = progress or (lambda _msg: None)
    src = bodies[0]
    comp = src.parent_component
    comp_id = comp.id
    design_id = getattr(design, "id", None)
    backend_design_id = getattr(design, "design_id", None)
    if not keep_source:
        try:
            design_id = design.id
            backend_design_id = design.design_id
            if not design_id or not backend_design_id:
                raise ValueError("設計識別不可用")
        except Exception as exc:
            raise SourceDeletionUncertain(f"原始 body 驗證結果未知：設計識別不可用: {exc}") from exc
    if sync_design is None:
        from .session_state import active_record
        record = active_record.get()
        if record is not None:
            sync_design = lambda: record.instance.get_active_design(sync_with_backend=True)
        elif not keep_source:
            raise RuntimeError("Geometry 連線狀態未知，無法安全刪除來源")

    # --- 1. 原始體積與質量（逐 body 密度）---
    parts = []
    for b in bodies:
        v = b.volume.m_as(UNITS.m ** 3)
        if not math.isfinite(v) or v <= 0:
            raise ValueError(f"原始 body '{b.name}' 體積量測異常 (V={v})")
        parts.append((b.name, v, body_density(b, default_rho, body_densities)))
    v_orig = sum(p[1] for p in parts)
    mass = sum(p[1] * p[2] for p in parts)
    if not math.isfinite(v_orig) or v_orig <= 0:
        raise ValueError(f"原始 body 體積量測異常 (V={v_orig})")

    tracked_parents = {str(comp_id), str(design.id)}
    before_keys = {(str(b.parent_component.id), str(b.id)) for b in design.get_all_bodies()
                   if str(b.parent_component.id) in tracked_parents}
    temps = []
    consumed_ids = set()
    consumed_keys = []
    source_keys = [(str(b.id), str(b.parent_component.id)) for b in bodies]
    uncertain_subtract = False

    def tree_changes(current_design, consumed):
        expected = before_keys | {(str(t.parent_component.id), str(t.id)) for t in temps}
        expected -= {(parent, body_id) for body_id, parent in consumed}
        current = [(str(b.parent_component.id), str(b.id)) for b in current_design.get_all_bodies()
                   if str(b.parent_component.id) in tracked_parents]
        return set(current) - expected, expected - set(current), len(current) != len(set(current))

    def cleanup_candidates():
        uncertain = []
        try:
            if sync_design is None:
                raise RuntimeError("無法同步伺服器設計樹")
            synced = sync_design()
            if (synced is not design or synced.id != design_id
                    or synced.design_id != backend_design_id):
                raise RuntimeError("作用中設計身分不一致或不可用")
            added, missing, duplicate = tree_changes(synced, consumed_keys)
            if added or missing or duplicate:
                return [f"{parent}/{body_id}" for parent, body_id in sorted(added | missing)] + (["重複 body occurrence"] if duplicate else [])
            current = {(str(b.parent_component.id), str(b.id)): b for b in synced.get_all_bodies()}
            candidates = [current[(str(t.parent_component.id), str(t.id))] for t in temps
                          if (str(t.parent_component.id), str(t.id)) in current]
        except Exception as exc:
            return [f"component {comp_id}: {exc}"]
        seen = set()
        for candidate in candidates:
            body_id = str(getattr(candidate, "id", "<unknown>"))
            if body_id in seen:
                continue
            seen.add(body_id)
            try:
                consumed = (body_id in consumed_ids and candidate.is_alive is False
                            and candidate.parent_component.search_body(candidate.id) is None)
            except Exception:
                consumed = False
            if not consumed and not safe_delete(candidate):
                uncertain.append(body_id)
        return uncertain

    def raise_cleanup_error(exc):
        uncertain = cleanup_candidates()
        if uncertain:
            message = f"{exc}；暫存 body 清理結果未知: {', '.join(uncertain)}"
            if isinstance(exc, TimeoutError):
                raise TimeoutError(message) from exc
            raise SourceDeletionUncertain(message) from exc
        raise exc

    class VerificationUncertain(SourceDeletionUncertain):
        pass

    pad = 1e-3  # 1mm：暫存切割體外擴量，確保布林乾淨
    try:
        # --- 2. 母體：原始 body 的 copy（多 body 則聯集成一體）---
        _p(f"複製並聯集 {len(bodies)} 個 body")
        work = src.copy(comp, base_name)
        temps.append(work)
        if len(bodies) > 1:
            others = []
            for body in bodies[1:]:
                copied = body.copy(comp, f"{base_name}_tmp_part")
                temps.append(copied)
                others.append(copied)
            consumed_keys.extend((str(b.id), str(b.parent_component.id)) for b in others)
            work.unite(others, keep_other=False)
            consumed_ids.update(str(b.id) for b in others)

        # --- 3. 幾何特徵分析（world 座標）---
        _p("分析底面 / 鰭片 / 鎖孔幾何特徵")
        lo, hi = bbox_m(work)
        y_top = hi[1]
        planes = horizontal_planes(work)
        _bf, y_bot = main_bottom_plane(planes)
        if y_bot is None:
            y_bot = lo[1]
        walls = vertical_walls(work)
        y_root = fin_root_y(planes, walls, y_bot, y_top)
        cyls = y_cylinders(work)
        all_holes = detect_mount_holes(cyls, min_radius_m=max(hole_min_dia_mm, 0.0) / 2000.0)
        holes = select_screw_holes(all_holes, lo, hi, hole_select=hole_select)
        corner_diag = diag_corner_cylinders(cyls, lo, hi)
        if diagnose_only:
            uncertain = cleanup_candidates()
            if uncertain:
                raise SourceDeletionUncertain(f"診斷暫存 body 清理結果未知: {', '.join(uncertain)}")
            return {
                "result_body": "(diagnose_only)", "component": comp.name, "parts": parts,
                "v_orig": v_orig, "mass": mass, "v_sim": v_orig, "rho_equiv": mass / v_orig,
                "lo": lo, "hi": hi, "y_bot": y_bot, "y_root": y_root, "y_top": y_top,
                "shape": {"plate": None, "top": None, "bottom": None}, "fin_axis": "none",
                "holes": holes, "all_holes": all_holes, "corner_diag": corner_diag,
                "removed_count": 0, "removed_vol": 0.0,
                "named_selection": None, "ns_faces": 0,
            }
        fill_from = y_root if y_root is not None else y_bot
        rects, fin_axis = fin_fill_rects(work, fill_from, y_top, all_holes, lo, hi)

        def _verify_work():
            nonlocal work
            work_key = (str(work.id), str(comp_id))
            try:
                observed = verify_boolean_tree(design, consumed_keys, [*source_keys, work_key])
                added, missing, duplicate = tree_changes(design, consumed_keys)
                if added or missing or duplicate:
                    raise RuntimeError(f"設計樹新增或消失的 body 狀態未知: 新增 {added}，消失 {missing}，重複 {duplicate}")
                work = observed[work_key]
                return observed
            except Exception as exc:
                raise VerificationUncertain(f"布林結果未知: {exc}；已保留相關 body") from exc

        # --- 4. 凸字形方塊組 ---
        contact_box = None
        if contact_body:
            cbs = [b for b in bodies if fnmatch.fnmatchcase(b.name, contact_body)]
            if not cbs:
                raise ValueError(f"contact_body '{contact_body}' 不在本組 body 中（需為 source 或 extra_sources 之一）")
            boxes_c = [bbox_m(b) for b in cbs]
            contact_box = (tuple(min(bx[0][i] for bx in boxes_c) for i in range(3)),
                           tuple(max(bx[1][i] for bx in boxes_c) for i in range(3)))
        shape = simple_heatsink_boxes(planes, holes, rects, lo, hi, y_bot, y_root,
                                      contact_box=contact_box, fin_box=fin_box)
        _p(f"建立凸字形方塊組並扣 {len(holes)} 個鎖孔")
        boxes = []
        for key in ("plate", "top", "bottom"):
            if shape[key] is not None:
                b = make_box_from_bbox(design, f"{base_name}_tmp_{key}", *shape[key])
                temps.append(b)
                boxes.append(b)
        blk = boxes[0]
        if len(boxes) > 1:
            consumed_keys.extend((str(b.id), str(b.parent_component.id)) for b in boxes[1:])
            blk.unite(boxes[1:], keep_other=False)
            consumed_ids.update(str(b.id) for b in boxes[1:])
        for i, h in enumerate(holes, start=1):
            cb = make_cylinder_body(design, f"{base_name}_tmp_hole_{i:02d}", h["cx"], h["cz"], h["radius"],
                                    lo[1] - pad, hi[1] + pad)
            temps.append(cb)
            try:
                consumed_keys.append((str(cb.id), str(cb.parent_component.id)))
                blk.subtract(cb, keep_other=False)
                consumed_ids.add(str(cb.id))
            except Exception as exc:
                uncertain_subtract = True
                message = f"鎖孔布林結果未知: {exc}；已保留相關 body: {', '.join(str(b.id) for b in temps)}"
                if isinstance(exc, TimeoutError):
                    raise TimeoutError(message) from exc
                raise SourceDeletionUncertain(message) from exc

        # --- 5. 將方塊組放進原始 body 所屬 component ---
        _p("將方塊組轉入原 component（布林）")
        blk2 = blk.copy(design, f"{base_name}_tmp_shape")
        temps.append(blk2)
        consumed_keys.append((str(blk.id), str(blk.parent_component.id)))
        work.unite([blk], keep_other=False)
        consumed_ids.add(str(blk.id))
        _verify_work()
        consumed_keys.append((str(blk2.id), str(blk2.parent_component.id)))
        work.intersect(blk2, keep_other=False)
        consumed_ids.add(str(blk2.id))
        _verify_work()
    except Exception as exc:
        if uncertain_subtract or isinstance(exc, VerificationUncertain):
            raise
        raise_cleanup_error(exc)

    try:
        _p("清除殘塊、建立 named selection 與命名")
    except TimeoutError as exc:
        raise_cleanup_error(exc)
    try:
        _verify_work()
    except VerificationUncertain:
        raise
    except Exception as exc:
        raise_cleanup_error(exc)
    main = work
    try:
        vols = {main.id: main.volume.m_as(UNITS.m ** 3)}
        if not math.isfinite(vols[main.id]) or vols[main.id] <= 0:
            raise ValueError(f"簡化體 '{base_name}' 體積量測異常 (V={vols[main.id]})")
        main_planes = horizontal_planes(main, strict=True)
        main_planes = [p for p in main_planes if math.isfinite(p[1]) and math.isfinite(p[2]) and p[2] > 0]
        _bf, y_ns = main_bottom_plane(main_planes)
        bottom_faces = [p[0] for p in main_planes
                        if not p[3] and y_ns is not None and abs(p[1] - y_ns) <= _HS_EPS]
        if not bottom_faces:
            raise ValueError(f"簡化體 '{base_name}' 無可辨識的有效朝下底面")
    except Exception as exc:
        raise_cleanup_error(exc)
    leftovers = []
    removed_vol = 0.0

    # --- 7. 底面 named selection ---
    ns_created = False
    if bottom_faces and named_selection:
        try:
            design.create_named_selection(named_selection, faces=bottom_faces)
            ns_created = True
        except Exception as e:
            logger.warning(f"建立底面 named selection '{named_selection}' 失敗: {e}")

    # --- 8. 反推等效密度並命名 ---
    v_sim = vols[main.id]
    if not math.isfinite(v_sim) or v_sim <= 0:
        raise ValueError(f"簡化體 '{base_name}' 體積量測異常 (V={v_sim})")
    rho_equiv = mass / v_sim
    final_name = f"{base_name}_rho{rho_equiv:.0f}" if name_density_suffix else base_name
    try:
        main.set_name(final_name)
    except Exception as e:
        logger.warning(f"重新命名簡化體為 '{final_name}' 失敗: {e}")
        final_name = base_name

    if not keep_source:
        def verify_fresh(consumed, required):
            synced = sync_design()
            if (synced is not design or not synced.id or not synced.design_id
                    or synced.id != design_id or synced.design_id != backend_design_id):
                raise RuntimeError("作用中設計身分不一致或不可用")
            observed = verify_boolean_tree(synced, consumed, required)
            added, missing, duplicate = tree_changes(synced, consumed)
            if added or missing or duplicate:
                raise RuntimeError(f"設計樹新增或消失的 body 狀態未知: 新增 {added}，消失 {missing}，重複 {duplicate}")
            candidate = observed[(str(work.id), str(comp_id))]
            volume = candidate.volume.m_as(UNITS.m ** 3)
            if not math.isfinite(volume) or volume <= 0:
                raise RuntimeError("替代體體積無效")
            if volume != v_sim:
                raise RuntimeError(f"替代體體積與密度計算基準不同 ({volume} != {v_sim} m³)，可能包含數值抖動")
            planes_fresh = horizontal_planes(candidate, strict=True)
            planes_fresh = [p for p in planes_fresh if math.isfinite(p[1]) and math.isfinite(p[2]) and p[2] > 0]
            _, bottom = main_bottom_plane(planes_fresh)
            if bottom is None or not any(not p[3] and abs(p[1] - bottom) <= _HS_EPS for p in planes_fresh):
                raise RuntimeError("替代體缺少有效朝下底面")
            return observed

        deleted_count = 0
        attempted_count = 0
        deleted_keys = []
        try:
            observed = verify_fresh(
                consumed_keys, [*source_keys, (str(work.id), str(comp_id))]
            )
        except Exception as exc:
            raise SourceDeletionUncertain(
                f"原始 body 驗證結果未知；確認刪除 {deleted_count}/{len(bodies)}，已保留替代幾何: {exc}"
            ) from exc

        for index, source_key in enumerate(source_keys):
            if index == 0:
                b = observed[source_key]
            else:
                try:
                    matches = [
                        body for body in design.get_all_bodies()
                        if (str(body.id), str(body.parent_component.id)) == source_key
                        and body.is_alive is True
                    ]
                    if len(matches) != 1:
                        raise RuntimeError(f"必要 body {source_key[0]} 的狀態未知")
                    b = matches[0]
                except Exception as exc:
                    raise SourceDeletionUncertain(
                        f"原始 body 驗證結果未知；確認刪除 {deleted_count}/{len(bodies)}，已保留替代幾何: {exc}"
                    ) from exc
            try:
                _p(f"刪除原始 body（已刪除 {deleted_count}/{len(bodies)}）")
            except TimeoutError as exc:
                if attempted_count:
                    raise TimeoutError(
                        f"{exc}；原始 body 可能部分刪除（確認 {deleted_count}，嘗試 {attempted_count} / {len(bodies)}），已保留替代幾何"
                    ) from exc
                raise_cleanup_error(exc)
            attempted_count += 1
            if not safe_delete(b):
                raise SourceDeletionUncertain(
                    f"原始 body '{b.name}' 刪除結果未知；確認刪除 {deleted_count}/{len(bodies)}，已保留替代幾何"
                )
            deleted_keys.append(source_key)

        try:
            verify_fresh(
                [*consumed_keys, *deleted_keys],
                [(str(work.id), str(comp_id))],
            )
        except Exception as exc:
            raise SourceDeletionUncertain(
                f"原始 body 刪除後狀態未知；確認刪除 {deleted_count}/{len(bodies)}，已保留替代幾何: {exc}"
            ) from exc
        deleted_count = len(deleted_keys)
        try:
            _p(f"原始 body 刪除後（確認 {deleted_count}/{len(bodies)}）")
        except TimeoutError as exc:
            raise TimeoutError(
                f"{exc}；原始 body 已部分或全部刪除（確認 {deleted_count}/{len(bodies)}），已保留替代幾何"
            ) from exc

    return {
        "result_body": final_name, "component": comp.name, "parts": parts,
        "v_orig": v_orig, "mass": mass, "v_sim": v_sim, "rho_equiv": rho_equiv,
        "lo": lo, "hi": hi, "y_bot": y_bot, "y_root": y_root, "y_top": y_top,
        "shape": shape, "fin_axis": fin_axis, "holes": holes, "all_holes": all_holes,
        "corner_diag": corner_diag,
        "removed_count": len(leftovers), "removed_vol": removed_vol,
        "named_selection": named_selection if ns_created else None,
        "ns_faces": len(bottom_faces),
    }


def _format_heatsink_result(r, material, default_rho, hole_min_dia_mm):
    """將單組簡化結果整理為人類可讀報告（毫米、g、kg/m³）。"""
    lo, hi = r["lo"], r["hi"]
    size = [hi[i] - lo[i] for i in range(3)]
    root_txt = f"{_mm(r['y_root'])}" if r["y_root"] is not None else "（無獨立底板）"
    lines = [f"✓ '{r['parts'][0][0]}' → '{r['result_body']}'（component '{r['component']}'）"]
    if len(r["parts"]) > 1:
        lines.append(f"  併入 {len(r['parts'])} 個 body：" + ", ".join(
            f"{n}(ρ={rho:.0f})" for n, _v, rho in r["parts"][:12])
            + (" …" if len(r["parts"]) > 12 else ""))
    lines += [
        f"  材料/密度假設: {material} ρ={default_rho:.1f} kg/m³（可由 body_densities 逐 body 覆寫）",
        f"  原始體積 V_orig = {r['v_orig']*1e9:.3f} mm³；估算質量 m = {r['mass']*1000:.3f} g",
        f"  外包圍尺寸 (mm): {[_mm(s) for s in size]}",
        f"  高度層 (Y, mm): 主接合底面={_mm(r['y_bot'])}  鰭片根部={root_txt}  頂={_mm(r['y_top'])}",
        f"  凸字形方塊（鰭片走向={r['fin_axis']}）: "
        + "；".join(f"{label} X[{_mm(b[0][0])},{_mm(b[1][0])}] Y[{_mm(b[0][1])},{_mm(b[1][1])}] Z[{_mm(b[0][2])},{_mm(b[1][2])}]"
                   for label, b in (("底板", r["shape"]["plate"]), ("上凸", r["shape"]["top"]),
                                    ("下凸", r["shape"]["bottom"])) if b is not None),
        f"  鎖孔 {len(r['holes'])} 個（Y 向直圓柱，孔徑 ≥{hole_min_dia_mm}mm）: "
        + ", ".join(f"Ø{_mm(h['radius']*2)}@({_mm(h['cx'])},{_mm(h['cz'])})" for h in r["holes"]),
        f"  [診斷] 偵測到全部孔 {len(r.get('all_holes', []))} 個: "
        + ", ".join(f"Ø{_mm(h['radius']*2)}@({_mm(h['cx'])},{_mm(h['cz'])})"
                    f"[screw_r={_mm(h.get('screw_r',0)*2)},clr={_mm(h.get('clearance',0)*2)}]"
                    for h in r.get("all_holes", [])),
        "  [診斷] 四角同軸Y圓柱群(僅內凹,凹角大/外側優先): "
        + "; ".join([f"@({_mm(g['cx'])},{_mm(g['cz'])})r={_mm(g['rmin']*2)}~{_mm(g['rmax']*2)}"
                     f"径距{_mm(g['radial'])}凹角{g['ang_cc']/3.14159:.2f}π"
                     f"{'[完整孔]' if g['full'] else '[未達完整]'}"
                     for g in r.get("corner_diag", []) if g.get("ang_cc", 0) > 0.01][:20]),
        f"  簡化後體積 V_sim = {r['v_sim']*1e9:.3f} mm³",
        f"  底面 named selection: {r['named_selection']}（{r['ns_faces']} 面）",
        f"  ★ 反推等效密度 ρ_equiv = m / V_sim = {r['rho_equiv']:.3f} kg/m³",
    ]
    return "\n".join(lines)


_DEFAULT_FIND_BODIES = _find_bodies_by_name
_DEFAULT_COMP_BODIES = _comp_bodies
_DEFAULT_MASTER_KEY = _master_key
_DEFAULT_BODY_DENSITY = _body_density
_DEFAULT_SAFE_DELETE = _safe_delete
_DEFAULT_BBOX_M = _bbox_m
_DEFAULT_HORIZONTAL_PLANES = _horizontal_planes
_DEFAULT_MAIN_BOTTOM_PLANE = _main_bottom_plane
_DEFAULT_VERTICAL_WALLS = _vertical_walls
_DEFAULT_FIN_ROOT_Y = _fin_root_y
_DEFAULT_Y_CYLINDERS = _y_cylinders
_DEFAULT_DETECT_MOUNT_HOLES = _detect_mount_holes
_DEFAULT_SELECT_SCREW_HOLES = _select_screw_holes
_DEFAULT_DIAG_CORNER_CYLINDERS = _diag_corner_cylinders
_DEFAULT_FIN_FILL_RECTS = _fin_fill_rects
_DEFAULT_SIMPLE_HEATSINK_BOXES = _simple_heatsink_boxes
_DEFAULT_MAKE_BOX_FROM_BBOX = _make_box_from_bbox
_DEFAULT_MAKE_CYLINDER_BODY = _make_cylinder_body
_DEFAULT_VERIFY_BOOLEAN_TREE = _verify_boolean_tree
