# -*- coding: utf-8 -*-
"""PyAnsys compatibility, deprecation, license, channel-security, and destructive-op guardrails.

Covers Gate B, Gate C, and Gate D rules for FP-Story-09 in pure ASCII.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from typing import Any, Mapping, Optional

# Channels that use unauthenticated HTTP or plain TCP and must NEVER be labeled tls/mtls.
PLAIN_TCP_OR_HTTP_CHANNELS: dict[str, dict[str, Any]] = {
    "ansys-geometry-mcp": {
        "protocol": "http",
        "supports_tls": False,
        "supports_mtls": False,
        "security_label": "unauthenticated_http",
        "advisory": "ansys-geometry-mcp HTTP transport has no built-in authentication; bind localhost only.",
    },
    "pyoptislang": {
        "package": "ansys-optislang-core",
        "protocol": "tcp",
        "supports_tls": False,
        "supports_mtls": False,
        "security_label": "plain_tcp",
        "advisory": "PyOptiSLang uses plain TCP/IPC by default and must not be labeled tls or mtls.",
    },
    "pyturbogrid": {
        "package": "ansys-turbogrid-core",
        "protocol": "tcp",
        "supports_tls": False,
        "supports_mtls": False,
        "security_label": "plain_tcp",
        "advisory": "PyTurboGrid uses plain TCP/IP and must not be labeled tls or mtls.",
    },
}

UNIT_TRAP_ADVISORIES: dict[str, str] = {
    "geometry": (
        "SpaceClaim IronPython API uses meters (m) while PyAnsys Geometry uses Pint quantities; "
        "convert millimeter inputs before calling geometry primitives."
    ),
    "chemkin": (
        "PyChemkin uses CGS units (dynes/cm^2, g/cm^3) instead of SI (Pa, kg/m^3)."
    ),
    "dpf": (
        "DPF d3plot results lack embedded unit metadata; attach the .actunits file to DataSources (DPF 6.1+)."
    ),
    "dpf_composites": (
        "dpf.operators.geo.elements_volume returns element area rather than volume for layered shells."
    ),
}


@dataclass(frozen=True)
class SdkCompatibilityRule:
    """Compatibility, Python runtime, deprecation, and license rule for a PyAnsys SDK."""

    key: str
    package: str
    python_min: Optional[tuple[int, int]] = None
    python_max: Optional[tuple[int, int]] = None
    requires_dotnet: Optional[str] = None
    version_lock_1_to_1: bool = False
    legacy_or_deprecated: bool = False
    deprecated_modules: tuple[str, ...] = ()
    unsupported_licenses: tuple[str, ...] = ()
    advisories: tuple[str, ...] = ()


SDK_COMPATIBILITY_MATRIX: dict[str, SdkCompatibilityRule] = {
    "primemesh": SdkCompatibilityRule(
        key="primemesh",
        package="ansys-meshing-prime",
        python_min=(3, 10),
        python_max=(3, 14),
        version_lock_1_to_1=True,
        advisories=(
            "PyPrimeMesh client version requires strict 1:1 matching with Ansys Prime Server version.",
        ),
    ),
    "dyna": SdkCompatibilityRule(
        key="dyna",
        package="ansys-dyna-core",
        python_min=(3, 9),
        python_max=(3, 14),
        deprecated_modules=("ansys.dyna.core.solvers", "ansys.dyna.core.pre"),
        advisories=(
            "PyDYNA deprecated and removed solvers and pre modules; use keywords, run, and DPF.",
        ),
    ),
    "mapdl_reader": SdkCompatibilityRule(
        key="mapdl_reader",
        package="ansys-mapdl-reader",
        legacy_or_deprecated=True,
        advisories=(
            "PyMAPDL Reader (ansys-mapdl-reader) is marked Legacy; migrate new workflows to DPF-Core and DPF-Post.",
        ),
    ),
    "aedt": SdkCompatibilityRule(
        key="aedt",
        package="ansys-aedt-core",
        python_min=(3, 12),
        python_max=(3, 15),
        advisories=(
            "PyAEDT legacy COM backend is deprecated for AEDT 2024 R1+; use gRPC.",
            "AEDT 2027 R1+ switches embedded interpreter to Python 3.13; rebuild venv and Toolkits when upgrading.",
        ),
    ),
    "fluent": SdkCompatibilityRule(
        key="fluent",
        package="ansys-fluent-core",
        python_min=(3, 12),
        python_max=(3, 14),
        unsupported_licenses=("Pro",),
        advisories=(
            "PyFluent does not support Fluent Pro licenses; PyFluent > 0.37 requires Fluent 2024 R2 or newer.",
        ),
    ),
    "ensight": SdkCompatibilityRule(
        key="ensight",
        package="ansys-pyensight-core",
        python_min=(3, 8),
        python_max=(3, 11),
        advisories=(
            "PyEnSight officially declares Python 3.8-3.11 support; verify runtime compatibility on Python 3.12+.",
        ),
    ),
    "hps": SdkCompatibilityRule(
        key="hps",
        package="ansys-hps-client",
        python_min=(3, 9),
        python_max=(3, 12),
        advisories=(
            "PyHPS officially declares Python 3.9-3.12 support; Python 3.13+ is outside tested bounds.",
        ),
    ),
    "turbogrid": SdkCompatibilityRule(
        key="turbogrid",
        package="ansys-turbogrid-core",
        python_min=(3, 9),
        python_max=(3, 12),
        advisories=(
            "PyTurboGrid officially declares Python 3.9-3.12 support and communicates over plain TCP/IP.",
        ),
    ),
    "dynamic_reporting": SdkCompatibilityRule(
        key="dynamic_reporting",
        package="ansys-dynamicreporting-core",
        python_min=(3, 9),
        python_max=(3, 12),
        advisories=(
            "PyDynamicReporting officially declares Python 3.9-3.12 support.",
        ),
    ),
    "scadeone": SdkCompatibilityRule(
        key="scadeone",
        package="ansys-scadeone-core",
        python_min=(3, 11),
        python_max=(3, 13),
        requires_dotnet="8",
        advisories=(
            "PyScadeOne supports Python 3.11-3.13 and requires .NET Runtime 8 on the host.",
        ),
    ),
    "geometry": SdkCompatibilityRule(
        key="geometry",
        package="ansys-geometry-core",
        python_min=(3, 12),
        python_max=(3, 15),
        advisories=(
            "ANSYS releases prior to 2024 R2 SP05 do not support default secure gRPC (wnua/uds/mtls).",
            UNIT_TRAP_ADVISORIES["geometry"],
        ),
    ),
    "mechanical": SdkCompatibilityRule(
        key="mechanical",
        package="ansys-mechanical-core",
        python_min=(3, 10),
        python_max=(3, 14),
    ),
    "optislang": SdkCompatibilityRule(
        key="optislang",
        package="ansys-optislang-core",
        python_min=(3, 12),
        python_max=(3, 14),
        advisories=(
            PLAIN_TCP_OR_HTTP_CHANNELS["pyoptislang"]["advisory"],
        ),
    ),
    "chemkin": SdkCompatibilityRule(
        key="chemkin",
        package="ansys-chemkin-core",
        python_min=(3, 10),
        python_max=(3, 15),
        advisories=(UNIT_TRAP_ADVISORIES["chemkin"],),
    ),
    "dpf": SdkCompatibilityRule(
        key="dpf",
        package="ansys-dpf-core",
        python_min=(3, 9),
        python_max=(3, 14),
        advisories=(UNIT_TRAP_ADVISORIES["dpf"],),
    ),
    "dpf_composites": SdkCompatibilityRule(
        key="dpf_composites",
        package="ansys-dpf-composites",
        python_min=(3, 9),
        python_max=(3, 14),
        advisories=(UNIT_TRAP_ADVISORIES["dpf_composites"],),
    ),
}

_PRODUCT_ALIASES: dict[str, str] = {
    "ansys-meshing-prime": "primemesh",
    "pyprimemesh": "primemesh",
    "ansys-dyna-core": "dyna",
    "pydyna": "dyna",
    "lsdyna": "dyna",
    "ansys-mapdl-reader": "mapdl_reader",
    "pymapdl-reader": "mapdl_reader",
    "ansys-aedt-core": "aedt",
    "pyaedt": "aedt",
    "ansys-fluent-core": "fluent",
    "pyfluent": "fluent",
    "ansys-pyensight-core": "ensight",
    "pyensight": "ensight",
    "ansys-hps-client": "hps",
    "pyhps": "hps",
    "ansys-turbogrid-core": "turbogrid",
    "pyturbogrid": "turbogrid",
    "ansys-dynamicreporting-core": "dynamic_reporting",
    "pydynamicreporting": "dynamic_reporting",
    "ansys-scadeone-core": "scadeone",
    "pyscadeone": "scadeone",
    "ansys-geometry-core": "geometry",
    "spaceclaim": "geometry",
    "ansys-mechanical-core": "mechanical",
    "ansys-optislang-core": "optislang",
    "pyoptislang": "optislang",
    "ansys-chemkin-core": "chemkin",
    "pychemkin": "chemkin",
    "ansys-dpf-core": "dpf",
    "ansys-dpf-composites": "dpf_composites",
}


def parse_ansys_release_tuple(version_str: Optional[str]) -> Optional[tuple[int, int, Optional[int]]]:
    """Parse an ANSYS release string into (release_code, sp_num_or_none) -> (major_3digit, 0, sp).

    Returns None when version_str is empty, 'unavailable', or cannot be parsed.
    Examples:
        '2024 R1' -> (241, 0, None)
        '2024 R2 SP04' -> (242, 0, 4)
        'v242' -> (242, 0, None)
        '251' -> (251, 0, None)
        '26.1' -> (261, 0, None)
    """
    if not version_str:
        return None
    text = str(version_str).strip()
    low = text.lower()
    if low in ("", "unavailable", "unknown", "none"):
        return None

    sp_num: Optional[int] = None
    sp_match = re.search(r"(?:sp|\.)\s*0*(\d+)\s*$", low)
    if re.search(r"sp\s*0*(\d+)", low):
        sp_match = re.search(r"sp\s*0*(\d+)", low)
        if sp_match:
            sp_num = int(sp_match.group(1))

    # Match 2024 R1 / 2024R2 / 2025 R1
    r_match = re.search(r"(20\d{2})\s*r\s*([12])", low)
    if r_match:
        yr = int(r_match.group(1)) - 2000
        rel = int(r_match.group(2))
        return (yr * 10 + rel, 0, sp_num)

    # Match dotted 24.2 or 24.2.4
    dot_match = re.match(r"^v?(20\d{2}|\d{2})\.([12])(?:\.(\d+))?$", low)
    if dot_match:
        yr = int(dot_match.group(1))
        if yr >= 2000:
            yr -= 2000
        rel = int(dot_match.group(2))
        sp = int(dot_match.group(3)) if dot_match.group(3) is not None else sp_num
        return (yr * 10 + rel, 0, sp)

    # Match v241 / 241 / v242sp4
    code_match = re.match(r"^v?(\d{3})(?:\s*[-_ ]?\s*sp\s*0*(\d+))?", low)
    if code_match:
        code = int(code_match.group(1))
        sp = int(code_match.group(2)) if code_match.group(2) is not None else sp_num
        return (code, 0, sp)

    return None


def is_legacy_insecure_only_ansys(version_str: Optional[str]) -> bool:
    """Return True only for explicit legacy ANSYS releases (< 2024 R2 SP05).

    'unavailable' (no local install / CI) returns False so modern secure transport
    defaults apply cleanly.
    """
    parsed = parse_ansys_release_tuple(version_str)
    if parsed is None:
        return False
    code, _, sp = parsed
    if code < 242:
        return True
    if code == 242 and (sp is None or sp < 5):
        return True
    return False


def is_channel_tls_eligible(channel_name: str) -> bool:
    """Return False for channels documented as unauthenticated HTTP or plain TCP."""
    key = channel_name.strip().lower().replace("_", "-")
    if key in PLAIN_TCP_OR_HTTP_CHANNELS:
        return False
    compact = key.replace("-", "")
    for name, info in PLAIN_TCP_OR_HTTP_CHANNELS.items():
        if name.replace("-", "") == compact or info.get("package") == key:
            return False
    return True


def evaluate_sdk_compatibility(
    product: str,
    *,
    sdk_name: Optional[str] = None,
    sdk_version: Optional[str] = None,
    ansys_version: Optional[str] = None,
    python_version: Optional[tuple[int, int]] = None,
    license_tier: Optional[str] = None,
) -> dict[str, Any]:
    """Evaluate Gate C/D compatibility, Python runtime bounds, deprecations, and license rules."""
    norm = (product or "").strip().lower()
    rule_key = _PRODUCT_ALIASES.get(norm, norm)
    if sdk_name and rule_key not in SDK_COMPATIBILITY_MATRIX:
        rule_key = _PRODUCT_ALIASES.get(sdk_name.strip().lower(), rule_key)

    rule = SDK_COMPATIBILITY_MATRIX.get(rule_key)
    py_ver = python_version if python_version is not None else (sys.version_info[0], sys.version_info[1])
    py_str = f"{py_ver[0]}.{py_ver[1]}"

    warnings: list[str] = []
    advisories: list[str] = []
    status = "compatible"

    if rule is None:
        return {
            "product": norm,
            "compatibility": "compatible",
            "guardrail_warnings": [],
            "advisories": [],
            "python_version": py_str,
        }

    advisories.extend(rule.advisories)

    if rule.python_min is not None and py_ver < rule.python_min:
        status = "warning"
        warnings.append(
            f"{rule.package} requires Python >= {rule.python_min[0]}.{rule.python_min[1]} (current: {py_str})."
        )
    if rule.python_max is not None and py_ver > rule.python_max:
        status = "warning"
        warnings.append(
            f"{rule.package} tested up to Python {rule.python_max[0]}.{rule.python_max[1]} (current: {py_str})."
        )

    if rule.requires_dotnet:
        advisories.append(f"{rule.package} requires .NET Runtime {rule.requires_dotnet}.")

    if rule.legacy_or_deprecated:
        status = "warning"
        warnings.append(f"{rule.package} is marked Legacy/Deprecated.")

    if rule.deprecated_modules:
        warnings.append(
            f"{rule.package} deprecated modules must not be used: {', '.join(rule.deprecated_modules)}."
        )

    if rule.version_lock_1_to_1:
        warnings.append(
            f"{rule.package} requires strict 1:1 client-to-server version lock."
        )
        if status == "compatible":
            status = "warning"

    if license_tier and rule.unsupported_licenses:
        if any(lic.lower() == license_tier.strip().lower() for lic in rule.unsupported_licenses):
            status = "incompatible"
            warnings.append(
                f"{rule.package} does not support license tier '{license_tier}'."
            )

    parsed_rel = parse_ansys_release_tuple(ansys_version)
    if parsed_rel is not None:
        code, _, _ = parsed_rel
        if rule.key == "geometry" and is_legacy_insecure_only_ansys(ansys_version):
            status = "warning"
            warnings.append(
                f"ANSYS release '{ansys_version}' (< 2024 R2 SP05) requires explicit transport_mode='insecure'."
            )
        if rule.key == "aedt" and code >= 271:
            status = "warning"
            warnings.append(
                "AEDT 2027 R1+ uses Python 3.13; rebuild virtual environments and Toolkits."
            )
        if rule.key == "fluent" and code < 242:
            status = "warning"
            warnings.append(
                "PyFluent > 0.37 dropped support for Fluent releases earlier than 2024 R2."
            )

    if rule.key in UNIT_TRAP_ADVISORIES:
        advisories.append(UNIT_TRAP_ADVISORIES[rule.key])

    return {
        "product": norm,
        "package": rule.package,
        "compatibility": status,
        "guardrail_warnings": list(dict.fromkeys(warnings)),
        "advisories": list(dict.fromkeys(advisories)),
        "python_version": py_str,
    }


def guard_destructive_op(
    operation: str,
    *,
    allow_destructive: bool = False,
    **params: Any,
) -> dict[str, Any]:
    """Block high-risk destructive PyAnsys wrapper operations unless allow_destructive=True.

    Covered destructive operations (Gate D / BDD-07):
    - pytwin.modify_pytwin_working_dir(erase=True)
    - systemcoupling.case.open(coupling_step=...)
    """
    op_norm = (operation or "").strip().lower().replace("()", "")

    is_pytwin_erase = op_norm in {
        "pytwin.modify_pytwin_working_dir",
        "pytwin.modify_working_dir",
        "modify_pytwin_working_dir",
    }
    is_syc_case_open = op_norm in {
        "systemcoupling.case.open",
        "systemcoupling.case_open",
        "case.open",
    }

    destructive = False
    reason = ""
    recovery = ""

    if is_pytwin_erase:
        # PyTwin defaults erase=True and clears non-empty target directories.
        erase_flag = params.get("erase", True)
        if bool(erase_flag):
            destructive = True
            reason = (
                "pytwin.modify_pytwin_working_dir with erase=True deletes non-empty working directory contents."
            )
            recovery = "Pass erase=False or confirm explicitly with allow_destructive=True."

    elif is_syc_case_open:
        step = params.get("coupling_step", params.get("step"))
        if step is not None:
            destructive = True
            reason = (
                f"systemcoupling.case.open(coupling_step={step}) deletes all restart files after step {step}."
            )
            recovery = "Create a snapshot with case.save_snapshot() or pass allow_destructive=True."

    if destructive and allow_destructive is not True:
        return {
            "ok": False,
            "allowed": False,
            "error_code": "DESTRUCTIVE_OP_BLOCKED",
            "error": f"Destructive operation '{operation}' blocked: {reason}",
            "operation": operation,
            "recovery_action": recovery,
        }

    return {
        "ok": True,
        "allowed": True,
        "operation": operation,
        "destructive": destructive,
    }
