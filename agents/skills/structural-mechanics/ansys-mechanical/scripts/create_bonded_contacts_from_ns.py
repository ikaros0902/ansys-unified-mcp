# -*- coding: utf-8 -*-
"""
create_bonded_contacts_from_ns.py
Batch-create Bonded Contacts from 2-face Named Selections ("Connect Topology*").

Supports static / thermal / lsdyna_explicit analyses.
See ansys-mechanical/references/connections_and_contacts.md for enum details.

Requires CPython 3.7+ via PyMechanical gRPC (`from __future__ import annotations`,
`dataclasses`, type hints). Do NOT paste directly into IronPython 2.7 ACT Editor.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable


DEFAULT_PINBALL_MM = 1.22
DEFAULT_NS_PREFIX = "Connect Topology"
DEFAULT_NS_PREFIXES: tuple[str, ...] = ("connect_", "connect ")
DEFAULT_GROUP_NAME = "_Bonded_by_script"


@dataclass
class BondedContactResult:
    """Structured result for objective caller verification."""

    created: int = 0
    skipped_empty: int = 0
    skipped_not_pair: int = 0
    skipped_duplicate: int = 0

    def to_dict(self) -> dict[str, int]:
        return {
            "created": self.created,
            "skipped_empty": self.skipped_empty,
            "skipped_not_pair": self.skipped_not_pair,
            "skipped_duplicate": self.skipped_duplicate,
        }


def _get_or_create_connection_group(model: Any, group_name: str) -> Any:
    """Return existing ConnectionGroup by name, or create a new one."""
    for grp in model.Connections.Children:
        if grp.Name == group_name:
            return grp
    new_grp = model.Connections.AddConnectionGroup()
    new_grp.Name = group_name
    return new_grp


def create_bonded_contacts_from_ns(
    model: Any,
    ext_api: Any,
    named_selections: Iterable[Any] | None = None,
    pinball_mm: float = DEFAULT_PINBALL_MM,
    ns_prefix: str | tuple[str, ...] | None = None,
    group_name: str = DEFAULT_GROUP_NAME,
) -> BondedContactResult:
    """
    Scan 2-face Named Selections with matching prefix(es) and create Bonded Contacts.

    Args:
        model: Mechanical Model object.
        ext_api: ACT ExtAPI object providing SelectionManager.
        named_selections: Optional iterable of Named Selections; defaults to model.NamedSelections.Children.
        pinball_mm: Pinball search radius in mm (default 1.22 mm).
        ns_prefix: Named Selection prefix or tuple of prefixes matched case-insensitively
            (default: ("connect_", "connect "), covering "Connect_*" and "Connect Topology*").
        group_name: Target ConnectionGroup name.

    Returns:
        BondedContactResult with creation and skip counts.
    """
    from Ansys.Core.Units import Quantity  # type: ignore
    from Ansys.ACT.Interfaces.Common import SelectionTypeEnum  # type: ignore
    from Ansys.Mechanical.DataModel.Enums import ContactType, ContactPinballType  # type: ignore

    result = BondedContactResult()
    group = _get_or_create_connection_group(model, group_name)
    existing_names = {c.Name for c in group.Children}

    if ns_prefix is None:
        prefixes = DEFAULT_NS_PREFIXES
    elif isinstance(ns_prefix, str):
        prefixes = (ns_prefix.lower(),)
    else:
        prefixes = tuple(str(p).lower() for p in ns_prefix)

    ns_list = named_selections if named_selections is not None else model.NamedSelections.Children

    for ns in ns_list:
        ns_name_lower = str(ns.Name).lower()
        if not any(ns_name_lower.startswith(p) for p in prefixes):
            continue

        if ns.Entities.Count == 0:
            result.skipped_empty += 1
            continue

        pair_ids = ns.Location.Ids
        if len(pair_ids) != 2:
            result.skipped_not_pair += 1
            continue

        if ns.Name in existing_names:
            result.skipped_duplicate += 1
            continue

        face1 = ext_api.SelectionManager.CreateSelectionInfo(SelectionTypeEnum.GeometryEntities)
        face1.Ids = [pair_ids[0]]
        face2 = ext_api.SelectionManager.CreateSelectionInfo(SelectionTypeEnum.GeometryEntities)
        face2.Ids = [pair_ids[1]]

        bonded = group.AddContactRegion()
        bonded.Name = ns.Name
        bonded.ContactType = ContactType.Bonded
        bonded.SourceLocation = face1
        bonded.TargetLocation = face2
        bonded.PinballRegion = ContactPinballType.Radius
        bonded.PinballRadius = Quantity(pinball_mm, "mm")
        bonded.ShellThicknessEffect = False

        result.created += 1
        existing_names.add(ns.Name)

    return result


def verify_contacts_with_tool(analysis: Any) -> Any:
    """
    Create and evaluate a Contact Tool returning Status / Penetration results.
    See references/contact_verification_and_overconstraint_guard.md.
    """
    contact_tool = analysis.Solution.AddContactTool()
    contact_tool.AddStatus()
    contact_tool.AddPenetration()
    contact_tool.EvaluateAllResults()
    return contact_tool


if __name__ == "__main__":
    # Standalone execution verifies data structure without live Mechanical
    demo_result = BondedContactResult(created=3, skipped_empty=1, skipped_not_pair=0, skipped_duplicate=0)
    print(demo_result.to_dict())
