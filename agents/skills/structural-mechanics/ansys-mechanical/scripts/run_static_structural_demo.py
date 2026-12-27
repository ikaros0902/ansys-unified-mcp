# ==============================================================================
# Script: run_static_structural_demo.py
# Purpose: End-to-end ANSYS Mechanical static structural automation demo.
# Flow: Units -> Materials -> Mesh & Quality Gate -> Contacts -> BCs -> Solve -> Images.
# Environment: ANSYS Mechanical ACT scripting console / PyMechanical.
# ==============================================================================

import os


def run_complete_static_structural_workflow(config=None):
    """
    Execute an end-to-end static structural analysis workflow.

    :param config: dict with output directory, mesh size, loads, and image size.
    """
    if config is None:
        config = {
            "output_dir": "C:/Temp/Mechanical_Outputs",
            "element_size_m": 0.005,
            "force_y_n": -10000.0,
            "pressure_pa": 2000000.0,
            "image_width": 1920,
            "image_height": 1080
        }

    print("=========================================================")
    print("=== [Step 1/7] Set active unit system and model handles ===")
    print("=========================================================")
    ExtAPI.Application.ActiveUnitSystem = MechanicalUnitSystem.StandardMKS
    model = DataModel.Project.Model
    mesh = model.Mesh

    # Get or require an existing Static Structural analysis
    if len(model.Analyses) == 0:
        raise RuntimeError("No analysis system found. Create a Static Structural system first.")
    analysis = model.Analyses[0]
    settings = analysis.Children[0]
    solution = analysis.Solution
    print("Analysis name: {}".format(analysis.Name))

    print("\n=========================================================")
    print("=== [Step 2/7] Assign and verify body materials ===")
    print("=========================================================")
    all_bodies = model.Geometry.GetChildren(
        Ansys.Mechanical.DataModel.Enums.DataModelObjectCategory.Body, True
    )
    print("Detected {} geometry bodies".format(len(all_bodies)))
    for body in all_bodies:
        # Assign default Structural Steel if material is unset
        if not body.Material:
            body.Material = "Structural Steel"
        print("Body [{}] -> Material: {}".format(body.Name, body.Material))

    print("\n=========================================================")
    print("=== [Step 3/7] Generate mesh and run quality gate ===")
    print("=========================================================")
    mesh.Activate()
    mesh.ElementSize = Quantity("{} [m]".format(config["element_size_m"]))
    mesh.ElementOrder = Ansys.Mechanical.DataModel.Enums.ElementOrder.ProgramControlled
    print("Generating global mesh (target size: {} m)...".format(config["element_size_m"]))
    mesh.GenerateMesh()
    print("Mesh complete! Elements: {}, Nodes: {}".format(mesh.Elements, mesh.Nodes))

    # Mandatory mesh quality gate before solving
    stats = mesh.MeshStatistics
    max_skewness = stats.MaxSkewness
    min_ortho = stats.MinOrthogonalQuality
    print("Mesh quality: MaxSkewness = {:.4f} (< 0.85), MinOrtho = {:.4f} (> 0.15)".format(
        max_skewness, min_ortho
    ))

    if max_skewness > 0.95 or min_ortho < 0.05:
        raise ValueError("[FATAL] Severely distorted mesh (Skewness > 0.95 or Ortho < 0.05). Solve aborted.")
    elif max_skewness > 0.85 or min_ortho < 0.15:
        print("[WARNING] Mesh quality is in the warning band. Local refinement is recommended.")
    else:
        print("[PASS] Mesh quality meets engineering solve criteria.")

    print("\n=========================================================")
    print("=== [Step 4/7] Configure and stabilize assembly contacts ===")
    print("=========================================================")
    if len(model.Connections.Children) > 0:
        for conn_group in model.Connections.Children:
            for contact in conn_group.Children:
                if hasattr(contact, "ContactFormulation"):
                    # Use Augmented Lagrange with reduced normal stiffness factor
                    contact.ContactFormulation = Ansys.Mechanical.DataModel.Enums.ContactFormulation.AugmentedLagrange
                    contact.NormalStiffnessFactor = 0.1
                    contact.UpdateStiffness = Ansys.Mechanical.DataModel.Enums.UpdateContactStiffness.EachIteration
                    print("Contact [{}] configured with AugmentedLagrange and per-iteration stiffness update.".format(contact.Name))

    print("\n=========================================================")
    print("=== [Step 5/7] Apply supports and working loads ===")
    print("=========================================================")
    named_selections = model.NamedSelections.Children if hasattr(model, "NamedSelections") else []
    ns_dict = {ns.Name: ns for ns in named_selections}

    # 1. Apply fixed support
    fixed_support = analysis.AddFixedSupport()
    fixed_support.Name = "Bottom_Fixed_Support"
    if "NS_FIXED_SUPPORT" in ns_dict:
        fixed_support.Location = ns_dict["NS_FIXED_SUPPORT"]
    else:
        # Fallback: scope to first face of first body for demo purposes
        sample_face = all_bodies[0].GetGeoBody().Faces[0]
        sel_info = ExtAPI.SelectionManager.CreateSelectionInfo(
            Ansys.ACT.Interfaces.Common.SelectionTypeEnum.GeometryEntities
        )
        sel_info.Entities = [sample_face]
        fixed_support.Location = sel_info
    print("Fixed support applied.")

    # 2. Apply force load components
    force_load = analysis.AddForce()
    force_load.Name = "Top_Force_Load"
    force_load.DefineBy = Ansys.Mechanical.DataModel.Enums.LoadDefineBy.Components
    force_load.XComponent.Output.SetDiscreteValue(0, Quantity("0 [N]"))
    force_load.YComponent.Output.SetDiscreteValue(0, Quantity("{} [N]".format(config["force_y_n"])))
    force_load.ZComponent.Output.SetDiscreteValue(0, Quantity("0 [N]"))
    if "NS_LOAD_FACES" in ns_dict:
        force_load.Location = ns_dict["NS_LOAD_FACES"]
    else:
        sample_face_2 = all_bodies[0].GetGeoBody().Faces[-1]
        sel_info_2 = ExtAPI.SelectionManager.CreateSelectionInfo(
            Ansys.ACT.Interfaces.Common.SelectionTypeEnum.GeometryEntities
        )
        sel_info_2.Entities = [sample_face_2]
        force_load.Location = sel_info_2
    print("Force load applied: {} N".format(config["force_y_n"]))

    print("\n=========================================================")
    print("=== [Step 6/7] Configure solver settings and solve ===")
    print("=========================================================")
    settings.LargeDeflection = True
    settings.AutomaticTimeStepping = Ansys.Mechanical.DataModel.Enums.AutomaticTimeStepping.On
    settings.InitialSubsteps = 10
    settings.MinimumSubsteps = 5
    settings.MaximumSubsteps = 100
    settings.NewtonRaphsonType = Ansys.Mechanical.DataModel.Enums.NewtonRaphsonType.Full
    settings.LineSearch = Ansys.Mechanical.DataModel.Enums.LineSearchType.On

    print("Starting nonlinear structural solve (synchronous)...")
    analysis.Solve(True)
    print("Solve finished! Status: {}".format(solution.Status))

    print("\n=========================================================")
    print("=== [Step 7/7] Evaluate results and export contour images ===")
    print("=========================================================")
    # Add result objects
    total_disp = solution.AddTotalDeformation()
    total_disp.Name = "Total_Deformation"

    von_mises = solution.AddEquivalentStress()
    von_mises.Name = "Von_Mises_Stress"

    solution.EvaluateAllResults()

    print("---------------------------------------------------------")
    print(">>> Result Summary <<<")
    print("Max Total Deformation: {} {}".format(total_disp.Maximum.Value, total_disp.Maximum.Unit))
    print("Max Equivalent Stress: {:.2f} MPa".format(von_mises.Maximum.Value / 1e6))
    print("---------------------------------------------------------")

    # Export white-background PNG images
    out_dir = config["output_dir"]
    if not os.path.exists(out_dir):
        os.makedirs(out_dir)

    img_settings = Ansys.Mechanical.Graphics.GraphicsImageExportSettings()
    img_settings.Resolution = GraphicsResolutionType.NormalResolution
    img_settings.Background = GraphicsBackgroundType.White
    img_settings.Width = config["image_width"]
    img_settings.Height = config["image_height"]

    for res in [total_disp, von_mises]:
        try:
            res.Activate()
            Graphics.Camera.SetSpecificViewOrientation(ViewOrientationType.Iso)
            Graphics.Camera.SetFit()
            clean_name = res.Name.replace(" ", "_")
            save_path = os.path.join(out_dir, "{}.png".format(clean_name))
            Graphics.ExportImage(save_path, GraphicsImageExportFormat.PNG, img_settings)
            print("Exported image: {}".format(save_path))
        except Exception as e:
            print("Image export failed [{}]: {}".format(res.Name, str(e)))

    print("\n=== Static structural workflow completed ===")


if __name__ == "__main__":
    run_complete_static_structural_workflow()
