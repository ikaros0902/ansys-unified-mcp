"""ANSYS Mechanical 邊界條件與負載管理模組 (Boundary & Load Operations).

提供固定支承、摩擦支承、位移、遠端位移、重力、集中力、壓力與彎矩等邊界條件之施加與查詢。
依循 Clean-Room 架構，所有操作均向 api._check_connection 與 api._run 委派，
內嵌 IronPython 腳本遵循全 ASCII 規範。
"""

from __future__ import annotations

import json
from typing import Optional

from ansys_unified_mcp.products.mechanical import api

_NS_VALIDATE = (
    "if _ns is None:\n"
    '    print(json.dumps({"ok": False, "verified": False, "partial_failure": False, "error": "Named selection not found: " + _NS_NAME}))\n'
    "else:\n"
    "    _ns_loc = getattr(_ns, 'Location', None)\n"
    "    _ns_ids = getattr(_ns_loc, 'Ids', None) if _ns_loc is not None else None\n"
    "    try:\n"
    "        _ns_count = int(_ns_ids.Count) if hasattr(_ns_ids, 'Count') else (len(_ns_ids) if _ns_ids is not None else 0)\n"
    "    except Exception:\n"
    "        _ns_count = 0\n"
    "    if _ns_count <= 0:\n"
    '        print(json.dumps({"ok": False, "verified": False, "partial_failure": False, "entity_count": 0, "error": "Named selection is empty (0 scoped entities): " + _NS_NAME}))\n'
    "    else:\n"
)


def _build_ns_bc_script(named_selection: str, body_lines: list[str]) -> str:
    """組合具名選擇查詢與 Ids.Count > 0 前檢的純 ASCII IronPython 腳本。"""
    safe_ns = api._esc(named_selection)
    indented = "\n".join("        " + line for line in body_lines)
    return (
        "import json\n"
        '_NS_NAME = "' + safe_ns + '"\n'
        + api._NS_LOOKUP
        + _NS_VALIDATE
        + indented
        + "\n"
    )


def _parse_bc_result(result: str) -> dict:
    """解析邊界條件腳本輸出並標準化信封欄位 (ok, verified, partial_failure)。"""
    try:
        data = json.loads(result)
        if isinstance(data, dict):
            return api._normalize_dict_envelope(data)
    except Exception:
        pass
    return api._parse_mechanical_output(result)


def add_fixed_support(named_selection: str, analysis_index: int = 0) -> dict:
    """為指定具名選擇 (Named Selection) 施加固定支承 (Fixed Support)。"""
    err = api._check_connection()
    if err:
        return err
    script = _build_ns_bc_script(
        named_selection,
        [
            "_analysis = ExtAPI.DataModel.Project.Model.Analyses[" + str(analysis_index) + "]",
            "_bc = _analysis.AddFixedSupport()",
            "_bc.Location = _ns",
            'print(json.dumps({"ok": True, "verified": True, "partial_failure": False, "entity_count": _ns_count, "message": "Fixed Support added"}))',
        ],
    )
    return _parse_bc_result(api._run(script))


def add_force(
    named_selection: str,
    fx_n: float = 0.0,
    fy_n: float = 0.0,
    fz_n: float = 0.0,
    analysis_index: int = 0,
) -> dict:
    """為指定具名選擇施加三維分量集中力 (Force, 單位: N)。"""
    err = api._check_connection()
    if err:
        return err
    script = _build_ns_bc_script(
        named_selection,
        [
            "_analysis = ExtAPI.DataModel.Project.Model.Analyses[" + str(analysis_index) + "]",
            "_bc = _analysis.AddForce()",
            "_bc.Location = _ns",
            "_bc.DefineBy = LoadDefineBy.Components",
            "_bc.XComponent.Output.SetDiscreteValue(0, Quantity(" + str(fx_n) + ', "N"))',
            "_bc.YComponent.Output.SetDiscreteValue(0, Quantity(" + str(fy_n) + ', "N"))',
            "_bc.ZComponent.Output.SetDiscreteValue(0, Quantity(" + str(fz_n) + ', "N"))',
            'print(json.dumps({"ok": True, "verified": True, "partial_failure": False, "entity_count": _ns_count, "message": "Force added"}))',
        ],
    )
    return _parse_bc_result(api._run(script))


def add_pressure(named_selection: str, magnitude_pa: float, analysis_index: int = 0) -> dict:
    """為指定具名選擇施加均勻表面壓力 (Pressure, 單位: Pa)。"""
    err = api._check_connection()
    if err:
        return err
    script = _build_ns_bc_script(
        named_selection,
        [
            "_analysis = ExtAPI.DataModel.Project.Model.Analyses[" + str(analysis_index) + "]",
            "_bc = _analysis.AddPressure()",
            "_bc.Location = _ns",
            "_bc.Magnitude.Output.SetDiscreteValue(0, Quantity(" + str(magnitude_pa) + ', "Pa"))',
            'print(json.dumps({"ok": True, "verified": True, "partial_failure": False, "entity_count": _ns_count, "message": "Pressure added"}))',
        ],
    )
    return _parse_bc_result(api._run(script))


def list_boundary_conditions(analysis_index: int = 0) -> dict:
    """列出指定分析系統中所有已定義的邊界條件與負載物件。"""
    err = api._check_connection()
    if err:
        return err
    script = (
        "import json\n"
        "analysis = ExtAPI.DataModel.Project.Model.Analyses[" + str(analysis_index) + "]\n"
        'bcs = [{"name": str(c.Name), "type": str(c.GetType().Name)} for c in analysis.Children]\n'
        'print(json.dumps({"boundary_conditions": bcs}))\n'
    )
    return _parse_bc_result(api._run(script))


def add_frictionless_support(named_selection: str, analysis_index: int = 0) -> dict:
    """為指定具名選擇施加無摩擦支承 (Frictionless Support)。"""
    err = api._check_connection()
    if err:
        return err
    script = _build_ns_bc_script(
        named_selection,
        [
            "_bc = ExtAPI.DataModel.Project.Model.Analyses[" + str(analysis_index) + "].AddFrictionlessSupport()",
            "_bc.Location = _ns",
            'print(json.dumps({"ok": True, "verified": True, "partial_failure": False, "entity_count": _ns_count, "message": "Frictionless Support added"}))',
        ],
    )
    return _parse_bc_result(api._run(script))


def add_displacement(
    named_selection: str,
    x_mm: float | None = None,
    y_mm: float | None = None,
    z_mm: float | None = None,
    analysis_index: int = 0,
) -> dict:
    """為指定具名選擇施加位移約束 (Displacement, 單位: mm, None 代表自由度不約束)。"""
    err = api._check_connection()
    if err:
        return err

    def comp_line(comp: str, val: float | None) -> str | None:
        if val is None:
            return None
        return (
            "_bc."
            + comp
            + "Component.Output.SetDiscreteValue(0, Quantity("
            + str(val / 1000.0)
            + ', "m"))'
        )

    lines = [
        "_bc = ExtAPI.DataModel.Project.Model.Analyses[" + str(analysis_index) + "].AddDisplacement()",
        "_bc.Location = _ns",
        "_bc.DefineBy = LoadDefineBy.Components",
    ]
    for comp, val in (("X", x_mm), ("Y", y_mm), ("Z", z_mm)):
        cl = comp_line(comp, val)
        if cl:
            lines.append(cl)
    lines.append(
        'print(json.dumps({"ok": True, "verified": True, "partial_failure": False, "entity_count": _ns_count, "message": "Displacement added"}))'
    )
    return _parse_bc_result(api._run(_build_ns_bc_script(named_selection, lines)))


def add_remote_displacement(
    named_selection: str,
    x_mm: float | None = None,
    y_mm: float | None = None,
    z_mm: float | None = None,
    rot_x_deg: float | None = None,
    rot_y_deg: float | None = None,
    rot_z_deg: float | None = None,
    analysis_index: int = 0,
) -> dict:
    """為指定具名選擇施加遠端位移與旋轉角約束 (Remote Displacement)。"""
    err = api._check_connection()
    if err:
        return err

    def trans_line(comp: str, val: float | None) -> str | None:
        if val is None:
            return None
        return (
            "_bc."
            + comp
            + "Component.Output.SetDiscreteValue(0, Quantity("
            + str(val / 1000.0)
            + ', "m"))'
        )

    def rot_line(comp: str, val: float | None) -> str | None:
        if val is None:
            return None
        return (
            "_bc."
            + comp
            + "Rotation.Output.SetDiscreteValue(0, Quantity("
            + str(val)
            + ', "deg"))'
        )

    lines = [
        "_bc = ExtAPI.DataModel.Project.Model.Analyses[" + str(analysis_index) + "].AddRemoteDisplacement()",
        "_bc.Location = _ns",
    ]
    for comp, val in (("X", x_mm), ("Y", y_mm), ("Z", z_mm)):
        tl = trans_line(comp, val)
        if tl:
            lines.append(tl)
    for comp, val in (("X", rot_x_deg), ("Y", rot_y_deg), ("Z", rot_z_deg)):
        rl = rot_line(comp, val)
        if rl:
            lines.append(rl)
    lines.append(
        'print(json.dumps({"ok": True, "verified": True, "partial_failure": False, "entity_count": _ns_count, "message": "Remote Displacement added"}))'
    )
    return _parse_bc_result(api._run(_build_ns_bc_script(named_selection, lines)))


def add_standard_gravity(
    analysis_index: int = 0,
    x_component: float = 0.0,
    y_component: float = -1.0,
    z_component: float = 0.0,
) -> dict:
    """為分析系統施加標準地球重力 (Standard Earth Gravity, 預設方向 -Y 向量)。"""
    err = api._check_connection()
    if err:
        return err
    result = api._run(
        "import json\n"
        "_grav = ExtAPI.DataModel.Project.Model.Analyses["
        + str(analysis_index)
        + "].AddStandardEarthGravity()\n"
        "_grav.DefineBy = LoadDefineBy.Components\n"
        "_grav.XComponent.Output.SetDiscreteValue(0, Quantity("
        + str(x_component * 9.80665)
        + ', "m s^-2"))\n'
        "_grav.YComponent.Output.SetDiscreteValue(0, Quantity("
        + str(y_component * 9.80665)
        + ', "m s^-2"))\n'
        "_grav.ZComponent.Output.SetDiscreteValue(0, Quantity("
        + str(z_component * 9.80665)
        + ', "m s^-2"))\n'
        'print(json.dumps({"ok": True, "verified": True, "partial_failure": False, "message": "Standard Earth Gravity added"}))\n'
    )
    return _parse_bc_result(result)


def add_remote_force(
    named_selection: str,
    fx_n: float = 0.0,
    fy_n: float = 0.0,
    fz_n: float = 0.0,
    analysis_index: int = 0,
) -> dict:
    """為指定具名選擇施加遠端集中力 (Remote Force, 單位: N)。"""
    err = api._check_connection()
    if err:
        return err
    script = _build_ns_bc_script(
        named_selection,
        [
            "_bc = ExtAPI.DataModel.Project.Model.Analyses[" + str(analysis_index) + "].AddRemoteForce()",
            "_bc.Location = _ns",
            "_bc.DefineBy = LoadDefineBy.Components",
            "_bc.XComponent.Output.SetDiscreteValue(0, Quantity(" + str(fx_n) + ', "N"))',
            "_bc.YComponent.Output.SetDiscreteValue(0, Quantity(" + str(fy_n) + ', "N"))',
            "_bc.ZComponent.Output.SetDiscreteValue(0, Quantity(" + str(fz_n) + ', "N"))',
            'print(json.dumps({"ok": True, "verified": True, "partial_failure": False, "entity_count": _ns_count, "message": "Remote Force added"}))',
        ],
    )
    return _parse_bc_result(api._run(script))


def add_moment(
    named_selection: str,
    mx_nm: float = 0.0,
    my_nm: float = 0.0,
    mz_nm: float = 0.0,
    analysis_index: int = 0,
) -> dict:
    """為指定具名選擇施加三維分量彎矩 (Moment, 單位: N·m)。"""
    err = api._check_connection()
    if err:
        return err
    script = _build_ns_bc_script(
        named_selection,
        [
            "_bc = ExtAPI.DataModel.Project.Model.Analyses[" + str(analysis_index) + "].AddMoment()",
            "_bc.Location = _ns",
            "_bc.DefineBy = LoadDefineBy.Components",
            "_bc.XComponent.Output.SetDiscreteValue(0, Quantity(" + str(mx_nm) + ', "N m"))',
            "_bc.YComponent.Output.SetDiscreteValue(0, Quantity(" + str(my_nm) + ', "N m"))',
            "_bc.ZComponent.Output.SetDiscreteValue(0, Quantity(" + str(mz_nm) + ', "N m"))',
            'print(json.dumps({"ok": True, "verified": True, "partial_failure": False, "entity_count": _ns_count, "message": "Moment added"}))',
        ],
    )
    return _parse_bc_result(api._run(script))
