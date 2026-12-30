"""Unit tests for kfile_static_validator.py."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = (
    REPO_ROOT
    / "agents"
    / "skills"
    / "structural-mechanics"
    / "shock-analysis-workflow"
    / "scripts"
)
KFILE_SCRIPT = SCRIPTS_DIR / "kfile_static_validator.py"
AUDIT_SCRIPT = SCRIPTS_DIR / "model_pre_export_audit.py"
MESH_AUDIT_SCRIPT = (
    REPO_ROOT
    / "agents"
    / "skills"
    / "geometry-meshing"
    / "ansys-mesh"
    / "scripts"
    / "lsdyna_mesh_audit_and_cfl_report.py"
)
SECTION_MASS_SCRIPT = (
    REPO_ROOT
    / "agents"
    / "skills"
    / "structural-mechanics"
    / "ansys-lsdyna"
    / "scripts"
    / "lsdyna_section_mass_implicit.py"
)
SHOCK_SETUP_SCRIPT = (
    REPO_ROOT
    / "agents"
    / "skills"
    / "structural-mechanics"
    / "ansys-lsdyna"
    / "scripts"
    / "lsdyna_shock_analysis_setup.py"
)
BONDED_CONTACT_SCRIPT = (
    REPO_ROOT
    / "agents"
    / "skills"
    / "structural-mechanics"
    / "ansys-mechanical"
    / "scripts"
    / "create_bonded_contacts_from_ns.py"
)


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def kf_mod():
    return _load_module("kfile_static_validator", KFILE_SCRIPT)


GOLDEN_KFILE = """\
$ Golden LS-DYNA square-wave shock deck
*KEYWORD
*CONTROL_TERMINATION
  0.020000         0   0.00000   0.00000   0.00000         0
*CONTROL_ENERGY
         2         2         2         2
*DATABASE_BINARY_D3PLOT
  0.000500
*PART
Chassis_Sheet
         1         1         1         0         0         0         0         0
*PART
Rubber_Foot
         2         2         2         0         0         0         0         0
*SECTION_SHELL
         1        16   0.83333         2       0.0       0.0         0         0
     1.200     1.200     1.200     1.200       0.0
*SECTION_SOLID
         2        13         0
*MAT_ELASTIC
         1  7.85e-09  200000.0      0.30
*MAT_ELASTIC
         2  1.10e-09     10.00      0.48
*END
"""


def test_kfile_golden_passes(kf_mod):
    """Given a complete valid .k file, Then status is PASS with parsed IDs."""
    result = kf_mod.validate_kfile_text(GOLDEN_KFILE)
    assert result["status"] == "PASS"
    assert result["missing_required"] == []
    assert result["warnings"] == []
    assert result["nan_inf_lines"] == []
    assert result["part_count"] == 2
    assert result["section_ids"] == [1, 2]
    assert result["mat_ids"] == [1, 2]


@pytest.mark.parametrize(
    "removed_line",
    [
        "*END",
        "*SECTION_SHELL\n         1        16   0.83333         2       0.0       0.0         0         0\n     1.200     1.200     1.200     1.200       0.0\n*SECTION_SOLID\n         2        13         0",
    ],
)
def test_kfile_missing_required_keyword_fails(kf_mod, removed_line):
    """Given a .k file missing *END or *SECTION_, Then status is FAIL."""
    broken = GOLDEN_KFILE.replace(removed_line, "")
    result = kf_mod.validate_kfile_text(broken)
    assert result["status"] == "FAIL"
    assert result["missing_required"]


def test_kfile_missing_control_energy_warns(kf_mod):
    """Given a .k file without *CONTROL_ENERGY, Then status is WARN."""
    no_energy = GOLDEN_KFILE.replace(
        "*CONTROL_ENERGY\n         2         2         2         2\n", ""
    )
    result = kf_mod.validate_kfile_text(no_energy)
    assert result["status"] == "WARN"
    assert any("*CONTROL_ENERGY" in w for w in result["warnings"])


def test_kfile_nan_or_inf_in_data_fails(kf_mod):
    """Given NaN in a non-comment data line, Then status is FAIL."""
    bad = GOLDEN_KFILE.replace(
        "     1.200     1.200     1.200     1.200       0.0",
        "       NaN     1.200     1.200     1.200       0.0",
    )
    result = kf_mod.validate_kfile_text(bad)
    assert result["status"] == "FAIL"
    assert len(result["nan_inf_lines"]) == 1


def test_kfile_nan_in_comment_is_ignored(kf_mod):
    """Given '$ NaN' on a comment line only, Then status remains PASS."""
    with_comment = "$ NaN inf -inf comment must be ignored\n" + GOLDEN_KFILE
    result = kf_mod.validate_kfile_text(with_comment)
    assert result["status"] == "PASS"
    assert result["nan_inf_lines"] == []


def test_kfile_part_undefined_mid_or_secid_fails(kf_mod):
    """Given *PART referencing undefined SECID or MID, Then status is FAIL."""
    bad_mid = GOLDEN_KFILE.replace(
        "         2         2         2         0         0         0         0         0",
        "         2         2        99         0         0         0         0         0",
    )
    res_mid = kf_mod.validate_kfile_text(bad_mid)
    assert res_mid["status"] == "FAIL"
    assert any("MID=99" in f for f in res_mid["findings"])

    bad_sec = GOLDEN_KFILE.replace(
        "         2         2         2         0         0         0         0         0",
        "         2        77         2         0         0         0         0         0",
    )
    res_sec = kf_mod.validate_kfile_text(bad_sec)
    assert res_sec["status"] == "FAIL"
    assert any("SECID=77" in f for f in res_sec["findings"])


def test_kfile_title_cards_pass_and_undefined_refs_fail(kf_mod):
    """Given *_TITLE section/mat cards, valid IDs PASS and undefined SECID=99/MID=99 FAIL."""
    title_kfile = """\
$ Title-card LS-DYNA deck
*KEYWORD
*CONTROL_TERMINATION
  0.020000         0   0.00000   0.00000   0.00000         0
*CONTROL_ENERGY
         2         2         2         2
*DATABASE_BINARY_D3PLOT
  0.000500
*PART
Chassis_Sheet
         1         1         1         0         0         0         0         0
*SECTION_SHELL_TITLE
Chassis Shell Title
         1        16   0.83333         2       0.0       0.0         0         0
     1.200     1.200     1.200     1.200       0.0
*MAT_ELASTIC_TITLE
Steel Elastic Title
         1  7.85e-09  200000.0      0.30
*END
"""
    res_ok = kf_mod.validate_kfile_text(title_kfile)
    assert res_ok["status"] == "PASS"
    assert res_ok["section_ids"] == [1]
    assert res_ok["mat_ids"] == [1]

    bad_refs_kfile = title_kfile.replace(
        "         1         1         1         0         0         0         0         0",
        "         1        99        99         0         0         0         0         0",
    )
    res_bad = kf_mod.validate_kfile_text(bad_refs_kfile)
    assert res_bad["status"] == "FAIL"
    assert any("SECID=99" in f for f in res_bad["findings"])
    assert any("MID=99" in f for f in res_bad["findings"])


def test_kfile_part_refs_fail_even_when_section_or_mat_ids_empty(kf_mod):
    """Given *SECTION_SHELL_TITLE/*MAT_ELASTIC_TITLE without numeric ID lines, *PART refs FAIL."""
    incomplete_kfile = """\
*KEYWORD
*CONTROL_TERMINATION
  0.020000
*CONTROL_ENERGY
         2         2         2         2
*DATABASE_BINARY_D3PLOT
  0.000500
*PART
Ghost_Part
         1        99        99         0         0         0         0         0
*SECTION_SHELL_TITLE
99_Should_Be_Skipped_As_Title
*MAT_ELASTIC_TITLE
99_Should_Be_Skipped_As_Title
*END
"""
    res = kf_mod.validate_kfile_text(incomplete_kfile)
    assert res["status"] == "FAIL"
    assert res["section_ids"] == []
    assert res["mat_ids"] == []
    assert any("SECID=99" in f for f in res["findings"])
    assert any("MID=99" in f for f in res["findings"])


def test_kfile_cli_exit_codes(kf_mod, tmp_path, capsys):
    """Given valid and invalid .k files, Then CLI returns 0 on PASS and 1 on FAIL."""
    good_path = tmp_path / "good.k"
    bad_path = tmp_path / "bad.k"
    good_path.write_text(GOLDEN_KFILE, encoding="utf-8")
    bad_path.write_text("*KEYWORD\n*END\n", encoding="utf-8")

    assert kf_mod.main(["--kfile", str(good_path)]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "PASS"

    assert kf_mod.main(["--kfile", str(bad_path)]) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "FAIL"


def test_retained_scripts_are_pure_ascii():
    """All retained reference scripts must contain zero non-ASCII bytes."""
    for path in (
        KFILE_SCRIPT,
        AUDIT_SCRIPT,
        MESH_AUDIT_SCRIPT,
        SECTION_MASS_SCRIPT,
        SHOCK_SETUP_SCRIPT,
        BONDED_CONTACT_SCRIPT,
    ):
        raw = path.read_bytes()
        assert all(b < 128 for b in raw), f"Non-ASCII byte found in {path.name}"
