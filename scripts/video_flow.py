"""video_flow — สร้าง video-flow.md (Flow prompt + shot list + ข้อความบนจอ) จาก pack; template ล้วน 0 AI tokens

Universal Master Prompt ใช้ verbatim จาก videos/UNIVERSAL_VIDEO_PROMPT.md (ห้ามแก้ตาม rules/video.md)
ข้อความไทยบนจอเป็น post-production (CapCut/Reels editor) เพราะ prompt ห้ามมี text ใน Flow
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UNIVERSAL = ROOT / "videos" / "UNIVERSAL_VIDEO_PROMPT.md"
BEATS = (
    ("01-hero", "hero", "Hero", "0-2s", "hook"),
    ("02-close-up", "close_up", "Detail", "2-6s", "b0"),
    ("03-wide-angle", "wide_angle", "Lifestyle", "6-10s", "b1"),
    ("04-context", "context", "Context", "10-13s", "b2"),
)


def beats(pack) -> tuple:
    """BEATS ของ pack: legacy = BEATS เดิมทุกประการ; layout อื่นเปลี่ยนเฉพาะชื่อรูป + key ตาม pack_layout (label/เวลาเหมือนเดิมจนกว่า P5)"""
    from scripts.pack_layout import LEGACY, image_stems, layout_of, roles
    if layout_of(pack) == LEGACY:
        return BEATS
    return tuple((stem, key, label, t, tk) for stem, key, (_i, _k, label, t, tk) in zip(image_stems(pack), roles(pack), BEATS))


CTA = "ลิงก์อยู่ในคอมเมนต์ / ใต้โพสต์ กดดูรายละเอียดได้เลย"
MAX_TEXT = 48  # ตัวอักษรต่อบรรทัดบนจอ (ตัดคำใน CapCut ได้อีกที)


def master_prompt(universal: Path = UNIVERSAL) -> str:
    """ดึงบล็อก Universal Master Prompt (section 3) ทั้งชุดแบบไม่แก้"""
    text = universal.read_text(encoding="utf-8")
    m = re.search(r"## 3\. Universal Master Prompt\s*\n(.*?)\n## 4\.", text, re.DOTALL)
    if not m:
        raise ValueError("ไม่พบ section 3 ใน UNIVERSAL_VIDEO_PROMPT.md")
    return m.group(1).strip()


def _short(s: str, n: int = MAX_TEXT) -> str:
    s = re.sub(r"\s+", " ", s.replace("•", "")).strip(" .")
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def parse_caption(caption: str) -> tuple[str, list[str]]:
    """hook = บรรทัดแรก; bullets = บรรทัดที่ขึ้นต้น •"""
    lines = [l.strip() for l in caption.splitlines()]
    hook = next((l for l in lines if l), "")
    bullets = [l for l in lines if l.startswith("•")]
    return hook, bullets


def build(pack: Path, universal: Path = UNIVERSAL) -> str:
    pack = Path(pack)
    hook, bullets = parse_caption((pack / "caption.txt").read_text(encoding="utf-8"))
    brief = {}
    if (pack / "brief.json").exists():
        brief = json.loads((pack / "brief.json").read_text(encoding="utf-8")).get("shots", {})
    texts = {"hook": hook, "b0": "", "b1": "", "b2": ""}
    for i, b in enumerate(bullets[:3]):
        texts[f"b{i}"] = b
    rows, uploads = [], []
    for img, key, role, t, tk in beats(pack):
        exists = (pack / "annotated" / f"{img}.png").exists()
        uploads.append(f"{len(uploads) + 1}. annotated/{img}.png" + ("" if exists else "  (ไม่พบไฟล์!)"))
        txt = _short(texts[tk]) or "-"
        rows.append(f"| {len(rows) + 1} {role} | {img} | {t} | {txt} | {_short(brief.get(key, ''), 70) or '-'} |")
    return "\n".join([
        f"# Video Flow — {pack.name}",
        "",
        "Flow: 9:16, single generation, output 1, 10-15s (12-24 credits ห้าม regen เกินจำเป็น)",
        "",
        "## 1. อัปโหลดภาพตามลำดับนี้",
        *uploads,
        "",
        "## 2. Prompt (copy ทั้งหมด ห้ามแก้)",
        "```",
        master_prompt(universal),
        "```",
        "",
        "## 3. Shot list + ข้อความไทยบนจอ (ใส่ตอนตัดต่อ ไม่ใส่ใน Flow)",
        "| Beat | ภาพ | ช่วงเวลา | ข้อความบนจอ | ภาพนี้คือ |",
        "|---|---|---|---|---|",
        *rows,
        "",
        f"- Hook (0-2s): {_short(hook, 60)}  <- ต้องขึ้นจอตั้งแต่เฟรมแรก",
        f"- CTA (ท้ายคลิป 2-3s): {CTA}",
        "- Caption Reels: ใช้ caption.txt เดิม ตัดบรรทัดพิกัดสินค้า แล้วใส่ลิงก์ในคอมเมนต์",
        "",
    ])


def write(pack: Path) -> Path:
    out = Path(pack) / "video-flow.md"
    out.write_text(build(pack), encoding="utf-8")
    return out
