# -*- coding: utf-8 -*-
"""
ANSYS Mechanical ACT Scripting Foundation & Automation Runner.
"""
def execute_mechanical_automation():
    """
    Mechanical automation base template script.
    """
    try:
        model = ExtAPI.DataModel.Project.Model
        geometry = model.Geometry
        mesh = model.Mesh
        analyses = model.Analyses
        
        print("Mechanical Model Info:")
        print(" -> Geometry Bodies: {}".format(geometry.Children.Count))
        print(" -> Mesh Nodes: {}".format(mesh.Nodes))
        print(" -> Analyses: {}".format(analyses.Count))
        return True
    except NameError:
        print("Note: Run this script in ANSYS Mechanical ACT Scripting Console or via PyMechanical run_python_script.")
        return False

if __name__ == "__main__":
    execute_mechanical_automation()
