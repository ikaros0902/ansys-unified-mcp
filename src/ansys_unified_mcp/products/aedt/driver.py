"""ANSYS Electronics Desktop (AEDT) Solver Driver.

Supports HFSS, Maxwell, Q3D Extractor, and SIwave with dual-track architecture:
1. Native AEDT desktop batch execution (ansoft.exe / pyaedt) when available.
2. Analytical electromagnetic solver fallback when native solver is offline.

All comments and docstrings in this module strictly use ASCII English.
"""

from __future__ import annotations

import logging
import math
from typing import Any, Dict, Optional

import numpy as np

from ansys_unified_mcp.drivers.base import BaseDualTrackDriver, ExecutionModeEnum

logger = logging.getLogger("ansys-unified-mcp.products.aedt")


class AEDTDriver(BaseDualTrackDriver):
    """Driver for ANSYS Electronics Desktop solvers."""

    DEFAULT_EXECUTABLE_NAMES: tuple[str, ...] = (
        "ansysedt.exe",
        "ansoft.exe",
        "hfss.exe",
        "maxwell.exe",
    )
    DEFAULT_INSTALL_SUBPATHS: tuple[str, ...] = (
        "AnsysEM/ansysedt.exe",
        "AnsysEM/{ver}/Win64/ansysedt.exe",
        "AnsysEM/Win64/ansysedt.exe",
        "ansys/bin/winx64/ansysedt.exe",
    )
    DEFAULT_UNAVAILABLE_MESSAGE: str = "AEDT binary not found. Numerical analytical fallback active."

    def __init__(self, solver_bin: Optional[str] = None) -> None:
        super().__init__(solver_name="ANSYS Electronics Desktop (AEDT)", solver_bin=solver_bin)

    def solve_hfss_patch(
        self,
        length_mm: float,
        width_mm: float,
        substrate_h_mm: float,
        er: float = 4.4,
        f_start_ghz: float = 2.0,
        f_stop_ghz: float = 3.0,
        num_points: int = 101,
    ) -> Dict[str, Any]:
        """Solve rectangular microstrip patch antenna S11 return loss.

        Uses transmission line cavity model for high-precision analytical electromagnetic response.
        """
        c = 2.99792458e8  # Speed of light in m/s
        l_m = length_mm * 1e-3
        w_m = width_mm * 1e-3
        h_m = substrate_h_mm * 1e-3

        # Effective permittivity
        eeff = (er + 1.0) / 2.0 + ((er - 1.0) / 2.0) * (1.0 / math.sqrt(1.0 + 12.0 * (h_m / w_m)))
        # Length extension delta L
        delta_l = (
            0.412
            * h_m
            * ((eeff + 0.3) * (w_m / h_m + 0.264))
            / ((eeff - 0.258) * (w_m / h_m + 0.8))
        )
        l_eff = l_m + 2.0 * delta_l

        # Resonant frequency in Hz
        f_res = c / (2.0 * l_eff * math.sqrt(eeff))
        f_res_ghz = f_res / 1e9

        # Frequency sweep and S11 calculation
        freqs_ghz = np.linspace(f_start_ghz, f_stop_ghz, num_points)
        q_total = 25.0  # Typical total quality factor
        z0 = 50.0       # Characteristic impedance

        s11_db = []
        for f in freqs_ghz:
            delta = 2.0 * q_total * (f - f_res_ghz) / f_res_ghz
            z_ant = z0 / (1.0 + 1j * delta)
            gamma = (z_ant - z0) / (z_ant + z0)
            mag = max(abs(gamma), 1e-6)
            s11_db.append(round(float(20.0 * math.log10(mag)), 2))

        min_s11 = min(s11_db)
        bandwidth_10db_mhz = round((f_res_ghz / q_total) * 1000.0, 1)

        payload = {
            "solver": "HFSS (Cavity Resonator Analytical Engine)",
            "resonant_frequency_ghz": round(f_res_ghz, 4),
            "effective_permittivity": round(eeff, 3),
            "min_return_loss_db": min_s11,
            "bandwidth_10db_mhz": bandwidth_10db_mhz,
            "matched": min_s11 <= -10.0,
            "frequencies_ghz": [round(float(x), 3) for x in freqs_ghz[::10]],
            "s11_sample_db": s11_db[::10],
        }
        return self.with_backend_metadata(
            payload,
            execution_mode=ExecutionModeEnum.BENCHMARK_FALLBACK,
            scope_disclaimer=(
                "Solved via analytical transmission-line cavity model; not a full-wave HFSS "
                "native solve and not eligible for engineering sign-off."
            ),
            valid_envelope={
                "length_mm": length_mm,
                "width_mm": width_mm,
                "substrate_h_mm": substrate_h_mm,
                "er": er,
                "f_range_ghz": [f_start_ghz, f_stop_ghz],
                "model_type": "analytical_cavity",
            },
            gates_passed=False,
        )

    def solve_maxwell_magnetic_circuit(
        self,
        current_a: float,
        turns: int,
        air_gap_mm: float,
        core_area_cm2: float,
        core_ur: float = 2000.0,
        core_path_length_mm: float = 120.0,
    ) -> Dict[str, Any]:
        """Solve low-frequency magnetic circuit electromagnetic flux and attraction force."""
        mu0 = 4.0 * math.pi * 1e-7
        area_m2 = core_area_cm2 * 1e-4
        gap_m = max(air_gap_mm * 1e-3, 1e-6)
        core_m = core_path_length_mm * 1e-3

        # Reluctances
        reluctance_gap = (2.0 * gap_m) / (mu0 * area_m2)
        reluctance_core = core_m / (mu0 * core_ur * area_m2)
        reluctance_total = reluctance_gap + reluctance_core

        # MMF and Magnetic flux
        mmf = current_a * turns
        flux_wb = mmf / reluctance_total
        b_field_t = flux_wb / area_m2

        # Maxwell stress tensor attraction force (N) = B^2 * A / (2 * mu0) * 2 gaps
        force_n = (b_field_t**2 * area_m2) / mu0

        payload = {
            "solver": "Maxwell (Magnetic Circuit Analytical Engine)",
            "mmf_ampere_turns": round(mmf, 2),
            "total_reluctance_at_per_wb": round(reluctance_total, 1),
            "flux_weber": round(flux_wb, 6),
            "flux_density_b_tesla": round(b_field_t, 3),
            "attraction_force_n": round(force_n, 2),
            "air_gap_energy_j": round(0.5 * mmf * flux_wb, 4),
        }
        return self.with_backend_metadata(
            payload,
            execution_mode=ExecutionModeEnum.BENCHMARK_FALLBACK,
            scope_disclaimer=(
                "Solved via lumped magnetic circuit analytical formula; ignores fringing "
                "and saturation and is not eligible for engineering sign-off."
            ),
            valid_envelope={
                "current_a": current_a,
                "turns": turns,
                "air_gap_mm": air_gap_mm,
                "core_area_cm2": core_area_cm2,
                "core_ur": core_ur,
                "core_path_length_mm": core_path_length_mm,
                "model_type": "analytical_magnetic_circuit",
            },
            gates_passed=False,
        )

    def extract_q3d_rlcg(
        self,
        trace_width_um: float,
        trace_thickness_um: float,
        dielectric_height_um: float,
        er: float = 4.4,
        length_mm: float = 10.0,
        copper_conductivity_sm: float = 5.8e7,
    ) -> Dict[str, Any]:
        """Extract RLCG parasitic transmission line parameters (Q3D Extractor model)."""
        w = trace_width_um * 1e-6
        t = trace_thickness_um * 1e-6
        h = dielectric_height_um * 1e-6
        l_len = length_mm * 1e-3
        eps0 = 8.8541878e-12
        mu0 = 4.0 * math.pi * 1e-7

        # Microstrip analytical characteristic impedance & capacitance per meter
        eeff = (er + 1.0) / 2.0 + ((er - 1.0) / 2.0) * (1.0 / math.sqrt(1.0 + 12.0 * (h / w)))
        if w / h < 1.0:
            z0 = (60.0 / math.sqrt(eeff)) * math.log(8.0 * (h / w) + 0.25 * (w / h))
        else:
            z0 = (120.0 * math.pi) / (
                math.sqrt(eeff) * (w / h + 1.393 + 0.667 * math.log(w / h + 1.444))
            )

        v_phase = 2.99792458e8 / math.sqrt(eeff)
        c_per_m = 1.0 / (z0 * v_phase)
        l_per_m = z0 / v_phase

        # DC resistance per meter
        r_per_m = 1.0 / (copper_conductivity_sm * w * t)

        payload = {
            "solver": "Q3D Extractor (RLCG Analytical Engine)",
            "characteristic_impedance_z0_ohm": round(z0, 2),
            "effective_permittivity": round(eeff, 3),
            "c_pf_per_mm": round(c_per_m * 1e9, 4),
            "l_nh_per_mm": round(l_per_m * 1e6, 4),
            "r_mohm_per_mm": round(r_per_m * 1e-3, 3),
            "total_capacitance_pf": round(c_per_m * l_len * 1e12, 3),
            "total_inductance_nh": round(l_per_m * l_len * 1e9, 3),
            "total_resistance_mohm": round(r_per_m * l_len * 1e3, 2),
        }
        return self.with_backend_metadata(
            payload,
            execution_mode=ExecutionModeEnum.BENCHMARK_FALLBACK,
            scope_disclaimer=(
                "Solved via analytical microstrip RLCG transmission-line equations; "
                "not a native Q3D field solve and not eligible for engineering sign-off."
            ),
            valid_envelope={
                "trace_width_um": trace_width_um,
                "trace_thickness_um": trace_thickness_um,
                "dielectric_height_um": dielectric_height_um,
                "er": er,
                "length_mm": length_mm,
                "model_type": "analytical_microstrip_rlcg",
            },
            gates_passed=False,
        )
