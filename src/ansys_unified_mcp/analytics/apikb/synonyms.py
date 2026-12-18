"""ANSYS API 與模擬領域同義詞擴展表 (Engineering Synonyms).

將常見 CAE / CFD / 結構力學 / 網格工程詞彙對應至 ANSYS API 與文件常見符號及關鍵字，
用以補強 FTS5 trigram 檢索對概念詞與短詞的召回率。
"""

from __future__ import annotations

import re

ENGINEERING_SYNONYMS: dict[str, tuple[str, ...]] = {
    "von mises": ("EquivalentStress", "VonMises", "von-mises", "stress"),
    "y+": ("turbulence", "wall_yplus", "WallYPlus", "yplus", "sst"),
    "yplus": ("turbulence", "y+", "WallYPlus", "sst"),
    "cantilever": ("beam", "BEAM188", "FixedSupport", "deflection", "bending"),
    "tetrahedral": ("tet", "Tetrahedrons", "PatchConforming", "MeshMethod"),
    "heat flux": ("HeatFlux", "HeatFluxProbe", "TotalHeatFlux", "ThermalCondition"),
    "natural frequency": ("Modal", "ModalAnalysis", "NaturalFrequency", "MODOPT", "Frequency"),
    "drop test": ("ExplicitDynamics", "DropTest", "INITIAL_VELOCITY", "Impact", "lsdyna"),
    "thermal warpage": ("ThermalStress", "ThermalStrain", "SteadyStateThermal", "DirectionalDeformation"),
    "fixed support": ("FixedSupport", "AddFixedSupport", "Support", "constraint"),
    "boundary condition": ("BoundaryCondition", "Support", "Pressure", "Force", "FixedSupport"),
    "mesh": ("Mesh", "MeshControl", "GenerateMesh", "Sizing", "PrimeMesh"),
    "hexahedral": ("hex", "HexDominant", "MultiZone", "Sweep", "PolyHexcore"),
    "contact": ("ContactRegion", "Contact", "Bonded", "Frictional", "Frictionless"),
    "bolt": ("BoltPretension", "AddBoltPretension", "Preload", "Pretension"),
    "fatigue": ("FatigueTool", "Life", "SafetyFactor", "Damage"),
    "buckling": ("LinearBuckling", "EigenvalueBuckling", "LoadMultiplier"),
    "harmonic": ("HarmonicResponse", "AddHarmonicResponseAnalysis", "FrequencyResponse"),
    "random vibration": ("RandomVibration", "PSD", "PowerSpectralDensity"),
    "turbulence": ("Turbulence", "k-omega", "SST", "k-epsilon", "Realizable"),
    "conjugate heat transfer": ("CHT", "CoupledThermal", "SystemCoupling", "Energy"),
    "pressure": ("Pressure", "AddPressure", "SurfaceLoad"),
    "displacement": ("DirectionalDeformation", "TotalDeformation", "Displacement", "Deformation"),
    "shear": ("ShearStress", "MaximumShearStress", "Torsion"),
    "principal stress": ("MaximumPrincipalStress", "MinimumPrincipalStress", "PrincipalStress"),
    "modal": ("Modal", "ModalAnalysis", "AddModalAnalysis", "NaturalFrequency"),
    "parametric": ("DesignXplorer", "Parameter", "optiSLang", "Optimization"),
    "sensitivity": ("optiSLang", "MOP", "Sensitivity", "CoP"),
    "cfd": ("Fluent", "CFX", "Fluid", "launch_fluent", "Velocity"),
    "fea": ("Mechanical", "MAPDL", "StaticStructural", "launch_mapdl"),
    "pcb": ("Sherlock", "AEDT", "Icepak", "Warpage"),
    "midsurface": ("Midsurface", "MidSurface", "Shell", "Thickness"),
    "eigenvalue": ("Eigenvalue", "Modal", "MODOPT", "Buckling"),
    "nonlinear": ("LargeDeflection", "NewtonRaphson", "Plasticity", "Contact"),
}

_TOKEN_RE = re.compile(r"[a-z0-9_+]+")


def expand_query_terms(query: str) -> list[str]:
    """依據工程同義詞表擴展查詢詞彙，保留順序並去除重複與原詞本身。"""
    if not query or not query.strip():
        return []
    q_lower = " ".join(query.strip().lower().split())
    tokens = set(_TOKEN_RE.findall(q_lower))

    expansions: list[str] = []
    seen: set[str] = {q_lower}

    def _add_terms(terms: tuple[str, ...]) -> None:
        for term in terms:
            t_low = term.lower()
            if t_low not in seen:
                seen.add(t_low)
                expansions.append(term)

    if q_lower in ENGINEERING_SYNONYMS:
        _add_terms(ENGINEERING_SYNONYMS[q_lower])

    for key, terms in ENGINEERING_SYNONYMS.items():
        if key == q_lower:
            continue
        if " " in key or "+" in key or "-" in key:
            if key in q_lower:
                _add_terms(terms)
        elif key in tokens:
            _add_terms(terms)

    return expansions
