"""散熱片 (heatsink) 幾何簡化與等效密度反推（統一入口與相容門面）。"""

import json
import logging

from ._geom_shared import (  # noqa: F401
    _bbox_m,
    _find_bodies_by_name,
    _make_box_from_bbox,
    _mm,
    _safe_delete,
    _source_body_name,
    _suppress_hide_sources,
)
from .heatsink_builder import (  # noqa: F401
    SourceDeletionUncertain,
    _body_density,
    _comp_bodies,
    _format_heatsink_result,
    _make_cylinder_body,
    _master_key,
    _resolve_heatsink_groups,
    _simplify_heatsink_group,
    _verify_boolean_tree,
)
from .heatsink_features import (  # noqa: F401
    HEATSINK_DENSITY_PRESETS,
    _HS_BOTTOM_AREA_RATIO,
    _HS_CONE_MAX_HALF_ANGLE,
    _HS_EPS,
    _HS_ROOT_FILLET_M,
    _detect_mount_holes,
    _diag_corner_cylinders,
    _face_area_m2,
    _face_extent,
    _fin_fill_rects,
    _fin_root_y,
    _hole_plate_span,
    _horizontal_planes,
    _level_areas,
    _main_bottom_plane,
    _q_m,
    _select_screw_holes,
    _simple_heatsink_boxes,
    _split_by_gap,
    _vertical_walls,
    _y_cylinders,
)

logger = logging.getLogger("ansys-mcp")

__all__ = [
    "HEATSINK_DENSITY_PRESETS",
    "_HS_EPS",
    "_HS_BOTTOM_AREA_RATIO",
    "_HS_ROOT_FILLET_M",
    "_HS_CONE_MAX_HALF_ANGLE",
    "_q_m",
    "_face_extent",
    "_face_area_m2",
    "_horizontal_planes",
    "_vertical_walls",
    "_level_areas",
    "_main_bottom_plane",
    "_fin_root_y",
    "_y_cylinders",
    "_detect_mount_holes",
    "_diag_corner_cylinders",
    "_select_screw_holes",
    "_hole_plate_span",
    "_simple_heatsink_boxes",
    "_split_by_gap",
    "_fin_fill_rects",
    "_comp_bodies",
    "_verify_boolean_tree",
    "_master_key",
    "_make_cylinder_body",
    "_resolve_heatsink_groups",
    "_body_density",
    "SourceDeletionUncertain",
    "_simplify_heatsink_group",
    "_format_heatsink_result",
    "_geom_simplify_heatsink",
]


def _geom_simplify_heatsink(source: str, result_name: str = None,
                            density: float = None, material: str = "aluminum",
                            keep_source: bool = True,
                            named_selection: str = "hs_bottom",
                            name_density_suffix: bool = True,
                            hole_min_dia_mm: float = 2.5,
                            extra_sources: list[str] | None = None,
                            body_densities: dict | None = None,
                            all_instances: bool = False,
                            contact_body: str | None = None,
                            fin_box: str = "largest",
                            hole_select: str = "screw",
                            progress=None,
                            diagnose_only: bool = False) -> str:
    """將散熱片簡化為凸字形方塊組（底板＋上凸＋下凸＋鎖孔直圓柱），並反推等效密度。

    流程（每組 = 同一 component instance 內的 source + extra_sources）：
      1. 量測原始體積，以密度（material 預設或 body_densities 逐 body）算質量 m。
      2. 分析主接合底面/鰭片根部/鎖孔/鰭片排，以方塊重建（見 _simple_heatsink_boxes）；
         contact_body 指定接觸體（下凸）、fin_box 指定上凸取最大一排或全部鰭片外框。
      3. 鎖孔以 Y 向直圓柱貫穿；主接合底面建立 named selection；ρ_equiv = m / V_sim 附加於 body 名稱。
    """
    _p = progress or (lambda _msg: None)
    from . import call_dispatch as _cd
    design = _cd._geom_get_design()
    _p(f"搜尋散熱片 body '{source}'")
    groups = _resolve_heatsink_groups(design, source, extra_sources, all_instances)
    if not groups:
        all_names = sorted({b.name for b in design.bodies})
        return json.dumps({"ok": False, "completed": 0, "failed": 0, "total": 0,
                           "source_disposition": "unchanged",
                           "error": f"找不到散熱片實體 body '{source}'。根層實體: {all_names}"}, ensure_ascii=False)

    rho = density
    if rho is None:
        rho = HEATSINK_DENSITY_PRESETS.get((material or "aluminum").lower(),
                                           HEATSINK_DENSITY_PRESETS["aluminum"])

    design_identity = (getattr(design, "id", None), getattr(design, "design_id", None))
    group_keys = [[(getattr(b.parent_component, "id", None), getattr(b, "id", None))
                   for b in group] for group in groups]
    try:
        initial_bodies = list(design.get_all_bodies())
    except Exception:
        initial_bodies = []
    reports, errors, group_results = [], [], []
    src_names = []
    processed_keys = set()
    completed_source_count = 0
    for idx, bodies in enumerate(groups, start=1):
        base = result_name or f"{source}_sim"
        if len(groups) > 1:
            base = f"{base}_{idx:02d}"
        ns = named_selection
        if ns and len(groups) > 1:
            ns = f"{ns}_{idx:02d}"
        grp_src_names = [n for n in (_source_body_name(b) for b in bodies) if n]
        try:
            if not all(design_identity) or (design.id, design.design_id) != design_identity:
                raise SourceDeletionUncertain("作用中設計身分不一致或不可用")
            current = {}
            for body in design.get_all_bodies():
                key = (getattr(body.parent_component, "id", None), getattr(body, "id", None))
                current.setdefault(key, []).append(body)
            keys = group_keys[idx - 1]
            if any(not all(key) or len(current.get(key, [])) != 1 for key in keys) or len(set(keys)) != len(keys):
                raise SourceDeletionUncertain("無法唯一確認來源 body occurrence，已保留來源")
            bodies = [current[key][0] for key in keys]
            r = _simplify_heatsink_group(design, bodies, base, rho, body_densities, keep_source,
                                         ns, name_density_suffix, hole_min_dia_mm,
                                         contact_body=contact_body, fin_box=fin_box,
                                         hole_select=hole_select,
                                         progress=lambda m, i=idx: _p(f"[{i}/{len(groups)}] {m}"),
                                         diagnose_only=diagnose_only)
            reports.append(_format_heatsink_result(r, material, rho, hole_min_dia_mm))
            group_results.append({"group": idx, "status": "completed", "report": reports[-1]})
            src_names.extend(grp_src_names)
            processed_keys.update(keys)
            if not keep_source and not diagnose_only:
                completed_source_count += len(bodies)
        except (TimeoutError, SourceDeletionUncertain) as exc:
            error = f"第 {idx} 組中止：{exc}；先前變更未回復，當前組狀態以錯誤內容為準"
            group_results.append({"group": idx, "status": "uncertain", "error": error})
            group_results.extend({"group": i, "status": "unattempted"} for i in range(idx + 1, len(groups) + 1))
            return json.dumps({"ok": False, "completed": len(reports), "failed": len(errors) + 1,
                               "unattempted": len(groups) - idx, "groups": group_results,
                               "total": len(groups), "current_group": idx,
                               "completed_reports": reports, "errors": [*errors, error],
                               "completed_source_deletions": completed_source_count,
                               "source_disposition": "unknown", "error": error}, ensure_ascii=False)
        except Exception as e:
            error = f"✗ component '{bodies[0].parent_component.name}': {e}"
            errors.append(error)
            group_results.append({"group": idx, "status": "failed", "error": error})

    head = f"散熱片簡化完成 {len(reports)}/{len(groups)} 組（'{source}'）"
    disposition = "unchanged"
    if keep_source and not diagnose_only and reports:
        other_names = {
            getattr(b, "name", None)
            for b in initial_bodies
            if (getattr(getattr(b, "parent_component", None), "id", None), getattr(b, "id", None)) not in processed_keys
        }
        if not src_names or any(name in other_names for name in src_names):
            head += "；⚠ 原始 body 抑制/隱藏未生效"
            errors.append("無法以穩定的 component 與 body 身分定位來源，已保留原始 body；請手動處理。")
            disposition = "not_suppressed"
        else:
            sup_ok, hide_detail = _suppress_hide_sources(src_names)
            if sup_ok:
                head += f"；已抑制+隱藏 {len(set(src_names))} 種原始 body 名稱"
                disposition = "suppressed"
            else:
                head += "；⚠ 原始 body 抑制/隱藏未生效"
                if hide_detail:
                    errors.append(hide_detail)
                disposition = "not_suppressed"
    elif not keep_source and not diagnose_only and reports:
        disposition = "partially_deleted" if errors else "deleted"
    ok = not errors
    return json.dumps({"ok": ok, "completed": len(reports), "failed": len(groups) - len(reports),
                       "total": len(groups), "unattempted": 0, "groups": group_results,
                       "completed_source_deletions": completed_source_count, "source_disposition": disposition,
                       "output": "\n".join([head] + reports + errors),
                       **({"error": "；".join(errors)} if errors else {})}, ensure_ascii=False)
