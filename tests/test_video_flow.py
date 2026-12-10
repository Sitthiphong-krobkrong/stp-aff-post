from scripts.video_flow import build, master_prompt, parse_caption


def test_master_prompt_verbatim():
    p = master_prompt()
    assert p.startswith("Create a photorealistic cinematic product commercial")
    assert p.rstrip().endswith("video 10s - 15s only")


def test_parse_caption():
    hook, b = parse_caption("หาไม่เจอทุกที\n\n• เชื่อม Find My\n• แบตอึด\n")
    assert hook == "หาไม่เจอทุกที" and len(b) == 2


def test_build(tmp_path):
    (tmp_path / "caption.txt").write_text("ฮุกนี้\n• ข้อ1\n• ข้อ2\n• ข้อ3\n", encoding="utf-8")
    md = build(tmp_path)
    assert "01-hero" in md and "ข้อ3" in md and "ฮุกนี้" in md
    assert md.index("01-hero") < md.index("04-context")
