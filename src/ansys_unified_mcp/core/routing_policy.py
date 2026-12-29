# -*- coding: utf-8 -*-
"""Runtime task complexity tiering and model routing policy.

Extends development-time tiering into runtime tool routing across four tiers:
- TIER0_ZERO_TOKEN: Deterministic scripts, CLI helpers, or local GUI bundles.
- TIER1_LIGHTWEIGHT: Simple discovery, status checks, or signature lookups.
- TIER2_STANDARD: Routine single-domain setup, meshing, or export workflows.
- TIER3_EXPERT: Multiphysics coupling, convergence debugging, or root-cause analysis.

All comments and docstrings in this module strictly use ASCII English.
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import Enum
import math
from typing import Any


class ExecutionTier(str, Enum):
    """Runtime execution tier mapped to minimum sufficient model class."""

    TIER0_ZERO_TOKEN = "tier_0"
    TIER1_LIGHTWEIGHT = "tier_1"
    TIER2_STANDARD = "tier_2"
    TIER3_EXPERT = "tier_3"


_TIER_TO_MODEL_CLASS: dict[ExecutionTier, str] = {
    ExecutionTier.TIER0_ZERO_TOKEN: "none",
    ExecutionTier.TIER1_LIGHTWEIGHT: "flash_lite",
    ExecutionTier.TIER2_STANDARD: "inherit",
    ExecutionTier.TIER3_EXPERT: "pro",
}

_TIER0_KEYWORDS: tuple[str, ...] = (
    "repeatable_parametric_run",
    "deterministic_bundle",
    "zero_token",
    "run_script_bundle",
    "ps1_launcher",
    "batch_replay",
)

_TIER3_KEYWORDS: tuple[str, ...] = (
    "multiphysics",
    "divergence",
    "convergence_failure",
    "root_cause",
    "cht",
    "fsi",
    "coupling",
    "lsdyna",
    "ls_dyna",
    "drop_test",
    "shock_analysis",
    "penetration",
    "submodel",
    "optislang",
    "architecture",
    "debug",
)

_TIER1_KEYWORDS: tuple[str, ...] = (
    "list_installed_versions",
    "list_domain_tools",
    "list_domain_tool",
    "list_instances",
    "list_materials",
    "list_named_selections",
    "list_bodies",
    "list_boundary_conditions",
    "list_point_masses",
    "list_udfs",
    "check_connection",
    "get_version",
    "get_status",
    "server_status",
    "status",
    "diagnose",
    "apikb",
    "signature_lookup",
    "lookup",
    "search_material",
    "summary",
    "ping",
)


def classify_task_tier(
    intent_or_tool: str,
    context: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Classify a tool call or intent into a runtime execution tier.

    Args:
        intent_or_tool: Tool name, task class, or user intent description.
        context: Optional routing hints such as ``deterministic_bundle_ready``,
            ``token_budget``, ``requested_model_class``, ``consecutive_failures``,
            or ``detail_level``.

    Returns:
        Dictionary containing:
        - ``tier``: ExecutionTier enum member.
        - ``recommended_model_class``: One of 'none', 'flash_lite', 'flash', 'inherit', 'pro'.
        - ``reason``: Short explanation for the selected tier.
        - ``prefer_cli_or_gui``: True when zero-token CLI or GUI execution is preferred.

    Raises:
        ValueError: When ``token_budget`` is invalid for non-zero-token tiers or
            when an unsafe downgrade is requested for a Tier-3 expert task.
    """
    ctx = dict(context) if context else {}
    text = (intent_or_tool or "").strip().lower()

    tier: ExecutionTier
    model_class: str
    reason: str
    prefer_cli_or_gui = False

    if ctx.get("deterministic_bundle_ready") is True or any(k in text for k in _TIER0_KEYWORDS):
        tier = ExecutionTier.TIER0_ZERO_TOKEN
        model_class = _TIER_TO_MODEL_CLASS[tier]
        reason = "Validated deterministic bundle or CLI/GUI workflow requires zero LLM tokens."
        prefer_cli_or_gui = True
    elif any(k in text for k in _TIER3_KEYWORDS):
        tier = ExecutionTier.TIER3_EXPERT
        model_class = _TIER_TO_MODEL_CLASS[tier]
        reason = "Complex multiphysics, explicit dynamics, or root-cause debugging requires expert tier."
    elif any(k in text for k in _TIER1_KEYWORDS):
        tier = ExecutionTier.TIER1_LIGHTWEIGHT
        if str(ctx.get("detail_level", "")).lower() == "schema":
            model_class = "flash"
            reason = "Single-tool schema lookup benefits from lightweight flash tier."
        else:
            model_class = _TIER_TO_MODEL_CLASS[tier]
            reason = "Simple status, version, discovery, or signature lookup fits lightweight tier."
        if "list_installed_versions" in text or "apikb" in text:
            prefer_cli_or_gui = True
    else:
        tier = ExecutionTier.TIER2_STANDARD
        model_class = _TIER_TO_MODEL_CLASS[tier]
        reason = "Standard single-domain setup or execution fits inherit tier."

    # Escalate repeated failures to expert tier to avoid burning retries on weak models.
    consecutive_failures = ctx.get("consecutive_failures", 0)
    if isinstance(consecutive_failures, int) and consecutive_failures >= 2 and tier != ExecutionTier.TIER3_EXPERT:
        tier = ExecutionTier.TIER3_EXPERT
        model_class = _TIER_TO_MODEL_CLASS[tier]
        reason = "Escalated to expert tier after repeated execution failures."
        prefer_cli_or_gui = False

    # Guard against unsafe downgrades on Tier-3 tasks.
    requested_model = str(ctx.get("requested_model_class", "") or "").strip().lower()
    if tier == ExecutionTier.TIER3_EXPERT and requested_model in ("none", "flash_lite"):
        raise ValueError(
            f"UNSAFE_DOWNGRADE: Task '{intent_or_tool}' requires {tier.value} (pro) "
            f"and cannot be downgraded to '{requested_model}'."
        )

    # Reject non-positive token budgets for LLM-backed tiers.
    if "token_budget" in ctx and ctx["token_budget"] is not None:
        raw_budget = ctx["token_budget"]
        if not isinstance(raw_budget, (int, float)) or isinstance(raw_budget, bool):
            raise ValueError("INVALID_TOKEN_BUDGET: token_budget must be a numeric value.")
        if not math.isfinite(raw_budget):
            raise ValueError(
                f"INVALID_TOKEN_BUDGET: token_budget must be finite, got {raw_budget}."
            )
        if tier != ExecutionTier.TIER0_ZERO_TOKEN and raw_budget <= 0:
            raise ValueError(
                f"INVALID_TOKEN_BUDGET: token_budget must be > 0 for {tier.value}, got {raw_budget}."
            )

    return {
        "tier": tier,
        "recommended_model_class": model_class,
        "reason": reason,
        "prefer_cli_or_gui": prefer_cli_or_gui,
    }
