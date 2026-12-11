"""Unit tests สำหรับ scripts/secret_scan.py (ค่าทดสอบประกอบขึ้นตอนรัน ไม่ใส่ secret จริงใน repo)"""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts import secret_scan as ss

FAKE_FB = "EAA" + "B" * 60
FAKE_GH = "ghp_" + "a1" * 20


def rules(text):
    return [f.rule for f in ss.scan_text(text)]


def test_detects_fb_token():
    assert rules(f"token = '{FAKE_FB}'") == ["fb-access-token"]


def test_detects_env_assignment_of_page_token():
    assert rules("FB_PAGE_TOKEN=" + "Zx9" * 10) == ["fb-app-secret-assign"]


def test_empty_env_value_is_not_flagged():
    assert rules("FB_PAGE_TOKEN=") == []


def test_detects_github_and_private_key():
    assert rules(FAKE_GH) == ["github-token"]
    assert rules("-----BEGIN RSA PRIVATE KEY-----") == ["private-key"]  # secret-scan: ignore


def test_detects_shopee_cookie_and_fb_cookie():
    assert rules('{"name": "SPC_EC", "value": "' + "Ab1+" * 10 + '"}') == ["shopee-cookie"]
    assert rules("c_user=1000123456789; xs=ab%3Acdef") == ["fb-session-cookie"]  # secret-scan: ignore


def test_detects_token_in_url():
    assert rules("https://graph.facebook.com/me?access_token=" + "A1b2" * 8) == ["url-token-param"]


def test_placeholder_and_ignore_marker_skipped():
    assert rules("FB_PAGE_TOKEN=your_token_goes_here_please") == []
    assert rules(f"x = '{FAKE_FB}'  # secret-scan: ignore") == []


def test_normal_code_and_thai_text_clean():
    assert rules("def f(x):\n    return x + 1\nพิกัด : https://shp.ee/abc") == []


def test_output_never_contains_full_secret():
    f = ss.scan_text(FAKE_FB)[0]
    assert FAKE_FB not in f.masked and "chars" in f.masked


def test_forbidden_file_names():
    assert ss.scan_path_name(".env")[0].rule == "forbidden-file"
    assert ss.scan_path_name("a/.shopee_session.json")
    assert ss.scan_path_name("x/server.pem")
    assert ss.scan_path_name(".env.example") == []
    assert ss.scan_path_name("scripts/pipeline.py") == []


def test_scan_file_skips_binary_and_large(tmp_path):
    img = tmp_path / "a.png"
    img.write_bytes(FAKE_FB.encode())
    assert ss.scan_file(img) == []
    big = tmp_path / "big.txt"
    big.write_text(FAKE_FB + "\n" + "x" * ss.MAX_FILE_BYTES)
    assert ss.scan_file(big) == []
    ok = tmp_path / "ok.txt"
    ok.write_text(FAKE_FB)
    assert ss.scan_file(ok)[0].line == 1


def test_cli_exit_codes(tmp_path, capsys):
    bad = tmp_path / "bad.txt"
    bad.write_text(FAKE_FB)
    good = tmp_path / "good.txt"
    good.write_text("hello")
    assert ss.main(["--paths", str(good)]) == 0
    assert ss.main(["--paths", str(bad)]) == 1
    out = capsys.readouterr().out
    assert FAKE_FB not in out


def test_history_scan_finds_secret_in_old_commit(tmp_path, monkeypatch):
    def git(*a):
        subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True)
    git("init", "-q")
    git("config", "user.email", "t@t")
    git("config", "user.name", "t")
    (tmp_path / "a.txt").write_text(FAKE_FB + "\n")
    git("add", ".")
    git("commit", "-qm", "leak")
    (tmp_path / "a.txt").write_text("clean\n")
    git("commit", "-qam", "remove")
    monkeypatch.chdir(tmp_path)
    found = ss.scan_history()
    assert [f.rule for f in found] == ["fb-access-token"]
