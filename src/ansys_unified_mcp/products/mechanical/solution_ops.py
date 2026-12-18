"""ANSYS Mechanical 求解、結果場評估與模型診斷模組 (Solution & Post-processing Operations).

提供求解執行、狀態查詢、變形/應力/反力後處理、報告生成、質點簡化 (Point Mass)、
樹狀結構診斷 (Model Tree Hierarchy)、BOM 材料批量指派與群組接頭自動化生成。
依循 Clean-Room 架構，所有操作均向 api 委派，內嵌腳本維持純 ASCII 英文。
"""

from __future__ import annotations

import json
import re
from typing import Optional

from ansys_unified_mcp.products.mechanical import api
from ansys_unified_mcp.products.mechanical.postprocess_ops import (
    _build_pm_script as _build_pm_script,
    _extract_json as _extract_json,
    assign_materials_from_bom as assign_materials_from_bom,
    capture_screenshot as capture_screenshot,
    convert_part_to_point_mass as convert_part_to_point_mass,
    convert_prefix_to_point_mass as convert_prefix_to_point_mass,
    generate_report as generate_report,
)
from ansys_unified_mcp.shared import structured_envelope

_SOLVED_STATUS_NAMES = frozenset({"done", "solved"})


def solve_analysis(analysis_index: int = 0, timeout_seconds: Optional[float] = 3600.0) -> dict:
    """執行指定分析系統之求解 (Solve)，並檢核 Solution.Status 是否為已完成狀態。"""
    err = api._check_connection()
    if err:
        return err
    script = (
        "import json\n"
        "analysis = ExtAPI.DataModel.Project.Model.Analyses[" + str(analysis_index) + "]\n"
        "analysis.Solution.Solve(True)\n"
        "_sol_status = str(analysis.Solution.Status)\n"
        'print(json.dumps({"ok": True, "solution_status": _sol_status, "message": "Solve complete. Status: " + _sol_status}))\n'
    )
    result = api._run(script, timeout=timeout_seconds)
    if not result or not result.strip():
        return structured_envelope(
            False,
            verified=False,
            error="Solve failed: empty output",
            message=result,
        )
    if api._is_error_output(result):
        return structured_envelope(
            False,
            verified=False,
            error=f"Solve failed: {result[:200]}",
            message=result,
        )

    sol_status = ""
    msg = result
    try:
        parsed_json = json.loads(result.strip())
    except Exception:
        parsed_json = None

    if isinstance(parsed_json, dict):
        if parsed_json.get("ok") is False or "error" in parsed_json:
            return api._normalize_dict_envelope({**parsed_json, "verified": False})
        sol_status = str(parsed_json.get("solution_status") or "")
        msg = str(parsed_json.get("message") or result)
    else:
        if "solve complete" not in result.lower():
            return structured_envelope(
                False,
                verified=False,
                error=f"Solve failed: {result[:200]}",
                message=result,
            )
        match = re.search(r"status\s*:\s*([A-Za-z0-9_.]+)", result, re.IGNORECASE)
        if match:
            sol_status = match.group(1)

    status_tail = sol_status.strip().rsplit(".", 1)[-1].lower()
    if status_tail not in _SOLVED_STATUS_NAMES or "failed" in result.lower():
        return structured_envelope(
            False,
            verified=False,
            solution_status=sol_status or None,
            error=f"Solve incomplete or failed (Solution.Status={sol_status!r}): {msg[:200]}",
            message=msg,
        )
    return structured_envelope(
        True,
        verified=True,
        solution_status=sol_status,
        message=msg,
    )


def get_solve_status(analysis_index: int = 0) -> dict:
    """獲取指定分析系統之求解狀態 (Solve Status)。"""
    err = api._check_connection()
    if err:
        return err
    script = (
        "import json\n"
        "analysis = ExtAPI.DataModel.Project.Model.Analyses[" + str(analysis_index) + "]\n"
        'print(json.dumps({"status": str(analysis.Solution.Status), "name": str(analysis.Name), "type": str(analysis.AnalysisType)}))\n'
    )
    result = api._run(script)
    try:
        return api._normalize_dict_envelope({"ok": True, **json.loads(result)})
    except Exception:
        return api._parse_mechanical_output(result)


def add_total_deformation_all_modes(num_modes: int = 6, analysis_index: int = 0) -> dict:
    """在模態分析中為前 N 階模態批次加入總變形結果 (Total Deformation)。"""
    err = api._check_connection()
    if err:
        return err
    script = (
        "solution = ExtAPI.DataModel.Project.Model.Analyses[" + str(analysis_index) + "].Solution\n"
        "for i in range(1, " + str(num_modes + 1) + "):\n"
        "    td = solution.AddTotalDeformation()\n"
        "    td.Mode = i\n"
        "solution.EvaluateAllResults()\n"
        'print("Total Deformation added for ' + str(num_modes) + ' modes.")\n'
    )
    result = api._run(script)
    if not result or not result.strip():
        return structured_envelope(False, verified=False, error="Failed to add deformation: empty output", raw_output=result)
    if api._is_error_output(result):
        return structured_envelope(False, verified=False, error=f"Failed to add deformation: {result[:200]}", raw_output=result)
    if "total deformation added" not in result.lower():
        return structured_envelope(False, verified=False, error=f"Failed to add deformation: {result[:200]}", raw_output=result)
    return structured_envelope(True, verified=True, message=result)


def add_total_deformation(mode: int = 0, analysis_index: int = 0) -> dict:
    """加入總變形結果項目 (Total Deformation)，支援靜態分析與指定階數模態。"""
    err = api._check_connection()
    if err:
        return err
    mode_line = ("    td.Mode = " + str(mode) + "\n") if mode > 0 else ""
    script = (
        "solution = ExtAPI.DataModel.Project.Model.Analyses[" + str(analysis_index) + "].Solution\n"
        "td = solution.AddTotalDeformation()\n" + mode_line + "solution.EvaluateAllResults()\n"
        'print("Total Deformation added. Max: " + str(td.Maximum))\n'
    )
    result = api._run(script)
    if not result or not result.strip():
        return structured_envelope(False, verified=False, error="Failed to add deformation: empty output", raw_output=result)
    if api._is_error_output(result):
        return structured_envelope(False, verified=False, error=f"Failed to add deformation: {result[:200]}", raw_output=result)
    if "total deformation added" not in result.lower():
        return structured_envelope(False, verified=False, error=f"Failed to add deformation: {result[:200]}", raw_output=result)
    return structured_envelope(True, verified=True, message=result)


def get_modal_frequencies(analysis_index: int = 0) -> dict:
    """提取模態分析中所有階數的固有頻率 (Natural Frequencies, 單位: Hz)。"""
    err = api._check_connection()
    if err:
        return err
    script = (
        "import json\n"
        "solution = ExtAPI.DataModel.Project.Model.Analyses[" + str(analysis_index) + "].Solution\n"
        "frequencies = []\n"
        "for r in solution.Children:\n"
        '    if "TotalDeformation" in str(r.GetType().Name):\n'
        "        try:\n"
        '            frequencies.append({"mode": int(r.Mode), "frequency_hz": float(str(r.ReportedFrequency).split()[0])})\n'
        "        except:\n"
        "            pass\n"
        'frequencies.sort(key=lambda x: x["mode"])\n'
        'print(json.dumps({"frequencies": frequencies}))\n'
    )
    result = api._run(script)
    try:
        return api._normalize_dict_envelope({"ok": True, **json.loads(result)})
    except Exception:
        return api._parse_mechanical_output(result)


def add_equivalent_stress(named_selection: str = "", analysis_index: int = 0) -> dict:
    """加入等效應力 (von Mises Stress) 結果，可選指定具名選擇作用範圍。"""
    err = api._check_connection()
    if err:
        return err
    scope_lines = ""
    if named_selection:
        safe_ns = api._esc(named_selection)
        scope_lines = '_NS_NAME = "' + safe_ns + '"\n' + api._NS_LOOKUP + "if _ns: _r.Location = _ns\n"
    result = api._run(
        "import json\n"
        "_solution = ExtAPI.DataModel.Project.Model.Analyses["
        + str(analysis_index)
        + "].Solution\n"
        "_r = _solution.AddEquivalentStress()\n" + scope_lines + "_solution.EvaluateAllResults()\n"
        'print(json.dumps({"ok": True, "max": str(_r.Maximum), "min": str(_r.Minimum)}))\n'
    )
    try:
        return json.loads(result)
    except Exception:
        return api._parse_mechanical_output(result)


def add_directional_deformation(
    axis: str = "Y", named_selection: str = "", analysis_index: int = 0
) -> dict:
    """加入方向變形 (Directional Deformation) 結果 (X/Y/Z 軸)。"""
    err = api._check_connection()
    if err:
        return err
    axis_map = {
        "X": "NormalOrientationType.XAxis",
        "Y": "NormalOrientationType.YAxis",
        "Z": "NormalOrientationType.ZAxis",
    }
    axis_key = axis.upper() if axis.upper() in axis_map else "Y"
    axis_enum = axis_map[axis_key]
    scope_lines = ""
    if named_selection:
        safe_ns = api._esc(named_selection)
        scope_lines = '_NS_NAME = "' + safe_ns + '"\n' + api._NS_LOOKUP + "if _ns: _r.Location = _ns\n"
    result = api._run(
        "import json\n"
        "_solution = ExtAPI.DataModel.Project.Model.Analyses["
        + str(analysis_index)
        + "].Solution\n"
        "_r = _solution.AddDirectionalDeformation()\n"
        "_r.NormalOrientation = "
        + axis_enum
        + "\n"
        + scope_lines
        + "_solution.EvaluateAllResults()\n"
        'print(json.dumps({"ok": True, "axis": "'
        + axis_key
        + '", "max": str(_r.Maximum), "min": str(_r.Minimum)}))\n'
    )
    try:
        return json.loads(result)
    except Exception:
        return api._parse_mechanical_output(result)


def add_principal_stress(which: str = "max", analysis_index: int = 0) -> dict:
    """加入主應力 (Principal Stress) 結果 (max, mid, min)。"""
    err = api._check_connection()
    if err:
        return err
    method_map = {
        "max": "AddMaximumPrincipalStress",
        "mid": "AddMiddlePrincipalStress",
        "min": "AddMinimumPrincipalStress",
    }
    method = method_map.get(which.lower(), "AddMaximumPrincipalStress")
    result = api._run(
        "import json\n"
        "_solution = ExtAPI.DataModel.Project.Model.Analyses["
        + str(analysis_index)
        + "].Solution\n"
        "_r = _solution." + method + "()\n"
        "_solution.EvaluateAllResults()\n"
        'print(json.dumps({"ok": True, "type": "'
        + api._esc(which)
        + ' principal", "max": str(_r.Maximum), "min": str(_r.Minimum)}))\n'
    )
    try:
        return json.loads(result)
    except Exception:
        return api._parse_mechanical_output(result)


def add_stress_tool(analysis_index: int = 0) -> dict:
    """加入應力工具 (Stress Tool, 計算結構安全係數與應力比)。"""
    err = api._check_connection()
    if err:
        return err
    result = api._run(
        "import json\n"
        "_solution = ExtAPI.DataModel.Project.Model.Analyses["
        + str(analysis_index)
        + "].Solution\n"
        "_st = _solution.AddStressTool()\n"
        "_solution.EvaluateAllResults()\n"
        'print(json.dumps({"ok": True, "message": "Stress Tool added and evaluated"}))\n'
    )
    try:
        return json.loads(result)
    except Exception:
        return api._parse_mechanical_output(result)


def add_reaction_force(named_selection: str, analysis_index: int = 0) -> dict:
    """在指定具名選擇邊界處加入反力探針 (Force Reaction Probe)。"""
    err = api._check_connection()
    if err:
        return err
    result = api._run(
        "import json\n"
        '_NS_NAME = "' + api._esc(named_selection) + '"\n' + api._NS_LOOKUP + "if _ns is None:\n"
        '    print(json.dumps({"ok": False, "error": "Named selection not found"}))\n'
        "else:\n"
        "    _solution = ExtAPI.DataModel.Project.Model.Analyses["
        + str(analysis_index)
        + "].Solution\n"
        "    _r = _solution.AddForceReaction()\n"
        "    _r.Location = _ns\n"
        "    _solution.EvaluateAllResults()\n"
        '    print(json.dumps({"ok": True, "x": str(_r.XAxis), "y": str(_r.YAxis), "z": str(_r.ZAxis), "total": str(_r.Total)}))\n'
    )
    try:
        return json.loads(result)
    except Exception:
        return api._parse_mechanical_output(result)


def get_model_tree_hierarchy(max_depth: int = 5) -> dict:
    """遞迴遍歷 Mechanical DataModel 樹狀階層結構，提取各節點名稱、類別、抑制狀態與健全度。"""
    err = api._check_connection()
    if err:
        return err

    script = f"""
import json

def get_node_category(node):
    try:
        return str(node.DataModelObjectCategory)
    except:
        return str(node.GetType())

def get_node_state(node):
    try:
        return str(node.ObjectState)
    except:
        return "Unknown"

def get_node_suppression(node):
    try:
        return bool(node.Suppressed)
    except:
        return False

def traverse_tree(node, current_depth, max_d):
    node_data = {{
        "name": str(node.Name),
        "category": get_node_category(node),
        "state": get_node_state(node),
        "suppressed": get_node_suppression(node),
        "children": []
    }}
    if current_depth < max_d:
        try:
            for child in node.Children:
                node_data["children"].append(traverse_tree(child, current_depth + 1, max_d))
        except:
            pass
    return node_data

model = ExtAPI.DataModel.Project.Model
if model is None:
    print(json.dumps({{"ok": False, "error": "No active Model found"}}))
else:
    tree = traverse_tree(model, 1, {max_depth})
    print(json.dumps({{"ok": True, "tree": tree}}))
"""
    raw = api._run(script)
    return api._parse_mechanical_output(raw)


def create_joints_from_groups(connection_type: str = "Fixed", group_prefix: str = "Joint_") -> dict:
    """自動為成對的具名選擇群組生成 Mechanical Joint 接頭連接。"""
    err = api._check_connection()
    if err:
        return err

    script = f"""
import json

prefix = {json.dumps(group_prefix)}
j_type = {json.dumps(connection_type)}

model = ExtAPI.DataModel.Project.Model
connections = model.Connections
all_ns = model.GetChildren(DataModelObjectCategory.NamedSelection, True)

matched_ns = [ns for ns in all_ns if ns.Name.startswith(prefix)]
created_joints = []

# Pair by base name or adjacent pairs
pairs = []
for i in range(0, len(matched_ns) - 1, 2):
    pairs.append((matched_ns[i], matched_ns[i+1]))

for ref_ns, mob_ns in pairs:
    try:
        joint = connections.AddJoint()
        joint.Name = "AutoJoint_" + ref_ns.Name.replace(prefix, "")
        joint.ConnectionType = getattr(JointScopingType, "BodyToBody", joint.ConnectionType)
        joint.SourceLocation = ref_ns
        joint.TargetLocation = mob_ns
        created_joints.append(joint.Name)
    except Exception as exc:
        pass

result = {{
    "ok": True,
    "created_count": len(created_joints),
    "created_joints": created_joints,
    "scanned_groups": len(matched_ns)
}}
print(json.dumps(result))
"""
    raw = api._run(script)
    return api._parse_mechanical_output(raw)
