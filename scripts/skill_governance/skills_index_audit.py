# -*- coding: utf-8 -*-
"""SSOT index synchronization check between agents/skills/ and README.md."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Callable, TypeVar

V = TypeVar("V")

SKILL_LINK_REGEX = re.compile(r"\]\(([^)\s]*SKILL\.md)\)")


def audit_skills_index_sync_impl(
    skills_root: Path,
    readme_path: Path,
    violation_factory: Callable[[str, str, Path, str], V],
) -> list[V]:
    """Compare SKILL.md files on disk with the registry in README.md in both directions."""
    if not readme_path.is_file():
        return [
            violation_factory(
                "SSOT Audit", "[Index]", readme_path, "README registry file is missing"
            )
        ]
    text = readme_path.read_text(encoding="utf-8", errors="replace")
    listed: set[str] = set()
    for raw in SKILL_LINK_REGEX.findall(text):
        rel = raw.replace("\\", "/")
        while rel.startswith("./"):
            rel = rel[2:]
        listed.add(rel)
    on_disk: set[str] = set()
    if skills_root.is_dir():
        for p in skills_root.rglob("*SKILL.md"):
            rel_parts = p.relative_to(skills_root).parts
            if any(part.startswith(".") for part in rel_parts):
                continue
            on_disk.add("/".join(rel_parts))
    violations: list[V] = []
    for rel in sorted(listed - on_disk):
        violations.append(
            violation_factory(
                "SSOT Audit",
                rel,
                readme_path,
                f"ghost entry: listed in README but missing on disk: {rel}",
            )
        )
    for rel in sorted(on_disk - listed):
        violations.append(
            violation_factory(
                "SSOT Audit",
                rel,
                skills_root / rel,
                f"unlisted file: on disk but not in README: {rel}",
            )
        )
    return violations
