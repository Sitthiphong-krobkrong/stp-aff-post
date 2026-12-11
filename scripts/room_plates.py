"""
room_plates — room library (บ้านเดียวกัน 5 ห้อง) สำหรับ lock ฉากของรูป pack ทุกชุด

- locked attributes ของแต่ละห้องอยู่ที่ `config/room_plates.json` ที่เดียว
- plate = รูปห้องเปล่า (ไม่มีสินค้า) ที่ gen ครั้งเดียว แล้วแนบเป็น reference ทุก shot ของทุก pack
- plate ใช้ได้เฉพาะหลัง STP approve (hash ใน approved.json ต้องตรงไฟล์) — กันใช้ plate ที่ถูก regen ทับโดยยังไม่ดู

Usage (Mac):
    python3 scripts/pipeline.py room-plates                 # gen plate ที่ยังไม่มี + review grid
    python3 scripts/pipeline.py room-plates --dry-run       # ดู prompt อย่างเดียว
    python3 scripts/pipeline.py room-plates --force kitchen # gen ใหม่เฉพาะห้อง (ของเดิมเข้า archive/)
    python3 scripts/pipeline.py room-plates --approve all   # STP OK แล้ว -> บันทึก hash
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config" / "room_plates.json"
CODEX_TIMEOUT_S = 900


@lru_cache(maxsize=1)
def load_config(path: Path = CONFIG_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def room_ids() -> list[str]:
    return list(load_config()["rooms"])


def room_for_type(product_type: str | None) -> str:
    """product_type (หรือชื่อสินค้า) -> room id; "" ถ้าไม่มี mapping (AI ต้องใส่ brief.room เอง)"""
    if not product_type:
        return ""
    cfg = load_config()
    if product_type in cfg["type_room"]:
        return cfg["type_room"][product_type]
    from scripts.product_type import infer_type_family
    return cfg["type_room"].get(infer_type_family(product_type), "")


def plate_dir() -> Path:
    return ROOT / load_config()["plate_dir"]


def plate_path(room: str) -> Path:
    return plate_dir() / f"{room}.png"


def _approved_path() -> Path:
    return plate_dir() / "approved.json"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_approved() -> dict:
    p = _approved_path()
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def approved_plate(room: str) -> Path | None:
    """คืน path plate เมื่อมีไฟล์ + STP approve แล้ว + hash ตรง; ไม่งั้น None"""
    p = plate_path(room)
    entry = load_approved().get(room) or {}
    if p.is_file() and entry.get("sha256") == _sha256(p):
        return p
    return None


def approve(rooms: list[str]) -> dict:
    data = load_approved()
    for room in rooms:
        p = plate_path(room)
        if not p.is_file():
            raise FileNotFoundError(f"ยังไม่มี plate: {p}")
        data[room] = {"sha256": _sha256(p), "file": p.name}
    _approved_path().write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return data


def never_list(room: str) -> list[str]:
    cfg = load_config()
    return list(cfg["rooms"][room]["never"]) + list(cfg["global_never"])


def scene_lock(room: str) -> str:
    """ข้อความ locked scene ที่ใส่ทุก shot (ไม่รวม never list)"""
    cfg = load_config()
    r = cfg["rooms"][room]
    return (
        f"{cfg['home_style']}. Room: {room.replace('_', ' ')}, {r['layout']}. "
        f"Walls/floor: {r['walls_floor']}. Furniture: {'; '.join(r['furniture'])}. "
        f"Windows/doors: {r['windows_doors']}. Props: {'; '.join(r['props'])}. "
        f"Lighting: {r['lighting']}. Orientation: {r['orientation_lock']}."
    )


def plate_prompt(room: str) -> str:
    """prompt สำหรับ gen plate ห้องเปล่า (ไม่มีสินค้า)"""
    cfg = load_config()
    r = cfg["rooms"][room]
    parts = [
        f"Create one square 1:1 natural smartphone photo of an EMPTY room environment plate: {room.replace('_', ' ')}.",
        "No product, no hands, no people; every surface listed as a zone is clear so products can be placed later.",
        scene_lock(room),
        f"Clear zones: {', '.join(r['zones'])}.",
        f"Camera: {r['camera']}, natural perspective, realistic uneven daylight shadows.",
        f"Never include: {', '.join(never_list(room))}.",
    ]
    if room != cfg["anchor_room"]:
        parts.insert(1, f"Match the attached {cfg['anchor_room']} plate exactly for wall colour, wood tone, "
                        "textiles, metal accents and light colour temperature: it is the same home.")
    return " ".join(parts)


def codex_command(room: str, out: Path, anchor: Path | None) -> list[str]:
    msg = (
        "Generate one image with your image_gen tool. Send the prompt below verbatim"
        + (" and attach the reference image for the call" if anchor else "")
        + f". Save the result to exactly {out} (create folders if needed). Do not modify any other files. "
        "Reply with one line: OK or FAIL + reason.\n\nPROMPT:\n" + plate_prompt(room)
    )
    cmd = ["codex", "exec", "-C", str(ROOT), "-s", "workspace-write", "--ephemeral",
           "-c", "model_reasoning_effort=low"]
    # -i รับหลายค่า (variadic) ต้องวาง prompt ก่อน ไม่งั้น prompt ถูกกลืนเป็น path รูป
    cmd.append(msg)
    if anchor:
        cmd += ["-i", str(anchor)]
    return cmd


def _archive(p: Path) -> None:
    """REGEN rule: ย้ายไฟล์เดิมเข้า archive/<room>_vN.png ก่อน overwrite"""
    arch = p.parent / "archive"
    arch.mkdir(parents=True, exist_ok=True)
    n = 1
    while (arch / f"{p.stem}_v{n}{p.suffix}").exists():
        n += 1
    shutil.move(str(p), arch / f"{p.stem}_v{n}{p.suffix}")


def generate(rooms: list[str], force: bool = False, runner=subprocess.run) -> list[dict]:
    """gen plate ทีละห้อง; anchor room ก่อน แล้วห้องอื่นแนบ anchor plate เป็น style reference"""
    cfg = load_config()
    anchor_room = cfg["anchor_room"]
    order = sorted(rooms, key=lambda r: r != anchor_room)
    results = []
    plate_dir().mkdir(parents=True, exist_ok=True)
    for room in order:
        out = plate_path(room)
        if out.exists() and not force:
            results.append({"room": room, "status": "exists", "path": str(out)})
            continue
        if out.exists():
            _archive(out)
        anchor = plate_path(anchor_room) if room != anchor_room else None
        if anchor is not None and not anchor.exists():
            results.append({"room": room, "status": "skipped_no_anchor", "path": str(out)})
            continue
        try:
            proc = runner(codex_command(room, out, anchor), capture_output=True, text=True, timeout=CODEX_TIMEOUT_S)
            code = proc.returncode
        except (OSError, subprocess.TimeoutExpired) as exc:
            code = type(exc).__name__
        results.append({"room": room, "status": "ok" if out.exists() else "failed", "codex_exit": code, "path": str(out)})
    return results


def build_review(out: Path | None = None) -> Path | None:
    """รวม plate ทุกห้องเป็นรูปเดียว (3x2 + ชื่อห้อง + สถานะ approve) ให้ STP ดูทีเดียว"""
    from PIL import Image, ImageDraw

    from scripts.overlay import _find_font

    rooms = [r for r in room_ids() if plate_path(r).exists()]
    if not rooms:
        return None
    cell, label_h, gap, cols = 600, 56, 12, 3
    rows = (len(rooms) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * cell + (cols + 1) * gap, rows * (cell + label_h) + (rows + 1) * gap), "white")
    draw = ImageDraw.Draw(canvas)
    font = _find_font(30)
    cfg = load_config()
    for i, room in enumerate(rooms):
        x = gap + (i % cols) * (cell + gap)
        y = gap + (i // cols) * (cell + label_h + gap)
        with Image.open(plate_path(room)) as im:
            canvas.paste(im.convert("RGB").resize((cell, cell)), (x, y))
        mark = "OK" if approved_plate(room) else "รอ approve"
        draw.text((x + 8, y + cell + 10), f"{i + 1}. {cfg['rooms'][room]['name_th']} ({room}) - {mark}",
                  fill="black", font=font)
    out = out or plate_dir() / "review.jpg"
    canvas.save(out, quality=88)
    return out


def run(args) -> int:
    """entry ของ `pipeline.py room-plates`"""
    all_rooms = room_ids()
    if args.approve:
        rooms = all_rooms if args.approve == ["all"] else args.approve
        print(json.dumps(approve(rooms), ensure_ascii=False, indent=2))
        build_review()
        return 0
    rooms = args.rooms or all_rooms
    unknown = [r for r in rooms if r not in all_rooms]
    if unknown:
        print(f"ไม่รู้จักห้อง: {unknown} (มี {all_rooms})")
        return 2
    if args.dry_run:
        for r in rooms:
            print(f"\n=== {r} -> {plate_path(r)}\n{plate_prompt(r)}")
        return 0
    results = generate(rooms, force=args.force)
    review = build_review()
    print(json.dumps({"results": results, "review": str(review) if review else None}, ensure_ascii=False, indent=2))
    if review:
        print(f"\nเปิดดู: open {review}\nOK ทั้งหมด: python3 scripts/pipeline.py room-plates --approve all")
    return 0 if all(r["status"] in ("ok", "exists") for r in results) else 1
