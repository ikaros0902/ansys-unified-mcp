# -*- coding: utf-8 -*-
"""Unit tests for FP-Story-03 deterministic script templates and ACT compat check."""

from __future__ import annotations

import ast
import importlib.util
from pathlib import Path

import pytest

from ansys_unified_mcp.core.script_templates import load_deterministic_script

_REPO_ROOT = Path(__file__).resolve().parents[2]
_CHECKER_PATH = _REPO_ROOT / "scripts" / "maintenance" / "check_file_policy.py"


def _load_checker_module():
    spec = importlib.util.spec_from_file_location("check_file_policy", _CHECKER_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestLoadDeterministicScript:
    def test_mesh_operations_happy_path(self) -> None:
        rendered = load_deterministic_script(
            "mechanical",
            "mesh_operations",
            {
                "operation": "set_element_size",
                "element_size_mm": 2.5,
                "target_timestep": 1e-7,
                "max_iterations": 3,
            },
        )
        assert rendered.isascii()
        assert 'op = "set_element_size"' in rendered
        assert "_set_element_size(2.5)" in rendered
        ast.parse(rendered)

    def test_boundary_operations_happy_path(self) -> None:
        rendered = load_deterministic_script(
            "mechanical",
            "boundary_operations.ironpy",
            {
                "operation": "force",
                "named_selection": "TopFace",
                "analysis_index": 0,
                "values": {"x": 0.0, "y": -100.0, "z": 0.0},
            },
        )
        assert rendered.isascii()
        assert 'op = "force"' in rendered
        assert 'ns_name = "TopFace"' in rendered
        assert '"y": -100.0' in rendered
        ast.parse(rendered)

    def test_missing_template_raises_file_not_found(self) -> None:
        with pytest.raises(FileNotFoundError):
            load_deterministic_script("mechanical", "does_not_exist", {})

    @pytest.mark.parametrize(
        "product,template_name",
        [
            ("../geometry", "mesh_operations"),
            ("mechanical", "../api"),
            ("mechanical", "..\\api"),
            ("mechanical/scripts", "mesh_operations"),
            ("mechanical", "sub/mesh_operations"),
            ("mechanical", "/abs/path.ironpy"),
        ],
    )
    def test_path_traversal_rejected(self, product: str, template_name: str) -> None:
        with pytest.raises(ValueError):
            load_deterministic_script(product, template_name, {})

    def test_non_ascii_parameter_rejected(self, tmp_path: Path) -> None:
        scripts_dir = tmp_path / "mech" / "scripts"
        scripts_dir.mkdir(parents=True)
        (scripts_dir / "sample.ironpy").write_text("x = ${label}\n", encoding="ascii")
        with pytest.raises(ValueError, match="non-ASCII"):
            load_deterministic_script(
                "mech",
                "sample",
                {"label": "中文"},
                products_root=tmp_path,
            )

    def test_missing_placeholder_rejected(self, tmp_path: Path) -> None:
        scripts_dir = tmp_path / "mech" / "scripts"
        scripts_dir.mkdir(parents=True)
        (scripts_dir / "sample.ironpy").write_text(
            "a = ${alpha}\nb = ${beta}\n", encoding="ascii"
        )
        with pytest.raises(ValueError, match="beta"):
            load_deterministic_script(
                "mech",
                "sample",
                {"alpha": 1},
                products_root=tmp_path,
            )

    def test_non_finite_float_rejected(self, tmp_path: Path) -> None:
        scripts_dir = tmp_path / "mech" / "scripts"
        scripts_dir.mkdir(parents=True)
        (scripts_dir / "sample.ironpy").write_text("v = ${val}\n", encoding="ascii")
        with pytest.raises(ValueError, match="finite"):
            load_deterministic_script(
                "mech",
                "sample",
                {"val": float("nan")},
                products_root=tmp_path,
            )

    def test_string_injection_escaped_safely(self, tmp_path: Path) -> None:
        scripts_dir = tmp_path / "mech" / "scripts"
        scripts_dir.mkdir(parents=True)
        (scripts_dir / "sample.ironpy").write_text("name = ${name}\n", encoding="ascii")
        rendered = load_deterministic_script(
            "mech",
            "sample",
            {"name": 'bad"\nimport os'},
            products_root=tmp_path,
        )
        assert rendered.isascii()
        parsed = ast.parse(rendered)
        assert len(parsed.body) == 1


class TestActCompiledCompatChecker:
    def test_clean_fixtures_pass(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        xml_file = tmp_path / "ext.xml"
        xml_file.write_text(
            "<extension>\n"
            '  <!-- <script src="ignored.py" compiled="false" /> -->\n'
            '  <script src="main.py" compiled="true" />\n'
            "</extension>\n",
            encoding="ascii",
        )
        py_file = tmp_path / "main.py"
        py_file.write_text("def run():\n    return 42\n", encoding="ascii")
        ironpy_file = tmp_path / "helper.ironpy"
        ironpy_file.write_text("x = 1\n", encoding="ascii")

        checker = _load_checker_module()
        rc = checker.main(["--check", "act-compiled-compat", str(tmp_path)])
        captured = capsys.readouterr()
        assert rc == 0
        assert captured.out == ""

    def test_repo_mechanical_scripts_pass(self, capsys: pytest.CaptureFixture[str]) -> None:
        checker = _load_checker_module()
        scripts_dir = _REPO_ROOT / "src" / "ansys_unified_mcp" / "products" / "mechanical" / "scripts"
        rc = checker.main(["--check", "act-compiled-compat", str(scripts_dir)])
        captured = capsys.readouterr()
        assert rc == 0, captured.out + captured.err

    def test_compiled_false_fails(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        xml_file = tmp_path / "bad.xml"
        xml_file.write_text(
            "<extension>\n"
            '  <script src="main.py" compiled="false" />\n'
            "</extension>\n",
            encoding="ascii",
        )
        checker = _load_checker_module()
        rc = checker.main(["--check", "act-compiled-compat", str(xml_file)])
        captured = capsys.readouterr()
        assert rc == 1
        assert f"{xml_file}:2:" in captured.out
        assert 'compiled="false"' in captured.out

    def test_missing_compiled_attr_fails(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        xml_file = tmp_path / "missing.xml"
        xml_file.write_text('<script src="main.py" />\n', encoding="ascii")
        checker = _load_checker_module()
        rc = checker.main(["--check", "act-compiled-compat", str(xml_file)])
        captured = capsys.readouterr()
        assert rc == 1
        assert f"{xml_file}:1:" in captured.out

    @pytest.mark.parametrize("snippet", ["execfile('a.py')", "p = __file__", "os.path.isfile('x')"])
    def test_forbidden_constructs_fail(
        self, tmp_path: Path, snippet: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        py_file = tmp_path / "bad.py"
        py_file.write_text(f"# header\n{snippet}\n", encoding="ascii")
        checker = _load_checker_module()
        rc = checker.main(["--check", "act-compiled-compat", str(py_file)])
        captured = capsys.readouterr()
        assert rc == 1
        assert f"{py_file}:2:" in captured.out

    def test_non_ascii_bytes_fail(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        ironpy_file = tmp_path / "bad.ironpy"
        ironpy_file.write_bytes(b"# clean line\nx = '\x80'\n")
        checker = _load_checker_module()
        rc = checker.main(["--check", "act-compiled-compat", str(ironpy_file)])
        captured = capsys.readouterr()
        assert rc == 1
        assert f"{ironpy_file}:2:" in captured.out
        assert "non-ASCII" in captured.out
