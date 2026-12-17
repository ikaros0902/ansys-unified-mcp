# -*- coding: utf-8 -*-
"""文件與安裝腳本一致性單元測試。

驗證 README.md、DEPLOYMENT_SOP.md、pyproject.toml 與 scripts/maintenance/setup.ps1
之間的版本規格、選用旗標說明與安全防呆實作保持一致。
"""

import re
import tomllib
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
_PYPROJECT_PATH = _REPO_ROOT / "pyproject.toml"
_README_PATH = _REPO_ROOT / "README.md"
_SOP_PATH = _REPO_ROOT / "docs" / "deployment" / "DEPLOYMENT_SOP.md"
_SETUP_PS1_PATH = _REPO_ROOT / "scripts" / "maintenance" / "setup.ps1"


def test_readme_python_badge_matches_pyproject():
    """README.md 的 Python 版本徽章必須與 pyproject.toml requires-python 一致。"""
    pyproject_data = tomllib.loads(_PYPROJECT_PATH.read_text(encoding="utf-8"))
    requires_python = pyproject_data["project"]["requires-python"]
    assert requires_python == ">=3.12"

    readme_text = _README_PATH.read_text(encoding="utf-8")
    match = re.search(r"\[!\[Python\s+([0-9]+\.[0-9]+\+)\]", readme_text)
    assert match is not None, "README.md 缺少 Python 版本徽章"
    assert match.group(1) == "3.12+"


def test_docs_document_opt_in_switches_and_version_bounds():
    """README.md 與 DEPLOYMENT_SOP.md 須記載選用旗標與 v202~v261 版本範圍。"""
    readme_text = _README_PATH.read_text(encoding="utf-8")
    sop_text = _SOP_PATH.read_text(encoding="utf-8")

    for doc_name, content in [("README.md", readme_text), ("DEPLOYMENT_SOP.md", sop_text)]:
        assert "-GenerateMcpConfig" in content, f"{doc_name} 未說明 -GenerateMcpConfig"
        assert "-ConfigureSpaceClaimAddin" in content, f"{doc_name} 未說明 -ConfigureSpaceClaimAddin"
        assert "v202" in content, f"{doc_name} 缺少下限版本 v202"
        assert "v261" in content, f"{doc_name} 缺少上限版本 v261"


def test_setup_ps1_error_handling_and_opt_in_gates():
    """setup.ps1 須檢查 pip 的 $LASTEXITCODE，並將 ProgramData 與 mcp_config.json 置於 opt-in 旗標後。"""
    ps1_text = _SETUP_PS1_PATH.read_text(encoding="utf-8")

    # 1. pip install 後必須檢查 $LASTEXITCODE，而非依賴 try/catch 捕捉原生執行檔錯誤碼
    assert re.search(r"&\s+\$pipExe\s+install[^\n]*\r?\n\s*if\s*\(\$LASTEXITCODE\s+-ne\s+0\)", ps1_text), (
        "setup.ps1 應在 & $pipExe install 後直接檢查 $LASTEXITCODE -ne 0"
    )

    # 2. ProgramData 與 mcp_config.json 必須受 opt-in switch 保護
    assert "if (-Not $ConfigureSpaceClaimAddin)" in ps1_text
    assert "if ($GenerateMcpConfig)" in ps1_text

    # 3. 應檢查系統管理員權限與處理既有的 .env 佔位符
    assert "WindowsPrincipal" in ps1_text
    assert "<YOUR_ANSYS_VERSION_HERE>" in ps1_text
    assert "WriteAllText" in ps1_text
