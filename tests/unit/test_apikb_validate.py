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
