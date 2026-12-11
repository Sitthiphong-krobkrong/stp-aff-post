import json
import subprocess
import sys
from pathlib import Path

import pytest

from scripts import context_alert as ca
from scripts import handoff as ho

ROOT = Path(__file__).resolve().parent.parent


def _line(i, usage, typ="assistant"):
    return json.dumps({"type": typ, "message": {"id": f"m{i}", "usage": usage}})


def test_context_tokens_uses_last_assistant(tmp_path):
    f = tmp_path / "t.jsonl"
    f.write_text("\n".join([
        _line(1, {"input_tokens": 5, "cache_read_input_tokens": 1000}),
        _line(2, {"input_tokens": 10, "cache_creation_input_tokens": 200, "cache_read_input_tokens": 300, "output_tokens": 999}),
        json.dumps({"type": "user", "message": {"content": "x"}}),
    ]), encoding="utf-8")
    assert ca.context_tokens(f) == 510


def test_context_tokens_tail_truncation_and_missing(tmp_path):
    f = tmp_path / "t.jsonl"
    f.write_text("garbage" * 100 + "\n" + _line(1, {"input_tokens": 7}), encoding="utf-8")
    assert ca.context_tokens(f, tail_bytes=200) == 7
    assert ca.context_tokens(tmp_path / "nope.jsonl") is None


def test_should_warn_threshold_and_rewarn(tmp_path, monkeypatch):
    monkeypatch.setenv("STP_CONTEXT_ALERT_TOKENS", "1000")
    assert not ca.should_warn(999, "s", tmp_path)
    assert ca.should_warn(1000, "s", tmp_path)
    assert not ca.should_warn(1000 + ca.REWARN_STEP - 1, "s", tmp_path)
    assert ca.should_warn(1000 + ca.REWARN_STEP, "s", tmp_path)
    assert ca.should_warn(2000, "other", tmp_path)


def test_threshold_invalid_env_falls_back(monkeypatch):
    monkeypatch.setenv("STP_CONTEXT_ALERT_TOKENS", "abc")
    assert ca.threshold() == ca.DEFAULT_THRESHOLD


def _hook(payload, env_tokens, tmp_path):
    import os
    env = {**os.environ, "STP_CONTEXT_ALERT_TOKENS": env_tokens, "TMPDIR": str(tmp_path)}
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "context_alert.py")],
                          input=payload, capture_output=True, text=True, env=env)


def test_hook_end_to_end(tmp_path):
    t = tmp_path / "t.jsonl"
    t.write_text(_line(1, {"input_tokens": 5000}), encoding="utf-8")
    p = json.dumps({"session_id": "e2e", "transcript_path": str(t)})
    r = _hook(p, "1000", tmp_path)
    assert r.returncode == 0
    out = json.loads(r.stdout)
    assert "handoff" in out["systemMessage"]
    assert out["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit"
    assert _hook(p, "100000", tmp_path).stdout == ""


def test_hook_silent_on_bad_input(tmp_path):
    r = _hook("not json", "1", tmp_path)
    assert r.returncode == 0 and r.stdout == ""


def test_settings_json_registers_hook():
    cfg = json.loads((ROOT / ".claude" / "settings.json").read_text())
    cmd = cfg["hooks"]["UserPromptSubmit"][0]["hooks"][0]["command"]
    assert "scripts/context_alert.py" in cmd


def test_manual_section_preserved():
    doc = ho.build("- งาน X\n")
    assert "งาน X" in doc and ho.M_START in doc
    again = ho.extract_manual(doc)
    assert again.strip() == "- งาน X"
    assert "(ยังไม่ได้กรอก)" in ho.extract_manual("no markers")


def test_tail_run_log(tmp_path):
    p = tmp_path / "r.jsonl"
    p.write_text("\n".join(json.dumps({"ts": f"t{i}", "command": "c", "status": i % 2, "duration_s": 1}) for i in range(10)) + "\nbad\n")
    rows = ho.tail_run_log(p, n=3)
    assert len(rows) == 2 and "FAIL" in rows[0] or "ok" in rows[0]
    assert ho.tail_run_log(tmp_path / "none") == []


def test_run_writes_file_and_keeps_manual(tmp_path, monkeypatch):
    monkeypatch.setattr(ho, "_run", lambda *a, **k: "stub")
    out = tmp_path / "HANDOFF.md"
    assert ho.run(path=out) == 0
    out.write_text(out.read_text().replace("- (ยังไม่ได้กรอก)\n\n### STP", "- my wip\n\n### STP", 1))
    ho.run(path=out)
    assert "my wip" in out.read_text()
