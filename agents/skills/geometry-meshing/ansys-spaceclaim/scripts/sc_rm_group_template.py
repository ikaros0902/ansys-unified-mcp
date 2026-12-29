# -*- coding: utf-8 -*-
"""
Generic SpaceClaim IronPython 2.7 template for RM hole-edge pairing and Named Selection grouping.

Notes:
- Pure ASCII only for IronPython 2.7 compatibility.
- Compatible with compiled ACT extensions (no execfile, __file__, or os.path.isfile).
- Detects shipped SpaceClaim API versions dynamically (V22 to V262).
- Operates on the active SpaceClaim selection or specified group prefix.
"""

import math
import clr


def get_spaceclaim_api():
    """Load the first available SpaceClaim Scripting API assembly."""
    versions = [
        "V262", "V261", "V26",
        "V252", "V251", "V25",
        "V242", "V241", "V24",
        "V232", "V231", "V23",
        "V22",
    ]
    for ver in versions:
        try:
            clr.AddReference("SpaceClaim.Api." + ver)
            clr.AddReference("SpaceClaim.Api." + ver + ".Scripting")
            import SpaceClaim.Api
            sc_api = getattr(SpaceClaim.Api, ver)
            clr.ImportExtensions(sc_api.Scripting.Extensions.DesignFaceExtensions)
            clr.ImportExtensions(sc_api.Scripting.Extensions.DesignEdgeExtensions)
            clr.ImportExtensions(sc_api.Scripting.Extensions.DesignBodyExtensions)
            clr.ImportExtensions(sc_api.Scripting.Extensions.ComponentExtensions)
            clr.ImportExtensions(sc_api.Scripting.Extensions.DocObjectExtensions)
            return sc_api
        except Exception:
            continue
    raise RuntimeError("No compatible SpaceClaim API version found (tried V22 to V262).")


def convert_edges_by_shape(sc, selection, shape_type):
    """Return an edge Selection containing only edges matching shape_type."""
    Selection = sc.Scripting.Selection.Selection
    EdgeSelection = sc.Scripting.Selection.EdgeSelection
    FaceSelection = sc.Scripting.Selection.FaceSelection
    if selection is None:
        return Selection.Empty()
    sel_type = selection.GetType()
    if sel_type not in (Selection, EdgeSelection, FaceSelection):
        return Selection.Empty()
    items = []
    for edge in selection.ConvertToEdges().Items:
        try:
            if edge.Shape.Geometry.GetType() == shape_type:
                items.append(edge)
        except Exception:
            continue
    return Selection.Create(items) if items else Selection.Empty()


def find_circle_edges(sc, selection, d_min, d_max, circle_mode=0, free_edge_only=True):
    """Find circular, NurbsCurve, and ProceduralCurve hole edges within [d_min, d_max].

    circle_mode:
        0 = full circle edges
        1 = half circle edges (~50% circumference)
        2 = arc smaller than half circle
    """
    Selection = sc.Scripting.Selection.Selection
    Gap = sc.Scripting.Helpers.Gap
    edges_sel = selection.ConvertToEdges()
    holes = []

    circles_sel = edges_sel.ConvertByShape(sc.Scripting.Selection.GeometryType.Circle)
    if circles_sel.Count > 0:
        filtered = circles_sel.FilterByRadius(d_min / 2.0, d_max / 2.0)
        for edge in filtered.Items:
            circ = 2.0 * math.pi * edge.Shape.Geometry.Radius
            length = edge.Shape.Length
            if circle_mode == 0 and length > circ * 0.999:
                holes.append(edge)
            elif circle_mode == 1 and 0.49 * circ < length < 0.51 * circ:
                holes.append(edge)
            elif circle_mode == 2 and length < 0.5 * circ:
                holes.append(edge)

    nurbs_sel = convert_edges_by_shape(sc, edges_sel, sc.Geometry.NurbsCurve)
    proc_sel = convert_edges_by_shape(sc, edges_sel, sc.Geometry.ProceduralCurve)
    curve_sel = nurbs_sel + proc_sel
    if curve_sel.Count > 0:
        for edge in curve_sel.Items:
            length = edge.Shape.Length
            pt1 = edge.Shape.StartPoint
            pt2 = edge.Shape.EndPoint
            chord = Gap.Create(pt1, pt2).Distance
            est_d = (length / math.pi) if chord == 0.0 else chord
            if d_min <= est_d <= d_max:
                if circle_mode == 0 and chord == 0.0:
                    holes.append(edge)
                elif circle_mode == 1 and length > 0.0 and abs(length - 0.5 * math.pi * est_d) / length < 0.01:
                    holes.append(edge)
                elif circle_mode == 2 and length < 0.5 * math.pi * est_d:
                    holes.append(edge)

    if free_edge_only:
        cleaned = []
        for edge in holes:
            try:
                if edge.Parent.Shape.Volume == 0.0 and edge.Faces.Count != 1:
                    continue
            except Exception:
                pass
            cleaned.append(edge)
        return cleaned
    return holes


def check_hierarchy_pairing(edge_a, edge_b, strategy):
    """Evaluate component hierarchy filter between two candidate edges."""
    try:
        comp_a = edge_a.Parent.Parent
        comp_b = edge_b.Parent.Parent
        if strategy == "within_component":
            return comp_a == comp_b
        return True
    except Exception:
        return True


def next_unique_group_name(sc, prefix, start_index):
    """Return the first unused Named Selection name matching '<prefix>_<index>'."""
    NamedSelection = sc.Scripting.Commands.NamedSelection
    try:
        groups = NamedSelection.GetGroups(sc.Scripting.Helpers.DocumentHelper.GetRootPart())
    except Exception:
        groups = NamedSelection.GetGroups()
    existing = set()
    for grp in groups:
        if not grp.IsDeleted and grp.Name.find(prefix) != -1:
            existing.add(grp.Name)
    idx = int(start_index)
    while True:
        candidate = "%s_%d" % (prefix, idx)
        if candidate not in existing:
            return candidate, idx + 1
        idx += 1


def create_rm_groups(
    diameter_min_mm=1.5,
    diameter_max_mm=8.0,
    dist_min_mm=0.0,
    dist_max_mm=15.0,
    axis_dist_max_mm=0.5,
    max_normal_deg=15.0,
    pairing_strategy="ignore_component",
    group_prefix="Scr_RM_grp",
    exclude_group_name="Scr_NOTGoConnections",
    all_group_name="Scr_RMgrp_ALL",
    start_index=1,
    enable_distance_tier=False,
    dist_tier1_mm=3.0,
    dist_tier2_mm=8.0,
):
    """Pair coaxial hole edges from the active SpaceClaim selection into Named Selections.

    Returns a dict summarizing created group count and total paired edges.
    """
    sc = get_spaceclaim_api()
    Selection = sc.Scripting.Selection.Selection
    MeasureHelper = sc.Scripting.Helpers.MeasureHelper
    NamedSelection = sc.Scripting.Commands.NamedSelection
    Gap = sc.Scripting.Helpers.Gap
    Point = sc.Geometry.Point
    Vector = sc.Geometry.Vector

    d_min = MM(diameter_min_mm)
    d_max = MM(diameter_max_mm)
    dist_min = MM(dist_min_mm)
    dist_max = MM(dist_max_mm)
    axis_dist_max = MM(axis_dist_max_mm)
    tier1 = MM(dist_tier1_mm)
    tier2 = MM(dist_tier2_mm)

    active_sel = Selection.GetActive()
    if active_sel.Count == 0:
        return {"created_groups": 0, "paired_edges": 0, "status": "empty_selection"}

    try:
        groups = NamedSelection.GetGroups(sc.Scripting.Helpers.DocumentHelper.GetRootPart())
    except Exception:
        groups = NamedSelection.GetGroups()

    excluded_edges = set()
    for grp in groups:
        if not grp.IsDeleted and grp.Name.find(exclude_group_name) != -1:
            for member in grp.Members:
                excluded_edges.add(member)
            break

    full_holes = find_circle_edges(sc, active_sel, d_min, d_max, circle_mode=0, free_edge_only=True)
    half_holes = find_circle_edges(sc, active_sel, d_min, d_max, circle_mode=1, free_edge_only=True)
    candidates = [e for e in (full_holes + half_holes) if e not in excluded_edges]

    if len(candidates) < 2:
        return {"created_groups": 0, "paired_edges": 0, "status": "insufficient_holes"}

    edge_sel_all = Selection.Create(candidates)
    visited = set()
    all_paired_edges = []
    created_groups = 0
    next_idx = int(start_index)

    for i in range(len(candidates) - 1):
        edge_a = candidates[i]
        visited.add(edge_a)
        pt1 = edge_a.Shape.StartPoint
        pt2 = edge_a.Shape.EndPoint
        if Gap.Create(pt1, pt2).Distance == 0.0:
            pt2 = edge_a.EvalMid().Point
        mid_a = Point.Create((pt1.X + pt2.X) * 0.5, (pt1.Y + pt2.Y) * 0.5, (pt1.Z + pt2.Z) * 0.5)
        rad_a = Gap.Create(pt1, mid_a).Distance
        search_r = ((rad_a * 3.0) ** 2 + dist_max ** 2) ** 0.5

        nearby = edge_sel_all.FilterByBoundingSphere(mid_a, search_r).Items
        normal_a = edge_a.Faces[0].GetFaceNormal(0, 0).UnitVector
        faces_a = set(edge_a.Faces)
        pair_edges = [edge_a]

        for edge_b in nearby:
            if edge_b in visited:
                continue
            if not check_hierarchy_pairing(edge_a, edge_b, pairing_strategy):
                continue
            if edge_a.Parent.Shape.Volume != 0.0 and edge_b.Parent.Shape.Volume != 0.0:
                if edge_a.Parent == edge_b.Parent:
                    continue
            if faces_a.intersection(set(edge_b.Faces)):
                continue

            sel_pair = Selection.Create(edge_a, edge_b)
            pair_dist = MeasureHelper.MinDistanceBetweenObjects(sel_pair).Distance
            if not (dist_min < pair_dist < dist_max):
                continue

            is_circle_pair = (
                edge_a.Shape.Geometry.GetType() == sc.Geometry.Circle
                and edge_b.Shape.Geometry.GetType() == sc.Geometry.Circle
            )
            if is_circle_pair:
                axis_dist = MeasureHelper.MinDistanceBetweenAxes(sel_pair).Distance
                dir_a = edge_a.Shape.Geometry.Axis.Direction
                dir_b = edge_b.Shape.Geometry.Axis.Direction
                if axis_dist >= axis_dist_max or not dir_a.IsParallel(dir_b):
                    continue
            else:
                pt4 = edge_b.Shape.StartPoint
                pt5 = edge_b.Shape.EndPoint
                if Gap.Create(pt4, pt5).Distance == 0.0:
                    pt5 = edge_b.EvalMid().Point
                mid_b = Point.Create((pt4.X + pt5.X) * 0.5, (pt4.Y + pt5.Y) * 0.5, (pt4.Z + pt5.Z) * 0.5)
                normal_b = edge_b.Faces[0].GetFaceNormal(0, 0).UnitVector
                dot_val = min(1.0, abs(Vector.Dot(normal_a, normal_b)))
                angle_deg = math.degrees(math.acos(dot_val))
                vec_ab = Gap.Create(mid_a, mid_b).GapVector
                axis_dist = Vector.Cross(vec_ab, normal_a).Magnitude
                if axis_dist >= axis_dist_max or angle_deg >= max_normal_deg:
                    continue

            pair_edges.append(edge_b)

        if len(pair_edges) > 1:
            base_prefix = group_prefix
            if enable_distance_tier:
                ref_dist = MeasureHelper.MinDistanceBetweenObjects(
                    Selection.Create(pair_edges[0], pair_edges[1])
                ).Distance
                if ref_dist <= tier1:
                    base_prefix = group_prefix + "_Near"
                elif ref_dist <= tier2:
                    base_prefix = group_prefix + "_Medium"
                else:
                    base_prefix = group_prefix + "_Far"

            grp_name, next_idx = next_unique_group_name(sc, base_prefix, next_idx)
            Selection.Create(pair_edges).CreateAGroup(grp_name)
            created_groups += 1
            for item in pair_edges:
                if item not in all_paired_edges:
                    all_paired_edges.append(item)

    if all_paired_edges and all_group_name:
        try:
            NamedSelection.Delete(all_group_name)
        except Exception:
            pass
        Selection.Create(all_paired_edges).CreateAGroup(all_group_name)

    return {
        "created_groups": created_groups,
        "paired_edges": len(all_paired_edges),
        "status": "ok",
    }
