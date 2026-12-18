"""Stage 0 Physical Model Data Sanitization and Secret Redaction Gate.

This module implements deterministic sanitization and secret redaction for:
1. CAE Material Models: Redacts proprietary alloy constants (Granta), Johnson-Cook
   plasticity parameters (A, B, n, C, m), Cowper-Symonds strain rate constants,
   and unpublished stress-strain curves/tables, while preserving linear elastic
   properties (Young's modulus, Poisson's ratio, density).
2. Optical Parameters: Redacts Zemax higher-order aspheric polynomial coefficients
   (4th order and above: a4, a6, a8, ...), replacing them with redaction markers.
3. BOM and Metadata: Redacts PCB vendor-specific part numbers, defense/military
   project codenames, high-precision GPS coordinates, and internal part numbers,
   replacing them with consistent generic identifiers (COMP_001, ZONE_A, PROJ_GENERIC_001).
4. System & Execution Secrets: Filters FlexNet license server endpoints (port@host),
   internal Windows user paths (C:\\Users\\<username>), and API tokens/keys.
5. Evidence Payloads: Recursively sanitizes structured simulation evidence dictionaries
   prior to persistence or MCP transport.
"""

from __future__ import annotations

import copy
import json
import re
from typing import Any, Dict, List, Optional, Set, Tuple, Union

from ansys_unified_mcp.core.sanitizer_rules import (
    GENERIC_COMP_PREFIX,
    GENERIC_PROJ_PREFIX,
    GENERIC_ZONE_PREFIX,
    REDACTED_API_KEY,
    REDACTED_ASPHERIC_COEFF,
    REDACTED_GEO,
    REDACTED_LICENSE_SERVER,
    REDACTED_PROPRIETARY_ALLOY,
    REDACTED_SECRET,
    REDACTED_TOKEN,
    REDACTED_USER,
    _ALLOWED_LINEAR_KEYS,
    _ENVELOPE_BOM_CONTAINER_KEYS,
    _ENVELOPE_EXPLICIT_PROPRIETARY_MATERIAL_KEYS,
    _ENVELOPE_MATERIAL_CONTAINER_KEYS,
    _ENVELOPE_OPTICAL_CONTAINER_KEYS,
    _ENVELOPE_SECRET_KEYS,
    _ENVELOPE_STRUCTURAL_PATH_KEYS,
    _HIGHER_ORDER_OPTICAL_KEYS,
    _PROPRIETARY_MATERIAL_KEYS,
    _RE_API_KEY_ANTHROPIC,
    _RE_API_KEY_GOOGLE,
    _RE_API_KEY_OPENAI,
    _RE_APDL_MISO,
    _RE_ASPHERIC_COEFF_TXT,
    _RE_BEARER_TOKEN,
    _RE_CS_EXPLICIT_TEXT,
    _RE_CS_TEXT,
    _RE_DYNA_MAT_15,
    _RE_FLEXNET_ENV,
    _RE_FLEXNET_IP_PORT,
    _RE_FLEXNET_PORT_HOST,
    _RE_GENERIC_SECRET,
    _RE_GPS_COORDS,
    _RE_GRANTA,
    _RE_JC_EXPLICIT_TEXT,
    _RE_JC_TEXT,
    _RE_PCB_PART_NUMBER,
    _RE_PROJECT_CODENAME,
    _RE_UNC_USER_PATH,
    _RE_WIN_USER_PATH,
    _RE_ZEMAX_PARM_HIGH,
)


class DataSanitizer:
    """Stage 0 Physical Model Data Sanitization and Secret Redaction Engine.

    Guarantees that sensitive constitutive model equations, proprietary alloy databases,
    high-order optical prescription polynomials, BOM tracking IDs, and infrastructure
    credentials are scrubbed prior to persistence or egress.
    """

    def __init__(self) -> None:
        """Initialize the DataSanitizer with session-isolated identifier mapping tables."""
        self._pn_map: Dict[str, str] = {}
        self._pn_counter: int = 1

        self._zone_map: Dict[str, str] = {}
        self._zone_counter: int = 1

        self._proj_map: Dict[str, str] = {}
        self._proj_counter: int = 1

    def reset_mappings(self) -> None:
        """Reset the internal anonymization identifier mappings."""
        self._pn_map.clear()
        self._pn_counter = 1
        self._zone_map.clear()
        self._zone_counter = 1
        self._proj_map.clear()
        self._proj_counter = 1

    def _get_generic_comp_id(self, raw_pn: str) -> str:
        """Return a deterministic generic component ID for a given part number."""
        clean = raw_pn.strip()
        if clean not in self._pn_map:
            self._pn_map[clean] = f"{GENERIC_COMP_PREFIX}{self._pn_counter:03d}"
            self._pn_counter += 1
        return self._pn_map[clean]

    def _get_generic_zone_id(self, raw_zone: str) -> str:
        """Return a deterministic generic zone ID for a given coordinate or location."""
        clean = raw_zone.strip()
        if clean not in self._zone_map:
            letter = chr(ord('A') + (self._zone_counter - 1) % 26)
            suffix = f"_{self._zone_counter // 26}" if self._zone_counter > 26 else ""
            self._zone_map[clean] = f"{GENERIC_ZONE_PREFIX}{letter}{suffix}"
            self._zone_counter += 1
        return self._zone_map[clean]

    def _get_generic_proj_id(self, raw_proj: str) -> str:
        """Return a deterministic generic project ID for a given codename."""
        clean = raw_proj.strip()
        if clean.lower().startswith("project "):
            clean = clean[8:].strip()
        if clean not in self._proj_map:
            self._proj_map[clean] = f"{GENERIC_PROJ_PREFIX}{self._proj_counter:03d}"
            self._proj_counter += 1
        return self._proj_map[clean]

    def sanitize_material_properties(
        self, properties: Union[Dict[str, Any], str]
    ) -> Union[Dict[str, Any], str]:
        """Detect and redact proprietary alloy constants and nonlinear plasticity parameters.

        Redacts Granta proprietary constants, Johnson-Cook parameters (A, B, n, C, m),
        Cowper-Symonds parameters, and stress-strain tables.
        Retains standard linear elastic constants (Young's modulus, Poisson's ratio, etc.).

        Args:
            properties: Material property dictionary or raw string (APDL, LS-DYNA, or JSON).

        Returns:
            Sanitized material property dictionary or string.
        """
        if isinstance(properties, dict):
            return self._sanitize_material_dict(properties)
        elif isinstance(properties, str):
            return self._sanitize_material_str(properties)
        return properties

    def _sanitize_material_dict(self, mat_dict: Dict[str, Any]) -> Dict[str, Any]:
        """Recursively sanitize a material property dictionary."""
        sanitized: Dict[str, Any] = {}

        for k, v in mat_dict.items():
            k_lower = str(k).strip().lower()

            # 1. Check if the key is explicitly recognized as proprietary
            if k_lower in _PROPRIETARY_MATERIAL_KEYS:
                sanitized[k] = REDACTED_PROPRIETARY_ALLOY
                continue

            # 2. Check if key is a known allowed linear elastic / descriptive key
            if k_lower in _ALLOWED_LINEAR_KEYS:
                if isinstance(v, dict):
                    sanitized[k] = self._sanitize_material_dict(v)
                elif isinstance(v, list):
                    # Lists under linear properties (e.g. isotropic temperature tables)
                    sanitized[k] = [
                        self._sanitize_material_dict(elem) if isinstance(elem, dict) else elem
                        for elem in v
                    ]
                elif isinstance(v, str):
                    sanitized[k] = self.sanitize_text(v)
                else:
                    sanitized[k] = v
                continue

            # 3. Check for nested dictionaries or sub-models
            if isinstance(v, dict):
                # If key looks like plasticity or constitutive model, scrub or recurse
                if any(tag in k_lower for tag in ("plastic", "yield", "harden", "jc", "cs", "granta")):
                    sanitized[k] = REDACTED_PROPRIETARY_ALLOY
                else:
                    sanitized[k] = self._sanitize_material_dict(v)
            elif isinstance(v, list):
                # Tabular data not explicitly whitelisted as linear is treated as proprietary
                if any(tag in k_lower for tag in ("curve", "table", "data", "point", "stress", "strain")):
                    sanitized[k] = REDACTED_PROPRIETARY_ALLOY
                else:
                    sanitized[k] = [
                        self._sanitize_material_dict(elem) if isinstance(elem, dict) else elem
                        for elem in v
                    ]
            elif isinstance(v, str):
                # String properties (may contain proprietary alloy descriptions)
                sanitized[k] = self._sanitize_material_str(v)
            else:
                # If numeric or other scalar, check if key is single letter JC or CS
                if k_lower in {"a", "b", "n", "c", "m", "p"}:
                    sanitized[k] = REDACTED_PROPRIETARY_ALLOY
                else:
                    sanitized[k] = v

        return sanitized

    def _sanitize_material_str(self, text: str) -> str:
        """Sanitize material representations in raw text format."""
        # Attempt JSON decoding first
        trimmed = text.strip()
        if (trimmed.startswith("{") and trimmed.endswith("}")) or (trimmed.startswith("[") and trimmed.endswith("]")):
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    sanitized_dict = self._sanitize_material_dict(parsed)
                    return json.dumps(sanitized_dict, indent=2)
            except Exception:
                pass

        out = text
        # Redact LS-DYNA *MAT_JOHNSON_COOK keyword blocks
        out = _RE_DYNA_MAT_15.sub(f"*MAT_JOHNSON_COOK\n{REDACTED_PROPRIETARY_ALLOY}\n", out)
        # Redact APDL MISO / PLAS tables
        out = _RE_APDL_MISO.sub(f"! {REDACTED_PROPRIETARY_ALLOY}\n", out)
        # Redact Granta references
        out = _RE_GRANTA.sub(REDACTED_PROPRIETARY_ALLOY, out)
        # Redact text lines specifying Johnson-Cook parameters
        out = _RE_JC_TEXT.sub(f"Johnson-Cook: {REDACTED_PROPRIETARY_ALLOY}", out)
        # Redact text lines specifying Cowper-Symonds parameters
        out = _RE_CS_TEXT.sub(f"Cowper-Symonds: {REDACTED_PROPRIETARY_ALLOY}", out)
        # Apply standard system & secret filters
        out = self.sanitize_text(out)
        return out

    def sanitize_optical_parameters(
        self, optical_data: Union[Dict[str, Any], str]
    ) -> Union[Dict[str, Any], str]:
        """Detect and redact Zemax higher-order aspheric polynomial coefficients (>= 4th order).

        Replaces coefficients (a4, a6, a8, alpha_2, ...) with REDACTED_ASPHERIC_COEFF.
        Preserves base quadric parameters (Curvature/Radius, Conic constant k).

        Args:
            optical_data: Optical prescription dictionary or raw string (Zemax ZMX format or JSON).

        Returns:
            Sanitized optical prescription dictionary or string.
        """
        if isinstance(optical_data, dict):
            return self._sanitize_optical_dict(optical_data)
        elif isinstance(optical_data, str):
            return self._sanitize_optical_str(optical_data)
        return optical_data

    def _sanitize_optical_dict(self, opt_dict: Dict[str, Any]) -> Dict[str, Any]:
        """Recursively sanitize an optical parameter dictionary."""
        sanitized: Dict[str, Any] = {}

        for k, v in opt_dict.items():
            k_lower = str(k).strip().lower()

            # Higher-order aspheric coefficient key match
            if k_lower in _HIGHER_ORDER_OPTICAL_KEYS:
                if isinstance(v, list):
                    # Redact 4th order and above in coefficient list
                    sanitized[k] = [REDACTED_ASPHERIC_COEFF for _ in v]
                else:
                    sanitized[k] = REDACTED_ASPHERIC_COEFF
                continue

            # Check for generic coefficient lists like aspheric_coefficients = [a2, a4, a6, a8]
            if any(tag in k_lower for tag in ("aspheric_coeff", "aspheric_coef", "poly_coeff", "higher_order")) and isinstance(v, list):
                sanitized_list = []
                for idx, item in enumerate(v):
                    # Keep 2nd order (index 0 if [a2, a4, ...]), redact index >= 1 (4th order+)
                    if idx >= 1:
                        sanitized_list.append(REDACTED_ASPHERIC_COEFF)
                    else:
                        sanitized_list.append(item)
                sanitized[k] = sanitized_list
                continue

            if isinstance(v, dict):
                sanitized[k] = self._sanitize_optical_dict(v)
            elif isinstance(v, list):
                sanitized[k] = [
                    self._sanitize_optical_dict(item) if isinstance(item, dict) else item
                    for item in v
                ]
            elif isinstance(v, str):
                sanitized[k] = self._sanitize_optical_str(v)
            else:
                sanitized[k] = v

        return sanitized

    def _sanitize_optical_str(self, text: str) -> str:
        """Sanitize optical prescription data in raw text format."""
        trimmed = text.strip()
        if (trimmed.startswith("{") and trimmed.endswith("}")) or (trimmed.startswith("[") and trimmed.endswith("]")):
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    sanitized_dict = self._sanitize_optical_dict(parsed)
                    return json.dumps(sanitized_dict, indent=2)
            except Exception:
                pass

        out = text
        # Redact Zemax PARM lines for 4th order and above (PARM 2, PARM 3, ...)
        out = _RE_ZEMAX_PARM_HIGH.sub(rf"\g<1>{REDACTED_ASPHERIC_COEFF}", out)
        # Redact generic aspheric coefficient key-values (a4 = ..., a6 = ...)
        out = _RE_ASPHERIC_COEFF_TXT.sub(rf"\1: {REDACTED_ASPHERIC_COEFF}", out)
        # Standard secret filters
        out = self.sanitize_text(out)
        return out

    def sanitize_bom_and_metadata(
        self, bom_data: Union[Dict[str, Any], List[Any], str]
    ) -> Union[Dict[str, Any], List[Any], str]:
        """Redact vendor part numbers, defense project codenames, and precision GPS coords.

        Replaces sensitive identifiers with deterministic generic IDs (COMP_001, ZONE_A, PROJ_GENERIC_001).

        Args:
            bom_data: BOM dictionary, list of component records, or raw text.

        Returns:
            Sanitized BOM data structure or string.
        """
        if isinstance(bom_data, dict):
            return self._sanitize_bom_dict(bom_data)
        elif isinstance(bom_data, list):
            return [self.sanitize_bom_and_metadata(item) for item in bom_data]
        elif isinstance(bom_data, str):
            return self._sanitize_bom_str(bom_data)
        return bom_data

    def _sanitize_bom_dict(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Recursively sanitize a BOM dictionary."""
        sanitized: Dict[str, Any] = {}

        for k, v in data.items():
            k_lower = str(k).strip().lower()

            # 1. Part numbers
            if any(tag in k_lower for tag in ("part_number", "vendor_pn", "mpn", "internal_pn", "ipn", "sku", "catalog_no")):
                if isinstance(v, str):
                    sanitized[k] = self._get_generic_comp_id(v)
                else:
                    sanitized[k] = self._get_generic_comp_id(str(v))
                continue

            # 2. Defense and military project codenames
            if any(tag in k_lower for tag in ("project", "codename", "defense_tag", "classification")):
                if isinstance(v, str):
                    sanitized[k] = self._get_generic_proj_id(v)
                else:
                    sanitized[k] = self._get_generic_proj_id(str(v))
                continue

            # 3. High precision geographic coordinates
            if any(tag in k_lower for tag in ("coordinates", "gps", "geo_location", "latitude", "longitude", "position_geo")):
                if isinstance(v, (int, float)):
                    # Lat/Lon float with precision > 2 decimals
                    sanitized[k] = self._get_generic_zone_id(str(v))
                elif isinstance(v, str):
                    sanitized[k] = self._get_generic_zone_id(v)
                elif isinstance(v, (list, tuple)):
                    sanitized[k] = self._get_generic_zone_id(str(v))
                else:
                    sanitized[k] = self._get_generic_zone_id(str(v))
                continue

            # 4. Recursion on nested structures
            if isinstance(v, dict):
                sanitized[k] = self._sanitize_bom_dict(v)
            elif isinstance(v, list):
                sanitized[k] = [
                    self._sanitize_bom_dict(elem) if isinstance(elem, dict)
                    else (self.sanitize_bom_and_metadata(elem) if isinstance(elem, (list, str)) else elem)
                    for elem in v
                ]
            elif isinstance(v, str):
                sanitized[k] = self._sanitize_bom_str(v)
            else:
                sanitized[k] = v

        return sanitized

    def _sanitize_bom_str(self, text: str) -> str:
        """Sanitize BOM and metadata fields inside text."""
        # Attempt JSON decoding first
        trimmed = text.strip()
        if (trimmed.startswith("{") and trimmed.endswith("}")) or (trimmed.startswith("[") and trimmed.endswith("]")):
            try:
                parsed = json.loads(text)
                if isinstance(parsed, (dict, list)):
                    sanitized_obj = self.sanitize_bom_and_metadata(parsed)
                    return json.dumps(sanitized_obj, indent=2)
            except Exception:
                pass

        out = text
        # Anonymize GPS coordinates
        def replace_gps(m: re.Match[str]) -> str:
            return self._get_generic_zone_id(m.group(0))

        out = _RE_GPS_COORDS.sub(replace_gps, out)

        # Anonymize Project codenames
        def replace_proj(m: re.Match[str]) -> str:
            val = m.group(1) if m.group(1) else m.group(0)
            return f"Project {self._get_generic_proj_id(val)}"

        out = _RE_PROJECT_CODENAME.sub(replace_proj, out)

        # Anonymize PCB Part Numbers
        def replace_pn(m: re.Match[str]) -> str:
            return self._get_generic_comp_id(m.group(0))

        out = _RE_PCB_PART_NUMBER.sub(replace_pn, out)

        # Standard secret filters
        out = self.sanitize_text(out)
        return out

    def _redact_flexnet(self, text: str) -> str:
        """Redact FlexNet port@host, private IP:port, and license env strings."""
        out = _RE_FLEXNET_PORT_HOST.sub(REDACTED_LICENSE_SERVER, text)
        out = _RE_FLEXNET_IP_PORT.sub(REDACTED_LICENSE_SERVER, out)
        out = _RE_FLEXNET_ENV.sub(rf"\1={REDACTED_LICENSE_SERVER}", out)
        return out

    def _redact_api_keys_and_secrets(self, text: str) -> str:
        """Redact API keys, Bearer tokens, and key=value generic secrets."""
        out = _RE_API_KEY_GOOGLE.sub(REDACTED_API_KEY, text)
        out = _RE_API_KEY_OPENAI.sub(REDACTED_API_KEY, out)
        out = _RE_API_KEY_ANTHROPIC.sub(REDACTED_API_KEY, out)
        out = _RE_BEARER_TOKEN.sub(f"Bearer {REDACTED_TOKEN}", out)
        out = _RE_GENERIC_SECRET.sub(rf"\1={REDACTED_SECRET}", out)
        return out

    def _sanitize_secrets_keep_paths(self, text: str) -> str:
        """Redact credentials and FlexNet endpoints while keeping local Windows paths usable."""
        if not isinstance(text, str):
            return text
        out = self._redact_flexnet(text)
        return self._redact_api_keys_and_secrets(out)

    def sanitize_text(self, text: str) -> str:
        """Comprehensive regex filter for credentials, license servers, and internal paths.

        Filters:
        - FlexNet License Server IP and Port combinations (e.g. 1055@lic.corp.com)
        - Internal Windows username paths (e.g. C:\\Users\\jdoe\\...)
        - API Keys (Google, OpenAI, Anthropic, Bearer tokens, secrets)

        Args:
            text: Arbitrary input text or log string.

        Returns:
            Sanitized text with credentials and paths redacted.
        """
        if not isinstance(text, str):
            return text

        # 1. Redact FlexNet Port@Host endpoints
        out = self._redact_flexnet(text)

        # 2. Redact Windows user paths (C:\Users\username\... -> C:\Users\<REDACTED_USER>\...)
        out = _RE_WIN_USER_PATH.sub(rf"\g<1>{REDACTED_USER}", out)
        out = _RE_UNC_USER_PATH.sub(rf"\g<1>{REDACTED_USER}", out)

        # 3. Redact API Keys, Bearer tokens, and generic secrets
        out = self._redact_api_keys_and_secrets(out)

        return out

    def sanitize_envelope_payload(self, payload: Any) -> Any:
        """Sanitize an MCP tool return envelope without breaking structural path fields or valid metadata."""
        return self._sanitize_envelope_node(payload)

    def _sanitize_envelope_str(self, text: str, preserve_user_paths: bool = False) -> str:
        """Sanitize a string inside an MCP envelope without false-positive corruption on logs."""
        if preserve_user_paths:
            out = self._sanitize_secrets_keep_paths(text)
        else:
            out = self.sanitize_text(text)

        # 僅處理明確的本構卡片、高階非球面多項式與料號格式，避免誤改正常狀態字串（如 "Project saved" 或 "Granta MI"）
        if "*MAT_" in out or "TB," in out or "Johnson" in out or "Cowper" in out:
            out = _RE_DYNA_MAT_15.sub(REDACTED_PROPRIETARY_ALLOY, out)
            out = _RE_APDL_MISO.sub(REDACTED_PROPRIETARY_ALLOY, out)
            out = _RE_JC_EXPLICIT_TEXT.sub(REDACTED_PROPRIETARY_ALLOY, out)
            out = _RE_CS_EXPLICIT_TEXT.sub(REDACTED_PROPRIETARY_ALLOY, out)
        if "PARM" in out or "a4" in out or "a6" in out or "a8" in out or "alpha_" in out:
            out = _RE_ZEMAX_PARM_HIGH.sub(rf"\g<1>{REDACTED_ASPHERIC_COEFF}", out)
            out = _RE_ASPHERIC_COEFF_TXT.sub(rf"\g<1>={REDACTED_ASPHERIC_COEFF}", out)
        if any(tag in out for tag in ("IPN-", "MPN:", "IPN:", "820-", "TPS", "STM32")):
            out = _RE_PCB_PART_NUMBER.sub(lambda m: self._get_generic_comp_id(m.group(0)), out)
        return out

    def _sanitize_envelope_node(
        self,
        node: Any,
        parent_key: str = "",
        preserve_user_paths: bool = False,
    ) -> Any:
        """Recursively construct a sanitized copy of an MCP envelope tree."""
        if isinstance(node, dict):
            sanitized_dict: Dict[str, Any] = {}
            in_material_scope = parent_key in _ENVELOPE_MATERIAL_CONTAINER_KEYS
            for k, v in node.items():
                k_lower = str(k).strip().lower()

                if k_lower in _ENVELOPE_STRUCTURAL_PATH_KEYS:
                    sanitized_dict[k] = self._sanitize_envelope_node(
                        v,
                        parent_key=k_lower,
                        preserve_user_paths=True,
                    )
                elif k_lower in _ENVELOPE_BOM_CONTAINER_KEYS:
                    sanitized_dict[k] = self.sanitize_bom_and_metadata(v)
                elif k_lower in _ENVELOPE_OPTICAL_CONTAINER_KEYS:
                    sanitized_dict[k] = self.sanitize_optical_parameters(v)
                elif k_lower in _ENVELOPE_MATERIAL_CONTAINER_KEYS:
                    sanitized_dict[k] = self.sanitize_material_properties(v)
                elif k_lower in _ENVELOPE_SECRET_KEYS:
                    if isinstance(v, (dict, list, tuple)):
                        sanitized_dict[k] = self._sanitize_envelope_node(
                            v,
                            parent_key=k_lower,
                            preserve_user_paths=preserve_user_paths,
                        )
                    elif isinstance(v, str):
                        if not v or v.startswith("<REDACTED_"):
                            sanitized_dict[k] = v
                        elif "license" in k_lower:
                            redacted = self._redact_flexnet(v)
                            sanitized_dict[k] = redacted if redacted != v else REDACTED_LICENSE_SERVER
                        else:
                            sanitized_dict[k] = REDACTED_SECRET
                    else:
                        sanitized_dict[k] = REDACTED_SECRET
                elif k_lower in _HIGHER_ORDER_OPTICAL_KEYS:
                    sanitized_dict[k] = self._sanitize_optical_dict({k: v})[k]
                elif k_lower in _ENVELOPE_EXPLICIT_PROPRIETARY_MATERIAL_KEYS or (
                    in_material_scope and k_lower in _PROPRIETARY_MATERIAL_KEYS
                ):
                    sanitized_dict[k] = self._sanitize_material_dict({k: v})[k]
                else:
                    sanitized_dict[k] = self._sanitize_envelope_node(
                        v,
                        parent_key=k_lower,
                        preserve_user_paths=preserve_user_paths,
                    )
            return sanitized_dict

        if isinstance(node, list):
            return [
                self._sanitize_envelope_node(
                    item,
                    parent_key=parent_key,
                    preserve_user_paths=preserve_user_paths,
                )
                for item in node
            ]

        if isinstance(node, tuple):
            return tuple(
                self._sanitize_envelope_node(
                    item,
                    parent_key=parent_key,
                    preserve_user_paths=preserve_user_paths,
                )
                for item in node
            )

        if isinstance(node, str):
            return self._sanitize_envelope_str(node, preserve_user_paths=preserve_user_paths)

        return node

    def sanitize_evidence_payload(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Deep recursive sanitization scanner for simulation results and evidence payloads.

        Scans nested dictionaries and lists before simulation artifacts, execution logs,
        or gatekeeper evidence manifests are persisted or returned across MCP tools.

        Args:
            payload: Arbitrary evidence payload dictionary.

        Returns:
            Sanitized deep-copy of the payload dictionary.
        """
        if not isinstance(payload, dict):
            return payload

        # Create a deep copy to guarantee input immutability
        copied_payload = copy.deepcopy(payload)
        return self._sanitize_evidence_node(copied_payload)

    def _sanitize_evidence_node(self, node: Any, parent_key: str = "") -> Any:
        """Internal recursive node scrubber for arbitrary evidence trees."""
        if isinstance(node, dict):
            sanitized_dict: Dict[str, Any] = {}
            for k, v in node.items():
                k_lower = str(k).strip().lower()

                # Dispatch based on domain semantics of the key
                # 1. BOM / Component List checks (check prior to 'material' to avoid matching 'bill_of_materials')
                if any(tag in k_lower for tag in ("bill_of_materials", "bill_of_material", "bom", "components", "parts_list", "part_list")):
                    sanitized_dict[k] = self.sanitize_bom_and_metadata(v)
                # 2. Optical parameters
                elif any(tag in k_lower for tag in ("optical", "aspheric", "zemax", "lens_prescription")):
                    sanitized_dict[k] = self.sanitize_optical_parameters(v)
                # 3. Material properties
                elif any(tag in k_lower for tag in ("material", "constitutive", "plasticity", "mat_prop")):
                    sanitized_dict[k] = self.sanitize_material_properties(v)
                # 4. License / credential / secret keys
                elif any(tag in k_lower for tag in ("license", "token", "secret", "password", "credential", "api_key", "apikey")):
                    if isinstance(v, dict):
                        sanitized_dict[k] = self._sanitize_evidence_node(v, parent_key=k_lower)
                    elif isinstance(v, list):
                        sanitized_dict[k] = [self._sanitize_evidence_node(elem, parent_key=k_lower) for elem in v]
                    elif isinstance(v, str):
                        sanitized_dict[k] = self.sanitize_text(v)
                    else:
                        sanitized_dict[k] = REDACTED_SECRET
                # 5. Direct BOM attribute keys (e.g. part_number, project_name, coordinates)
                elif any(tag in k_lower for tag in ("part_number", "vendor_pn", "mpn", "internal_pn", "ipn", "sku", "project", "codename", "coordinates", "gps")):
                    res = self._sanitize_bom_dict({k: v})
                    sanitized_dict[k] = res[k]
                # 6. Direct optical attribute keys
                elif k_lower in _HIGHER_ORDER_OPTICAL_KEYS:
                    res = self._sanitize_optical_dict({k: v})
                    sanitized_dict[k] = res[k]
                # 7. Direct material attribute keys
                elif k_lower in _PROPRIETARY_MATERIAL_KEYS:
                    res = self._sanitize_material_dict({k: v})
                    sanitized_dict[k] = res[k]
                else:
                    sanitized_dict[k] = self._sanitize_evidence_node(v, parent_key=k_lower)
            return sanitized_dict

        elif isinstance(node, list):
            return [self._sanitize_evidence_node(item, parent_key=parent_key) for item in node]

        elif isinstance(node, str):
            # Check if string has domain-specific triggers
            sanitized_str = self.sanitize_text(node)
            if any(term in sanitized_str for term in ("*MAT_", "Johnson-Cook", "Cowper-Symonds", "Granta")):
                sanitized_str = self._sanitize_material_str(sanitized_str)
            if any(term in sanitized_str for term in ("PARM", "a4", "a6", "a8")):
                sanitized_str = self._sanitize_optical_str(sanitized_str)
            if any(term in sanitized_str for term in ("Project ", "820-", "IPN-", "MPN:")):
                sanitized_str = self._sanitize_bom_str(sanitized_str)
            return sanitized_str

        return node


# Module-level default singleton instance
_DEFAULT_SANITIZER = DataSanitizer()


def sanitize_material_properties(
    properties: Union[Dict[str, Any], str]
) -> Union[Dict[str, Any], str]:
    """Module-level convenience wrapper for DataSanitizer.sanitize_material_properties."""
    return _DEFAULT_SANITIZER.sanitize_material_properties(properties)


def sanitize_optical_parameters(
    optical_data: Union[Dict[str, Any], str]
) -> Union[Dict[str, Any], str]:
    """Module-level convenience wrapper for DataSanitizer.sanitize_optical_parameters."""
    return _DEFAULT_SANITIZER.sanitize_optical_parameters(optical_data)


def sanitize_bom_and_metadata(
    bom_data: Union[Dict[str, Any], List[Any], str]
) -> Union[Dict[str, Any], List[Any], str]:
    """Module-level convenience wrapper for DataSanitizer.sanitize_bom_and_metadata."""
    return _DEFAULT_SANITIZER.sanitize_bom_and_metadata(bom_data)


def sanitize_text(text: str) -> str:
    """Module-level convenience wrapper for DataSanitizer.sanitize_text."""
    return _DEFAULT_SANITIZER.sanitize_text(text)


def sanitize_evidence_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Module-level convenience wrapper for DataSanitizer.sanitize_evidence_payload."""
    return _DEFAULT_SANITIZER.sanitize_evidence_payload(payload)


def sanitize_envelope_payload(payload: Any) -> Any:
    """Module-level convenience wrapper for DataSanitizer.sanitize_envelope_payload."""
    return _DEFAULT_SANITIZER.sanitize_envelope_payload(payload)
