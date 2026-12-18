"""Geometry 簡化 (RAM/Heatsink)、中曲面、去特徵、BGA 陣列、壓印、孔配對、抑制與截圖分派。"""

import json
import os
import tempfile
from typing import Any, Callable

import anyio

from ansys_unified_mcp.products.geometry.session_state import active_record
from ansys_unified_mcp.products.geometry.spaceclaim_scripts import load_script
from ansys_unified_mcp.shared import looks_like_error, structured_envelope

from .dispatch_primitives import _cd_resolve
from .simplify_heatsink import _geom_simplify_heatsink
from .simplify_ram import _geom_simplify_ram, _geom_simplify_ram_batch

_SUPPRESS_HIDE_SCRIPT = load_script("suppress_hide")

_SCREENSHOT_VIEWS = ("current", "iso", "front", "back", "top", "bottom", "left", "right")
_SCREENSHOT_FORMATS = {
    "png": "png",
    "jpg": "jpg",
    "jpeg": "jpg",
    "bmp": "bmp",
    "tif": "tiff",
    "tiff": "tiff",
    "gif": "gif",
}
_SCREENSHOT_SCRIPT = load_script("screenshot")
_MIDSURFACE_SCRIPT = load_script("midsurface")
_RM_GROUP_SCRIPT = load_script("rm_group")
_DEFEATURE_SCRIPT = load_script("defeature")
_BGA_ARRAY_SCRIPT = load_script("bga_array")
_IMPRINT_CONTACTS_SCRIPT = load_script("imprint_contacts")


def _run_spaceclaim_script(
    script_body: str,
    script_args: dict[str, str],
    err_prefix: str,
) -> tuple[dict[str, Any] | None, str | None]:
    """Execute a temporary IronPython script in SpaceClaim and refresh active design cache."""
    tmp = tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8")
    try:
        tmp.write(script_body)
        tmp.close()
        values, _design = active_record.get().instance.run_script_file(
            tmp.name, script_args=script_args
        )
        if _design is not None:
            active_record.get().cache["design"] = _design
        return dict(values or {}), None
    except Exception as exc:
        return None, f"{err_prefix}: {exc}"
    finally:
        try:
            os.remove(tmp.name)
        except Exception:
            pass


def _parse_int(values: dict[str, Any], key: str, *, allow_negative: bool = False) -> int:
    raw = str(values.get(key, "0"))
    valid = raw.lstrip("-").isdigit() if allow_negative else raw.isdigit()
    return int(raw) if valid else 0


def _err_dict(msg: str, **extra: Any) -> dict[str, Any]:
    return structured_envelope(ok=False, verified=False, error=msg, **extra)


def _parse_json_list(raw: Any) -> list[Any]:
    if isinstance(raw, list):
        return list(raw)
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return parsed
        except (TypeError, ValueError):
            pass
    return []


def _parse_json_or_lines(raw: Any) -> list[str]:
    if isinstance(raw, list):
        return [str(x) for x in raw if str(x).strip()]
    if isinstance(raw, str) and raw.strip():
        stripped = raw.strip()
        if stripped.startswith("["):
            try:
                parsed = json.loads(stripped)
                if isinstance(parsed, list):
                    return [str(x) for x in parsed if str(x).strip()]
            except (TypeError, ValueError):
                pass
        return [line.strip() for line in stripped.splitlines() if line.strip()]
    return []


def _err_json(msg: str) -> str:
    return json.dumps({"ok": False, "error": msg}, ensure_ascii=False)


def _geom_suppress_hide(patterns, exclude=None, suppress=True, hide=True):
    """依 body 名稱（glob）批次 suppress-for-physics 與隱藏，走 SpaceClaim 伺服器端腳本。"""
    pats = [p for p in (patterns or []) if str(p).strip()]
    if not pats:
        return _err_json("未提供任何 body 名稱樣式 (patterns)")

    script_args = {
        "patterns_hex": "\n".join(pats).encode("utf-8").hex(),
        "exclude_hex": "\n".join(exclude or []).encode("utf-8").hex(),
        "do_suppress": "1" if suppress else "0",
        "do_hide": "1" if hide else "0",
    }
    values, err = _run_spaceclaim_script(
        _SUPPRESS_HIDE_SCRIPT, script_args, "SpaceClaim suppress/hide 腳本執行失敗"
    )
    if err is not None:
        return _err_json(err)

    assert values is not None
    if str(values.get("ok", "")).lower() != "yes" or values.get("failed") or str(values.get("matched")) == "0":
        detail = values.get("failed") or values.get("error") or "沒有符合的 body"
        return json.dumps({
            "ok": False,
            "error": f"suppress/hide 失敗: {detail}",
            "matched": values.get("matched"),
            "suppressed": values.get("suppressed"),
            "hidden": values.get("hidden"),
        }, ensure_ascii=False)

    lines = [
        "✓ SpaceClaim suppress/hide 完成",
        f"  掃描 body 總數: {values.get('total_bodies')}",
        f"  符合樣式: {values.get('matched')}",
        f"  已抑制 (suppress for physics): {values.get('suppressed')}"
        + (f"（屬性: {values.get('suppress_attr')}）" if values.get("suppress_attr") else ""),
        f"  已隱藏: {values.get('hidden')}"
        + (f"（屬性: {values.get('hide_attr')}）" if values.get("hide_attr") else ""),
    ]
    if values.get("failed"):
        lines.append(f"  ⚠ 失敗項: {values.get('failed')}")
    if values.get("names"):
        lines.append("  處理清單:")
        for n in str(values["names"]).split("\n"):
            lines.append("    - " + n)
    return "\n".join(lines)


def _geom_screenshot(file_path: str, image_format: str | None = None,
                     fit: bool = True, view: str = "current",
                     bodies: list[str] | None = None) -> dict[str, Any]:
    """送 IronPython 腳本到 SpaceClaim 伺服器端，將 3D 視窗出圖為影像檔。"""
    if active_record.get() is None:
        return _err_dict("Geometry 未連線，請先執行 geometry_launch")

    out_path = os.path.abspath(file_path)
    ext = os.path.splitext(out_path)[1].lower().lstrip(".")
    if image_format:
        fmt = _SCREENSHOT_FORMATS.get(image_format.lower())
        if fmt is None:
            return _err_dict(f"不支援的影像格式 '{image_format}'，可用: {sorted(_SCREENSHOT_FORMATS)}")
        if ext and _SCREENSHOT_FORMATS.get(ext) != fmt:
            return _err_dict(f"image_format='{image_format}' 與副檔名 '.{ext}' 不一致")
    elif ext:
        fmt = _SCREENSHOT_FORMATS.get(ext)
        if fmt is None:
            return _err_dict(f"無法由副檔名 '.{ext}' 推斷影像格式，可用: {sorted(_SCREENSHOT_FORMATS)}")
    else:
        fmt = "png"
    if not ext:
        out_path += "." + fmt

    view = (view or "current").lower()
    if view not in _SCREENSHOT_VIEWS:
        return _err_dict(f"不支援的視角 '{view}'，可用: {list(_SCREENSHOT_VIEWS)}")

    out_dir = os.path.dirname(out_path)
    if out_dir and not os.path.isdir(out_dir):
        try:
            os.makedirs(out_dir, exist_ok=True)
        except Exception as e:
            return _err_dict(f"無法建立輸出目錄 '{out_dir}': {e}")

    script_args = {
        "out_path_hex": out_path.encode("utf-8").hex(),
        "img_format": fmt,
        "fit": "1" if fit else "0",
        "view": view,
        "bodies_hex": "\n".join(bodies or []).encode("utf-8").hex(),
    }
    values, err = _run_spaceclaim_script(
        _SCREENSHOT_SCRIPT, script_args, "SpaceClaim 截圖腳本執行失敗"
    )
    if err is not None:
        return _err_dict(err)

    assert values is not None
    if str(values.get("ok", "")).lower() != "yes":
        return _err_dict(f"截圖失敗: {values.get('error', '未知錯誤')}（view={view}, fit={fit}）")

    size = str(values.get("bytes", ""))
    warnings = [f"{k}: {values[k]}" for k in ("view_warn", "fit_warn", "isolate_warn", "restore_warn")
                if values.get(k)]
    extra: dict[str, Any] = {
        "file_path": out_path,
        "format": fmt,
        "bytes": int(size) if size.isdigit() else None,
        "view": view,
        "fit": fit,
        "api": values.get("api"),
        "local_file_exists": os.path.isfile(out_path),
    }
    if bodies:
        extra["isolated_bodies"] = list(bodies)
    return structured_envelope(
        ok=True,
        verified=True,
        warnings=warnings if warnings else None,
        **extra,
    )


def _geom_midsurface(max_thickness_mm: float = 6.0, main_surface_ratio: float = 0.7,
                     area_difference_ratio: float = 0.1, complex_area_diff: float = 0.05,
                     enable_sheet_metal_check: bool = True,
                     hide_source_bodies: bool = True,
                     min_thickness_mm: float = 0.300) -> dict[str, Any]:
    """送 IronPython 腳本到 SpaceClaim 伺服器端，對目前「已選取」的 body 批次建立中曲面。"""
    if active_record.get() is None:
        return _err_dict("Geometry 未連線，請先執行 geometry_launch")
    if max_thickness_mm is None or max_thickness_mm <= 0:
        return _err_dict("max_thickness_mm 必須大於 0")
    if min_thickness_mm is None or not 0.0 <= min_thickness_mm < float("inf"):
        return _err_dict("min_thickness_mm 必須為非負有限數值")
    if min_thickness_mm > max_thickness_mm:
        return _err_dict("min_thickness_mm 不得大於 max_thickness_mm")

    script_args = {
        "max_thickness_mm": str(max_thickness_mm),
        "min_thickness_mm": str(min_thickness_mm),
        "main_surface_ratio": str(main_surface_ratio),
        "area_difference_ratio": str(area_difference_ratio),
        "complex_area_diff": str(complex_area_diff),
        "enable_sheet_metal_check": "1" if enable_sheet_metal_check else "0",
        "hide_source_bodies": "1" if hide_source_bodies else "0",
    }
    values, err = _run_spaceclaim_script(
        _MIDSURFACE_SCRIPT, script_args, "SpaceClaim 中曲面腳本執行失敗"
    )
    if err is not None:
        return _err_dict(err)

    assert values is not None
    if str(values.get("ok", "")).lower() != "yes":
        return _err_dict(f"中曲面建立失敗: {values.get('error', '未知錯誤')}")

    selected_count = _parse_int(values, "selected_count")
    success_count = _parse_int(values, "success")
    skipped_count = _parse_int(values, "skipped")
    failed_count = _parse_int(values, "failed")
    incomplete_count = _parse_int(values, "incomplete")
    try:
        metrics = json.loads(values.get("metrics", "[]"))
    except (TypeError, ValueError):
        metrics = []
    if not isinstance(metrics, list):
        metrics = []

    is_partial = failed_count > 0 or incomplete_count > 0
    failed_items: list[Any] = []
    warnings: list[str] = []
    if is_partial:
        for entry in metrics:
            if isinstance(entry, dict) and entry.get("status") in ("FAIL", "INCOMPLETE"):
                failed_items.append({
                    "name": entry.get("name"),
                    "status": entry.get("status"),
                    "reason": entry.get("reason"),
                    "error_stage": entry.get("error_stage"),
                })
        if not failed_items:
            failed_items.append({"failed": failed_count, "incomplete": incomplete_count})
        warnings.append(
            f"Midsurface completed with partial issues: failed={failed_count}, incomplete={incomplete_count}"
        )

    extra: dict[str, Any] = {
        "selected_count": selected_count,
        "success": success_count,
        "skipped": skipped_count,
        "failed": failed_count,
        "incomplete": incomplete_count,
        "api": values.get("api"),
        "metrics": metrics,
    }
    details = values.get("details")
    if details:
        extra["details"] = details.split("\n")

    return structured_envelope(
        ok=True,
        verified=True,
        partial_failure=is_partial,
        failed_items=failed_items if is_partial else None,
        warnings=warnings if is_partial else None,
        **extra,
    )


def _geom_create_hole_groups(diameter_min_mm: float = 2.0, diameter_max_mm: float = 20.0,
                             mode: int = 0, pairing_strategy: str = "Ignore Component",
                             distance_min_mm: float = 0.0, distance_max_mm: float = 10.0,
                             holes_axis_dist_max_mm: float = 1.0, deg_max_circles: float = 10.0,
                             grp_name_create: str = "Scr_AllHoles", index_grp_start: int = 1,
                             rm_grp_create: bool = True, rm_grp_name_create: str = "Scr_RMgrp",
                             index_rm_start: int = 1, grp_name_not_go: str = "NOTGoConnections",
                             enable_distance_grouping: bool = False,
                             distance_level1_mm: float = 5.0,
                             distance_level2_mm: float = 20.0) -> dict[str, Any]:
    """偵測圓孔並建立 named selection 群組，再對同軸、距離在門檻內的孔兩兩配對建立 RM 連接群組。"""
    if active_record.get() is None:
        return _err_dict("Geometry 未連線，請先執行 geometry_launch")
    if mode not in (0, 1):
        return _err_dict("mode 僅支援 0 (僅圓孔邊) 或 1 (任意邊)")

    script_args = {
        "diameter_min_mm": str(diameter_min_mm),
        "diameter_max_mm": str(diameter_max_mm),
        "mode": str(mode),
        "pairing_strategy": pairing_strategy,
        "distance_min_mm": str(distance_min_mm),
        "distance_max_mm": str(distance_max_mm),
        "holes_axis_dist_max_mm": str(holes_axis_dist_max_mm),
        "deg_max_circles": str(deg_max_circles),
        "grp_name_create": grp_name_create,
        "index_grp_start": str(index_grp_start),
        "rm_grp_create": "1" if rm_grp_create else "0",
        "rm_grp_name_create": rm_grp_name_create,
        "index_rm_start": str(index_rm_start),
        "grp_name_not_go": grp_name_not_go,
        "enable_distance_grouping": "1" if enable_distance_grouping else "0",
        "distance_level1_mm": str(distance_level1_mm),
        "distance_level2_mm": str(distance_level2_mm),
    }
    values, err = _run_spaceclaim_script(
        _RM_GROUP_SCRIPT, script_args, "SpaceClaim 孔配對腳本執行失敗"
    )
    if err is not None:
        return _err_dict(err)

    assert values is not None
    if str(values.get("ok", "")).lower() != "yes":
        return _err_dict(f"孔配對群組建立失敗: {values.get('error', '未知錯誤')}")

    extra: dict[str, Any] = {
        "selected_count": _parse_int(values, "selected_count", allow_negative=True),
        "holes_found": _parse_int(values, "holes_found", allow_negative=True),
        "holes_group_name": values.get("holes_group_name") or None,
        "rm_group_new": _parse_int(values, "rm_group_new", allow_negative=True),
        "rm_group_replace": _parse_int(values, "rm_group_replace", allow_negative=True),
        "hierarchy": {
            "same_body": _parse_int(values, "hier_same_body", allow_negative=True),
            "within_component": _parse_int(values, "hier_internal", allow_negative=True),
            "across_component": _parse_int(values, "hier_external", allow_negative=True),
        },
        "api": values.get("api"),
    }
    if enable_distance_grouping:
        extra["distance_grouping"] = {
            "near": _parse_int(values, "dist_near", allow_negative=True),
            "medium": _parse_int(values, "dist_medium", allow_negative=True),
            "far": _parse_int(values, "dist_far", allow_negative=True),
        }
    return structured_envelope(ok=True, verified=True, **extra)


def _geom_defeature_features(defeature_face_exe: bool = True, defeature_edge_exe: bool = True,
                             max_edges_at_once: int = 3000, r_max_cylinder: float = 3.5,
                             r_min_circle: float = 0.0, r_max_circle: float = 3.5,
                             fs_grp_sizefilter: float = 1.5,
                             grp_dont_defeature: str = "Scr_UserInput_DONT_DEFEATURE_GRP",
                             target_body_name: str = "") -> dict[str, Any]:
    """送 IronPython 腳本至 SpaceClaim 伺服器端：自動消除圓柱孔、小圓弧邊與倒角特徵。"""
    if active_record.get() is None:
        return _err_dict("Geometry 未連線，請先執行 geometry_launch")

    script_args = {
        "defeature_face_exe": "1" if defeature_face_exe else "0",
        "defeature_edge_exe": "1" if defeature_edge_exe else "0",
        "max_edges_at_once": str(max_edges_at_once),
        "r_max_cylinder": str(r_max_cylinder),
        "r_min_circle": str(r_min_circle),
        "r_max_circle": str(r_max_circle),
        "fs_grp_sizefilter": str(fs_grp_sizefilter),
        "grp_dont_defeature": grp_dont_defeature,
        "target_body_name": target_body_name,
    }
    values, err = _run_spaceclaim_script(
        _DEFEATURE_SCRIPT, script_args, "SpaceClaim 去特徵腳本執行失敗"
    )
    if err is not None:
        return _err_dict(err)

    assert values is not None
    if str(values.get("ok", "")).lower() != "yes":
        return _err_dict(f"去特徵失敗: {values.get('error', '未知錯誤')}")

    failed_count = _parse_int(values, "failed")
    incomplete_count = _parse_int(values, "incomplete")
    failed_items = _parse_json_list(values.get("failed_items"))
    warnings = _parse_json_or_lines(values.get("warnings"))
    is_partial = failed_count > 0 or incomplete_count > 0 or bool(failed_items)
    if is_partial:
        if not failed_items:
            failed_items.append({"failed": failed_count, "incomplete": incomplete_count})
        if not warnings:
            warnings.append(
                f"Defeature completed with partial issues: failed={failed_count}, incomplete={incomplete_count}"
            )

    return structured_envelope(
        ok=True,
        verified=True,
        partial_failure=is_partial,
        failed_items=failed_items if is_partial else None,
        warnings=warnings if (is_partial or warnings) else None,
        failed=failed_count,
        incomplete=incomplete_count,
        message=values.get("message", "Defeature completed"),
        elapsed_sec=values.get("elapsed_sec"),
        api=values.get("api"),
    )


def _geom_create_bga_array(bga_diameter_mm: float = 0.65, bga_height_mm: float = 0.51,
                           low_pad_d_mm: float = 0.50, low_pad_h_mm: float = 0.02,
                           high_pad_d_mm: float = 0.50, high_pad_h_mm: float = 0.02,
                           n_dir1: int = 10, n_dir2: int = 10,
                           pitch_dir1_mm: float = 1.0, pitch_dir2_mm: float = 1.0,
                           array_type: int = 0, mating_face: str = "bottom") -> dict[str, Any]:
    """送 IronPython 腳本至 SpaceClaim 伺服器端：自動建立 BGA 錫球與陣列幾何。"""
    if active_record.get() is None:
        return _err_dict("Geometry 未連線，請先執行 geometry_launch")

    script_args = {
        "bga_diameter_mm": str(bga_diameter_mm),
        "bga_height_mm": str(bga_height_mm),
        "low_pad_d_mm": str(low_pad_d_mm),
        "low_pad_h_mm": str(low_pad_h_mm),
        "high_pad_d_mm": str(high_pad_d_mm),
        "high_pad_h_mm": str(high_pad_h_mm),
        "n_dir1": str(n_dir1),
        "n_dir2": str(n_dir2),
        "pitch_dir1_mm": str(pitch_dir1_mm),
        "pitch_dir2_mm": str(pitch_dir2_mm),
        "array_type": str(array_type),
        "mating_face": mating_face,
    }
    values, err = _run_spaceclaim_script(
        _BGA_ARRAY_SCRIPT, script_args, "SpaceClaim BGA 陣列腳本執行失敗"
    )
    if err is not None:
        return _err_dict(err)

    assert values is not None
    if str(values.get("ok", "")).lower() != "yes":
        return _err_dict(f"BGA 陣列建立失敗: {values.get('error', '未知錯誤')}")

    total_balls = _parse_int(values, "total_balls", allow_negative=True)
    if n_dir1 > 0 and n_dir2 > 0 and total_balls <= 0:
        return _err_dict(
            f"BGA 陣列建立未產生錫球 (total_balls={total_balls})",
            total_balls=total_balls,
        )

    return structured_envelope(
        ok=True,
        verified=True,
        total_balls=total_balls,
        message=values.get("message"),
        elapsed_sec=values.get("elapsed_sec"),
        api=values.get("api"),
    )


def _geom_imprint_contacts(distance_range_mm: float = 0.51, imprint_curves: bool = True,
                           imprint_distance_range_mm: float = 0.01) -> dict[str, Any]:
    """送 IronPython 腳本至 SpaceClaim 伺服器端：自動執行面壓印與距離共拓撲 Named Selection。"""
    if active_record.get() is None:
        return _err_dict("Geometry 未連線，請先執行 geometry_launch")

    script_args = {
        "distance_range_mm": str(distance_range_mm),
        "imprint_curves": "1" if imprint_curves else "0",
        "imprint_distance_range_mm": str(imprint_distance_range_mm),
    }
    values, err = _run_spaceclaim_script(
        _IMPRINT_CONTACTS_SCRIPT, script_args, "SpaceClaim 壓印與接觸腳本執行失敗"
    )
    if err is not None:
        return _err_dict(err)

    assert values is not None
    if str(values.get("ok", "")).lower() != "yes":
        return _err_dict(f"接觸壓印失敗: {values.get('error', '未知錯誤')}")

    failed_count = _parse_int(values, "failed")
    incomplete_count = _parse_int(values, "incomplete")
    failed_items = _parse_json_list(values.get("failed_items"))
    warnings = _parse_json_or_lines(values.get("warnings"))

    for stage_key, stage_name in (
        ("imprint_warning", "FixImprint"),
        ("share_topology_warning", "ShareTopologyNamedSelection"),
    ):
        warn_val = values.get(stage_key)
        if warn_val:
            warnings.append(f"{stage_name}: {warn_val}")
            failed_items.append({"stage": stage_name, "error": str(warn_val)})

    is_partial = failed_count > 0 or incomplete_count > 0 or bool(failed_items) or bool(warnings)
    if is_partial and not failed_items:
        failed_items.append({"failed": failed_count, "incomplete": incomplete_count})
    if is_partial and not warnings:
        warnings.append(
            f"Imprint contacts completed with partial issues: failed={failed_count}, incomplete={incomplete_count}"
        )

    return structured_envelope(
        ok=True,
        verified=True,
        partial_failure=is_partial,
        failed_items=failed_items if is_partial else None,
        warnings=warnings if (is_partial or warnings) else None,
        failed=failed_count,
        incomplete=incomplete_count,
        message=values.get("message"),
        elapsed_sec=values.get("elapsed_sec"),
        api=values.get("api"),
    )


_SYNC_SIMPLIFICATION_TOOLS = frozenset({
    "geometry_simplify_ram",
    "geometry_simplify_ram_batch",
    "geometry_midsurface",
    "geometry_defeature_features",
    "geometry_create_bga_array",
    "geometry_imprint_contacts",
    "geometry_create_hole_groups",
    "geometry_suppress_and_hide",
    "geometry_screenshot",
})


def _dispatch_sync_simplification(name: str, arguments: dict[str, Any]) -> str | None:
    """執行同步的幾何簡化/修復/截圖工具（於背景執行緒呼叫）。"""
    if name == "geometry_simplify_ram":
        fn = _cd_resolve("_geom_simplify_ram", _geom_simplify_ram, _DEFAULT_SIMPLIFY_RAM)
        return fn(
            ram=arguments["ram"],
            socket=arguments["socket"],
            motherboard=arguments.get("motherboard", ""),
            result_name=arguments.get("result_name", "RAM_simplified"),
            named_selection=arguments.get("named_selection", "ram_bottom"),
            move_to_component=arguments.get("move_to_component", True),
            component_name=arguments.get("component_name", "RAM_simplified"),
            hide_source=arguments.get("hide_source", True),
        )
    if name == "geometry_simplify_ram_batch":
        fn = _cd_resolve("_geom_simplify_ram_batch", _geom_simplify_ram_batch, _DEFAULT_SIMPLIFY_RAM_BATCH)
        return fn(
            ram=arguments["ram"],
            socket=arguments["socket"],
            motherboard=arguments.get("motherboard", ""),
            result_prefix=arguments.get("result_prefix", "RAM_simplified"),
            ns_prefix=arguments.get("ns_prefix", "ram_bottom"),
            tol_mm=arguments.get("tol_mm", 2.0),
            move_to_component=arguments.get("move_to_component", True),
            component_name=arguments.get("component_name", "RAM_simplified"),
            hide_source=arguments.get("hide_source", True),
        )
    if name == "geometry_midsurface":
        fn = _cd_resolve("_geom_midsurface", _geom_midsurface, _DEFAULT_MIDSURFACE)
        return fn(
            max_thickness_mm=arguments.get("max_thickness_mm", 6.0),
            main_surface_ratio=arguments.get("main_surface_ratio", 0.7),
            area_difference_ratio=arguments.get("area_difference_ratio", 0.1),
            complex_area_diff=arguments.get("complex_area_diff", 0.05),
            enable_sheet_metal_check=arguments.get("enable_sheet_metal_check", True),
            hide_source_bodies=arguments.get("hide_source_bodies", True),
            min_thickness_mm=arguments.get("min_thickness_mm", 0.300),
        )
    if name == "geometry_defeature_features":
        fn = _cd_resolve("_geom_defeature_features", _geom_defeature_features, _DEFAULT_DEFEATURE)
        return fn(
            defeature_face_exe=arguments.get("defeature_face_exe", True),
            defeature_edge_exe=arguments.get("defeature_edge_exe", True),
            max_edges_at_once=arguments.get("max_edges_at_once", 3000),
            r_max_cylinder=arguments.get("r_max_cylinder", 3.5),
            r_min_circle=arguments.get("r_min_circle", 0.0),
            r_max_circle=arguments.get("r_max_circle", 3.5),
            fs_grp_sizefilter=arguments.get("fs_grp_sizefilter", 1.5),
            grp_dont_defeature=arguments.get("grp_dont_defeature", "Scr_UserInput_DONT_DEFEATURE_GRP"),
            target_body_name=arguments.get("target_body_name", ""),
        )
    if name == "geometry_create_bga_array":
        fn = _cd_resolve("_geom_create_bga_array", _geom_create_bga_array, _DEFAULT_BGA_ARRAY)
        return fn(
            bga_diameter_mm=arguments.get("bga_diameter_mm", 0.65),
            bga_height_mm=arguments.get("bga_height_mm", 0.51),
            low_pad_d_mm=arguments.get("low_pad_d_mm", 0.50),
            low_pad_h_mm=arguments.get("low_pad_h_mm", 0.02),
            high_pad_d_mm=arguments.get("high_pad_d_mm", 0.50),
            high_pad_h_mm=arguments.get("high_pad_h_mm", 0.02),
            n_dir1=arguments.get("n_dir1", 10),
            n_dir2=arguments.get("n_dir2", 10),
            pitch_dir1_mm=arguments.get("pitch_dir1_mm", 1.0),
            pitch_dir2_mm=arguments.get("pitch_dir2_mm", 1.0),
            array_type=arguments.get("array_type", 0),
            mating_face=arguments.get("mating_face", "bottom"),
        )
    if name == "geometry_imprint_contacts":
        fn = _cd_resolve("_geom_imprint_contacts", _geom_imprint_contacts, _DEFAULT_IMPRINT_CONTACTS)
        return fn(
            distance_range_mm=arguments.get("distance_range_mm", 0.51),
            imprint_curves=arguments.get("imprint_curves", True),
            imprint_distance_range_mm=arguments.get("imprint_distance_range_mm", 0.01),
        )
    if name == "geometry_create_hole_groups":
        fn = _cd_resolve("_geom_create_hole_groups", _geom_create_hole_groups, _DEFAULT_CREATE_HOLE_GROUPS)
        return fn(
            diameter_min_mm=arguments.get("diameter_min_mm", 2.0),
            diameter_max_mm=arguments.get("diameter_max_mm", 20.0),
            mode=arguments.get("mode", 0),
            pairing_strategy=arguments.get("pairing_strategy", "Ignore Component"),
            distance_min_mm=arguments.get("distance_min_mm", 0.0),
            distance_max_mm=arguments.get("distance_max_mm", 10.0),
            holes_axis_dist_max_mm=arguments.get("holes_axis_dist_max_mm", 1.0),
            deg_max_circles=arguments.get("deg_max_circles", 10.0),
            grp_name_create=arguments.get("grp_name_create", "Scr_AllHoles"),
            index_grp_start=arguments.get("index_grp_start", 1),
            rm_grp_create=arguments.get("rm_grp_create", True),
            rm_grp_name_create=arguments.get("rm_grp_name_create", "Scr_RMgrp"),
            index_rm_start=arguments.get("index_rm_start", 1),
            grp_name_not_go=arguments.get("grp_name_not_go", "NOTGoConnections"),
            enable_distance_grouping=arguments.get("enable_distance_grouping", False),
            distance_level1_mm=arguments.get("distance_level1_mm", 5.0),
            distance_level2_mm=arguments.get("distance_level2_mm", 20.0),
        )
    if name == "geometry_suppress_and_hide":
        fn = _cd_resolve("_geom_suppress_hide", _geom_suppress_hide, _DEFAULT_SUPPRESS_HIDE)
        raw = fn(
            patterns=arguments.get("patterns") or [],
            exclude=arguments.get("exclude"),
            suppress=arguments.get("suppress", True),
            hide=arguments.get("hide", True),
        )
        if isinstance(raw, dict):
            return raw
        if isinstance(raw, str):
            stripped = raw.strip()
            if stripped.startswith("{"):
                try:
                    parsed = json.loads(stripped)
                    if isinstance(parsed, dict):
                        return structured_envelope(
                            ok=bool(parsed.get("ok", False)),
                            verified=bool(parsed.get("ok", False)),
                            **{k: v for k, v in parsed.items() if k != "ok"},
                        )
                except (TypeError, ValueError):
                    pass
            ok_flag = stripped.startswith("✓") or not looks_like_error(stripped)
            return structured_envelope(ok=ok_flag, verified=ok_flag, output=raw)
        return raw
    if name == "geometry_screenshot":
        fn = _cd_resolve("_geom_screenshot", _geom_screenshot, _DEFAULT_SCREENSHOT)
        return fn(
            file_path=arguments["file_path"],
            image_format=arguments.get("image_format"),
            fit=arguments.get("fit", True),
            view=arguments.get("view", "current"),
            bodies=arguments.get("bodies"),
        )
    return None


async def _handle_simplification_tool(
    name: str,
    arguments: dict[str, Any],
    progress: Callable[[str], None] | None,
    run_long: Callable[..., Any],
) -> str | None:
    """Dispatch geometry simplification, repair, suppression, and screenshot tools."""
    if name == "geometry_simplify_heatsink":
        fn = _cd_resolve("_geom_simplify_heatsink", _geom_simplify_heatsink, _DEFAULT_SIMPLIFY_HEATSINK)
        return await run_long(
            lambda prog: fn(
                progress=prog,
                source=arguments["source"],
                result_name=arguments.get("result_name"),
                density=arguments.get("density"),
                material=arguments.get("material", "aluminum"),
                keep_source=arguments.get("keep_source", True),
                named_selection=arguments.get("named_selection", "hs_bottom"),
                name_density_suffix=arguments.get("name_density_suffix", True),
                hole_min_dia_mm=arguments.get("hole_min_dia_mm", 2.5),
                extra_sources=arguments.get("extra_sources"),
                body_densities=arguments.get("body_densities"),
                all_instances=arguments.get("all_instances", False),
                contact_body=arguments.get("contact_body"),
                fin_box=arguments.get("fin_box", "largest"),
                hole_select=arguments.get("hole_select", "screw"),
                diagnose_only=arguments.get("diagnose_only", False),
            ),
            timeout_s=float(arguments.get("timeout_s", 600)),
            notify=progress,
            label="散熱片簡化",
        )
    if name in _SYNC_SIMPLIFICATION_TOOLS:
        return await anyio.to_thread.run_sync(_dispatch_sync_simplification, name, arguments)
    return None


_DEFAULT_SIMPLIFY_RAM = _geom_simplify_ram
_DEFAULT_SIMPLIFY_RAM_BATCH = _geom_simplify_ram_batch
_DEFAULT_SIMPLIFY_HEATSINK = _geom_simplify_heatsink
_DEFAULT_MIDSURFACE = _geom_midsurface
_DEFAULT_DEFEATURE = _geom_defeature_features
_DEFAULT_BGA_ARRAY = _geom_create_bga_array
_DEFAULT_IMPRINT_CONTACTS = _geom_imprint_contacts
_DEFAULT_CREATE_HOLE_GROUPS = _geom_create_hole_groups
_DEFAULT_SUPPRESS_HIDE = _geom_suppress_hide
_DEFAULT_SCREENSHOT = _geom_screenshot
