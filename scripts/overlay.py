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


class CalloutPlacementError(ValueError):
    """วางข้อความ/ลูกศรให้อ่านง่ายไม่ได้ (ไม่มีตำแหน่งที่เข้ากฎ) ห้ามวาดต่อ ให้แก้ text/target/avoid"""


# ความยาวเส้นลูกศร (จุดเริ่มข้างกล่องข้อความ -> ปลายหัว) เป็นสัดส่วนของด้านสั้นของรูป
ARROW_MIN = 0.085
ARROW_MAX = 0.32
ARROW_IDEAL = 0.16
_ARROW_TOL_PX = 4          # เผื่อ rounding ของ x/y ที่เก็บใน post.json (3 ตำแหน่ง)
_BEND_RATIO = 0.2          # ความโค้ง = สัดส่วนของความยาวเส้น
_SOFT_PROBLEMS = {"text_moved_to_fit_margin"}   # draw ดันกล่องเข้ากรอบให้เอง ไม่ใช่ error


def _ref_line_h(font: ImageFont.FreeTypeFont) -> int:
    """ความสูงบรรทัดอ้างอิงคงที่ต่อฟอนต์ (สระ/วรรณยุกต์ซ้อนสูง + หางล่าง) ให้ระยะบรรทัดเท่ากันทุกข้อความ ไม่ขึ้นกับตัวอักษรในบรรทัด"""
    b = font.getbbox("ใช้ปู่ฎ้ๆ")
    return b[3] - b[1]


def _text_layout(text: str, font: ImageFont.FreeTypeFont, w: int, h: int, x: float, y: float) -> dict:
    """ขนาดกล่องข้อความ + ตำแหน่งกลางหลังดันเข้ากรอบปลอดภัย (pad = 5.5% ของด้านสั้น) ใช้ร่วมกันทั้ง draw/lint/place"""
    lines = text.split("\n")
    metrics = [font.getbbox(t) for t in lines]
    line_h = max(max(m[3] - m[1] for m in metrics), _ref_line_h(font))
    gap = int(line_h * 0.25)
    total_h = line_h * len(lines) + gap * (len(lines) - 1)
    box_w = max(m[2] - m[0] for m in metrics)
    pad = int(min(w, h) * 0.055)
    cx = int(min(max(x, pad + box_w / 2), w - pad - box_w / 2))
    cy = int(min(max(y, pad + total_h / 2), h - pad - total_h / 2))
    return {"lines": lines, "metrics": metrics, "line_h": line_h, "gap": gap, "total_h": total_h,
            "box_w": box_w, "x": cx, "y": cy, "moved": abs(cx - x) > 1 or abs(cy - y) > 1}


def _rect_dist(rect, px: float, py: float) -> float:
    """ระยะจากจุดถึงสี่เหลี่ยม (0 ถ้าอยู่ข้างใน)"""
    x0, y0, x1, y1 = rect
    return math.hypot(max(x0 - px, 0, px - x1), max(y0 - py, 0, py - y1))


def _rect_hits(rect, boxes) -> bool:
    x0, y0, x1, y1 = rect
    return any(x0 < bx1 and x1 > bx0 and y0 < by1 and y1 > by0 for bx0, by0, bx1, by1 in boxes or [])


def _in_rect(rect, px: float, py: float) -> bool:
    return rect[0] <= px <= rect[2] and rect[1] <= py <= rect[3]


def _path_cross(cx: float, cy: float, tx: float, ty: float, boxes, n: int = 12) -> float:
    """สัดส่วนจุดบนเส้นตรง กลางกล่อง -> target (70% แรก) ที่ตกในกล่อง avoid; ส่วนปลายที่ลงบน target ไม่นับ"""
    k = int(n * 0.7)
    hit = sum(1 for i in range(k) if any(_in_rect(b, cx + (tx - cx) * i / n, cy + (ty - cy) * i / n) for b in boxes))
    return hit / max(1, k)


def plan_arrow(cx: float, cy: float, box_w: float, box_h: float, line_h: float,
               tx: float, ty: float, w: int, h: int, bend_pref: int = 1, avoid=None) -> dict:
    """คำนวณเส้นลูกศร: เริ่มที่ขอบกล่องด้านที่หันหา target (เลื่อนตามแนวขอบให้ใกล้ target ไม่ใช่กลางด้านเสมอ)
    เลือกโค้งซ้าย/ขวาด้านที่โล่ง (ไม่พาดข้อความ/ออกนอกรูป/ทับสินค้า) หัวลูกศรสัดส่วนกับความยาวเส้น
    คืน dict: pts, head, length, bend_dir, problems (arrow_too_short/long, arrow_crosses_text, arrow_out_of_image)
    """
    short = min(w, h)
    hw, hh = box_w / 2, box_h / 2
    margin = line_h * 0.4
    dx, dy = tx - cx, ty - cy
    if abs(dx) / (hw or 1) > abs(dy) / (hh or 1):
        start = (cx + (1 if dx > 0 else -1) * (hw + margin), min(max(ty, cy - hh * 0.6), cy + hh * 0.6))
    else:
        start = (min(max(tx, cx - hw * 0.6), cx + hw * 0.6), cy + (1 if dy > 0 else -1) * (hh + margin))
    d = math.hypot(tx - start[0], ty - start[1]) or 1.0
    ux, uy = (tx - start[0]) / d, (ty - start[1]) / d
    back = line_h * 0.35
    end = (tx - ux * back, ty - uy * back)
    length = max(0.0, d - back)
    head = max(6.0, min(line_h * 0.55, length * 0.4))

    text_rect = (cx - hw - line_h * 0.15, cy - hh - line_h * 0.15, cx + hw + line_h * 0.15, cy + hh + line_h * 0.15)
    edge = short * 0.01
    best = None
    for sign in (bend_pref, -bend_pref):
        mx, my = (start[0] + end[0]) / 2, (start[1] + end[1]) / 2
        bend = sign * _BEND_RATIO * length
        ctrl = (mx - uy * bend, my + ux * bend)
        pts = _quad_bezier(start, ctrl, end)
        out = any(not (edge <= px <= w - edge and edge <= py <= h - edge) for px, py in pts)
        cross = any(_in_rect(text_rect, px, py) for px, py in pts)
        n_avoid = sum(1 for px, py in pts[: int(len(pts) * 0.75)] if any(_in_rect(b, px, py) for b in avoid or []))
        score = (1000 if out else 0) + (1000 if cross else 0) + n_avoid + (0.001 if sign != bend_pref else 0)
        if best is None or score < best[0]:
            best = (score, sign, pts, out, cross)
    _score, sign, pts, out, cross = best
    problems = []
    if length < ARROW_MIN * short - _ARROW_TOL_PX:
        problems.append("arrow_too_short")
    if length > ARROW_MAX * short + _ARROW_TOL_PX:
        problems.append("arrow_too_long")
    if cross:
        problems.append("arrow_crosses_text")
    if out:
        problems.append("arrow_out_of_image")
    return {"pts": pts, "head": head, "length": length, "bend_dir": sign, "problems": problems}


def draw_arrow_callout(
    layer: Image.Image,
    text: str,
    x: int,
    y: int,
    tx: int,
    ty: int,
    font: ImageFont.FreeTypeFont,
    bend_dir: int = 1,
    avoid=None,
):
    """callout แบบข้อความขาวมีเงา + ลูกศรโค้งชี้ไปที่จุด (tx, ty)
    วาดเงา (ดำ blur) แยก layer แล้ว composite ก่อนตัวขาว เพื่ออ่านได้บนพื้นสว่างและมืด
    bend_dir เป็นแค่ด้านที่ชอบ: ถ้าอีกด้านโล่งกว่า (ไม่พาดข้อความ/ทับสินค้า) จะโค้งไปอีกด้านเอง
    """
    shadow = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    fg = ImageDraw.Draw(layer)
    w, h = layer.size
    line_w = max(2, int(min(w, h) * 0.0045))

    # กันข้อความชิด/ล้นขอบรูป: ดันกล่องข้อความเข้ามาอยู่ในกรอบปลอดภัย
    lay = _text_layout(text, font, w, h, x, y)
    x, y, line_h, gap, total_h = lay["x"], lay["y"], lay["line_h"], lay["gap"], lay["total_h"]
    top = y - total_h // 2
    rtop = min(min(m[1] for m in lay["metrics"]), font.getbbox("ใช้ปู่ฎ้ๆ")[1])
    for i, (t, m) in enumerate(zip(lay["lines"], lay["metrics"])):
        tw = m[2] - m[0]
        tx0 = x - tw // 2
        ty0 = top + i * (line_h + gap) - rtop   # ฐานบรรทัดเดียวกันทุกบรรทัด (ไม่จัดตามหัวอักษรสูงสุดของแต่ละบรรทัด)
        sd.text((tx0 + 1, ty0 + 2), t, fill=(0, 0, 0, 255), font=font, stroke_width=max(1, int(min(w, h) * 0.003)))
        # ขอบดำบางรอบตัวขาว ให้อ่านออกแม้พื้นหลังสว่าง/ขาว (กันกลืน)
        fg.text((tx0, ty0), t, fill=(255, 255, 255, 255), font=font)

    plan = plan_arrow(x, y, lay["box_w"], total_h, line_h, tx, ty, w, h, -1 if bend_dir < 0 else 1, avoid)
    pts, head = plan["pts"], plan["head"]
    for d, col in ((sd, (0, 0, 0, 255)), (fg, (255, 255, 255, 255))):
        off = (2, 3) if d is sd else (0, 0)
        wd = line_w + 2 if d is sd else line_w
        d.line([(px + off[0], py + off[1]) for px, py in pts], fill=col, width=wd, joint="curve")
        # หัวลูกศร 2 ขีด ตามทิศ tangent ปลายเส้น (ขนาดหัวสัดส่วนกับความยาวเส้น)
        ex, ey = pts[-1]
        px, py = pts[-4]
        ang = math.atan2(ey - py, ex - px)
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
    line_h = max(max(m[3] - m[1] for m in metrics), _ref_line_h(font))
    gap = int(line_h * 0.25)
    return (max(m[2] - m[0] for m in metrics),
            line_h * len(lines) + gap * (len(lines) - 1))


def auto_place_text(img: Image.Image, text: str, tx: int, ty: int,
                    font: ImageFont.FreeTypeFont, avoid: list | None = None) -> tuple[int, int]:
    """เลือกตำแหน่งกลางกล่องข้อความอัตโนมัติ จากบริเวณที่รูปเรียบ (detail ต่ำ) และไม่สว่างจนตัวขาวกลืน
    กติกา: ห่างขอบ >= pad, ไม่ครอบจุดชี้, ไม่ทับกล่อง avoid (สินค้า/มือ), ความยาวเส้นลูกศร (วัดจากขอบกล่อง)
    อยู่ใน ARROW_MIN..ARROW_MAX ของด้านสั้น และเส้นโค้งไม่พาดข้อความ/ออกนอกรูป
    avoid: กล่อง px [(x0,y0,x1,y1)] ที่ข้อความห้ามทับ
    ไม่มีตำแหน่งไหนเข้ากฎ -> raise CalloutPlacementError (ไม่เดา)
    """
    import numpy as np

    w, h = img.size
    lay = _text_layout(text, font, w, h, 0, 0)
    bw, bh, line_h = lay["box_w"], lay["total_h"], lay["line_h"]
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

    short = min(w, h)
    margin, back = line_h * 0.4, line_h * 0.35
    lo, hi = ARROW_MIN * short, ARROW_MAX * short
    step = max(8, int(short * 0.02))
    cands = []
    n_free = 0
    for cy in range(pad + bh // 2, h - pad - bh // 2 + 1, step):
        for cx in range(pad + bw // 2, w - pad - bw // 2 + 1, step):
            x0, y0, x1, y1 = cx - bw // 2, cy - bh // 2, cx + bw // 2, cy + bh // 2
            m = int(short * 0.04)
            if x0 - m <= tx <= x1 + m and y0 - m <= ty <= y1 + m:
                continue
            if _rect_hits((x0, y0, x1, y1), avoid):
                continue
            n_free += 1
            # ความยาวเส้นโดยประมาณ = ระยะจากขอบกล่อง (ขยับออก margin) ถึงปลายหัว
            shaft = _rect_dist((x0 - margin, y0 - margin, x1 + margin, y1 + margin), tx, ty) - back
            if not lo <= shaft <= hi:
                continue
            q = lambda v: int(v / 4)
            box = (q(max(0, x0)), q(max(0, y0)), max(q(x0) + 1, q(min(w, x1))), max(q(y0) + 1, q(min(h, y1))))
            det = mean(idet, *box)
            lum = mean(ilum, *box)
            # เส้นตรงจากกลางกล่องไป target ไม่ควรลากผ่านสินค้ายาวๆ (ส่วนปลายที่ลงบน target ไม่นับ)
            cross = _path_cross(cx, cy, tx, ty, avoid) if avoid else 0.0
            cost = det * 10.0 + max(0.0, lum - 0.72) * 3.0 + abs(shaft / short - ARROW_IDEAL) * 4.0 + cross * 0.8
            cands.append((cost, cx, cy))
    cands.sort()
    for _cost, cx, cy in cands[:60]:
        plan = plan_arrow(cx, cy, bw, bh, line_h, tx, ty, w, h, 1, avoid)
        if not plan["problems"]:
            return cx, cy
    first = text.splitlines()[0]
    if not n_free:
        why = "ไม่มีที่ว่างในรูปที่กล่องข้อความไม่ทับสินค้า/มือ (avoid)"
    elif not cands:
        why = f"มีที่ว่างนอกสินค้า แต่ไม่มีจุดไหนที่ลูกศรยาว {int(lo)}-{int(hi)}px พอดีกับ target"
    else:
        why = "จุดที่ลูกศรยาวพอ เส้นลูกศรพาดข้อความหรือออกนอกรูปทุกจุด"
    raise CalloutPlacementError(
        f"วางข้อความ {first!r} ไม่ได้: {why}. "
        "แก้: ย่อข้อความ/ตัดบรรทัดให้แคบลง, ย้าย target, ทำ avoid ให้พอดีสินค้า หรือขยับ crop ให้มีที่ว่างข้างสินค้า")


def lint_arrow_callout(c: dict, w: int, h: int, font: ImageFont.FreeTypeFont, avoid=None) -> list[str]:
    """ตรวจ callout แบบลูกศรหลังวางตำแหน่ง: ข้อความอยู่ในกรอบ, จุดชี้อยู่ในรูป, ไม่ครอบจุดชี้,
    ลูกศรไม่สั้น/ยาวเกิน (ARROW_MIN..ARROW_MAX), เส้นไม่พาดข้อความ/ออกนอกรูป, ข้อความไม่ทับ avoid
    avoid: กล่อง px; ไม่ส่งมา = ใช้ c["avoid"] (สัดส่วน 0-1) ถ้ามี
    """
    problems = []
    tx, ty = c["tx"] * w, c["ty"] * h
    if not (0 < c["tx"] < 1 and 0 < c["ty"] < 1):
        problems.append("target_out_of_image")
    lay = _text_layout(c["text"], font, w, h, c["x"] * w, c["y"] * h)
    if lay["moved"]:
        problems.append("text_moved_to_fit_margin")
    bw, bh, cx, cy = lay["box_w"], lay["total_h"], lay["x"], lay["y"]
    if cx - bw / 2 <= tx <= cx + bw / 2 and cy - bh / 2 <= ty <= cy + bh / 2:
        problems.append("target_inside_text_box")
    if avoid is None:
        avoid = [(a[0] * w, a[1] * h, a[2] * w, a[3] * h) for a in c.get("avoid") or []]
    if avoid and _rect_hits((cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2), avoid):
        problems.append("text_overlaps_avoid")
    if "target_out_of_image" not in problems and "target_inside_text_box" not in problems:
        plan = plan_arrow(cx, cy, bw, bh, lay["line_h"], tx, ty, w, h, -1 if c.get("bend", 1) < 0 else 1, avoid)
        problems += plan["problems"]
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
            arrow_font = _find_arrow_font(int(min(w, h) * 0.056 * float(c.get("font_scale", 1.0)))) if not explicit_size else font   # font_scale: ย่อเฉพาะใบที่ที่ว่างแคบ
            avoid = [(a[0] * w, a[1] * h, a[2] * w, a[3] * h) for a in c.get("avoid") or []]
            tx_px, ty_px = int(c["tx"] * w), int(c["ty"] * h)
            if "x" not in c or "y" not in c or c.get("auto"):
                try:
                    cx, cy = auto_place_text(img, c["text"], tx_px, ty_px, arrow_font, avoid or None)
                except CalloutPlacementError as e:
                    raise CalloutPlacementError(f"{image_path.name}: {e}") from None
            # ตำแหน่งที่ใส่มือ (ไม่ผ่าน auto) ก็ต้องผ่าน lint เดียวกัน; ปิดเฉพาะอันได้ด้วย "lint": false
            if c.get("lint", True):
                bad = [p for p in lint_arrow_callout({**c, "x": cx / w, "y": cy / h}, w, h, arrow_font, avoid)
                       if p not in _SOFT_PROBLEMS]
                if bad:
                    raise CalloutPlacementError(
                        f"{image_path.name}: callout {c['text'].splitlines()[0]!r} วาดไม่ได้ ({', '.join(bad)}) "
                        "ย้ายข้อความ/target หรือให้ auto วางตำแหน่ง (ไม่ใส่ x,y)")
            shadows.append(draw_arrow_callout(overlay, c["text"], cx, cy, tx_px, ty_px, arrow_font,
                                              -1 if c.get("bend", 1) < 0 else 1, avoid or None))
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
