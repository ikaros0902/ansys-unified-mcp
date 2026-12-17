# -*- coding: utf-8 -*-
"""檔案政策檢查工具 (File Policy Checker)

供 Agent Hook 共用的輕量檢查後端，僅依標準庫。提供五種檢查：

1. ascii      : ANSYS 內嵌腳本（ACT / APDL / SpaceClaim，IronPython 2.7）的註解與
                字串若含非 ASCII 字元，會導致解譯器編碼崩潰，必須標記。
2. abs-path   : 偵測硬編碼的機器專屬絕對路徑（如 C:/Users/... 或 D:/...），
                防止跨電腦不可攜。
3. unc-path   : 偵測硬編碼內網 UNC 共享路徑（\\\\server\\share）。
4. ip-leak    : 偵測非 RFC 5737 / 非本機保留 IPv4 位址。
5. skill-lines: SKILL.md 超過 150 行違反漸進式揭露原則（見 11-skill-evolution）。

違規時以 `<檔案>:<行號>: <說明>` 輸出並回傳 exit code 1；無違規回傳 0。
"""

import argparse
import ipaddress
import os
import re
import sys
from pathlib import Path

# 防止 Windows 終端機 CP950 編碼輸出報錯
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# 機器專屬絕對路徑樣式：Windows 磁碟代號開頭（C:/、D:\ 等）。
# 相對路徑與純檔名不受影響。
_ABS_PATH_RE = re.compile(r"[A-Za-z]:[\\/]")
# 僅匹配實際 UNC 共享路徑（\\server\share），排除前導磁碟機路徑（如 C:\\...）、
# 具名管道／裝置命名空間（\\.\pipe\...、\\?\...）與 Markdown 跳脫底線（\\_...）。
_UNC_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9_.:\\])\\\\[A-Za-z0-9](?:[A-Za-z0-9_.-]*[A-Za-z0-9])?\\[A-Za-z0-9_.$~-]+"
)
_IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_ALLOWED_IPV4 = {
    ipaddress.IPv4Address("127.0.0.1"),
    ipaddress.IPv4Address("0.0.0.0"),
}
_ALLOWED_IPV4_NETS = (
    ipaddress.IPv4Network("192.0.2.0/24"),
    ipaddress.IPv4Network("198.51.100.0/24"),
    ipaddress.IPv4Network("203.0.113.0/24"),
)

SKILL_LINE_LIMIT = 150


def _read_lines(path: Path) -> list[str]:
    """以 UTF-8 讀取檔案行（忽略無法解碼的位元組，避免檢查器自身崩潰）。"""
    return path.read_text(encoding="utf-8", errors="replace").splitlines()


def check_ascii(path: Path) -> list[tuple[int, str]]:
    """回傳含非 ASCII 字元的行 (行號, 說明)。行號從 1 起算。"""
    violations: list[tuple[int, str]] = []
    for i, line in enumerate(_read_lines(path), start=1):
        if any(ord(ch) > 127 for ch in line):
            violations.append((i, "含非 ASCII 字元（ANSYS 內嵌腳本須純英文）"))
    return violations


def check_abs_path(path: Path) -> list[tuple[int, str]]:
    """回傳含機器專屬絕對路徑的行 (行號, 說明)。"""
    violations: list[tuple[int, str]] = []
    for i, line in enumerate(_read_lines(path), start=1):
        if _ABS_PATH_RE.search(line):
            violations.append((i, "疑似硬編碼絕對路徑（請改用相對路徑或設定注入）"))
    return violations


def check_unc_path(path: Path) -> list[tuple[int, str]]:
    """回傳含硬編碼內網 UNC 路徑（\\\\server\\share）的行 (行號, 說明)。"""
    violations: list[tuple[int, str]] = []
    for i, line in enumerate(_read_lines(path), start=1):
        if _UNC_PATH_RE.search(line):
            violations.append((i, "疑似硬編碼內網 UNC 路徑（請改由環境變數或設定注入）"))
    return violations


def check_ip_leak(path: Path) -> list[tuple[int, str]]:
    """回傳含非 RFC 5737 / 非本機保留 IPv4 位址的行 (行號, 說明)。"""
    violations: list[tuple[int, str]] = []
    for i, line in enumerate(_read_lines(path), start=1):
        for match in _IPV4_RE.finditer(line):
            try:
                addr = ipaddress.IPv4Address(match.group(0))
            except ipaddress.AddressValueError:
                continue
            if addr in _ALLOWED_IPV4 or any(addr in net for net in _ALLOWED_IPV4_NETS):
                continue
            violations.append((i, f"疑似硬編碼非保留 IP 位址 {addr}（測試請改用 RFC 5737 網段）"))
            break
    return violations


def check_skill_lines(path: Path, limit: int = SKILL_LINE_LIMIT) -> list[tuple[int, str]]:
    """SKILL.md 超過行數上限時回傳單一違規 (超限行號, 說明)。"""
    lines = _read_lines(path)
    if len(lines) > limit:
        return [(len(lines), f"SKILL.md 共 {len(lines)} 行，超過上限 {limit} 行")]
    return []


_CHECKS = {
    "ascii": check_ascii,
    "abs-path": check_abs_path,
    "unc-path": check_unc_path,
    "ip-leak": check_ip_leak,
    "skill-lines": check_skill_lines,
}


_EXCLUDED_DIRS = frozenset({
    "__pycache__",
    ".git",
    ".venv",
    "venv",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "node_modules",
})
_BINARY_EXTENSIONS = frozenset({
    ".pyc", ".pyo", ".pyd", ".so", ".dll", ".dylib", ".exe", ".bin",
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".webp",
    ".pdf", ".zip", ".gz", ".tar", ".7z", ".whl",
    ".db", ".sqlite", ".sqlite3", ".db-shm", ".db-wal", ".shm", ".wal",
    ".pptx", ".docx", ".xlsx",
    ".fcstd", ".sldprt", ".wbpz", ".scdoc", ".dsco", ".rst", ".rdb",
})


def _is_binary_file(path: Path) -> bool:
    """判斷是否為應跳過的二進位或 SQLite WAL/SHM 檔案。"""
    name = path.name.lower()
    return path.suffix.lower() in _BINARY_EXTENSIONS or any(
        name.endswith(ext) for ext in _BINARY_EXTENSIONS
    )


def _iter_target_files(raw_path: Path) -> list[Path]:
    """將單一檔案或目錄展開為待檢查檔案清單，遞迴走訪時排除快取與二進位檔案。"""
    if raw_path.is_file():
        if _is_binary_file(raw_path):
            return []
        return [raw_path]
    if raw_path.is_dir():
        files: list[Path] = []
        for dirpath, dirnames, filenames in os.walk(raw_path):
            dirnames[:] = sorted(d for d in dirnames if d not in _EXCLUDED_DIRS)
            base = Path(dirpath)
            for fname in sorted(filenames):
                fpath = base / fname
                if _is_binary_file(fpath):
                    continue
                files.append(fpath)
        return files
    return []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="檔案政策檢查（Agent Hook 共用後端）")
    parser.add_argument("--check", required=True, choices=sorted(_CHECKS), help="檢查類型")
    parser.add_argument("paths", nargs="+", help="待檢查的檔案或目錄路徑")
    args = parser.parse_args(argv)

    check_fn = _CHECKS[args.check]
    total = 0
    missing = 0
    for p in args.paths:
        path = Path(p)
        if not path.exists():
            print(f"[check-{args.check}] 路徑不存在: {path}", file=sys.stderr)
            missing += 1
            continue
        for file_path in _iter_target_files(path):
            for line_no, msg in check_fn(file_path):
                print(f"{file_path}:{line_no}: {msg}")
                total += 1

    if total:
        print(f"[check-{args.check}] 發現 {total} 項違規", file=sys.stderr)
    if total or missing:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
