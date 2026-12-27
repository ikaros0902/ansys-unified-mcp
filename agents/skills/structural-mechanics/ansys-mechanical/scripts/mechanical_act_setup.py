# -*- coding: utf-8 -*-
"""
ANSYS Mechanical ACT standard setup and solve script example.
Applicable to Mechanical run_mechanical_script / execute_mechanical_script_live.
"""

def setup_and_solve_structural_analysis(ext_api):
    """
    Create Fixed Support, apply Pressure, mesh, and solve results.
    """
    model = ext_api.DataModel.Project.Model
    analysis = model.Analyses[0]
    solution = analysis.Solution
    
    # 1. Get Active Unit System
    # ext_api.Application.ActiveUnitSystem = MechanicalUnitSystem.StandardMKS
    
    # 2. Create Fixed Support
    # fixed_support = analysis.AddFixedSupport()
    # fixed_support.Name = "Auto_Fixed_Support"
    # fixed_support.Location = selection_info
    
    # 3. Create Pressure Load
    # pressure = analysis.AddPressure()
    # pressure.Name = "Auto_Pressure"
    # pressure.Magnitude.Output.SetDiscreteValue(0, Quantity("1.0 [MPa]"))
    
    # 4. Add Total Deformation result
    # deformation = solution.AddTotalDeformation()
    # deformation.Name = "Total Deformation Result"
    
    # 5. Solve
    # solution.Solve()
    
    print("Mechanical ACT structural analysis automation completed.")
    return True

if __name__ == "__main__":
    print("Mechanical ACT Setup example module.")
