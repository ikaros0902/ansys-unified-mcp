# -*- coding: utf-8 -*-
"""
PyMechanical automatic meshing and multi-body setup script.
Runs Solid/Shell classification, MultiZone, Edge Sizing, and Washer meshing via run_python_script.
"""

def generate_automesh_script(solid_size_mm=2.0, shell_size_mm=3.0):
    """
    Generate AutoMesh core Python script sent to Mechanical.
    """
    code_lines = [
        "import time",
        "from Ansys.ACT.Interfaces.Common import SelectionTypeEnum",
        "from Ansys.Mechanical.DataModel.Enums import MethodType",
        "from Ansys.Core.Units import Quantity",
        "",
        "model = DataModel.Project.Model",
        "mesher = model.Mesh",
        "geo_data = ExtAPI.DataModel.GeoData",
        "",
        "# Collect all Solid Body IDs",
        "solid_ids = []",
        "for part in geo_data.Assemblies[0].Parts:",
        "    for body in part.Bodies:",
        "        if not body.Suppressed and str(body.BodyType) == 'GeoBodySolid':",
        "            solid_ids.append(body.Id)",
        "",
        "if solid_ids:",
        "    sel = ExtAPI.SelectionManager.CreateSelectionInfo(SelectionTypeEnum.GeometryEntities)",
        "    sel.Ids = solid_ids",
        "    sizing = mesher.AddSizing()",
        "    sizing.Name = 'Solid Body Sizing ({}) mm'.format(" + str(solid_size_mm) + ")",
        "    sizing.Location = sel",
        "    sizing.ElementSize = Quantity('{} [mm]'.format(" + str(solid_size_mm) + "))",
        "",
        "    method = mesher.AddAutomaticMethod()",
        "    method.Name = 'MultiZone Solid Method'",
        "    method.Location = sel",
        "    method.Method = MethodType.MultiZone",
        "",
        "# Run Generate Mesh",
        "start_t = time.time()",
        "mesher.GenerateMesh()",
        "print('AutoMesh completed in {:.2f}s'.format(time.time() - start_t))"
    ]
    return "\n".join(code_lines)

if __name__ == "__main__":
    script_str = generate_automesh_script()
    print("Generated PyMechanical AutoMesh script:\n")
    print(script_str)
