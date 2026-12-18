"""
腳本 API 靜態校驗器單元測試
"""
import pytest
from ansys_unified_mcp.analytics.apikb.validate import validate_script, extract_accessed_attributes

def test_extract_attributes():
    code = """
model = ExtAPI.DataModel.Project.Model
mesh = model.Mesh
mesh.ElementSize = 2.5
mesh.GenerateMesh()
"""
    attrs = extract_accessed_attributes(code)
    assert "ElementSize" in attrs
    assert "GenerateMesh" in attrs
    assert "Mesh" in attrs

def test_validate_valid_script():
    valid_script = """
analysis = ExtAPI.DataModel.Project.Model.Analyses[0]
fixed = analysis.AddFixedSupport()
eqv = analysis.Solution.AddEquivalentStress()
eqv.EvaluateAllResults()
val = eqv.Maximum.Value
"""
    res = validate_script(valid_script, "mechanical")
    assert res["valid"] is True
    assert res["error_count"] == 0

def test_validate_hallucinated_script():
    bad_script = """
analysis = ExtAPI.DataModel.Project.Model.Analyses[0]
fixed = analysis.AddNonExistentSupportFeature()
val = eqv.Maximum.Val
"""
    res = validate_script(bad_script, "mechanical")
    assert res["valid"] is False
    assert res["error_count"] >= 1
    err_names = [e["attribute"] for e in res["errors"]]
    assert "Val" in err_names or "AddNonExistentSupportFeature" in err_names
    # 檢查是否有給出建議
    val_err = next((e for e in res["errors"] if e["attribute"] == "Val"), None)
    if val_err:
        assert "Value" in val_err["suggestions"]


def test_unknown_requested_release_is_coverage_unavailable():
    result = validate_script(
        "model = ExtAPI.DataModel.Project.Model\nmodel.Mesh.GenerateMesh()",
        "mechanical",
        release="release-that-is-not-indexed",
    )
    assert result["verification_status"] == "coverage_unavailable"
    assert result["coverage_available"] is False
    assert result["valid"] is None
    assert result["errors"] == []



def test_unverified_syntax_and_token_fallback():
    for code in ('if :', 'print "hello"', 'print ".ImaginaryMember" # .FakeMember'):
        result = validate_script(code, 'mechanical')
        assert result['valid'] is None
        assert result['syntax_status'] == 'unverified'
        assert result['syntax_diagnostic']['message']
        assert result['errors'] == []
    assert extract_accessed_attributes('print ".ImaginaryMember" # .FakeMember') == set()


def test_unverified_syntax_detects_actual_unknown_member():
    result = validate_script('print "hello"\nobj.NonExistentHallucinatedMethodXYZ()', 'mechanical')
    assert result['valid'] is False
    assert result['syntax_status'] == 'unverified'
    assert result['name_check_complete'] is True
    assert result['errors'][0]['attribute'] == 'NonExistentHallucinatedMethodXYZ'


def test_incomplete_tokenization_and_missing_coverage():
    incomplete = validate_script('print "hello"\nobj.known(', 'mechanical')
    assert incomplete['syntax_status'] == 'unverified'
    assert incomplete['name_check_complete'] is False
    unclosed_string = validate_script('print "unterminated .FakeMember', 'mechanical')
    assert unclosed_string['valid'] is None
    assert unclosed_string['name_check_complete'] is False
    assert unclosed_string['errors'] == []
    missing = validate_script('print "hello"\nobj.Missing()', 'mechanical', release='release-that-is-not-indexed')
    assert missing['verification_status'] == 'coverage_unavailable'
    assert missing['valid'] is None
    assert missing['syntax_status'] == 'unverified'


def test_valid_python_reports_parser_status():
    result = validate_script('x = 1', 'mechanical')
    assert result['valid'] is True
    assert result['syntax_status'] == 'verified'
    assert result['name_check_complete'] is True



def test_compile_only_errors_are_unverified():
    for code in ("break", "return"):
        result = validate_script(code, "mechanical")
        assert result["valid"] is None
        assert result["syntax_status"] == "unverified"


def test_fallback_keeps_dot_across_comments_and_newlines():
    code = 'print 1\n(x. # comment\n MissingMethodExample())'
    result = validate_script(code, "mechanical")
    assert result["name_check_complete"] is True
    assert result["valid"] is False
    assert {item["attribute"] for item in result["errors"]} == {"MissingMethodExample"}


def test_lone_surrogate_is_unverified():
    code = "\ud800"
    assert extract_accessed_attributes(code) == set()
    result = validate_script(code, "mechanical")
    assert result["valid"] is None
    assert result["syntax_status"] == "unverified"
    assert result["syntax_diagnostic"]["message"]


def test_validate_stdlib_and_third_party_import_aliases_excluded():
    code = """
import json
import json as j
from pathlib import Path
from pathlib import Path as P
import numpy as np

raw = Path("input.json").read_text()
p = P("other.json")
txt = p.read_text()
data = json.loads(raw)
dumped = j.dumps(data)
arr = np.linspace(0, 1, 5)
analysis = ExtAPI.DataModel.Project.Model.Analyses[0]
analysis.AddFixedSupport()
"""
    res = validate_script(code, "mechanical")
    assert res["valid"] is True
    assert res["error_count"] == 0
    assert res["errors"] == []

    bad_ansys_import = """
import json
from ansys.mechanical.core import launch_mechanical

_ = json.loads("{}")
mech = launch_mechanical()
mech.CompletelyFakeMechanicalMethodXYZ()
"""
    bad_res = validate_script(bad_ansys_import, "pymechanical")
    assert bad_res["valid"] is False
    assert any(e["attribute"] == "CompletelyFakeMechanicalMethodXYZ" for e in bad_res["errors"])


def test_validate_composite_product_and_warm_timing():
    code = """
import json
analysis = ExtAPI.DataModel.Project.Model.Analyses[0]
fixed = analysis.AddFixedSupport()
eqv = analysis.Solution.AddEquivalentStress()
eqv.EvaluateAllResults()
_ = json.dumps({"ok": True})
"""
    cold = validate_script(code, "pymechanical")
    assert cold["valid"] is True

    import time

    timings_ms = []
    for _ in range(5):
        t0 = time.perf_counter()
        warm = validate_script(code, "pymechanical")
        timings_ms.append((time.perf_counter() - t0) * 1000.0)
        assert warm["valid"] is True
        assert warm["error_count"] == 0

    assert min(timings_ms) < 5.0


def test_validate_edge_traversal_and_dynamic_unverified():
    dynamic_code = """
analysis = ExtAPI.DataModel.Project.Model.Analyses[0]
com_val = analysis.InternalObject.CustomDynamicComProp
item = ExtAPI.DataModel.GetObjectById(1)
tag = item.RuntimeDynamicTag
"""
    res = validate_script(dynamic_code, "mechanical")
    assert res["valid"] is True
    assert res["error_count"] == 0
    dyn_attrs = {d["attribute"] for d in res["dynamic_unverified"]}
    assert {"CustomDynamicComProp", "RuntimeDynamicTag"} <= dyn_attrs
    assert all(d["status"] == "dynamic_unverified" for d in res["dynamic_unverified"])

    bad_concrete = """
analysis = ExtAPI.DataModel.Project.Model.Analyses[0]
analysis.NonExistentAnalysisMethodXYZ()
"""
    bad_res = validate_script(bad_concrete, "mechanical")
    assert bad_res["valid"] is False
    assert bad_res["errors"][0]["attribute"] == "NonExistentAnalysisMethodXYZ"


def test_validate_traverses_inherits_edges(tmp_path, monkeypatch):
    import json
    import sqlite3
    from ansys_unified_mcp.analytics.apikb import config as cfg
    from ansys_unified_mcp.analytics.apikb.build import build_database
    from ansys_unified_mcp.analytics.apikb.validate import clear_validation_cache

    docs = tmp_path / "api_inventory"
    docs.mkdir()
    mech_json = docs / "mechanical_api.json"
    mech_json.write_text(
        json.dumps(
            {
                "version": "v251",
                "modules": {
                    "Ansys.Test": {
                        "classes": {
                            "IMechanicalExtAPI": {
                                "properties": [{"name": "DataModel", "type": "Ansys.Test.MechanicalDataModel"}]
                            },
                            "MechanicalDataModel": {
                                "properties": [{"name": "CustomSub", "type": "Ansys.Test.DerivedNode"}]
                            },
                            "BaseNode": {
                                "methods": [{"name": "BaseOnlyAction", "parameters": [], "return_type": "Ansys.Test.LeafNode"}]
                            },
                            "DerivedNode": {"methods": [], "properties": []},
                            "LeafNode": {
                                "methods": [{"name": "LeafHelper", "parameters": [], "return_type": "typing.Any"}],
                                "properties": [],
                            },
                        }
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(cfg, "DOCS_DIR", docs)
    monkeypatch.setattr(cfg, "SOURCES", {"mechanical": mech_json})
    monkeypatch.setattr(cfg, "DB_DIR", tmp_path / "db")
    monkeypatch.setattr(cfg, "DB_PATH", tmp_path / "db" / "api.sqlite")
    build_database(force=True)

    con = sqlite3.connect(cfg.DB_PATH)
    try:
        derived_id = con.execute("SELECT id FROM symbols WHERE name='DerivedNode'").fetchone()[0]
        base_id = con.execute("SELECT id FROM symbols WHERE name='BaseNode'").fetchone()[0]
        con.execute(
            "INSERT INTO edges (src_symbol_id, dst_symbol_id, rel, via_member_id) VALUES (?, ?, 'inherits', NULL)",
            (derived_id, base_id),
        )
        con.commit()
    finally:
        con.close()

    clear_validation_cache()
    res = validate_script(
        "leaf = ExtAPI.DataModel.CustomSub.BaseOnlyAction()\ndyn = leaf.LeafHelper()\ndyn.UnindexedLeafProp",
        "mechanical",
    )
    assert res["valid"] is True
    assert res["error_count"] == 0
    assert any(d["attribute"] == "UnindexedLeafProp" for d in res["dynamic_unverified"])

    bad_leaf = validate_script(
        "leaf = ExtAPI.DataModel.CustomSub.BaseOnlyAction()\nleaf.FakeLeafMethodXYZ()",
        "mechanical",
    )
    assert bad_leaf["valid"] is False
    assert bad_leaf["errors"][0]["attribute"] == "FakeLeafMethodXYZ"
    clear_validation_cache()
