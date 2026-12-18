# -*- coding: utf-8 -*-
"""SpaceClaim server-side IronPython script resources (stored as .ironpy files).

These scripts are executed on the SpaceClaim server (IronPython) via
Modeler.run_script_file, where runtime globals such as argsDict,
GetRootPart, Selection, and ViewHelper exist. Storing them with the
.ironpy extension prevents CPython from importing them and avoids false
positives from static analyzers on SpaceClaim-only globals. Scripts are
read back verbatim as UTF-8, matching the prior inline string behavior.
"""
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent


def load_script(stem: str) -> str:
    """Read raw UTF-8 contents of <stem>.ironpy verbatim."""
    return (_SCRIPT_DIR / (stem + ".ironpy")).read_text(encoding="utf-8")
