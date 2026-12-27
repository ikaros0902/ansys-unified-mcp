# -*- coding: utf-8 -*-
"""
ACT Wizard Programmatic Invocation Script.
"""
def invoke_wizard_step(wizard_name="MECH_AutoMesh", step_index=0, properties=None):
    """
    Programmatically invoke an installed ACT Wizard extension (.wbex) via ExtAPI.ExtensionManager.
    """
    try:
        ext_mgr = ExtAPI.ExtensionManager
        wizard = ext_mgr.GetWizardByName(wizard_name)
        if wizard is None:
            print("Wizard extension not found: {}".format(wizard_name))
            return False
        
        wizard.Open()
        step = wizard.Steps[step_index]
        if properties:
            for group_name, prop_dict in properties.items():
                for prop_key, prop_val in prop_dict.items():
                    step.Properties[group_name].Properties[prop_key].Value = prop_val
        step.Update()  # Equivalent to clicking Submit
        print("Successfully invoked Wizard: {}".format(wizard_name))
        return True
    except Exception as e:
        print("ACT Wizard invocation failed: {}".format(e))
        return False

if __name__ == "__main__":
    invoke_wizard_step()
