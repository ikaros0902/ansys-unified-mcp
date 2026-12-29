# -*- coding: utf-8 -*-
"""Offline CPython CLI guard for ANSYS ACT XML extensions: require compiled="true" on <script> tags.

This script runs under CPython (not inside a compiled .wbex ACT extension), so it safely uses
os.path.isfile for offline inspection. It warns (without failing) when a compiled script
references file-based loading APIs (execfile, __file__, os.path.isfile) that break once
packaged into a compiled .wbex unless guarded by an embedded-source or ExtensionManager fallback.

Usage:
    python check_act_compiled.py --root <extensions_dir> [--require-first <script.py>]

Exit codes:
    0: all checked XML files pass (warnings may still be printed)
    1: one or more <script> tags are not compiled="true" or ordering rule violated
"""

import argparse
import os
import re
import sys

SCRIPT_RE = re.compile(r"<script\b([^>]*)>", re.I)
SRC_RE = re.compile(r'\bsrc\s*=\s*"([^"]+)"', re.I)
COMP_RE = re.compile(r'\bcompiled\s*=\s*"(\w+)"', re.I)
EXT_RE = re.compile(r'<extension\b[^>]*\bname\s*=\s*"([^"]+)"', re.I)
RISK_RE = re.compile(r"\bexecfile\s*\(|\b__file__\b|os\.path\.isfile\s*\(")


def read_text(path):
    """Read file bytes and decode as UTF-8 ignoring malformed sequences."""
    with open(path, "rb") as fh:
        return fh.read().decode("utf-8", "ignore")


def check_xml(xml_path, allowlist=None, require_first=None):
    """Return (failures, warnings) lists for a single ACT extension XML file."""
    allowlist = allowlist or {}
    text = read_text(xml_path)
    ext_match = EXT_RE.search(text)
    if not ext_match:
        return [], []
    ext_name = ext_match.group(1)
    if ext_name in allowlist:
        return [], []

    failures = []
    warnings = []
    base_dir = os.path.dirname(xml_path)
    scripts = []

    for attrs in SCRIPT_RE.findall(text):
        src_match = SRC_RE.search(attrs)
        if not src_match:
            continue
        src = src_match.group(1)
        scripts.append(src)
        comp_match = COMP_RE.search(attrs)
        state = comp_match.group(1).lower() if comp_match else "none"
        if state != "true":
            failures.append(
                "%s: <script src=%s> compiled=%s (must be true)" % (ext_name, src, state)
            )
            continue

        if src.endswith("_embedded_sources.py"):
            continue

        real_base = os.path.realpath(base_dir)
        for candidate in (os.path.join(base_dir, ext_name, src), os.path.join(base_dir, src)):
            real_candidate = os.path.realpath(candidate)
            if not (real_candidate == real_base or real_candidate.startswith(real_base + os.sep)):
                continue
            if os.path.isfile(real_candidate):
                lines = read_text(real_candidate).splitlines()
                hits = [
                    (idx + 1, line.strip())
                    for idx, line in enumerate(lines)
                    if RISK_RE.search(line) and not line.lstrip().startswith(("#", '"""'))
                ]
                for line_no, snippet in hits[:3]:
                    warnings.append(
                        "%s: %s:%d file-based loading (confirm guarded): %s"
                        % (ext_name, src, line_no, snippet[:90])
                    )
                break

    if require_first and require_first in scripts and scripts[0] != require_first:
        failures.append(
            "%s: %s must be listed first in <script> order" % (ext_name, require_first)
        )

    return failures, warnings


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Verify that ACT extension XML files set compiled='true' on every <script>."
    )
    parser.add_argument(
        "--root",
        default=".",
        help="Directory to scan recursively for ACT XML files (default: current directory).",
    )
    parser.add_argument(
        "--require-first",
        default=None,
        help="Optional script filename that must appear first when referenced in <script> tags.",
    )
    args = parser.parse_args(argv)

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        print("ERROR: directory does not exist: %s" % root)
        return 1

    fail_count = 0
    warn_count = 0
    xml_count = 0

    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            if not name.lower().endswith(".xml"):
                continue
            xml_path = os.path.join(dirpath, name)
            failures, warnings = check_xml(xml_path, require_first=args.require_first)
            xml_count += 1
            rel_path = os.path.relpath(xml_path, root)
            for msg in failures:
                fail_count += 1
                print("FAIL %s | %s" % (rel_path, msg))
            for msg in warnings:
                warn_count += 1
                print("WARN %s | %s" % (rel_path, msg))

    print("checked %d xml, %d failure(s), %d warning(s)" % (xml_count, fail_count, warn_count))
    return 1 if fail_count else 0


if __name__ == "__main__":
    sys.exit(main())
