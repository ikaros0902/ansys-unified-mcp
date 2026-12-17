# -*- coding: utf-8 -*-
"""check_file_policy 政策檢查腳本的單元測試。

驗證三種檢查的核心邏輯（ascii / abs-path / skill-lines），全部在 tmp_path 造樣本，
不觸碰真實專案檔案，符合測試隔離原則。
"""

import importlib.util
from pathlib import Path

# 以檔案路徑動態載入 scripts/maintenance/check_file_policy.py（非套件模組）
_MODULE_PATH = (
    Path(__file__).resolve().parents[2]
    / "scripts"
    / "maintenance"
    / "check_file_policy.py"
)
_spec = importlib.util.spec_from_file_location("check_file_policy", _MODULE_PATH)
cfp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cfp)


# ===== ascii 檢查：ANSYS 內嵌腳本註解必須純 ASCII =====

def test_ascii_flags_non_ascii_comment(tmp_path: Path):
    f = tmp_path / "listener.py"
    # 第 2 行為含繁中的註解，應被標記
    f.write_text("x = 1\n# 這是中文註解\ny = 2\n", encoding="utf-8")
    violations = cfp.check_ascii(f)
    assert len(violations) == 1
    assert violations[0][0] == 2  # 行號


def test_ascii_passes_pure_ascii(tmp_path: Path):
    f = tmp_path / "listener.py"
    f.write_text("x = 1  # pure ascii comment\ny = 2\n", encoding="utf-8")
    assert cfp.check_ascii(f) == []


# ===== abs-path 檢查：不得硬編碼機器專屬絕對路徑 =====

def test_abs_path_flags_windows_user_path(tmp_path: Path):
    f = tmp_path / "config.py"
    f.write_text('P = "C:/Users/someone/data.pmdb"\n', encoding="utf-8")
    violations = cfp.check_abs_path(f)
    assert len(violations) == 1
    assert violations[0][0] == 1


def test_abs_path_flags_drive_root(tmp_path: Path):
    f = tmp_path / "config.py"
    f.write_text('# ok line\nP = r"D:\\Ikaros\\model.scdoc"\n', encoding="utf-8")
    violations = cfp.check_abs_path(f)
    assert len(violations) == 1
    assert violations[0][0] == 2


def test_abs_path_passes_relative(tmp_path: Path):
    f = tmp_path / "config.py"
    f.write_text('P = "data/model.scdoc"\nQ = "./out.rst"\n', encoding="utf-8")
    assert cfp.check_abs_path(f) == []


# ===== skill-lines 檢查：SKILL.md 不得超過 150 行 =====

def test_skill_lines_flags_oversized(tmp_path: Path):
    f = tmp_path / "SKILL.md"
    f.write_text("\n".join(f"line {i}" for i in range(151)), encoding="utf-8")
    violations = cfp.check_skill_lines(f, limit=150)
    assert len(violations) == 1


def test_skill_lines_passes_within_limit(tmp_path: Path):
    f = tmp_path / "SKILL.md"
    f.write_text("\n".join(f"line {i}" for i in range(150)), encoding="utf-8")
    assert cfp.check_skill_lines(f, limit=150) == []


# ===== unc-path 檢查：不得硬編碼內網 UNC 路徑 =====

def test_unc_path_flags_internal_share(tmp_path: Path):
    f = tmp_path / "plugin.py"
    f.write_text('LOG_DIR = r"\\\\Twtrkei017\\e\\shared"\n', encoding="utf-8")
    violations = cfp.check_unc_path(f)
    assert len(violations) == 1
    assert violations[0][0] == 1


def test_unc_path_passes_local_or_env(tmp_path: Path):
    f = tmp_path / "plugin.py"
    f.write_text('LOG_DIR = os.getenv("ANSYS_MCP_ACT_USAGE_LOG_DIR")\n', encoding="utf-8")
    assert cfp.check_unc_path(f) == []


# ===== ip-leak 檢查：不得硬編碼真實私有/公網 IP =====

def test_ip_leak_flags_private_and_public_ip(tmp_path: Path):
    f = tmp_path / "conn.py"
    f.write_text('HOST1 = "192.168.1.50"\nHOST2 = "10.200.1.50"\n', encoding="utf-8")
    violations = cfp.check_ip_leak(f)
    assert [v[0] for v in violations] == [1, 2]


def test_ip_leak_allows_loopback_and_rfc5737(tmp_path: Path):
    f = tmp_path / "conn.py"
    f.write_text(
        'A = "127.0.0.1"\nB = "0.0.0.0"\n'
        'C = "192.0.2.10"\nD = "198.51.100.20"\nE = "203.0.113.30"\n',
        encoding="utf-8",
    )
    assert cfp.check_ip_leak(f) == []


# ===== unc-path 誤報排除與 CLI 目錄走訪檢查 =====

def test_unc_path_ignores_named_pipe_and_drive_letter_strings(tmp_path: Path):
    f = tmp_path / "false_positives.py"
    f.write_text(
        'PIPE = r"\\\\.\\pipe\\ansys_mcp_structural"\n'
        'DEV = r"\\\\?\\C:\\Windows\\System32"\n'
        'MSG = "Writing temporary mesh to C:\\\\Users\\\\johndoe\\\\AppData\\\\Local\\\\Temp\\\\mesh.msh.\\n"\n'
        'ESC = "C:\\\\Users\\test"\n'
        'MD = "# download\\\\_block\\\\_model\\\\_fmd\\n"\n',
        encoding="utf-8",
    )
    assert cfp.check_unc_path(f) == []


def test_cli_main_recursively_scans_directory_and_skips_excluded_dirs(tmp_path: Path, capsys):
    scan_root = tmp_path / "scan_root"
    nested = scan_root / "pkg" / "sub"
    nested.mkdir(parents=True)
    bad_file = nested / "bad_unc.py"
    bad_file.write_text('LOG_DIR = r"\\\\Twtrkei017\\e\\shared"\n', encoding="utf-8")

    # 應排除 __pycache__、.venv、.git 及二進位/SQLite WAL/SHM 副檔名
    pycache = scan_root / "__pycache__"
    pycache.mkdir()
    (pycache / "ignored.pyc").write_bytes(b"\\\\Twtrkei017\\e\\shared\xff\xfe")

    venv_dir = scan_root / ".venv"
    venv_dir.mkdir()
    (venv_dir / "ignored.py").write_text('LOG_DIR = r"\\\\Twtrkei017\\e\\shared"\n', encoding="utf-8")

    git_dir = scan_root / ".git"
    git_dir.mkdir()
    (git_dir / "config").write_text('path = \\\\Twtrkei017\\e\\shared\n', encoding="utf-8")

    (scan_root / "chart.png").write_bytes(b"\x89PNG\\\\Twtrkei017\\e\\shared\x80")

    jobs_dir = scan_root / "jobs"
    jobs_dir.mkdir()
    for fname in ("queue_state.db", "queue_state.db-shm", "queue_state.db-wal"):
        (jobs_dir / fname).write_bytes(b"SQLite format 3\x00\\\\Twtrkei017\\e\\shared\xff\xfe")

    rc = cfp.main(["--check", "unc-path", str(scan_root)])
    out = capsys.readouterr().out
    assert rc == 1
    assert "bad_unc.py:1:" in out
    assert "ignored.pyc" not in out
    assert ".venv" not in out
    assert ".git" not in out
    assert "chart.png" not in out
    assert "queue_state.db" not in out

    # 移除違規檔後，ascii 掃描也必須忽略 .pyc / 二進位 / SQLite WAL/SHM 檔並通過
    bad_file.unlink()
    clean_file = nested / "clean.py"
    clean_file.write_text("x = 1  # ascii only\n", encoding="utf-8")
    assert cfp.main(["--check", "ascii", str(scan_root)]) == 0


def test_cli_main_fails_on_nonexistent_path(tmp_path: Path, capsys):
    missing = tmp_path / "missing_dir"
    rc = cfp.main(["--check", "unc-path", str(missing)])
    err = capsys.readouterr().err
    assert rc != 0
    assert "不存在" in err or str(missing) in err
