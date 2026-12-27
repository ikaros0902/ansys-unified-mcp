# -*- coding: utf-8 -*-
"""
ANSYS Mechanical universal boundary condition script (apply_boundary_conditions.py).

Switches logic by bc_mode across static / thermal / shock:
- static  : Static structural BCs (Fixed/Displacement/Force/Pressure).
- thermal : Thermal BCs (Convection/Radiation/HeatFlux/Temperature).
- shock   : LS-DYNA shock pulse BCs (InitialVelocity from half-sine delta-v).

Designed as an IronPython ACT execution template. At runtime in the Mechanical
ACT scripting console, ExtAPI / Model / Quantity / LoadDefineBy are injected.
All comments and docstrings are pure ASCII English for IronPython 2.7 safety.
"""

import math


# Shock G conversion constant: 1G = 9806.65 mm/s^2 (standard gravity)
G_TO_MM_S2 = 9806.65


def compute_half_sine_delta_v(shock_g, pulse_duration_s):
    """
    Compute total velocity change (Delta-V) for a half-sine shock pulse.

    Formula (see references/shock_pulse_boundary_conditions.md Section 1):
        a(t) = A0 * sin(pi * t / T)
        delta_v = 2 * A0 * T / pi

    Args:
        shock_g: Peak shock acceleration (unit: G).
        pulse_duration_s: Pulse duration (unit: s).

    Returns:
        delta_v_mm_s: Total velocity change (unit: mm/s).
    """
    a0_mm_s2 = shock_g * G_TO_MM_S2
    delta_v_mm_s = (2.0 * a0_mm_s2 * pulse_duration_s) / math.pi
    return delta_v_mm_s


def apply_static_boundary(analysis, bc_config):
    """
    Apply static structural boundary conditions (Fixed/Force/Pressure).

    Full API examples are in ansys-mechanical/references/boundary_conditions_and_loads.md.
    This function demonstrates parameter routing only.

    Args:
        analysis: Mechanical analysis object (Model.Analyses[i]).
        bc_config: dict containing "bc_type" and "location_ns".
    """
    bc_type = bc_config.get("bc_type")
    location_ns = bc_config.get("location_ns")

    if bc_type == "fixed":
        fixed_support = analysis.AddFixedSupport()
        fixed_support.Name = bc_config.get("name", "FixedSupport_Auto")
        fixed_support.Location = _get_named_selection(location_ns)
        return fixed_support

    if bc_type == "force":
        force = analysis.AddForce()
        force.Name = bc_config.get("name", "Force_Auto")
        force.Location = _get_named_selection(location_ns)
        force.DefineBy = _load_define_by_components()
        components = bc_config.get("component_values", {"X": 0, "Y": 0, "Z": 0})
        _set_force_components(force, components)
        return force

    if bc_type == "pressure":
        pressure = analysis.AddPressure()
        pressure.Name = bc_config.get("name", "Pressure_Auto")
        pressure.Location = _get_named_selection(location_ns)
        pressure.Magnitude.Output.SetDiscreteValue(0, _quantity(bc_config.get("magnitude", "0 [MPa]")))
        return pressure

    raise ValueError("Unsupported static bc_type: {0}. Refer to ansys-mechanical docs.".format(bc_type))


def apply_thermal_boundary(analysis, bc_config):
    """
    Apply thermal boundary conditions (Convection/Radiation/HeatFlux/Temperature).

    See references/thermal_boundary_conditions.md for detailed API examples.

    Args:
        analysis: Mechanical thermal analysis object.
        bc_config: dict containing "bc_type" and "location_ns".
    """
    bc_type = bc_config.get("bc_type")
    location_ns = bc_config.get("location_ns")

    if bc_type == "convection":
        conv = analysis.AddConvection()
        conv.Name = bc_config.get("name", "Convection_Auto")
        conv.Location = _get_named_selection(location_ns)
        conv.FilmCoefficient.Output.SetDiscreteValue(
            0, _quantity(bc_config.get("htc_value", "15 [W m^-2 C^-1]"))
        )
        conv.AmbientTemperature.Output.SetDiscreteValue(
            0, _quantity(bc_config.get("ambient_temp", "25 [C]"))
        )
        return conv

    if bc_type == "radiation":
        rad = analysis.AddRadiation()
        rad.Name = bc_config.get("name", "Radiation_Auto")
        rad.Location = _get_named_selection(location_ns)
        rad.Emissivity.Output.SetDiscreteValue(
            0, _quantity(bc_config.get("emissivity", "0.85 [m^-1 m^-1]"))
        )
        rad.AmbientTemperature.Output.SetDiscreteValue(
            0, _quantity(bc_config.get("ambient_temp", "25 [C]"))
        )
        return rad

    if bc_type == "heat_flux":
        hf = analysis.AddHeatFlux()
        hf.Name = bc_config.get("name", "HeatFlux_Auto")
        hf.Location = _get_named_selection(location_ns)
        hf.Magnitude.Output.SetDiscreteValue(
            0, _quantity(bc_config.get("magnitude", "0 [W m^-2]"))
        )
        return hf

    if bc_type == "temperature":
        temp = analysis.AddTemperature()
        temp.Name = bc_config.get("name", "Temperature_Auto")
        temp.Location = _get_named_selection(location_ns)
        temp.Magnitude.Output.SetDiscreteValue(
            0, _quantity(bc_config.get("magnitude", "25 [C]"))
        )
        return temp

    raise ValueError("Unsupported thermal bc_type: {0}".format(bc_type))


def apply_shock_boundary(analysis, bc_config):
    """
    Apply LS-DYNA shock pulse boundary condition (InitialVelocity from half-sine pulse).

    See references/shock_pulse_boundary_conditions.md for derivation and examples.
    Configure Analysis Settings (Hourglass/TSSFAC/double precision) separately
    via shock-analysis-workflow 06-constraint-load.

    Args:
        analysis: LS-DYNA Explicit Dynamics analysis object.
        bc_config: dict with "shock_g", "pulse_duration", "shock_axis", and "location_ns".
    """
    shock_g = bc_config.get("shock_g")
    pulse_duration = bc_config.get("pulse_duration")
    shock_axis = bc_config.get("shock_axis", "-Y")  # Format: sign + axis
    location_ns = bc_config.get("location_ns")

    delta_v_mm_s = compute_half_sine_delta_v(shock_g, pulse_duration)

    sign = shock_axis[0]  # "+" or "-"
    axis = shock_axis[1].upper()  # "X" / "Y" / "Z"
    signed_delta_v = delta_v_mm_s if sign == "+" else -delta_v_mm_s

    ini_vel = analysis.AddInitialVelocity()
    ini_vel.Name = bc_config.get("name", "Scr_Initial_vel_{0}".format(shock_axis))
    ini_vel.Location = _get_named_selection(location_ns)
    ini_vel.DefineBy = _load_define_by_components()

    _set_velocity_component(ini_vel, axis, signed_delta_v)

    return ini_vel


def apply_boundary_conditions(analysis, bc_mode, bc_config):
    """
    Unified entry point: route to the handler matching bc_mode.

    Args:
        analysis: Mechanical analysis object.
        bc_mode: "static" / "thermal" / "shock".
        bc_config: dict, see individual handler docstrings.

    Returns:
        The newly created boundary condition object.
    """
    if bc_mode == "static":
        return apply_static_boundary(analysis, bc_config)
    if bc_mode == "thermal":
        return apply_thermal_boundary(analysis, bc_config)
    if bc_mode == "shock":
        return apply_shock_boundary(analysis, bc_config)
    raise ValueError("Unknown bc_mode: {0}. Must be static/thermal/shock.".format(bc_mode))


# --------------------------------------------------------------------------
# ACT environment helpers (injected by ExtAPI/Quantity at runtime)
# --------------------------------------------------------------------------

def _get_named_selection(name):
    """Get a Named Selection object via ExtAPI (injected at runtime)."""
    return ExtAPI.DataModel.GetObjectsByName(name)[0]  # noqa: F821


def _quantity(value_str):
    """Wrap Quantity construction (injected at runtime)."""
    return Quantity(value_str)  # noqa: F821


def _load_define_by_components():
    """Return LoadDefineBy.Components enum (injected at runtime)."""
    return LoadDefineBy.Components  # noqa: F821


def _set_force_components(force_obj, components):
    """Set 3-axis Force components from dict."""
    if "X" in components:
        force_obj.XComponent.Output.SetDiscreteValue(0, _quantity("{0} [N]".format(components["X"])))
    if "Y" in components:
        force_obj.YComponent.Output.SetDiscreteValue(0, _quantity("{0} [N]".format(components["Y"])))
    if "Z" in components:
        force_obj.ZComponent.Output.SetDiscreteValue(0, _quantity("{0} [N]".format(components["Z"])))


def _set_velocity_component(vel_obj, axis, value_mm_s):
    """Set a single InitialVelocity axis component; leave others at default 0."""
    quantity_str = "{0} [mm sec^-1]".format(value_mm_s)
    if axis == "X":
        vel_obj.XComponent = _quantity(quantity_str)
    elif axis == "Y":
        vel_obj.YComponent = _quantity(quantity_str)
    elif axis == "Z":
        vel_obj.ZComponent = _quantity(quantity_str)
    else:
        raise ValueError("Unknown axis: {0}".format(axis))
