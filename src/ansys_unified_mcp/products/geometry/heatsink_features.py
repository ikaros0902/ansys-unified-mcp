"""散熱片幾何特徵萃取模組（水平面、垂直側壁、Y 向圓柱/錐孔、鎖孔篩選與鰭片填實矩形）。"""

from bisect import bisect_left, bisect_right
import math
import sys
from typing import Any

HEATSINK_DENSITY_PRESETS = {
    "aluminum": 2700.0,       # 鋁合金（最常見擠型/壓鑄散熱片）
    "aluminum_6063": 2700.0,
    "copper": 8960.0,         # 純銅散熱片 / 銅底
    "copper_c110": 8890.0,
}

_HS_EPS = 1e-6               # 1µm：Y 高度比對容差（公尺）
_HS_BOTTOM_AREA_RATIO = 0.10  # 底面層總面積 ≥ 最大朝下層的 10% 才算「實質底面」（排除螺絲尾端）
_HS_ROOT_FILLET_M = 1.5e-3    # 鰭片根部圓角容差：側壁起點可高於根部平面至多 1.5mm
_HS_CONE_MAX_HALF_ANGLE = math.radians(15.0)  # 拔模錐孔上限；45° 倒角等更陡錐面不視為孔壁


def _hs_resolve(name: str, local_val: Any, default_val: Any) -> Any:
    """Resolve a helper through simplify_heatsink facade when monkeypatched in tests."""
    if local_val is not default_val:
        return local_val
    mod = sys.modules.get("ansys_unified_mcp.products.geometry.simplify_heatsink")
    if mod is not None:
        return getattr(mod, name, local_val)
    return local_val


def _q_m(v) -> float:
    """pint.Quantity（或純數）轉為公尺純數值。"""
    from ansys.geometry.core.misc import UNITS

    return v.m_as(UNITS.m) if hasattr(v, "m_as") else float(v)


def _face_extent(face):
    """以 face 各 edge 端點估算其 world 包圍盒 (lo, hi)，單位公尺；取不到則回傳 None。

    Face.bounding_box 需 Ansys 25.2+，25.1 無法使用，故改取 edge 端點。
    部分退化 edge 取端點會丟 ValueError（零長向量），逐條容錯略過。
    """
    q_m = _hs_resolve("_q_m", _q_m, _DEFAULT_Q_M)
    pts = []
    for e in face.edges:
        try:
            pts.append(e.start)
            pts.append(e.end)
        except Exception:
            continue
    if not pts:
        return None
    xs = [q_m(p.x) for p in pts]
    ys = [q_m(p.y) for p in pts]
    zs = [q_m(p.z) for p in pts]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def _face_area_m2(face) -> float:
    from ansys.geometry.core.misc import UNITS

    a = face.area
    return a.m_as(UNITS.m ** 2) if hasattr(a, "m_as") else float(a)


def _horizontal_planes(body, strict=False):
    """列出 body 所有水平平面：list[(face, y, area, up)]，up=True 表法向朝 +Y。"""
    from ansys.geometry.core.designer.face import SurfaceType

    q_m = _hs_resolve("_q_m", _q_m, _DEFAULT_Q_M)
    face_area_m2 = _hs_resolve("_face_area_m2", _face_area_m2, _DEFAULT_FACE_AREA_M2)
    out = []
    for f in body.faces:
        try:
            if f.surface_type != SurfaceType.SURFACETYPE_PLANE:
                continue
            n = f.normal(0.5, 0.5)
            nx, ny, nz = (float(n.x), float(n.y), float(n.z))
            if not all(math.isfinite(value) for value in (nx, ny, nz)):
                raise ValueError("平面法向包含非有限數值")
            if abs(ny) < 0.9:
                continue
            out.append((f, q_m(f.point(0.5, 0.5).y), face_area_m2(f), ny > 0))
        except Exception:
            if strict:
                raise
            continue
    return out


def _vertical_walls(body):
    """列出 body 的垂直平面（法向 ±X 或 ±Z）：list[(axis 0=X/2=Z, lo, hi, area)]（world 公尺）。"""
    from ansys.geometry.core.designer.face import SurfaceType

    face_extent = _hs_resolve("_face_extent", _face_extent, _DEFAULT_FACE_EXTENT)
    face_area_m2 = _hs_resolve("_face_area_m2", _face_area_m2, _DEFAULT_FACE_AREA_M2)
    out = []
    for f in body.faces:
        try:
            if f.surface_type != SurfaceType.SURFACETYPE_PLANE:
                continue
            n = f.normal(0.5, 0.5)
            if abs(float(n.y)) > 0.1:
                continue
            if abs(float(n.x)) > 0.9:
                axis = 0
            elif abs(float(n.z)) > 0.9:
                axis = 2
            else:
                continue
            ext = face_extent(f)
            if ext is not None:
                out.append((axis, ext[0], ext[1], face_area_m2(f)))
        except Exception:
            continue
    return out


def _level_areas(planes, up):
    """將同方向水平面依高度彙總：{y: 總面積}（高度以 1µm 量化合併）。"""
    acc = {}
    for _f, y, area, is_up in planes:
        if is_up != up:
            continue
        key = round(y / _HS_EPS)
        acc.setdefault(key, [y, 0.0])
        acc[key][1] += area
    return {v[0]: v[1] for v in acc.values()}


def _main_bottom_plane(planes):
    """主接合底面：總面積 ≥ 最大朝下層 10% 的「最低」朝下層，回傳 (該層最大面, y)；無則 (None, None)。

    - 不取 body 最低 Y：彈簧螺絲/推銷尾端常往下突出（面積極小）。
    - 不只取面積最大層：許多散熱片底部有較小的接觸凸台（pedestal）比底板更低，
      它才是真正貼合晶片的熱接觸面，必須保留並當作底面基準。
    """
    level_areas = _hs_resolve("_level_areas", _level_areas, _DEFAULT_LEVEL_AREAS)
    levels = level_areas(planes, up=False)
    if not levels:
        return None, None
    a_max = max(levels.values())
    y_bot = min(y for y, a in levels.items() if a >= _HS_BOTTOM_AREA_RATIO * a_max)
    faces = [p for p in planes if not p[3] and abs(p[1] - y_bot) <= _HS_EPS]
    return max(faces, key=lambda p: p[2])[0], y_bot


def _fin_root_y(planes, walls, y_bot, y_top):
    """鰭片根部（底板頂面）高度。

    主要依據：鰭片側壁的起點——對每個介於底面與頂面之間的朝上層 L，累計「起點落在
    [L, L+1.5mm]（含根部圓角）」的垂直側壁面積，取最大者（鰭片最多的層）。
    → 可避開上蓋頂面等大面積朝上平面（例如折片鰭片夾在底板與上蓋之間）。
    無任何側壁時退回「朝上層總面積最大者」；仍無則回傳 None（無獨立底板）。
    """
    level_areas = _hs_resolve("_level_areas", _level_areas, _DEFAULT_LEVEL_AREAS)
    levels = {y: a for y, a in level_areas(planes, up=True).items()
              if y_bot + _HS_EPS < y < y_top - _HS_EPS}
    if not levels:
        return None
    score = {y: sum(w[3] for w in walls
                    if y - 1e-5 <= w[1][1] <= y + _HS_ROOT_FILLET_M and w[2][1] - w[1][1] > 1e-3)
             for y in levels}
    best = max(score, key=lambda y: score[y])
    if score[best] > 0:
        return best
    return max(levels, key=lambda y: levels[y])


def _y_cylinders(body):
    """列出 body 上軸向沿 Y 的圓柱面：list[dict(cx, cz, r, ylo, yhi, concave, angle)]（公尺/弧度）。

    壓鑄件鎖孔常帶拔模斜度而成為小半錐角的錐面，半錐角 ≤ _HS_CONE_MAX_HALF_ANGLE 者
    一併視為圓柱，半徑取面中點至軸心距離（≈ 中段孔徑）。
    concave（內凹＝孔壁）判定：面外法向指向軸心 → 法向與徑向向量內積 < 0。
    angle：該面涵蓋的圓周角 ≈ 面積 / (r·高)，用於區分完整孔（2π）與圓角（π/2）。
    """
    from ansys.geometry.core.designer.face import SurfaceType

    q_m = _hs_resolve("_q_m", _q_m, _DEFAULT_Q_M)
    face_extent = _hs_resolve("_face_extent", _face_extent, _DEFAULT_FACE_EXTENT)
    face_area_m2 = _hs_resolve("_face_area_m2", _face_area_m2, _DEFAULT_FACE_AREA_M2)
    out = []
    for f in body.faces:
        try:
            is_cone = f.surface_type == SurfaceType.SURFACETYPE_CONE
            if f.surface_type != SurfaceType.SURFACETYPE_CYLINDER and not is_cone:
                continue
            cyl = f.shape.geometry
            if abs(float(cyl.dir_z.y)) < 0.9:
                continue
            cx, cz = q_m(cyl.origin.x), q_m(cyl.origin.z)
            p = f.point(0.5, 0.5)
            if is_cone:
                ha = cyl.half_angle
                ha = ha.m_as("radian") if hasattr(ha, "m_as") else float(ha)
                if abs(ha) > _HS_CONE_MAX_HALF_ANGLE:
                    continue
                r = math.hypot(q_m(p.x) - cx, q_m(p.z) - cz)
            else:
                r = q_m(cyl.radius)
            n = f.normal(0.5, 0.5)
            dot = float(n.x) * (q_m(p.x) - cx) + float(n.z) * (q_m(p.z) - cz)
            ext = face_extent(f)
            if ext is None:
                continue
            h = ext[1][1] - ext[0][1]
            angle = face_area_m2(f) / (r * h) if r > 0 and h > 0 else 0.0
            out.append({"cx": cx, "cz": cz, "r": r, "ylo": ext[0][1], "yhi": ext[1][1],
                        "concave": dot < 0, "angle": angle})
        except Exception:
            continue
    return out


def _detect_mount_holes(cyls, min_radius_m, concentric_tol_m=2e-4):
    """偵測鎖孔：原始 body 上所有挖孔（完整圓周的內凹 Y 向圓柱），簡化為貫穿的 Y 向直圓柱。

    1. 只看內凹、半徑 ≥ min_radius_m 的圓柱面；同 (中心, 半徑) 的分片面累加圓周角，
       ≥ 0.9·2π 才算孔（排除內圓角）。不論高度、盲孔/通孔、開口方向。
    2. 同軸者合併，孔徑取最小半徑（沉孔/倒角等細節捨棄，只留一支直圓柱）。
    3. clearance：同軸所有 Y 向圓柱的最大半徑，用於排除螺絲側面誤判為鰭片。
    4. screw_r：同軸外凸圓柱的最大半徑（與本體融合的螺絲/墊圈/彈簧），0 表示無螺絲。
    回傳 list[dict(cx, cz, radius, clearance, screw_r)]（公尺）。
    """
    # 以「同軸中心」分群（忽略半徑差異），累加該中心所有內凹 Y 圓柱分片的圓周角。
    # 沉孔/counterbore 的孔會被切成「大徑沉孔環 + 小徑孔喉」兩段不同半徑，各自可能都
    # 不足完整圓周；但同一中心累加後 ≥ 0.9·2π 即視為真實挖孔，孔徑取該中心最小半徑（孔喉）。
    centers = {}
    cell = concentric_tol_m * 1.01 if concentric_tol_m > 0 else 0.0
    grid = {}
    for c in cyls:
        gk = (math.floor(c["cx"] / cell), math.floor(c["cz"] / cell)) if cell > 0 else (c["cx"], c["cz"])
        grid.setdefault(gk, []).append(c)
        if not c["concave"] or c["r"] < min_radius_m:
            continue
        key = (round(c["cx"] / concentric_tol_m), round(c["cz"] / concentric_tol_m)) if concentric_tol_m > 0 else (c["cx"], c["cz"])
        g = centers.setdefault(key, {"cx": c["cx"], "cz": c["cz"], "angle": 0.0,
                                     "rmin": c["r"], "segs": []})
        g["angle"] += c["angle"]
        g["rmin"] = min(g["rmin"], c["r"])
        g["segs"].append(c)
    full = [g for g in centers.values() if g["angle"] >= 0.9 * 2 * math.pi]

    holes = [{"cx": g["cx"], "cz": g["cz"], "radius": g["rmin"]} for g in full]

    for h in holes:
        if cell > 0:
            hx, hz = math.floor(h["cx"] / cell), math.floor(h["cz"] / cell)
            coax = [
                c
                for dx in (-1, 0, 1)
                for dz in (-1, 0, 1)
                for c in grid.get((hx + dx, hz + dz), ())
                if abs(c["cx"] - h["cx"]) <= concentric_tol_m and abs(c["cz"] - h["cz"]) <= concentric_tol_m
            ]
        else:
            coax = [
                c for c in grid.get((h["cx"], h["cz"]), ())
                if c["cx"] == h["cx"] and c["cz"] == h["cz"]
            ]
        concave = [c for c in coax if c["concave"]]
        h["ylo"] = min(c["ylo"] for c in concave) if concave else 0.0
        h["yhi"] = max(c["yhi"] for c in concave) if concave else 0.0
        h["clearance"] = max([c["r"] for c in coax] + [h["radius"]])
        h["screw_r"] = max([c["r"] for c in coax if not c["concave"]] + [0.0])
    return holes


def _diag_corner_cylinders(cyls, bbox_lo, bbox_hi, concentric_tol_m=2e-4, near_corner_m=25e-3):
    """[診斷] 統計靠近四角的同軸 Y 圓柱群，回傳每群 (cx,cz,最小/最大半徑,總圓周角,是否完整圓周)。

    用於找出外側螺絲鎖孔為何未被 _detect_mount_holes 偵測（圓周角不足？半徑不符？外凸？）。
    """
    cx0, cz0 = (bbox_lo[0] + bbox_hi[0]) / 2.0, (bbox_lo[2] + bbox_hi[2]) / 2.0
    corners = [(bbox_lo[0], bbox_lo[2]), (bbox_hi[0], bbox_lo[2]),
               (bbox_hi[0], bbox_hi[2]), (bbox_lo[0], bbox_hi[2])]
    groups = {}
    for c in cyls:
        if not any(abs(c["cx"] - qx) <= near_corner_m and abs(c["cz"] - qz) <= near_corner_m
                   for qx, qz in corners):
            continue
        key = (round(c["cx"] / concentric_tol_m), round(c["cz"] / concentric_tol_m))
        g = groups.setdefault(key, {"cx": c["cx"], "cz": c["cz"], "rmin": c["r"], "rmax": c["r"],
                                    "ang_cc": 0.0, "ang_cx": 0.0})
        g["rmin"] = min(g["rmin"], c["r"])
        g["rmax"] = max(g["rmax"], c["r"])
        if c["concave"]:
            g["ang_cc"] += c["angle"]
        else:
            g["ang_cx"] += c["angle"]
    out = []
    for g in groups.values():
        g["radial"] = ((g["cx"] - cx0) ** 2 + (g["cz"] - cz0) ** 2) ** 0.5
        g["full"] = g["ang_cc"] >= 0.9 * 2 * math.pi
        out.append(g)
    # 內凹（孔壁）優先、再依徑向最外優先，方便診斷真實鎖孔分佈
    out.sort(key=lambda g: (-g["ang_cc"], -g["radial"]))
    return out


def _select_screw_holes(holes, bbox_lo, bbox_hi, hole_select="screw", outer_margin=0.6):
    """從所有偵測到的孔中挑出真正的「螺絲鎖孔」，排除內側定位點 (locating pin) 孔。

    - "all"：不過濾，保留所有孔（原始行為）。
    - "screw"（預設）：以角落分群取最外一孔為主，同角落兩孔徑向相近時以 screw_r / clearance 決勝。
    - "outer"：四象限角落分群，每群保留徑向最遠一孔，剔除明顯偏內孤立孔。
    """
    if not holes or hole_select == "all":
        return holes

    cx0 = (bbox_lo[0] + bbox_hi[0]) / 2.0
    cz0 = (bbox_lo[2] + bbox_hi[2]) / 2.0

    def _radius(h):
        return ((h["cx"] - cx0) ** 2 + (h["cz"] - cz0) ** 2) ** 0.5

    def _outer_by_corner(subset, use_screw_tiebreak=False):
        if len(subset) <= 1:
            return subset
        corner_tol = 3e-3  # 3mm：同角落兩孔徑向距離差在此內視為相近
        quads = {}  # (sign_x, sign_z) -> 該象限代表孔
        for h in subset:
            qx = 1 if (h["cx"] - cx0) >= 0 else -1
            qz = 1 if (h["cz"] - cz0) >= 0 else -1
            cur = quads.get((qx, qz))
            if cur is None:
                quads[(qx, qz)] = h
                continue
            dr = _radius(h) - _radius(cur)
            if dr > corner_tol:
                quads[(qx, qz)] = h          # 明顯更外 → 取代
            elif dr < -corner_tol:
                pass                          # 明顯更內 → 保留原本
            elif use_screw_tiebreak:
                hk = (h.get("screw_r", 0.0) > 0.0, h.get("clearance", h["radius"]), _radius(h))
                ck = (cur.get("screw_r", 0.0) > 0.0, cur.get("clearance", cur["radius"]), _radius(cur))
                if hk > ck:
                    quads[(qx, qz)] = h
            elif _radius(h) > _radius(cur):
                quads[(qx, qz)] = h
        picked = list(quads.values())
        r_max = max(_radius(h) for h in picked)
        if r_max > 1e-9:
            picked = [h for h in picked if _radius(h) >= outer_margin * r_max]
        keep = {id(h) for h in picked}
        return [h for h in holes if id(h) in keep]

    if hole_select == "outer":
        return _outer_by_corner(holes, use_screw_tiebreak=False)

    return _outer_by_corner(holes, use_screw_tiebreak=True)


def _hole_plate_span(planes, h):
    """鎖孔所在板材的 (下表面 y, 上表面 y)；找不到回傳 None。

    下表面 = 孔壁最低點以下、涵蓋孔中心的最高朝下平面；上表面 = 其上第一個涵蓋孔中心的朝上平面。
    不以孔壁最高點找上表面：孔上方常有同軸的彈簧座/螺頭沉孔，會把範圍誤拉到鰭片頂。
    """
    face_extent = _hs_resolve("_face_extent", _face_extent, _DEFAULT_FACE_EXTENT)

    def _covers(f):
        ext = face_extent(f)
        return ext is not None and ext[0][0] <= h["cx"] <= ext[1][0] and ext[0][2] <= h["cz"] <= ext[1][2]

    downs = [y for f, y, _a, up in planes if not up and y <= h["ylo"] + 1e-5 and _covers(f)]
    if not downs:
        return None
    yb = max(downs)
    ups = [y for f, y, _a, up in planes if up and y > yb + 1e-5 and _covers(f)]
    if not ups:
        return None
    return yb, min(ups)


def _simple_heatsink_boxes(planes, holes, rects, lo, hi, y_bot, y_root, contact_box=None, fin_box="largest"):
    """凸字形簡化的三個方塊（world 公尺，各為 (lo_xyz, hi_xyz) 或 None）：無階梯、無圓角。"""
    hole_plate_span = _hs_resolve("_hole_plate_span", _hole_plate_span, _DEFAULT_HOLE_PLATE_SPAN)
    face_extent = _hs_resolve("_face_extent", _face_extent, _DEFAULT_FACE_EXTENT)

    y_mid = y_root if y_root is not None else y_bot
    spans = [s for s in (hole_plate_span(planes, h) for h in holes) if s is not None]
    y_pb = min(s[0] for s in spans) if spans else y_bot
    if contact_box is not None:
        y_pb = contact_box[1][1]
    y_pb = min(max(y_pb, y_bot), y_mid)

    plate = ((lo[0], y_pb, lo[2]), (hi[0], y_mid, hi[2])) if y_mid - y_pb > 1e-5 else None

    if fin_box == "all":
        x0, x1 = min(r[0] for r in rects), max(r[1] for r in rects)
        z0, z1 = min(r[2] for r in rects), max(r[3] for r in rects)
        yt = max(r[4] for r in rects)
    else:
        x0, x1, z0, z1, yt = max(rects, key=lambda r: (r[1] - r[0]) * (r[3] - r[2]))
    top = ((x0, y_mid, z0), (x1, yt, z1)) if yt - y_mid > 1e-5 else None

    bottom = None
    if contact_box is not None:
        (cx0, cy0, cz0), (cx1, _cy1, cz1) = contact_box
        if y_pb - cy0 > 1e-5:
            bottom = ((cx0, cy0, cz0), (cx1, y_pb, cz1))
    elif y_pb - y_bot > 1e-5:
        faces = [(f, a) for f, y, a, up in planes if not up and abs(y - y_bot) <= _HS_EPS]
        a_max = max((a for _f, a in faces), default=0.0)
        exts = [e for e in (face_extent(f) for f, a in faces if a >= _HS_BOTTOM_AREA_RATIO * a_max) if e]
        if exts:
            bx0, bx1 = min(e[0][0] for e in exts), max(e[1][0] for e in exts)
            bz0, bz1 = min(e[0][2] for e in exts), max(e[1][2] for e in exts)
            if any(bx0 - h["radius"] < h["cx"] < bx1 + h["radius"] and bz0 - h["radius"] < h["cz"] < bz1 + h["radius"]
                   for h in holes):
                bx0, bx1, bz0, bz1 = max(bx0, x0), min(bx1, x1), max(bz0, z0), min(bz1, z1)
            if bx1 - bx0 > 1e-5 and bz1 - bz0 > 1e-5:
                bottom = ((bx0, y_bot, bz0), (bx1, y_pb, bz1))
    if plate is None and top is None and bottom is None:
        raise ValueError("無法建立凸字形簡化體（底板/上凸/下凸皆為空）")
    return {"plate": plate, "top": top, "bottom": bottom, "y_plate_bot": y_pb}


def _split_by_gap(own, support, ci, cap_tol):
    """將一個長度群的側壁依排列方向切成子群，回傳 list[(cross_lo, cross_hi, [own walls])]。"""
    pos = sorted([(w, True) for w in own] + [(w, False) for w in support], key=lambda t: t[0][1][ci])
    if len(pos) < 2:
        return [(pos[0][0][1][ci], pos[0][0][2][ci], [pos[0][0]])] if pos else []
    gaps = [pos[i + 1][0][1][ci] - pos[i][0][2][ci] for i in range(len(pos) - 1)]
    med = sorted(gaps)[len(gaps) // 2]
    limit = max(3.0 * med, cap_tol)
    segs, cur = [], [pos[0]]
    for g, t in zip(gaps, pos[1:]):
        if g > limit:
            segs.append(cur)
            cur = []
        cur.append(t)
    segs.append(cur)
    out = []
    for seg in segs:
        mine = [w for w, is_own in seg if is_own]
        if mine:
            out.append((min(w[1][ci] for w, _o in seg), max(w[2][ci] for w, _o in seg), mine))
    return out


def _fin_fill_rects(body, y_root, y_top, holes, bbox_lo, bbox_hi, group_tol_m=2e-4):
    """由鰭片側壁推算鰭片區的填實矩形：(list[(x0, x1, z0, z1, y_top_of_group)], 鰭片走向)（公尺）。"""
    vertical_walls = _hs_resolve("_vertical_walls", _vertical_walls, _DEFAULT_VERTICAL_WALLS)
    split_by_gap = _hs_resolve("_split_by_gap", _split_by_gap, _DEFAULT_SPLIT_BY_GAP)

    hole_grid = None
    hole_cell = 0.0
    if holes:
        max_hole_r = max(h["clearance"] + 5e-4 for h in holes)
        if max_hole_r > 0:
            hole_cell = max_hole_r * 1.01
            hole_grid = {}
            for h in holes:
                hk = (math.floor(h["cx"] / hole_cell), math.floor(h["cz"] / hole_cell))
                hole_grid.setdefault(hk, []).append(h)

    def _near_any_hole(mx, mz):
        if not holes:
            return False
        if hole_grid is None:
            return any(((mx - h["cx"]) ** 2 + (mz - h["cz"]) ** 2) ** 0.5 <= h["clearance"] + 5e-4 for h in holes)
        gx, gz = math.floor(mx / hole_cell), math.floor(mz / hole_cell)
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                for h in hole_grid.get((gx + dx, gz + dz), ()):
                    if ((mx - h["cx"]) ** 2 + (mz - h["cz"]) ** 2) ** 0.5 <= h["clearance"] + 5e-4:
                        return True
        return False

    walls = []
    for w in vertical_walls(body):
        axis, lo, hi, _area = w
        if lo[1] < y_root - 1e-5 or lo[1] > y_root + _HS_ROOT_FILLET_M:
            continue
        mx, mz = (lo[0] + hi[0]) / 2.0, (lo[2] + hi[2]) / 2.0
        if _near_any_hole(mx, mz):
            continue
        walls.append(w)
    if walls:
        h_max = max(w[2][1] - w[1][1] for w in walls)
        walls = [w for w in walls if w[2][1] - w[1][1] >= 0.5 * h_max]

    sides_x = [w for w in walls if w[0] == 0]
    sides_z = [w for w in walls if w[0] == 2]
    if not walls:
        return [(bbox_lo[0], bbox_hi[0], bbox_lo[2], bbox_hi[2], y_top)], "none"

    along_z = len(sides_x) >= len(sides_z)
    li, ci = (2, 0) if along_z else (0, 2)
    sides, caps = (sides_x, sides_z) if along_z else (sides_z, sides_x)

    by_len = []
    len_cell = group_tol_m * 1.01 if group_tol_m > 0 else 0.0
    len_grid = {}
    for w in sides:
        l0, l1 = w[1][li], w[2][li]
        if l1 - l0 < 1e-5:
            continue
        if len_cell > 0:
            k0, k1 = math.floor(l0 / len_cell), math.floor(l1 / len_cell)
            best_idx = None
            for d0 in (-1, 0, 1):
                for d1 in (-1, 0, 1):
                    for idx in len_grid.get((k0 + d0, k1 + d1), ()):
                        if best_idx is not None and idx >= best_idx:
                            continue
                        g = by_len[idx]
                        if abs(g[0] - l0) <= group_tol_m and abs(g[1] - l1) <= group_tol_m:
                            best_idx = idx
            if best_idx is not None:
                by_len[best_idx][2].append(w)
            else:
                idx = len(by_len)
                by_len.append([l0, l1, [w]])
                len_grid.setdefault((k0, k1), []).append(idx)
        else:
            idx = len_grid.get((l0, l1))
            if idx is not None:
                by_len[idx][2].append(w)
            else:
                idx = len(by_len)
                by_len.append([l0, l1, [w]])
                len_grid[(l0, l1)] = idx

    groups = []
    cap_tol = 2e-3
    n_len = len(by_len)
    if n_len:
        uniq_g1 = sorted({g[1] for g in by_len})
        tree_size = 1
        while tree_size < len(uniq_g1):
            tree_size <<= 1
        counts = [0] * (2 * tree_size)
        buckets = [[] for _ in range(tree_size)]

        def _tree_add(g1_val, gi):
            pos = bisect_left(uniq_g1, g1_val)
            buckets[pos].append(gi)
            node = tree_size + pos
            while node:
                counts[node] += 1
                node >>= 1

        def _tree_query_ge(min_g1):
            lo_pos = bisect_left(uniq_g1, min_g1)
            if lo_pos >= len(uniq_g1):
                return []
            matched = []
            stack = [(1, 0, tree_size)]
            while stack:
                node, nl, nr = stack.pop()
                if not counts[node] or nr <= lo_pos:
                    continue
                if node >= tree_size:
                    matched.extend(buckets[node - tree_size])
                    continue
                mid = (nl + nr) >> 1
                stack.append((node * 2 + 1, mid, nr))
                if lo_pos < mid:
                    stack.append((node * 2, nl, mid))
            return matched

        add_order = sorted(range(n_len), key=lambda gi: by_len[gi][0])
        query_order = sorted(range(n_len), key=lambda gi: by_len[gi][0])
        support_per_group = [[] for _ in range(n_len)]
        add_ptr = 0
        for qi in query_order:
            l0, l1, _ws = by_len[qi]
            max_g0 = l0 + group_tol_m
            while add_ptr < n_len and by_len[add_order[add_ptr]][0] <= max_g0:
                gi = add_order[add_ptr]
                _tree_add(by_len[gi][1], gi)
                add_ptr += 1
            sup_idxs = sorted(gi for gi in _tree_query_ge(l1 - group_tol_m)
                              if (by_len[gi][0], by_len[gi][1]) != (l0, l1))
            support_per_group[qi] = [w for gi in sup_idxs for w in by_len[gi][2]]

        for qi, (l0, l1, ws) in enumerate(by_len):
            for c0, c1, sub in split_by_gap(ws, support_per_group[qi], ci, cap_tol):
                groups.append([l0, l1, c0, c1, max(w[2][1] for w in sub)])

    if caps and groups:
        by_g0 = sorted((g[0], idx) for idx, g in enumerate(groups))
        g0_vals = [t[0] for t in by_g0]
        by_g1 = sorted((g[1], idx) for idx, g in enumerate(groups))
        g1_vals = [t[0] for t in by_g1]
        for _a, lo, hi, _area in caps:
            v = lo[li]
            cand_idxs = set()
            i0 = bisect_left(g0_vals, v - group_tol_m)
            i1 = bisect_right(g0_vals, v + group_tol_m)
            for k in range(i0, i1):
                cand_idxs.add(by_g0[k][1])
            j0 = bisect_left(g1_vals, v - group_tol_m)
            j1 = bisect_right(g1_vals, v + group_tol_m)
            for k in range(j0, j1):
                cand_idxs.add(by_g1[k][1])
            for idx in cand_idxs:
                g = groups[idx]
                if hi[ci] < g[2] - cap_tol or lo[ci] > g[3] + cap_tol:
                    continue
                g[2], g[3] = min(g[2], lo[ci]), max(g[3], hi[ci])

    groups = [g for g in groups if g[3] - g[2] >= 1e-5]

    bridges = []
    srt = sorted(groups, key=lambda g: g[0])
    srt_starts = [g[0] for g in srt]
    for i, a in enumerate(srt):
        max_gap_a = min(a[1] - a[0], 5e-3)
        j = bisect_right(srt_starts, a[1] + 1e-6, lo=i + 1)
        while j < len(srt):
            b = srt[j]
            gap = b[0] - a[1]
            if gap > max_gap_a:
                break
            if gap <= b[1] - b[0]:
                c0, c1 = max(a[2], b[2]), min(a[3], b[3])
                if c1 - c0 >= 1e-5:
                    bridges.append([a[1], b[0], c0, c1, min(a[4], b[4])])
                    break
            j += 1

    rects = []
    for l0, l1, c0, c1, y in groups + bridges:
        rects.append((c0, c1, l0, l1, y) if along_z else (l0, l1, c0, c1, y))
    if not rects:
        return [(bbox_lo[0], bbox_hi[0], bbox_lo[2], bbox_hi[2], y_top)], "none"
    return rects, ("Z" if along_z else "X")


_DEFAULT_Q_M = _q_m
_DEFAULT_FACE_EXTENT = _face_extent
_DEFAULT_FACE_AREA_M2 = _face_area_m2
_DEFAULT_VERTICAL_WALLS = _vertical_walls
_DEFAULT_LEVEL_AREAS = _level_areas
_DEFAULT_HOLE_PLATE_SPAN = _hole_plate_span
_DEFAULT_SPLIT_BY_GAP = _split_by_gap
