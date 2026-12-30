# -*- coding: utf-8 -*-
"""LS-DYNA section assignment, system mass summary, and implicit solver switch.

Compatible with ANSYS Mechanical IronPython 2.7 ACT extensions.
"""

import time


def _log_message(message):
    """Write a non-blocking log line to Mechanical log and stdout."""
    text = "[DYNA_Section_Mass] " + str(message)
    try:
        ExtAPI.Log.WriteMessage(text)
    except Exception:
        pass
    print(text)


def onupdateStep(step):
    """Assign LS-DYNA sections, compute net mass, and optionally configure implicit mode."""
    start_time = time.time()

    show_system_weight = step.Properties["showSystemWeight"].Value
    create_section = step.Properties["createSection"].Value
    implicit_prop = step.Properties["DynaImplicitSwitch"]
    implicit_boolean = implicit_prop.Value

    errors = []
    sections_created = {}
    system_weight = None
    system_unit = ""
    implicit_updated = False

    def _create_section():
        """Assign each active meshed body to its LS-DYNA section formulation.

        Rules for solid tetrahedral bodies:
            Body name or material contains "rubber" or "elastomer":
                -> 1 point Nodal Pressure Tetrahedron (scr_rubber_tetra_ex13)
            Other tetrahedral bodies:
                -> 1 point Tetrahedron (scr_tetra_ex10)
        """
        bodies = DataModel.GetObjectsByType(DataModelObjectCategory.Body)
        mesh = DataModel.MeshDataByName(DataModel.MeshDataNames[0])

        shell_ids = []
        rubber_tetra_ids = []
        normal_tetra_ids = []
        hex_ids = []

        for bo in bodies:
            if bo.Suppressed is not False:
                continue
            if bo.Elements == 0:
                msg = "Error: Element not found in part named: " + str(bo.Name)
                errors.append(msg)
                _log_message(msg)
                continue

            bg = bo.GetGeoBody()
            bo_mesh = mesh.MeshRegionById(bg.Id)
            body_type = bg.BodyType.ToString()

            if body_type == "GeoBodySheet":
                exist_linear_shell = False
                exist_quadratic_shell = False
                for element in bo_mesh.Elements:
                    elem_type = element.Type
                    if elem_type in (ElementTypeEnum.kTri3, ElementTypeEnum.kQuad4):
                        exist_linear_shell = True
                    elif elem_type in (ElementTypeEnum.kTri6, ElementTypeEnum.kQuad8):
                        exist_quadratic_shell = True
                if exist_quadratic_shell:
                    msg = "Error: Quadratic Shell Elements found in part named: " + str(bo.Name)
                    errors.append(msg)
                    _log_message(msg)
                elif exist_linear_shell:
                    shell_ids.append(bg.Id)

            elif body_type == "GeoBodySolid":
                tetra_count = 0
                hex_count = 0
                exist_quadratic_solid = False
                for element in bo_mesh.Elements:
                    elem_type = element.Type
                    if elem_type == ElementTypeEnum.kTet4:
                        tetra_count += 1
                    elif elem_type == ElementTypeEnum.kHex8:
                        hex_count += 1
                    elif elem_type in (ElementTypeEnum.kTet10, ElementTypeEnum.kHex20):
                        exist_quadratic_solid = True
                if exist_quadratic_solid:
                    msg = "Error: Quadratic Solid Elements found in part named: " + str(bo.Name)
                    errors.append(msg)
                    _log_message(msg)
                elif tetra_count > hex_count:
                    body_mat = ""
                    try:
                        body_mat = str(bo.Material)
                    except Exception:
                        body_mat = ""
                    body_tag = (str(bo.Name) + " " + body_mat).lower()
                    if "rubber" in body_tag or "elastomer" in body_tag:
                        rubber_tetra_ids.append(bg.Id)
                    else:
                        normal_tetra_ids.append(bg.Id)
                elif hex_count >= tetra_count and hex_count > 0:
                    hex_ids.append(bg.Id)

        analysis = ExtAPI.DataModel.AnalysisList[0]
        analysis.Activate()

        section_specs = [
            (shell_ids, r"Fully Integrated Shell Element", r"scr_shell_ex16"),
            (
                rubber_tetra_ids,
                r"1 point Nodal Pressure Tetrahedron",
                r"scr_rubber_tetra_ex13",
            ),
            (normal_tetra_ids, r"1 point Tetrahedron", r"scr_tetra_ex10"),
            (
                hex_ids,
                r"Poor Aspect Ratio, Fully Integrated S/R Solid , Accurate Formulation",
                r"scr_hex_ex-2",
            ),
        ]
        for ids, formulation, section_name in section_specs:
            if len(ids) == 0:
                continue
            dyna_section = analysis.CreateLoadObject("Section", "LSDYNA")
            selection = ExtAPI.SelectionManager.CreateSelectionInfo(
                SelectionTypeEnum.GeometryEntities
            )
            selection.Ids = ids
            dyna_section.Properties["Geometry/DefineBy/Geo"].Value = selection
            dyna_section.Properties["Formulation"].Value = formulation
            DataModel.GetObjectById(dyna_section.ObjectId).Name = section_name
            sections_created[section_name] = len(ids)

        # Force Mechanical tree/UI update for asynchronous section scoping
        temp_comment = Model.AddComment()
        temp_comment.Delete()

    def _show_system_weight():
        """Calculate total system mass excluding fixture, point, and distributed masses."""
        weight_by_body = {}
        total_weight = 0.0
        unit_text = ""
        bodies = ExtAPI.DataModel.Project.Model.Geometry.GetChildren(
            DataModelObjectCategory.Body, True
        )
        for body in bodies:
            if body.Suppressed is not False:
                continue
            if "fixture" in str(body.Name).lower():
                continue
            mass_parts = str(body.Mass).strip().split(" ")
            mass_val = float(mass_parts[0])
            if len(mass_parts) > 1:
                unit_text = mass_parts[1].strip().strip("[]")
            weight_by_body[body.Name] = mass_val
            total_weight = round(total_weight + mass_val, 3)
        return weight_by_body, total_weight, unit_text

    def _configure_implicit():
        """Switch LS-DYNA analysis solver controls to implicit structural mode."""
        implicit_analysis = ExtAPI.DataModel.Project.Model.Analyses[0]
        solver = implicit_analysis.Solver

        solver_type = solver.Properties["Solver Controls/Solver Type"]
        solver_type.Value = r"Structural Analysis Only"
        ExtAPI.DataModel.Tree.Refresh()

        explicit_only = solver.Properties["Solver Controls/Explicit Solution Only"]
        explicit_only.Value = r"No"
        ExtAPI.DataModel.Tree.Refresh()

        end_time_val = implicit_prop.Properties["EndTime"].Value
        solver.Properties["Step Controls/Endtime"].Value = end_time_val
        ExtAPI.DataModel.Tree.Refresh()

        initial_dt = implicit_prop.Properties["InitialTimeStep"].Value
        solver.Properties["Implicit Controls/Initial Time Step"].Value = initial_dt

        max_dt = implicit_prop.Properties["MaximumTimeStep"].Value
        solver.Properties["Implicit Controls/Maximum Time Step Size"].Value = max_dt

        calc_results_at = solver.Properties["Output Controls/Calculate Results At"]
        calc_results_at.Value = r"Time"
        calc_results_at.Validate()

        d3plot_interval = implicit_prop.Properties["D3plotOutputIntervalTime"].Value
        solver.Properties["Output Controls/Time"].Value = d3plot_interval
        ExtAPI.DataModel.Tree.Refresh()

        solver_precision_val = implicit_prop.Properties["SolverPrecision"].Value
        solver_precision_prop = solver.Properties["Solver Controls/Solver Precision"]
        if solver_precision_val == "Double":
            solver_precision_prop.Value = r"double"
            ExtAPI.DataModel.Tree.Refresh()
        elif solver_precision_val == "Single":
            solver_precision_prop.Value = r"single"
            ExtAPI.DataModel.Tree.Refresh()

        solver.NotifyChange()
        ExtAPI.DataModel.Tree.Refresh()

    if show_system_weight:
        _, system_weight, system_unit = _show_system_weight()
        _log_message(
            "System weight excluding fixture/distribution/point mass: {0} {1}".format(
                system_weight, system_unit
            ).strip()
        )

    if create_section:
        existing_section_names = (
            "scr_shell_ex16",
            "scr_tetra_ex10",
            "scr_rubber_tetra_ex13",
            "scr_hex_ex-2",
            "scr_hex_ex2",
            "scr_hex_ex10",
        )
        existing_count = 0
        for sec_name in existing_section_names:
            existing_count += len(DataModel.GetObjectsByName(sec_name))
        if existing_count > 0:
            msg = "Error: please delete all existing LS-DYNA sections first!"
            errors.append(msg)
            _log_message(msg)
        else:
            _create_section()

    if implicit_boolean:
        _configure_implicit()
        implicit_updated = True

    elapsed_sec = round(time.time() - start_time, 3)
    status = "error" if errors else "ok"
    _log_message("Done (status={0}, elapsed={1}s)".format(status, elapsed_sec))

    return {
        "status": status,
        "elapsed_sec": elapsed_sec,
        "errors": errors,
        "sections_created": sections_created,
        "system_weight": system_weight,
        "system_unit": system_unit,
        "implicit_updated": implicit_updated,
    }
