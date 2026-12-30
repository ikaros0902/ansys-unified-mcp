# -*- coding: utf-8 -*-
"""LS-DYNA multi-axis shock analysis setup and .k file export.

Compatible with ANSYS Mechanical IronPython 2.7 ACT extensions.

Required Naming Rules:
1. Case-insensitive matching is used for fixture and Named Selection names.
2. Component / Body naming:
   - Shock fixtures require "scr", "fixture", and face/orientation
     (e.g., "scr_Bottom_fixture_01" or "Scr_left_fixture").
3. Named Selections:
   - "Scr_All_Bodies": all bodies scoped for Initial Velocity.
   - "Scr_fixture_<face>": fixture face for L10 velocity boundary condition.
   - "Scr_fixture_L10.5": fixture face for L10.5/L11 velocity boundary condition.
4. Shock_faces format:
   - "<sign><axis>_<face>", e.g. "+Y_Top", "-Y_Bottom", "+X_Right", "-X_Left",
     "+Z_Front", "-Z_Back".
"""

import datetime
import math
import os
import time


def _log_message(message):
    """Write a non-blocking log line to Mechanical log and stdout."""
    text = "[MECH_LSDYNA_Shock] " + str(message)
    try:
        ExtAPI.Log.WriteMessage(text)
    except Exception:
        pass
    print("[UI_OUTPUT] " + str(message))


def _resolve_kfile_base_dir(raw_kfile_dir):
    """Resolve output directory, falling back to a sibling folder next to .wbpj."""
    if raw_kfile_dir is not None and str(raw_kfile_dir).strip():
        return str(raw_kfile_dir).strip()
    try:
        proj_dir = ExtAPI.DataModel.Project.ProjectDirectory
        if proj_dir and str(proj_dir).strip():
            cleaned = str(proj_dir).rstrip("\\/")
            parent_dir = os.path.dirname(cleaned)
            if parent_dir:
                return os.path.join(parent_dir, "Shock_KFiles")
            return os.path.join(cleaned, "Shock_KFiles")
    except Exception:
        pass
    return os.path.join(os.getcwd(), "Shock_KFiles")


def _prepare_kfile_path(base_dir, face_label):
    """Build output .k file path with os.makedirs and timestamp overwrite guard."""
    if not os.path.exists(base_dir):
        os.makedirs(base_dir)
    face_dir = os.path.join(base_dir, str(face_label))
    kfile_path = os.path.join(face_dir, str(face_label) + ".k")
    if os.path.exists(kfile_path):
        ts_folder = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        face_dir = os.path.join(face_dir, ts_folder)
        kfile_path = os.path.join(face_dir, str(face_label) + ".k")
    if not os.path.exists(face_dir):
        os.makedirs(face_dir)
    return kfile_path


def onupdateStep(step):
    """Configure LS-DYNA shock settings, load cases, and optional .k file exports."""
    start_time = time.time()

    shock_type = 0
    if step.Properties["Shock_type"].Value == "L10":
        shock_type = 0
    elif step.Properties["Shock_type"].Value == "L10.5/L11":
        shock_type = 1

    shock_wave = 0
    if step.Properties["Shock_wave_list"].Value == "Square Wave":
        shock_wave = 0
    elif step.Properties["Shock_wave_list"].Value == "Half Sine":
        shock_wave = 1

    shock_g = step.Properties["Shock_wave_list"].Properties["Shock_G"].Value
    sw_shock_vcips = step.Properties["Shock_wave_list"].Properties["SWShock_Vcips"].Value
    hs_shock_ts = step.Properties["Shock_wave_list"].Properties["HSShock_Ts"].Value
    shock_hist_pts = step.Properties["Shock_wave_list"].Properties["ShockHist_pts"].Value

    top_str = step.Properties["Axis of top"].Value + "_Top"
    bottom_str = step.Properties["Axis of bottom"].Value + "_Bottom"
    right_str = step.Properties["Axis of right"].Value + "_Right"
    left_str = step.Properties["Axis of left"].Value + "_Left"
    front_str = step.Properties["Axis of front"].Value + "_Front"
    back_str = step.Properties["Axis of back"].Value + "_Back"

    shock_faces = []
    if step.Properties["Check_top"].Value is True:
        shock_faces.append(top_str)
    if step.Properties["Check_bottom"].Value is True:
        shock_faces.append(bottom_str)
    if step.Properties["Check_right"].Value is True:
        shock_faces.append(right_str)
    if step.Properties["Check_left"].Value is True:
        shock_faces.append(left_str)
    if step.Properties["Check_front"].Value is True:
        shock_faces.append(front_str)
    if step.Properties["Check_back"].Value is True:
        shock_faces.append(back_str)

    vel_set_update = step.Properties["velsetupdate"].Value
    add_pt_t0 = step.Properties["AddPtT0"].Value
    ans_set_update = step.Properties["Anssetupdate"].Value
    output_kfile = step.Properties["Outputkfile"].Value
    kfile_dir = _resolve_kfile_base_dir(step.Properties["kfile_dir"].Value)

    def generate_hs_shock_avd_hist(g_level, ts_sec, pts=20, axis_dir="-"):
        """Generate half-sine shock time, acceleration, velocity, displacement histories."""
        dt = float(ts_sec) / float(pts)
        t_list = []
        w = 2.0 * math.pi / 2.0 / float(ts_sec)
        acc_list = []
        vel_list = []
        dis_list = []
        signed_g = float(g_level) * (-1.0) if axis_dir == "+" else float(g_level)
        for i in range(pts + 1):
            t = i * dt
            t_list.append(t)
            acc_list.append(signed_g * math.sin(w * t))
            vel_list.append(signed_g * (-1.0) * 9806.65 / w * math.cos(w * t) - signed_g * 9806.65 / w)
            dis_list.append(
                signed_g * (-1.0) * 9806.65 / w / w * math.sin(w * t) - signed_g * 9806.65 / w * t
            )
        return t_list, acc_list, vel_list, dis_list, dt

    def generate_sw_shock_avd_hist(g_level, vc_ips, t1=0.0, pts=20, axis_dir="-"):
        """Generate square-wave shock time, acceleration, velocity, displacement histories."""
        ts_sec = float(vc_ips) * 2.54 / 100.0 / float(g_level) / 9.80665
        dt = ts_sec / float(pts)
        t_list = []
        acc_list = []
        vel_list = []
        dis_list = []
        signed_g = float(g_level) * (-1.0) if axis_dir == "+" else float(g_level)
        for i in range(pts + 1):
            t = i * dt
            t_list.append(t)
            acc_list.append(signed_g)
            vel_list.append(signed_g * (-1.0) * 9806.65 * (ts_sec - t))
            dis_list.append(signed_g * (-1.0) * 9806.65 * (ts_sec * t - t * t / 2.0))
        return t_list, acc_list, vel_list, dis_list, dt

    def shock_fixture_setup(axis_str):
        """Suppress or unsuppress shock fixture bodies for the active shock orientation."""
        gm = Model.Geometry
        opposite_map = {
            "top": "bottom",
            "bottom": "top",
            "left": "right",
            "right": "left",
            "front": "back",
            "back": "front",
        }
        face_key = axis_str[3:].lower()
        opposite_key = opposite_map.get(face_key, "")
        with Transaction(True):
            for assembly in ExtAPI.DataModel.GeoData.Assemblies:
                for part in assembly.Parts:
                    for body in part.Bodies:
                        name_lower = str(body.Name).lower()
                        if "scr" not in name_lower or "fixture" not in name_lower:
                            continue
                        tree_body = gm.GetBody(body)
                        if shock_type == 0:
                            if face_key in name_lower or (opposite_key and opposite_key in name_lower):
                                tree_body.Suppressed = False
                            else:
                                tree_body.Suppressed = True
                        elif shock_type == 1:
                            tree_body.Suppressed = True
        try:
            Model.NamedSelections.GenerateAllNamedSelections()
        except Exception:
            _log_message("NamedSelections.GenerateAllNamedSelections() not supported in this version.")

    def main_ui_thread(args):
        analysis = None
        analysis_settings = None

        act_obj = Tree.FirstActiveObject
        obj_ns = str(act_obj.GetType())
        if "Analysis" in obj_ns:
            analysis = act_obj
        else:
            for _ in range(3):
                act_obj = act_obj.Parent
                if act_obj is None:
                    break
                obj_ns = str(act_obj.GetType())
                if "Analysis" in obj_ns:
                    analysis = act_obj
                    break

        if analysis is None:
            _log_message("Error: Active object is not inside an LS-DYNA analysis.")
            return

        if "LSDYNA" not in str(analysis.Properties[6].StringValue):
            _log_message("Error: This automation is for LS-Dyna analysis only.")
            return

        for child in analysis.Children:
            if "Analysis Settings" in str(child.Name):
                analysis_settings = child
                break

        if ans_set_update and analysis_settings is not None:
            prop_names = [str(p) for p in analysis_settings.Properties]
            analysis_settings.Activate()
            analysis_settings.Properties[prop_names.index("Step Controls/Endtime")].InternalValue = (
                step.Properties["StepControlsEndtime"].Value
            )

            mem_alloc_map = {"Program Controlled": 0, "Manual": 1}
            mem_alloc_val = step.Properties["Memory Allocation"].Value
            if mem_alloc_val in mem_alloc_map:
                analysis_settings.Properties[
                    prop_names.index("Memory Management/Memory Allocation")
                ].InternalValue = mem_alloc_map[mem_alloc_val]

            analysis_settings.Properties[
                prop_names.index("Memory Management/--- Value")
            ].InternalValue = step.Properties["Memory Value"].Value
            analysis_settings.Properties[
                prop_names.index("Memory Management/NCPUS")
            ].InternalValue = step.Properties["NCPUS"].Value

            precision_map = {"Program Controlled": 0, "Single": 1, "Double": 2}
            prec_val = step.Properties["Solver Precision"].Value
            if prec_val in precision_map:
                analysis_settings.Properties[
                    prop_names.index("Solver Controls/Solver Precision")
                ].InternalValue = precision_map[prec_val]

            analysis_settings.Properties[
                prop_names.index("Output Controls/Binary File Size Scale Factor")
            ].InternalValue = step.Properties["BinaryFileSizeScaleFactor"].Value

            yes_no_map = {"No": 0, "Yes": 1}
            for step_key, prop_key in (
                ("OutputControlsStress", "Output Controls/Stress"),
                ("OutputControlsStrain", "Output Controls/Strain"),
                ("OutputControlsPlasticStrain", "Output Controls/Plastic Strain"),
            ):
                val = step.Properties[step_key].Value
                if val in yes_no_map:
                    analysis_settings.Properties[prop_names.index(prop_key)].InternalValue = (
                        yes_no_map[val]
                    )

            calc_map = {"Program Controlled": 0, "Equally Spaced Points": 1, "Time": 2}
            calc_val = step.Properties["OutputControlsCalculateResultsAt"].Value
            if calc_val in calc_map:
                analysis_settings.Properties[
                    prop_names.index("Output Controls/Calculate Results At")
                ].InternalValue = calc_map[calc_val]

            analysis_settings.Properties[
                prop_names.index("Output Controls/--- Value")
            ].InternalValue = step.Properties["OutputControlsValue"].Value

            th_map = {"No": 0, "Equally Spaced Points": 1}
            th_val = step.Properties["TimeHistoryOutputControlsCalculateResultsAt"].Value
            if th_val in th_map:
                analysis_settings.Properties[
                    prop_names.index("Time History Output Controls/Calculate Results At")
                ].InternalValue = th_map[th_val]

            analysis_settings.Properties[
                prop_names.index("Time History Output Controls/--- Value")
            ].InternalValue = step.Properties["TimeHistoryOutputControlsValue"].Value

            DataModel.Tree.Refresh()

        all_ns = ExtAPI.DataModel.Project.Model.GetChildren(
            DataModelObjectCategory.NamedSelection, True
        )
        mesh_batch_setting_save = ExtAPI.DataModel.Project.Model.Mesh.MeshBasedConnection

        # Capture original Suppressed states so try/finally can restore them cleanly
        orig_fixture_states = []
        gm = Model.Geometry
        for assembly in ExtAPI.DataModel.GeoData.Assemblies:
            for part in assembly.Parts:
                for body in part.Bodies:
                    name_lower = str(body.Name).lower()
                    if "scr" in name_lower and "fixture" in name_lower:
                        tree_body = gm.GetBody(body)
                        orig_fixture_states.append((tree_body, tree_body.Suppressed))

        orig_load_states = []
        for ic in analysis.InitialConditions:
            if str(ic.Name).lower().startswith("scr_initial_vel_"):
                orig_load_states.append((ic, ic.Suppressed))
        for ch in analysis.Children:
            if str(ch.Name).lower().startswith("scr_velocity_"):
                orig_load_states.append((ch, ch.Suppressed))

        all_ics_names = [str(ic.Name).lower() for ic in analysis.InitialConditions]
        all_ana_chd_names = [str(ch.Name).lower() for ch in analysis.Children]

        try:
            if vel_set_update or output_kfile:
                for face_label in shock_faces:
                    shock_fixture_setup(face_label)
                    with Transaction(True):
                        analysis.Solution.Activate()
                        if vel_set_update:
                            if shock_wave == 0:
                                Shock_tAVD = generate_sw_shock_avd_hist(
                                    shock_g,
                                    sw_shock_vcips,
                                    pts=shock_hist_pts,
                                    axis_dir=face_label[0],
                                )
                            else:
                                Shock_tAVD = generate_hs_shock_avd_hist(
                                    shock_g,
                                    hs_shock_ts,
                                    pts=shock_hist_pts,
                                    axis_dir=face_label[0],
                                )

                            if add_pt_t0:
                                Shock_tAVD[0][:] = [0.0] + [t + Shock_tAVD[4] for t in Shock_tAVD[0]]
                                Shock_tAVD[1].insert(0, 0.0)
                                Shock_tAVD[2].insert(0, Shock_tAVD[2][0])
                                Shock_tAVD[3].insert(0, Shock_tAVD[3][0])

                            initial_velocity_str = str(Shock_tAVD[2][0]) + " [mm sec^-1]"
                            ini_vel_name = "Scr_Initial_vel_" + str(face_label)
                            ini_vel_lower = ini_vel_name.lower()
                            if ini_vel_lower not in all_ics_names:
                                ini_vel = analysis.AddInitialVelocity()
                                all_ics_names.append(ini_vel_lower)
                            else:
                                ini_vel = analysis.InitialConditions[
                                    all_ics_names.index(ini_vel_lower)
                                ]
                            ini_vel.Name = ini_vel_name

                            for ns_item in all_ns:
                                if str(ns_item.Name).lower().startswith("scr_all_bodies"):
                                    if getattr(ini_vel.Location, "Name", None) != ns_item.Name:
                                        ini_vel.Location = ns_item
                                    break

                            ini_vel.DefineBy = LoadDefineBy.Components
                            axis_attr = str(face_label[1]).upper() + "Component"
                            setattr(ini_vel, axis_attr, Quantity(initial_velocity_str))

                            vel_name = "Scr_Velocity_" + str(face_label)
                            vel_name_lower = vel_name.lower()
                            if vel_name_lower not in all_ana_chd_names:
                                vel = analysis.AddVelocity()
                                all_ana_chd_names.append(vel_name_lower)
                            else:
                                vel = analysis.Children[all_ana_chd_names.index(vel_name_lower)]
                            vel.Name = vel_name

                            face_suffix_lower = face_label[3:].lower()
                            for ns_item in all_ns:
                                ns_lower = str(ns_item.Name).lower()
                                if "scr" not in ns_lower or "fixture" not in ns_lower:
                                    continue
                                if shock_type == 0 and face_suffix_lower in ns_lower:
                                    vel.Location = ns_item
                                    break
                                if shock_type == 1 and "l10.5" in ns_lower:
                                    vel.Location = ns_item
                                    break

                            vel.DefineBy = LoadDefineBy.Components
                            active_axis_lower = str(face_label[1]).lower()
                            for axis_name in ("X", "Y", "Z"):
                                comp = getattr(vel, axis_name + "Component")
                                comp.Inputs[0].DiscreteValues = [
                                    Quantity(str(tt) + "[s]") for tt in Shock_tAVD[0]
                                ]
                                if axis_name.lower() == active_axis_lower:
                                    comp.Output.DiscreteValues = [
                                        Quantity(str(tt) + "[mm/s]") for tt in Shock_tAVD[2]
                                    ]
                                else:
                                    comp.Output.DiscreteValues = [
                                        Quantity("0.0[mm/s]") for _ in Shock_tAVD[2]
                                    ]

                        # Match full exact face names when toggling load Suppressed states
                        target_ic_lower = ("Scr_Initial_vel_" + str(face_label)).lower()
                        target_vel_lower = ("Scr_Velocity_" + str(face_label)).lower()
                        for ic in analysis.InitialConditions:
                            ic_lower = str(ic.Name).lower()
                            if ic_lower.startswith("scr_initial_vel_"):
                                ic.Suppressed = ic_lower != target_ic_lower
                        for ch in analysis.Children:
                            ch_lower = str(ch.Name).lower()
                            if ch_lower.startswith("scr_velocity_"):
                                ch.Suppressed = ch_lower != target_vel_lower

                    if output_kfile:
                        kfile_str = _prepare_kfile_path(kfile_dir, face_label)
                        if mesh_batch_setting_save is True:
                            mesh_obj = ExtAPI.DataModel.Project.Model.Mesh
                            if mesh_obj.ObjectState == ObjectState.NotSolved:
                                if mesh_obj.MeshBasedConnection is True:
                                    mesh_obj.MeshBasedConnection = False
                                with Transaction(True):
                                    try:
                                        mesh_obj.InternalObject.ForceUpdateMeshStates()
                                    except Exception:
                                        pass
                                    ExtAPI.DataModel.Tree.Refresh()
                            if mesh_obj.ObjectState == ObjectState.NotSolved:
                                with Transaction(True):
                                    try:
                                        mesh_obj.GenerateMesh()
                                    except Exception:
                                        pass
                                    ExtAPI.DataModel.Tree.Refresh()
                        analysis.WriteInputFile(kfile_str)
        finally:
            with Transaction(True):
                for tree_body, orig_state in orig_fixture_states:
                    try:
                        tree_body.Suppressed = orig_state
                    except Exception:
                        pass
                for load_obj, orig_state in orig_load_states:
                    try:
                        load_obj.Suppressed = orig_state
                    except Exception:
                        pass
            mesh_obj = ExtAPI.DataModel.Project.Model.Mesh
            if mesh_batch_setting_save != mesh_obj.MeshBasedConnection:
                mesh_obj.MeshBasedConnection = mesh_batch_setting_save
                with Transaction(True):
                    try:
                        mesh_obj.InternalObject.ForceUpdateMeshStates()
                    except Exception:
                        pass
                    ExtAPI.DataModel.Tree.Refresh()

    ExtAPI.Application.ActiveUnitSystem = MechanicalUnitSystem.StandardNMM
    ExtAPI.Application.InvokeUIThread(main_ui_thread, [None])

    elapsed_sec = round(time.time() - start_time, 3)
    _log_message("Done, took {0} seconds".format(elapsed_sec))
    return {"status": "ok", "elapsed_sec": elapsed_sec, "kfile_dir": kfile_dir}
