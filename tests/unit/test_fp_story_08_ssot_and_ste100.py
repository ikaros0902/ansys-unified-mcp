# -*- coding: utf-8 -*-
"""Tests for FP-Story-08: skills index SSOT audit and STE-100 tool checker.

Covers BDD-05, BDD-06, Canary-05, Canary-06.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


skills_ci = _load("_fp08_skills_ci", "scripts/skill_governance/validate_skills_ci.py")
policy = _load("_fp08_file_policy", "scripts/maintenance/check_file_policy.py")


def _make_skills(tmp_path: Path, names: list[str]) -> Path:
    root = tmp_path / "skills"
    for n in names:
        d = root / n
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text("x", encoding="utf-8")
    return root


def _readme(tmp_path: Path, names: list[str]) -> Path:
    p = tmp_path / "skills" / "README.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(f"| [s]({n}/SKILL.md) |" for n in names), encoding="utf-8")
    return p


# BDD-05: SSOT audit
def test_index_in_sync_has_no_violation(tmp_path):
    root = _make_skills(tmp_path, ["a/one", "b/two"])
    readme = _readme(tmp_path, ["a/one", "b/two"])
    assert skills_ci.audit_skills_index_sync(root, readme) == []


def test_ghost_entry_detected(tmp_path):
    root = _make_skills(tmp_path, ["a/one"])
    readme = _readme(tmp_path, ["a/one", "doc/ghost"])
    v = skills_ci.audit_skills_index_sync(root, readme)
    assert len(v) == 1 and "ghost" in v[0].message and "doc/ghost" in v[0].message


def test_unlisted_file_detected(tmp_path):
    root = _make_skills(tmp_path, ["a/one", "a/two"])
    readme = _readme(tmp_path, ["a/one"])
    v = skills_ci.audit_skills_index_sync(root, readme)
    assert len(v) == 1 and "unlisted" in v[0].message and "a/two" in v[0].message


def test_track2_skill_file_counts_as_on_disk(tmp_path):
    root = _make_skills(tmp_path, ["a/one"])
    (root / "a" / "one" / "TRACK2_SKILL.md").write_text("x", encoding="utf-8")
    readme = _readme(tmp_path, ["a/one"])
    v = skills_ci.audit_skills_index_sync(root, readme)
    assert len(v) == 1 and "TRACK2_SKILL.md" in v[0].message


def test_missing_readme_is_violation(tmp_path):
    root = _make_skills(tmp_path, ["a/one"])
    assert skills_ci.audit_skills_index_sync(root, tmp_path / "nope.md")


# Canary-05: a checker that always passes must be caught by the ghost test
def test_canary_05_noop_audit_would_fail_ghost_case(tmp_path):
    root = _make_skills(tmp_path, ["a/one"])
    readme = _readme(tmp_path, ["a/one", "x/ghost"])
    assert skills_ci.audit_skills_index_sync(root, readme) != []


# BDD-06: STE-100 checker
def _write_tool(tmp_path: Path, doc: str, name: str = "tools.py") -> Path:
    p = tmp_path / name
    p.write_text(
        "@tool\ndef f():\n    \"\"\"" + doc + "\"\"\"\n    return 1\n", encoding="utf-8"
    )
    return p


def _write_schema(tmp_path: Path, desc: str) -> Path:
    p = tmp_path / "schemas.py"
    p.write_text("S = {'type': 'object', 'description': " + repr(desc) + "}\n", encoding="utf-8")
    return p


def test_clean_docstring_passes(tmp_path):
    p = _write_tool(tmp_path, "Run the solver. Return the result.")
    assert policy.check_ste100_tools(p) == []


@pytest.mark.parametrize(
    "doc,needle",
    [
        ("Run the solver; return data.", "semicolon"),
        ("Run the solver in a seamless way.", "marketing"),
        ("Spin up the solver.", "phrasal"),
        ("Set up the solver.", "phrasal"),
        ("Kick off the job.", "phrasal"),
        ("Run the solver \u4e2d.", "non-ASCII"),
        (" ".join(["word"] * 21) + ".", "limit 20"),
    ],
)
def test_docstring_violations(tmp_path, doc, needle):
    out = policy.check_ste100_tools(_write_tool(tmp_path, doc))
    assert out and any(needle in m for _, m in out)
    assert all(line > 0 for line, _ in out)


def test_args_section_is_ignored(tmp_path):
    p = _write_tool(tmp_path, "Run it.\n\n    Args:\n        x: robust; thing\n    ")
    assert policy.check_ste100_tools(p) == []


def test_schema_description_limit_is_25(tmp_path):
    ok = _write_schema(tmp_path, " ".join(["w"] * 25) + ".")
    assert policy.check_ste100_tools(ok) == []
    bad = _write_schema(tmp_path, " ".join(["w"] * 26) + ".")
    out = policy.check_ste100_tools(bad)
    assert out and "limit 25" in out[0][1]


def test_unrelated_file_ignored(tmp_path):
    p = tmp_path / "other.py"
    p.write_text("def f():\n    \"\"\"Spin up; robust.\"\"\"\n", encoding="utf-8")
    assert policy.check_ste100_tools(p) == []


def test_cli_exit_code_and_location(tmp_path):
    bad = _write_tool(tmp_path, "Spin up the solver.")
    r = subprocess.run(
        [sys.executable, str(ROOT / "scripts/maintenance/check_file_policy.py"),
         "--check", "ste100-tools", str(bad)],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert r.returncode == 1
    assert f"{bad}:3:" in r.stdout


def test_existing_checks_still_registered():
    for k in ("ascii", "abs-path", "unc-path", "ip-leak", "skill-lines", "ste100-tools", "act-compiled-compat"):
        assert k in policy._CHECKS


# Canary-06: a lenient checker would miss this; the real one must flag it
def test_canary_06_known_bad_sample_is_flagged(tmp_path):
    p = _write_tool(tmp_path, "Spin up a powerful solver; it is seamless.")
    msgs = [m for _, m in policy.check_ste100_tools(p)]
    assert len(msgs) >= 4
