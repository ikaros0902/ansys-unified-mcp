"""Sanitization constants, key sets, and compiled regex rules for DataSanitizer."""

from __future__ import annotations

import re
from typing import Set

# Redaction Marker Constants
REDACTED_PROPRIETARY_ALLOY: str = "<REDACTED_PROPRIETARY_ALLOY_COEFFICIENTS>"
REDACTED_ASPHERIC_COEFF: str = "<REDACTED_ASPHERIC_COEFF>"
REDACTED_LICENSE_SERVER: str = "<REDACTED_LICENSE_SERVER>"
REDACTED_USER: str = "<REDACTED_USER>"
REDACTED_API_KEY: str = "<REDACTED_API_KEY>"
REDACTED_SECRET: str = "<REDACTED_SECRET>"
REDACTED_TOKEN: str = "<REDACTED_TOKEN>"
REDACTED_GEO: str = "<REDACTED_GEO_COORDINATES>"

GENERIC_COMP_PREFIX: str = "COMP_"
GENERIC_ZONE_PREFIX: str = "ZONE_"
GENERIC_PROJ_PREFIX: str = "PROJ_GENERIC_"

# Allowed Standard Linear Elastic & Metadata Keys (Case-insensitive matching)
_ALLOWED_LINEAR_KEYS: Set[str] = {
    # Modulus of Elasticity
    "youngs_modulus", "elastic_modulus", "young_modulus", "modulus_of_elasticity",
    "ex", "ey", "ez", "e",
    # Poisson's Ratio
    "poissons_ratio", "poisson_ratio", "prxy", "pryz", "prxz", "nuxy", "nu",
    # Shear Modulus
    "shear_modulus", "gxy", "gyz", "gxz", "g",
    # Density
    "density", "dens", "rho",
    # Linear Thermal Expansion
    "secant_cte", "instantaneous_cte", "cte", "thermal_expansion", "alpx", "alpy", "alpz",
    # Thermal Conductivity
    "thermal_conductivity", "kxx", "kyy", "kzz", "k",
    # Specific Heat
    "specific_heat", "cp", "c_p",
    # General descriptive metadata
    "name", "id", "material_name", "material_type", "type", "unit", "units",
    "unit_system", "category", "display_name", "status", "description",
}

# Proprietary Material Keywords Requiring Redaction
_PROPRIETARY_MATERIAL_KEYS: Set[str] = {
    # Johnson-Cook Model
    "johnson_cook", "jc", "jc_parameters", "jc_model", "johnson_cook_plasticity",
    "jc_a", "jc_b", "jc_n", "jc_c", "jc_m",
    "jc_t_melt", "jc_t_room", "jc_eps0", "jc_t_ref",
    "t_melt", "t_room", "t_ref", "eps0", "epso",
    # Johnson-Cook single-letter parameters (when in material context)
    "a", "b", "n", "c", "m",
    # Cowper-Symonds Strain Rate Model
    "cowper_symonds", "cs", "cs_parameters", "cowper_symonds_c", "cowper_symonds_p",
    "cs_c", "cs_p", "src", "srp", "p",
    # Tabular Stress-Strain & Plasticity Hardening Curves
    "stress_strain", "stress_strain_curve", "stress_strain_table", "stress_strain_data",
    "plastic_strain", "true_stress", "true_strain", "engineering_stress", "engineering_strain",
    "effective_stress", "effective_plastic_strain", "yield_stress_table",
    "hardening_table", "miso_table", "biso_table", "kinematic_hardening",
    "multilinear_isotropic_hardening", "bilinear_isotropic_hardening",
    "sn_curve", "wohler_curve", "fatigue_data", "creep_data", "plasticity",
    # Granta Design / MI References
    "granta", "granta_id", "granta_mi_id", "record_id", "proprietary_alloys",
    "producer_data", "supplier_data", "patent_ref", "proprietary_coefficients",
}

# Optical Higher-Order Aspheric Keys (4th Order and Above)
_HIGHER_ORDER_OPTICAL_KEYS: Set[str] = {
    "a4", "a6", "a8", "a10", "a12", "a14", "a16", "a18", "a20",
    "a_4", "a_6", "a_8", "a_10", "a_12", "a_14", "a_16", "a_18", "a_20",
    "alpha_2", "alpha_3", "alpha_4", "alpha_5", "alpha_6",
    "c4", "c6", "c8", "c10", "c12",
    "coeff_4", "coeff_6", "coeff_8", "coeff_10",
}

# MCP 信封脫敏專用鍵名分類：保留結構化檔案路徑與命令欄位（避免破壞 tmp_path 與 isfile 驗證），僅脫敏憑證/授權字串
_ENVELOPE_STRUCTURAL_PATH_KEYS: Set[str] = {
    "file_path", "script_path", "working_dir", "workdir",
    "output_log", "log_path", "out_file", "project_file",
    "input_file", "journal", "journal_file", "log_file",
    "result_file", "k_file", "cfile", "archive", "artifacts",
    "command", "solver_bin", "executable", "solver_executable",
    "prepost_executable", "uploaded", "config_path", "path",
    "job_dir", "project_dir", "wbpj_path", "output_path",
    "save_path", "export_path", "file",
}

_ENVELOPE_SECRET_KEYS: Set[str] = {
    "api_key", "apikey", "secret", "password", "passwd", "pwd",
    "access_token", "auth_token", "bearer_token", "private_key",
    "credential", "credentials", "license_server",
    "ansyslmd_license_file", "lm_license_file",
}

_ENVELOPE_MATERIAL_CONTAINER_KEYS: Set[str] = {
    "material_properties", "material_models", "constitutive_model",
    "plasticity_model", "johnson_cook", "cowper_symonds",
    "stress_strain_curve", "mat_prop",
}

_ENVELOPE_BOM_CONTAINER_KEYS: Set[str] = {
    "bill_of_materials", "bill_of_material", "bom",
    "components", "parts_list", "part_list",
}

_ENVELOPE_OPTICAL_CONTAINER_KEYS: Set[str] = {
    "optical_prescription", "optical_parameters", "aspheric_coefficients",
    "lens_prescription", "zemax_parameters",
}

# 避免 top-level 單字母鍵 (a, b, c, m, n, p) 與一般結果欄位衝突，僅於顯式本構鍵時直接遮罩
_ENVELOPE_EXPLICIT_PROPRIETARY_MATERIAL_KEYS: Set[str] = _PROPRIETARY_MATERIAL_KEYS - {
    "a", "b", "c", "m", "n", "p", "t_ref", "granta", "record_id",
}

# Regex Patterns for String Redaction
_RE_GRANTA: re.Pattern = re.compile(
    r"(?i)\bGranta(?:\s+(?:MI|Design))?(?:[-_\sA-Za-z0-9]+)?",
    re.IGNORECASE,
)

_RE_JC_TEXT: re.Pattern = re.compile(
    r"(?i)\b(?:Johnson[-_ ]Cook|JC)\b[^\n\r]*",
    re.IGNORECASE,
)

_RE_JC_EXPLICIT_TEXT: re.Pattern = re.compile(
    r"(?i)\bJohnson[-_ ]Cook\b[^\n\r]*",
    re.IGNORECASE,
)

_RE_CS_TEXT: re.Pattern = re.compile(
    r"(?i)\b(?:Cowper[-_ ]Symonds|CS)\b[^\n\r]*",
    re.IGNORECASE,
)

# 信封內僅匹配完整 Cowper-Symonds，避免誤傷 Mechanical/SpaceClaim 常見的 Coordinate System (CS) 縮寫
_RE_CS_EXPLICIT_TEXT: re.Pattern = re.compile(
    r"(?i)\bCowper[-_ ]Symonds\b[^\n\r]*",
    re.IGNORECASE,
)

_RE_DYNA_MAT_15: re.Pattern = re.compile(
    r"(\*MAT_(?:JOHNSON_COOK|015)[\s\S]*?)(?=\n\*[A-Z]|\Z)",
    re.IGNORECASE,
)

_RE_APDL_MISO: re.Pattern = re.compile(
    r"(?i)(TB,(?:MISO|PLAS|BISO|KINH)[^\n\r]*[\r\n]+(?:(?:TB[A-Z0-9]+|\s*!)[^\n\r]*[\r\n]*)+)",
    re.IGNORECASE,
)

_RE_ZEMAX_PARM_HIGH: re.Pattern = re.compile(
    r"(?i)^(\s*PARM\s+([2-9]|\d{2,})\s+)[^\r\n]+",
    re.MULTILINE,
)

_RE_ASPHERIC_COEFF_TXT: re.Pattern = re.compile(
    r"(?i)\b(a_?0*[468]|a_?1[0-9]|alpha_0*[2-9]|c_?0*[468]|coeff_0*[468])\s*[:=]\s*[-+]?[0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?",
    re.IGNORECASE,
)

_RE_FLEXNET_PORT_HOST: re.Pattern = re.compile(
    r"\b(\d{4,5})@([a-zA-Z0-9.\-_]+)\b"
)

_RE_FLEXNET_IP_PORT: re.Pattern = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[0-1])\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}):(?:1055|2325|2700[0-9])\b"
)

_RE_FLEXNET_ENV: re.Pattern = re.compile(
    r"(?i)\b(ANSYSLMD_LICENSE_FILE|LM_LICENSE_FILE)\s*=\s*['\"]?[^'\";\r\n]+['\"]?"
)

_RE_WIN_USER_PATH: re.Pattern = re.compile(
    r"(?i)\b([a-zA-Z]:[\\/]+Users[\\/]+)([^\\/\s:;\"\'\<\>]+)"
)

_RE_UNC_USER_PATH: re.Pattern = re.compile(
    r"(?i)(\\\\Users\\\\)([^\\/\s:;\"\'\<\>]+)"
)

_RE_API_KEY_GOOGLE: re.Pattern = re.compile(r"\bAIza[0-9A-Za-z\-_]{30,40}\b")
_RE_API_KEY_OPENAI: re.Pattern = re.compile(r"\bsk-(?:proj-)?[a-zA-Z0-9_\-]{20,}\b")
_RE_API_KEY_ANTHROPIC: re.Pattern = re.compile(r"\bsk-ant-[a-zA-Z0-9_\-]{20,}\b")
_RE_BEARER_TOKEN: re.Pattern = re.compile(r"\bBearer\s+[a-zA-Z0-9\-._~+/]+=*\b")
_RE_GENERIC_SECRET: re.Pattern = re.compile(
    r"(?i)\b(password|passwd|pwd|api[-_]?key|secret|access[-_]?token)\s*[:=]\s*['\"]?([^\s\"';&]{6,})['\"]?"
)

_RE_GPS_COORDS: re.Pattern = re.compile(
    r"\b[-+]?([0-8]?\d\.\d{3,}|90\.0{3,})\s*,\s*[-+]?(1[0-7]\d\.\d{3,}|180\.0{3,}|[0-9]?\d\.\d{3,})\b"
)

_RE_PCB_PART_NUMBER: re.Pattern = re.compile(
    r"\b(?:\d{3}-\d{5}(?:-[A-Za-z0-9]+)?|(?:IPN|MPN|PN)[-:#\s]+[A-Za-z0-9\-_]{4,}|(?:TPS\d{5}|STM32[A-Z0-9]+|MAX\d{3,4}|XC[0-9A-Z]{4,})[A-Za-z0-9\-]*)\b",
    re.IGNORECASE,
)

_RE_PROJECT_CODENAME: re.Pattern = re.compile(
    r"\b(?:Project\s+([A-Za-z0-9_\-]+)|ITAR\b|DARPA\b|NAVSEA\b|AFRL\b|USAF\b|Skunkworks\b|Blackhawk\b|Aegis\b)",
    re.IGNORECASE,
)
