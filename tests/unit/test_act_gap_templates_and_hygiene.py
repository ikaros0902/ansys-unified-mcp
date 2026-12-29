# -*- coding: utf-8 -*-
"""BDD tests for ACT gap standard script templates and skills hygiene."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from ansys_unified_mcp.core import script_templates

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SKILLS_ROOT = _REPO_ROOT / "agents" / "skills"

_EXPECTED_SKILL_MODULES = frozenset(
    {
        "electromagnetics",
        "fluids-cfd",
        "geometry-meshing",
        "materials-reliability",
        "mcp-foundation",
        "multibody-particles",
        "multiphysics",
        "optical-engineering",
        "optimization-surrogates",
        "structural-mechanics",
        "systems-coupling",
        "thermal-cooling",
    }
)

_FORBIDDEN_SNIPPETS = ("execfile", "__file__", "os.path.isfile")
_UNC_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9_.:\\])\\\\[A-Za-z0-9](?:[A-Za-z0-9_.-]*[A-Za-z0-9])?\\[A-Za-z0-9_.$~-]+"
)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_MARKETING_RE = re.compile(
    r"\b(seamless(?:ly)?|robust|powerful|effortless(?:ly)?|cutting-edge|blazing-fast)\b",
    re.IGNORECASE,
)


class TestSkillsDirectoryHygiene:
    """Given cleaned agents/skills layout, verify no leftover empty shells remain."""

    def test_top_level_modules_and_no_legacy_shells(self) -> None:
        # Given the repository skills root
        assert _SKILLS_ROOT.is_dir()

        # When listing top-level directories
        top_dirs = {p.name for p in _SKILLS_ROOT.iterdir() if p.is_dir()}

        # Then exactly the 12 canonical module directories exist
        assert top_dirs == _EXPECTED_SKILL_MODULES
        assert "ansys-midsurface" not in top_dirs
        assert not (_SKILLS_ROOT / "geometry-meshing" / "act-extension-development").exists()


class TestStandardScriptTemplates:
    """BDD checks for sc_rm_group_tag and mech_material_assign_dual templates."""

    def test_templates_are_registered(self) -> None:
        # Given the standard template catalog
        catalog = script_templates.list_standard_templates()

        # Then both required deterministic templates are exposed
        assert "sc_rm_group_tag" in catalog
        assert "mech_material_assign_dual" in catalog

    @pytest.mark.parametrize(
        "template_name",
        ["sc_rm_group_tag", "mech_material_assign_dual"],
    )
    def test_template_descriptions_follow_ste100_structure(self, template_name: str) -> None:
        # Given the template metadata description
        meta = script_templates.STANDARD_TEMPLATES[template_name]
        desc = meta["description"]

        # Then it is pure ASCII, has no semicolons, no marketing words, and <= 20 words per sentence
        assert isinstance(desc, str) and desc.strip()
        assert desc.isascii()
        assert ";" not in desc
        assert _MARKETING_RE.search(desc) is None
        sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(" ".join(desc.split())) if s.strip()]
        assert sentences
        for sentence in sentences:
            assert len(sentence.split()) <= 20, f"Sentence exceeds 20 words: {sentence}"

    def test_sc_rm_group_tag_renders_valid_ascii_ironpython(self) -> None:
        # Given SpaceClaim naming rules and group prefix
        params = {
            "group_prefix": "RM_",
            "name_patterns": ["HEATSINK", "BRACKET"],
            "case_sensitive": False,
            "unmatched_group_name": "RM_UNMATCHED",
        }

        # When rendering the template
        rendered = script_templates.render_standard_template("sc_rm_group_tag", params)

        # Then output is pure ASCII, syntactically valid, safe, and injects parameters
        assert rendered.isascii()
        ast.parse(rendered)
        for forbidden in _FORBIDDEN_SNIPPETS:
            assert forbidden not in rendered
        assert _UNC_PATH_RE.search(rendered) is None
        assert '"RM_"' in rendered
        assert '"HEATSINK"' in rendered
        assert '"BRACKET"' in rendered
        assert '"RM_UNMATCHED"' in rendered
        assert "unmatched" in rendered

    def test_mech_material_assign_dual_renders_valid_ascii_ironpython(self) -> None:
        # Given a JSON-style exact material map and keyword fallback table
        params = {
            "material_map": {"TopCover": "Aluminum Alloy", "BasePlate": "Stainless Steel"},
            "keyword_rules": [{"keyword": "pcb", "material": "FR4"}, {"keyword": "sink", "material": "Copper Alloy"}],
            "default_material": "",
            "case_sensitive": False,
        }

        # When rendering the template
        rendered = script_templates.render_standard_template("mech_material_assign_dual", params)

        # Then output is pure ASCII, syntactically valid, safe, and implements dual-track + unmatched isolation
        assert rendered.isascii()
        ast.parse(rendered)
        for forbidden in _FORBIDDEN_SNIPPETS:
            assert forbidden not in rendered
        assert _UNC_PATH_RE.search(rendered) is None
        assert '"TopCover": "Aluminum Alloy"' in rendered
        assert '"keyword": "pcb"' in rendered
        assert '"material": "FR4"' in rendered
        assert "matched_by_exact" in rendered
        assert "matched_by_keyword" in rendered
        assert "unmatched_bodies" in rendered
