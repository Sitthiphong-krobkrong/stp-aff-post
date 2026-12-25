"""video_ingest — ลด hands-on ของ Reel 20:30 (Google Flow ยังต้องทำมือ: ไม่มี API)

  handoff <pack>   สร้าง video-flow.md + prompt.txt ใน output/.handoff + พิมพ์คำสั่ง pbcopy/open
  qa <file>        ตรวจ duration / aspect 9:16 / ขนาด / codec ด้วย ffprobe (0 tokens)
  ingest <pack>    หาไฟล์ .mp4 ใหม่ใน ~/Downloads -> QA -> ย้ายเป็น <pack>/video.mp4
  stage <pack>     สถานะ Reels ของ pack (ใช้ใน pipeline.py status)

ไม่ยิง FB เอง: หลัง ingest ผ่านจะพิมพ์คำสั่ง fb_post.py reel (dry-run) ให้ STP ตรวจก่อน --live
"""

import argparse
import json
import shutil
import subprocess
from pathlib import Path

from scripts.pack_layout import image_stems
from scripts.video_flow import master_prompt
from scripts.video_flow import write as write_flow

ROOT = Path(__file__).resolve().parent.parent
HANDOFF = ROOT / "output" / ".handoff"
DOWNLOADS = Path.home() / "Downloads"
MIN_S, MAX_S = 10.0, 15.5      # rules/video.md: 10-15s
MAX_BYTES = 1_000_000_000      # Reels API จำกัดไฟล์ใหญ่; เตือนก่อนอัปโหลดนาน
MIN_W, MIN_H = 540, 960        # ขั้นต่ำของ Reels


def probe(video: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height,codec_name:format=duration,size", "-of", "json", str(video)],
        capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    s = (d.get("streams") or [{}])[0]
    f = d.get("format", {})
    return {"w": int(s.get("width", 0)), "h": int(s.get("height", 0)), "codec": s.get("codec_name", ""),
            "duration": float(f.get("duration", 0) or 0), "size": int(f.get("size", 0) or 0)}


def check(info: dict) -> list[str]:
    """คืนรายการปัญหา (ว่าง = ผ่าน)"""
    errs = []
    if not (MIN_S <= info["duration"] <= MAX_S):
        errs.append(f"duration {info['duration']:.1f}s นอกช่วง {MIN_S:.0f}-{MAX_S:.0f}s")
    w, h = info["w"], info["h"]
    if not w or abs(w / h - 9 / 16) > 0.02:
        errs.append(f"aspect {w}x{h} ไม่ใช่ 9:16")
    if w < MIN_W or h < MIN_H:
        errs.append(f"ความละเอียด {w}x{h} ต่ำกว่า {MIN_W}x{MIN_H}")
    if info["size"] > MAX_BYTES:
        errs.append(f"ไฟล์ใหญ่ {info['size'] / 1e6:.0f}MB")
    if info["codec"] not in ("h264", "hevc"):
        errs.append(f"codec {info['codec']} (ต้อง h264/hevc)")
    return errs


def handoff(pack: Path) -> str:
    pack = Path(pack)
    write_flow(pack)
    HANDOFF.mkdir(parents=True, exist_ok=True)
    prompt = HANDOFF / f"flow-prompt-{pack.name}.txt"
    prompt.write_text(master_prompt() + "\n", encoding="utf-8")
    ann = pack / "annotated"
    from scripts.video_prompt import write as write_prompt
    alt = write_prompt(pack)["b"] if (pack / "product.json").exists() else None
    return "\n".join([
        f"[1] pbcopy < {prompt}        # prompt พร้อม paste ใน Flow (ห้ามแก้)",
        *([f"[1b] pbcopy < {alt}   # ทางเลือก adaptive (experimental) ถ้า A เพี้ยน; ดู {pack}/video-prompt.md"] if alt else []),
        f"[2] open {ann}               # อัปโหลดตามลำดับ {', '.join(image_stems(pack))}",
        "[3] Flow: 9:16, output 1, 10-15s -> Generate -> Download .mp4 (เก็บใน ~/Downloads)",
        f"[4] python3 -m scripts.video_ingest ingest {pack}   # QA + ย้ายเป็น video.mp4 อัตโนมัติ",
    ])


def find_new_video(since: float, folder: Path = DOWNLOADS) -> Path | None:
    """ไฟล์ .mp4 ใหม่สุดที่ถูกแก้หลัง since (ข้ามไฟล์ที่ยังโหลดไม่เสร็จ .crdownload)"""
    cands = [p for p in folder.glob("*.mp4") if p.stat().st_mtime >= since]
    return max(cands, key=lambda p: p.stat().st_mtime) if cands else None


def ingest(pack: Path, src: Path | None = None, folder: Path = DOWNLOADS) -> dict:
    pack = Path(pack)
    flow = pack / "video-flow.md"
    since = flow.stat().st_mtime if flow.exists() else 0
    src = src or find_new_video(since, folder)
    if not src:
        return {"ok": False, "reason": f"ไม่พบ .mp4 ใหม่ใน {folder} (หลังสร้าง video-flow.md)"}
    info = probe(src)
    errs = check(info)
    if errs:
        return {"ok": False, "file": str(src), "errors": errs, "info": info}
    dst = pack / "video.mp4"
    shutil.move(str(src), dst)
    return {"ok": True, "video": str(dst), "info": info,
            "next": f"python3 scripts/fb_post.py reel --package {pack} --video {dst}   # dry-run ก่อน; --live ต้อง STP OK"}


def stage(pack: Path) -> str:
    pack = Path(pack)
    post = pack / "post.json"
    sched = (json.loads(post.read_text(encoding="utf-8")).get("fb_scheduled") or {}) if post.exists() else {}
    if sched.get("reel"):
        return "scheduled"
    if (pack / "video.mp4").exists():
        return "video_ready"          # ผ่าน QA แล้ว รอ schedule
    if (pack / "video-flow.md").exists():
        return "flow_ready"           # รอ STP generate ใน Flow
    if (pack / "video-candidate.md").exists():
        return "candidate"
    return "none"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("handoff", "ingest", "stage"):
        sub.add_parser(n).add_argument("pack")
    q = sub.add_parser("qa")
    q.add_argument("file")
    a = ap.parse_args()
    if a.cmd == "handoff":
        print(handoff(Path(a.pack)))
    elif a.cmd == "stage":
        print(stage(Path(a.pack)))
    elif a.cmd == "qa":
        info = probe(Path(a.file))
        errs = check(info)
        print(json.dumps({"ok": not errs, "errors": errs, "info": info}, ensure_ascii=False))
        return 1 if errs else 0
    else:
        res = ingest(Path(a.pack))
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["ok"] else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
