# -*- coding: utf-8 -*-
"""
create_joints_from_ns.py
Create Fixed / Revolute / Cylindrical Joints from _Mobile / _Reference Named Selections.

Combines core logic from rm_joint_creator.py and MECH_Joint_Creation.py for
static / thermal / lsdyna_explicit analyses. See
references/joint_and_remote_point_creation.md for UnderDefined handling.

Requires CPython 3.7+ via PyMechanical gRPC (`from __future__ import annotations`,
`dataclasses`, type hints). Do NOT paste directly into IronPython 2.7 ACT Editor.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable


DEFAULT_GROUP_NAME = "Scr_Joints_Group"
DEFAULT_PREFIX = "Scr_RM_grp"
MOBILE_SUFFIX = "_Mobile"
REFERENCE_SUFFIX = "_Reference"

# String -> JointType mapping to avoid cross-module enum import issues
_JOINT_TYPE_NAMES = ("Fixed", "Revolute", "Cylindrical")


@dataclass
class JointCreationResult:
    """Structured result for objective caller verification."""

    created: int = 0
    skipped_empty: int = 0
    skipped_not_two_bodies: int = 0
    underdefined_revolute_or_cylindrical: int = 0
    promoted_to_remote_point: int = 0

    def to_dict(self) -> dict[str, int]:
        return {
            "created": self.created,
            "skipped_empty": self.skipped_empty,
            "skipped_not_two_bodies": self.skipped_not_two_bodies,
            "underdefined_revolute_or_cylindrical": self.underdefined_revolute_or_cylindrical,
            "promoted_to_remote_point": self.promoted_to_remote_point,
        }


def _partition_entities_by_body(ns_entities: Iterable[Any]) -> list[tuple[int, list[Any]]]:
    """
    Group entities by entity.Bodies[0].Id (never use Part.Id on multi-body parts).
    Matches MECH_Joint_Creation.py behavior for 2-body NS partitioning.
    """
    body_entities_map: list[tuple[int, list[Any]]] = []
    for entity in ns_entities:
        try:
            if entity.Bodies is not None and entity.Bodies.Count > 0:
                b_id = entity.Bodies[0].Id
            else:
                continue
        except Exception:
            continue

        found = False
        for idx, (existing_id, entities) in enumerate(body_entities_map):
            if existing_id == b_id:
                entities.append(entity)
                found = True
                break
        if not found:
            body_entities_map.append((b_id, [entity]))
    return body_entities_map


def _get_or_create_joint_group(model: Any, group_name: str) -> Any:
    for grp in model.Connections.Children:
        if grp.Name == group_name:
            return grp
    new_grp = model.Connections.AddConnectionGroup()
    new_grp.Name = group_name
    return new_grp


def create_joints_from_ns(
    model: Any,
    ext_api: Any,
    joint_type_name: str,
    named_selections: Iterable[Any] | None = None,
    prefix: str = DEFAULT_PREFIX,
    group_name: str = DEFAULT_GROUP_NAME,
    promote_underdefined_to_remote_point: bool = False,
) -> JointCreationResult:
    """
    Scan Named Selections by prefix and create BodyToBody Joints for pairs of 2 bodies.

    Args:
        model: Mechanical Model object.
        ext_api: ACT ExtAPI object.
        joint_type_name: "Fixed" | "Revolute" | "Cylindrical".
        named_selections: Optional iterable of NS; defaults to model.NamedSelections.Children.
        prefix: NS name prefix filter.
        group_name: Target ConnectionGroup name.
        promote_underdefined_to_remote_point: If True, call PromoteToRemotePoint()
            on UnderDefined Revolute/Cylindrical joints; default False.

    Returns:
        JointCreationResult with creation, skip, and UnderDefined counts.
    """
    from Ansys.ACT.Interfaces.Common import SelectionTypeEnum  # type: ignore
    from Ansys.Mechanical.DataModel.Enums import JointType, JointScopingType, ObjectState  # type: ignore

    if joint_type_name not in _JOINT_TYPE_NAMES:
        raise ValueError(
            "Unknown joint_type_name: {!r}; allowed values are {}".format(joint_type_name, _JOINT_TYPE_NAMES)
        )
    joint_type = getattr(JointType, joint_type_name)

    result = JointCreationResult()
    group = _get_or_create_joint_group(model, group_name)

    ns_list = named_selections if named_selections is not None else model.NamedSelections.Children

    for ns in ns_list:
        if not ns.Name.startswith(prefix):
            continue
        if ns.Name == "Scr_RMgrp_ALL" or MOBILE_SUFFIX in ns.Name or REFERENCE_SUFFIX in ns.Name:
            continue

        if ns.Entities.Count == 0:
            result.skipped_empty += 1
            continue

        body_entities_map = _partition_entities_by_body(ns.Entities)
        if len(body_entities_map) != 2:
            result.skipped_not_two_bodies += 1
            continue

        ref_entities = body_entities_map[0][1]
        mob_entities = body_entities_map[1][1]

        joint = group.AddJoint()
        joint.Name = ns.Name
        joint.Type = joint_type
        joint.ConnectionType = JointScopingType.BodyToBody

        ref_sel = ext_api.SelectionManager.CreateSelectionInfo(SelectionTypeEnum.GeometryEntities)
        ref_sel.Ids = [e.Id for e in ref_entities]
        joint.ReferenceLocation = ref_sel

        mob_sel = ext_api.SelectionManager.CreateSelectionInfo(SelectionTypeEnum.GeometryEntities)
        mob_sel.Ids = [e.Id for e in mob_entities]
        joint.MobileLocation = mob_sel

        result.created += 1

    # Check UnderDefined state; do not downgrade destructively by default
    for joint in list(group.Children):
        if joint.ObjectState == ObjectState.UnderDefined:
            if joint.Type in (JointType.Revolute, JointType.Cylindrical):
                result.underdefined_revolute_or_cylindrical += 1

    if promote_underdefined_to_remote_point:
        for joint in list(group.Children):
            if joint.ObjectState == ObjectState.UnderDefined:
                try:
                    joint.Activate()
                    joint.PromoteToRemotePoint()
                    result.promoted_to_remote_point += 1
                except Exception:
                    pass  # Do not abort batch on single failure; compare created vs promoted

    return result


if __name__ == "__main__":
    # Standalone execution verifies data structure without live Mechanical
    demo_result = JointCreationResult(created=2, skipped_empty=1, skipped_not_two_bodies=0,
                                       underdefined_revolute_or_cylindrical=1, promoted_to_remote_point=0)
    print(demo_result.to_dict())
