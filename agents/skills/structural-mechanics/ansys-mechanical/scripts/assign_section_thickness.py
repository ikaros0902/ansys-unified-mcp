# -*- coding: utf-8 -*-
"""
assign_section_thickness.py
Universal shell thickness / section property assignment utility.

Switches between two paths based on analysis_type:
  - "static" / "thermal" / "modal": Mechanical implicit API (Body.Thickness)
  - "lsdyna_explicit": Emit *SECTION_SHELL / *SECTION_SOLID keyword cards

This script uses `from __future__ import annotations`, `dataclasses`, and type
hints, requiring CPython 3.7+ via PyMechanical gRPC. Do NOT paste directly
into the ACT Script Editor (IronPython 2.7), which will raise SyntaxError.
For IronPython 2.7, strip type hints and dataclasses and use plain functions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable


# Supported analysis type constants
ANALYSIS_TYPES_IMPLICIT = ("static", "thermal", "modal")
ANALYSIS_TYPE_EXPLICIT = "lsdyna_explicit"


@dataclass
class SectionAssignmentResult:
    """Structured result for objective caller verification."""

    analysis_type: str
    assigned_shell: int = 0
    assigned_solid: int = 0
    skipped_suppressed: int = 0
    skipped_unknown_type: int = 0
    explicit_cards: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "analysis_type": self.analysis_type,
            "assigned_shell": self.assigned_shell,
            "assigned_solid": self.assigned_solid,
            "skipped_suppressed": self.skipped_suppressed,
            "skipped_unknown_type": self.skipped_unknown_type,
            "explicit_card_count": len(self.explicit_cards),
        }


def _iter_active_bodies(model: Any) -> Iterable[Any]:
    """
    Iterate all bodies in the model.
    DataModelObjectCategory is imported from the active ACT / PyMechanical environment.
    """
    from Ansys.Mechanical.DataModel.Enums import DataModelObjectCategory  # type: ignore

    bodies = model.Geometry.GetChildren(DataModelObjectCategory.Body, True)
    for body in bodies:
        yield body


def assign_section_thickness(
    model: Any,
    analysis_type: str,
    shell_thickness_mm: float = 0.8,
    solid_mesh_form: str = "tet",
) -> SectionAssignmentResult:
    """
    Unified entry point: dispatch implicit or explicit path by analysis_type.

    Args:
        model: Mechanical Model object (ACT Model or PyMechanical app.DataModel.Project.Model).
        analysis_type: "static" | "thermal" | "modal" | "lsdyna_explicit".
        shell_thickness_mm: Default shell thickness in mm.
        solid_mesh_form: Solid mesh form for explicit path ("tet" or "hex").

    Returns:
        SectionAssignmentResult with counts and generated explicit keyword cards.
    """
    if analysis_type in ANALYSIS_TYPES_IMPLICIT:
        return _assign_implicit(model, analysis_type, shell_thickness_mm)
    if analysis_type == ANALYSIS_TYPE_EXPLICIT:
        return _assign_explicit_lsdyna(model, shell_thickness_mm, solid_mesh_form)

    raise ValueError(
        "Unknown analysis_type: {!r}; allowed values are {} or {!r}".format(
            analysis_type, ANALYSIS_TYPES_IMPLICIT, ANALYSIS_TYPE_EXPLICIT
        )
    )


def _assign_implicit(
    model: Any, analysis_type: str, shell_thickness_mm: float
) -> SectionAssignmentResult:
    """
    Mechanical implicit path: assign Body.Thickness directly.
    Only shell thickness is assigned here; beam cross-sections require
    verified AddCrossSection signatures for the target ANSYS version.
    """
    from Ansys.Core.Units import Quantity  # type: ignore

    result = SectionAssignmentResult(analysis_type=analysis_type)

    for body in _iter_active_bodies(model):
        if getattr(body, "Suppressed", False):
            result.skipped_suppressed += 1
            continue

        geo_body = body.GetGeoBody()
        body_type_str = str(geo_body.BodyType) if geo_body else ""

        if body_type_str == "GeoBodySheet":
            body.Thickness = Quantity(shell_thickness_mm, "mm")
            result.assigned_shell += 1
        elif body_type_str == "GeoBodySolid":
            # Solid bodies do not need thickness in implicit analysis
            result.assigned_solid += 1
        else:
            result.skipped_unknown_type += 1

    return result


def _assign_explicit_lsdyna(
    model: Any, shell_thickness_mm: float, solid_mesh_form: str
) -> SectionAssignmentResult:
    """
    LS-DYNA explicit path: classify bodies and emit *SECTION_SHELL / *SECTION_SOLID cards.
    """
    result = SectionAssignmentResult(analysis_type=ANALYSIS_TYPE_EXPLICIT)

    shell_secid = 1
    solid_secid = 2
    shell_assigned = False
    solid_assigned = False

    for body in _iter_active_bodies(model):
        if getattr(body, "Suppressed", False):
            result.skipped_suppressed += 1
            continue

        geo_body = body.GetGeoBody()
        body_type_str = str(geo_body.BodyType) if geo_body else ""

        if body_type_str == "GeoBodySheet":
            result.assigned_shell += 1
            shell_assigned = True
        elif body_type_str == "GeoBodySolid":
            result.assigned_solid += 1
            solid_assigned = True
        else:
            result.skipped_unknown_type += 1

    if shell_assigned:
        result.explicit_cards.append(_build_section_shell_card(shell_secid, shell_thickness_mm))
    if solid_assigned:
        result.explicit_cards.append(_build_section_solid_card(solid_secid, solid_mesh_form))

    return result


def _build_section_shell_card(secid: int, thickness_mm: float) -> str:
    """
    Build a *SECTION_SHELL keyword card string.
    ELFORM=16 (Fully Integrated Shell) + NIP=5 is standard for impact/bending.
    See references/section_cards_explicit_lsdyna.md.
    """
    return (
        "*SECTION_SHELL\n"
        "$#   secid    elform      shrf       nip     propt     qr/ir     icomp      setyp\n"
        "{secid:>10}{elform:>10}{shrf:>10.3f}{nip:>10}{propt:>10}{qrir:>10}{icomp:>10}{setyp:>10}\n"
        "$#      t1        t2        t3        t4      nloc     marea      idof    edgset\n"
        "{t:>10.3f}{t:>10.3f}{t:>10.3f}{t:>10.3f}{nloc:>10.3f}{marea:>10.3f}{idof:>10.3f}{edgset:>10}"
    ).format(
        secid=secid, elform=16, shrf=1.000, nip=5, propt=1, qrir=0, icomp=0, setyp=1,
        t=thickness_mm, nloc=0.000, marea=0.000, idof=0.000, edgset=0,
    )


def _build_section_solid_card(secid: int, mesh_form: str) -> str:
    """
    Build a *SECTION_SOLID keyword card string.
    Tet4 defaults to ELFORM=10 (stabilized 1-point tetrahedron).
    Hex8 defaults to ELFORM=1 (constant stress solid; configure *HOURGLASS separately).
    """
    elform = 10 if mesh_form.lower() == "tet" else 1
    return (
        "*SECTION_SOLID\n"
        "$#   secid    elform       aet\n"
        "{secid:>10}{elform:>10}{aet:>10}"
    ).format(secid=secid, elform=elform, aet=0)


if __name__ == "__main__":
    # Standalone execution demonstrates card generation without live Mechanical
    print(_build_section_shell_card(1, 0.8))
    print()
    print(_build_section_solid_card(2, "tet"))
