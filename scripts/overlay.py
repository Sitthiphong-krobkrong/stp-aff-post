"""
overlay — วาง text callout บนรูป UGC สไตล์รีวิว
ใช้ font Mali-Italic หรือ Sriracha (assets/fonts/) สำหรับ Thai text

Usage:
    # วาง callout เดียว
    python scripts/overlay.py input.png output.png --callout "เปิดฝาสะดวก" 0.7 0.3

    # วาง callout หลายตัวจาก JSON
    python scripts/overlay.py input.png output.png --json callouts.json

    # ใช้ใน pipeline — อ่าน config จาก post.json
    python scripts/overlay.py --package output/ready-to-post/2026-12-03_1830-wheeled-trash-bin/

JSON format:
    [
        {"text": "เปิดฝาสะดวก", "x": 0.7, "y": 0.3},
        {"text": "ล้อแข็งแรง", "x": 0.2, "y": 0.8, "anchor": "left"}
    ]
    x, y เป็น fraction 0.0-1.0 ของขนาดรูป
"""

import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # รันตรงด้วย python3 scripts/overlay.py ได้

from scripts.pack_layout import gen_dir as _pack_gen_dir  # noqa: E402

# ---------------------------------------------------------------------------
# Font
# ---------------------------------------------------------------------------

_ASSETS_FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"

_FONT_SEARCH_PATHS = [
    _ASSETS_FONTS / "Sriracha-Regular.ttf",
    _ASSETS_FONTS / "Mali-Italic.ttf",
    Path.home() / "Library/Fonts/Mitr-SemiBold.ttf",
    Path.home() / "Library/Fonts/Kanit-SemiBold.ttf",
    Path.home() / "Library/Fonts/NotoSansThai-Bold.ttf",
    Path("/Library/Fonts/THSarabun Bold.ttf"),
    Path("/System/Library/Fonts/Supplemental/Krungthep.ttf"),
]


def _find_arrow_font(size: int):
    """ฟอนต์ลายมือ (Mali) สำหรับ callout แบบลูกศร; ไม่มีไฟล์ให้ fallback ไป font หลัก"""
    path = _ASSETS_FONTS / "Mali-Italic.ttf"
    return ImageFont.truetype(str(path), size) if path.exists() else _find_font(size)


def _find_font(size: int = 32) -> ImageFont.FreeTypeFont:
    """หา Thai font ที่ใช้ได้"""
    for path in _FONT_SEARCH_PATHS:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------

def _draw_rounded_rect(
    draw: ImageDraw.ImageDraw,
    x1: int, y1: int, x2: int, y2: int,
    radius: int,
    fill: tuple,
):
    """วาดสี่เหลี่ยมมุมมน"""
    draw.rounded_rectangle([x1, y1, x2, y2], radius=radius, fill=fill)


def draw_callout(
    draw: ImageDraw.ImageDraw,
    text: str,
    x: int,
    y: int,
    font: ImageFont.FreeTypeFont,
    anchor: str = "center",
):
    """วาด callout แบบ pill — พื้นขาวกึ่งโปร่งใส มุมมน text สีเข้ม"""
    bbox = font.getbbox(text)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]

    pad_x = int(text_h * 0.6)
    pad_y = int(text_h * 0.35)

    if anchor == "left":
        box_x = x
    elif anchor == "right":
        box_x = x - text_w - pad_x * 2
    else:
        box_x = x - (text_w + pad_x * 2) // 2

    box_y = y - (text_h + pad_y * 2) // 2
    radius = (text_h + pad_y * 2) // 2

    _draw_rounded_rect(
        draw,
        box_x, box_y,
        box_x + text_w + pad_x * 2,
        box_y + text_h + pad_y * 2,
        radius=radius,
        fill=(255, 255, 255, 210),
    )
    draw.text(
        (box_x + pad_x, box_y + pad_y - bbox[1]),
        text,
        fill=(30, 30, 30),
        font=font,
    )



def _quad_bezier(p0, p1, p2, steps: int = 40):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t ** 2 * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t ** 2 * p2[1]
        pts.append((x, y))
    return pts


def draw_arrow_callout(
    layer: Image.Image,
    text: str,
    x: int,
    y: int,
    tx: int,
    ty: int,
    font: ImageFont.FreeTypeFont,
    bend_dir: int = 1,
):
    """callout แบบข้อความขาวมีเงา + ลูกศรโค้งชี้ไปที่จุด (tx, ty)
    วาดเงา (ดำ blur) แยก layer แล้ว composite ก่อนตัวขาว เพื่ออ่านได้บนพื้นสว่างและมืด
    """
    shadow = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    fg = ImageDraw.Draw(layer)
    w, h = layer.size
    line_w = max(2, int(min(w, h) * 0.0045))
    stroke = 0

    lines = text.split("\n")
    metrics = [font.getbbox(t) for t in lines]
    line_h = max(m[3] - m[1] for m in metrics)
    gap = int(line_h * 0.25)
    total_h = line_h * len(lines) + gap * (len(lines) - 1)
    # กันข้อความชิด/ล้นขอบรูป: ดันกล่องข้อความเข้ามาอยู่ในกรอบปลอดภัย (pad = 5.5% ของด้านสั้น)
    pad = int(min(w, h) * 0.055)
    box_w = max(m[2] - m[0] for m in metrics)
    x = int(min(max(x, pad + box_w / 2), w - pad - box_w / 2))
    y = int(min(max(y, pad + total_h / 2), h - pad - total_h / 2))
    top = y - total_h // 2
    max_w = 0
    for i, (t, m) in enumerate(zip(lines, metrics)):
        tw = m[2] - m[0]
        max_w = max(max_w, tw)
        tx0 = x - tw // 2
        ty0 = top + i * (line_h + gap) - m[1]
        sd.text((tx0 + 1, ty0 + 2), t, fill=(0, 0, 0, 255), font=font, stroke_width=max(1, int(min(w, h) * 0.003)))
        # ขอบดำบางรอบตัวขาว ให้อ่านออกแม้พื้นหลังสว่าง/ขาว (กันกลืน)
        fg.text((tx0, ty0), t, fill=(255, 255, 255, 255), font=font)

    # จุดเริ่มลูกศร: ขอบข้อความด้านที่หันไปหา target
    dx, dy = tx - x, ty - y
    dist = math.hypot(dx, dy) or 1.0
    ux, uy = dx / dist, dy / dist
    # จุดเริ่มอยู่นอกกรอบข้อความเสมอ (ไม่ให้เส้นพาดทับตัวหนังสือ): ออกด้านซ้าย/ขวาหรือบน/ล่าง
    # ตามทิศที่ target อยู่เทียบกับสัดส่วนกรอบข้อความ
    hw, hh = max_w / 2, total_h / 2
    margin = line_h * 0.4
    if abs(dx) / (hw or 1) > abs(dy) / (hh or 1):
        start = (x + (1 if dx > 0 else -1) * (hw + margin), y)
    else:
        start = (x, y + (1 if dy > 0 else -1) * (hh + margin))
    end = (tx - ux * line_h * 0.35, ty - uy * line_h * 0.35)
    # control point เยื้องตั้งฉากเพื่อให้โค้งแบบเขียนมือ
    mx, my = (start[0] + end[0]) / 2, (start[1] + end[1]) / 2
    bend = bend_dir * 0.22 * math.hypot(end[0] - start[0], end[1] - start[1])
    ctrl = (mx - uy * bend, my + ux * bend)
    pts = _quad_bezier(start, ctrl, end)
    for d, col in ((sd, (0, 0, 0, 255)), (fg, (255, 255, 255, 255))):
        off = (2, 3) if d is sd else (0, 0)
        wd = line_w + 2 if d is sd else line_w
        d.line([(px + off[0], py + off[1]) for px, py in pts], fill=col, width=wd, joint="curve")
        # หัวลูกศร 2 ขีด ตามทิศ tangent ปลายเส้น
        ex, ey = pts[-1]
        px, py = pts[-4]
        ang = math.atan2(ey - py, ex - px)
        head = line_h * 0.55
        for sign in (-1, 1):
            a = ang + math.pi + sign * math.radians(28)
            d.line([(ex + off[0], ey + off[1]),
                    (ex + math.cos(a) * head + off[0], ey + math.sin(a) * head + off[1])],
                   fill=col, width=wd)
    # เงานุ่มกระจายรอบตัวอักษร/ลูกศร (blur กว้าง) ซ้อน 2 ชั้นให้เข้มพอบนพื้นสว่าง
    blurred = shadow.filter(ImageFilter.GaussianBlur(max(3, int(min(w, h) * 0.007))))
    return Image.alpha_composite(blurred, blurred)


def _text_box_size(text: str, font: ImageFont.FreeTypeFont) -> tuple[int, int]:
    """ขนาดกล่องข้อความหลายบรรทัด (px) ตามกติกาเดียวกับ draw_arrow_callout"""
    lines = text.split("\n")
    metrics = [font.getbbox(t) for t in lines]
    line_h = max(m[3] - m[1] for m in metrics)
    gap = int(line_h * 0.25)
    return (max(m[2] - m[0] for m in metrics),
            line_h * len(lines) + gap * (len(lines) - 1))


def auto_place_text(img: Image.Image, text: str, tx: int, ty: int,
                    font: ImageFont.FreeTypeFont, avoid: list | None = None) -> tuple[int, int]:
    """เลือกตำแหน่งกลางกล่องข้อความอัตโนมัติ จากบริเวณที่รูปเรียบ (detail ต่ำ) และไม่สว่างจนตัวขาวกลืน
    ห่างขอบ >= pad, ไม่ครอบจุดที่ต้องการชี้ และห่างจากจุดชี้ในระยะที่ลูกศรอ่านง่าย
    avoid: กล่อง px [(x0,y0,x1,y1)] ที่ข้อความห้ามทับ (สินค้า/มือ)
    """
    import numpy as np

    w, h = img.size
    bw, bh = _text_box_size(text, font)
    pad = int(min(w, h) * 0.055)
    gray = img.convert("L").resize((w // 4, h // 4))
    g = np.asarray(gray, dtype=np.float32) / 255.0
    gy, gx = np.gradient(g)
    detail = np.hypot(gx, gy)
    # integral image ของ detail และ luminance เพื่อหาค่าเฉลี่ยในกล่องเร็วๆ
    def integral(a):
        return np.pad(a.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    idet, ilum = integral(detail), integral(g)

    def mean(ii, x0, y0, x1, y1):
        area = max(1, (x1 - x0) * (y1 - y0))
        return (ii[y1, x1] - ii[y0, x1] - ii[y1, x0] + ii[y0, x0]) / area

    best, best_cost = None, float("inf")
    step = max(8, int(min(w, h) * 0.03))
    short = min(w, h)
    for cy in range(pad + bh // 2, h - pad - bh // 2 + 1, step):
        for cx in range(pad + bw // 2, w - pad - bw // 2 + 1, step):
            x0, y0, x1, y1 = cx - bw // 2, cy - bh // 2, cx + bw // 2, cy + bh // 2
            m = int(short * 0.04)
            if x0 - m <= tx <= x1 + m and y0 - m <= ty <= y1 + m:
                continue
            d = math.hypot(cx - tx, cy - ty) / short
            if d < 0.12:
                continue
            if avoid and any(x0 < ax1 and x1 > ax0 and y0 < ay1 and y1 > ay0 for ax0, ay0, ax1, ay1 in avoid):
                continue
            q = lambda v: int(v / 4)
            box = (q(max(0, x0)), q(max(0, y0)), max(q(x0) + 1, q(min(w, x1))), max(q(y0) + 1, q(min(h, y1))))
            det = mean(idet, *box)
            lum = mean(ilum, *box)
            cost = det * 6.0 + max(0.0, lum - 0.72) * 3.0 + abs(d - 0.28) * 0.6
            if cost < best_cost:
                best, best_cost = (cx, cy), cost
    return best if best else (min(max(tx, pad), w - pad), min(max(ty + int(short * 0.2), pad), h - pad))


def lint_arrow_callout(c: dict, w: int, h: int, font: ImageFont.FreeTypeFont) -> list[str]:
    """ตรวจ callout แบบลูกศรหลังวางตำแหน่ง: ข้อความอยู่ในกรอบ, จุดชี้อยู่ในรูป, ไม่ครอบจุดชี้"""
    problems = []
    tx, ty = c["tx"] * w, c["ty"] * h
    if not (0 < c["tx"] < 1 and 0 < c["ty"] < 1):
        problems.append("target_out_of_image")
    bw, bh = _text_box_size(c["text"], font)
    pad = int(min(w, h) * 0.055)
    cx = min(max(c["x"] * w, pad + bw / 2), w - pad - bw / 2)
    cy = min(max(c["y"] * h, pad + bh / 2), h - pad - bh / 2)
    if abs(cx - c["x"] * w) > 1 or abs(cy - c["y"] * h) > 1:
        problems.append("text_moved_to_fit_margin")
    if cx - bw / 2 <= tx <= cx + bw / 2 and cy - bh / 2 <= ty <= cy + bh / 2:
        problems.append("target_inside_text_box")
    return problems

# ---------------------------------------------------------------------------
# High-level API
# ---------------------------------------------------------------------------

def overlay_callouts(
    image_path: Path,
    callouts: list[dict],
    output_path: Path | None = None,
    font_size: int | None = None,
) -> Path:
    """วาง callouts ทั้งหมดบนรูป แล้ว save

    callouts: [{"text": "...", "x": 0.0-1.0, "y": 0.0-1.0, "anchor": "center"}, ...]
    """
    img = Image.open(image_path).convert("RGBA")
    w, h = img.size

    # auto font size ตามขนาดรูป
    explicit_size = font_size is not None
    if font_size is None:
        font_size = max(16, int(min(w, h) * 0.04))
    font = _find_font(font_size)

    # สร้าง overlay layer
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    shadows = []
    for c in callouts:
        cx = int(c.get("x", 0.5) * w)
        cy = int(c.get("y", 0.5) * h)
        anchor = c.get("anchor", "center")

        if c.get("style") == "arrow" and "tx" in c and "ty" in c:
            # ข้อความขาว + เงา + ลูกศรชี้ (ใช้ font ใหญ่กว่า pill เล็กน้อย)
            arrow_font = _find_arrow_font(int(min(w, h) * 0.056)) if not explicit_size else font
            if "x" not in c or "y" not in c or c.get("auto"):
                avoid = [(a[0] * w, a[1] * h, a[2] * w, a[3] * h) for a in c.get("avoid") or []]
                cx, cy = auto_place_text(img, c["text"], int(c["tx"] * w), int(c["ty"] * h), arrow_font, avoid or None)
            shadows.append(draw_arrow_callout(overlay, c["text"], cx, cy,
                                              int(c["tx"] * w), int(c["ty"] * h), arrow_font,
                                              -1 if c.get("bend", 1) < 0 else 1))
        else:
            draw_callout(draw, c["text"], cx, cy, font, anchor=anchor)

    # composite (เงาอยู่ใต้ตัวขาว)
    result = img
    for sh in shadows:
        result = Image.alpha_composite(result, sh)
    result = Image.alpha_composite(result, overlay)

    if output_path is None:
        stem = image_path.stem
        output_path = image_path.parent / f"{stem}-annotated.png"

    result.save(str(output_path), "PNG")
    return output_path


def overlay_package(package_dir: Path, callouts_map: dict[str, list[dict]]):
    """วาง callouts บนรูปทุกตัวใน package

    callouts_map: {"01-hero.png": [{"text": "...", "x": 0.5, "y": 0.3}], ...}
    """
    gen_dir = _pack_gen_dir(package_dir)
    out_dir = package_dir / "annotated"
    out_dir.mkdir(exist_ok=True)

    results = []
    for filename, callouts in callouts_map.items():
        src = gen_dir / filename
        if not src.exists():
            # ลอง match แบบ prefix
            matches = list(gen_dir.glob(f"{Path(filename).stem}*"))
            if matches:
                src = matches[0]
            else:
                print(f"  SKIP {filename}: not found in {gen_dir}")
                continue

        dst = out_dir / src.name
        overlay_callouts(src, callouts, dst)
        results.append(dst)
        print(f"  Annotated: {dst}")

    return results


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    import argparse

    parser = argparse.ArgumentParser(description="Add text callouts to UGC images")
    parser.add_argument("input", nargs="?", help="Input image path")
    parser.add_argument("output", nargs="?", help="Output image path")
    parser.add_argument("--callout", nargs=3, metavar=("TEXT", "X", "Y"),
                        action="append", help="Add callout: TEXT X(0-1) Y(0-1)")
    parser.add_argument("--json", dest="json_file", help="Callouts JSON file")
    parser.add_argument("--package", help="Package directory")
    parser.add_argument("--font-size", type=int, help="Font size (auto if omitted)")
    parser.add_argument("--demo", action="store_true",
                        help="Generate demo with sample callouts on input image")
    args = parser.parse_args()

    if args.package:
        # Package mode — อ่าน callouts จาก post.json["image_callouts"] หรือ callouts.json
        pkg = Path(args.package)
        post_json = pkg / "post.json"
        callouts_file = pkg / "callouts.json"

        callouts_map: dict = {}
        if post_json.exists():
            data = json.loads(post_json.read_text(encoding="utf-8"))
            callouts_map = data.get("image_callouts", {})

        if not callouts_map and callouts_file.exists():
            callouts_map = json.loads(callouts_file.read_text(encoding="utf-8"))

        if not callouts_map:
            print(f"No callouts found in post.json[image_callouts] or callouts.json in {pkg}")
            print("Add image_callouts to post.json:")
            print(json.dumps({
                "image_callouts": {
                    "01-hero.png": [{"text": "จุดเด่น 1", "x": 0.3, "y": 0.2}],
                    "02-detail.png": [{"text": "จุดเด่น 2", "x": 0.7, "y": 0.5}],
                }
            }, ensure_ascii=False, indent=2))
            sys.exit(1)

        overlay_package(pkg, callouts_map)
        return

    if not args.input:
        parser.print_help()
        sys.exit(1)

    input_path = Path(args.input)
    output_path = Path(args.output) if args.output else None

    callouts: list[dict] = []

    if args.json_file:
        callouts = json.loads(Path(args.json_file).read_text(encoding="utf-8"))
    elif args.callout:
        for text, x, y in args.callout:
            callouts.append({"text": text, "x": float(x), "y": float(y)})
    elif args.demo:
        callouts = [
            {"text": "จุดเด่น 1", "x": 0.3, "y": 0.2},
            {"text": "จุดเด่น 2", "x": 0.7, "y": 0.5},
            {"text": "จุดเด่น 3", "x": 0.4, "y": 0.8},
        ]
    else:
        print("ต้องระบุ --callout, --json, หรือ --demo")
        sys.exit(1)

    result = overlay_callouts(input_path, callouts, output_path, args.font_size)
    print(f"Saved: {result}")


if __name__ == "__main__":
    main()
