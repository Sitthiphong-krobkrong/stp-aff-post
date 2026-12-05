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
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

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
    if font_size is None:
        font_size = max(16, int(min(w, h) * 0.04))
    font = _find_font(font_size)

    # สร้าง overlay layer
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    for c in callouts:
        cx = int(c["x"] * w)
        cy = int(c["y"] * h)
        anchor = c.get("anchor", "center")

        draw_callout(draw, c["text"], cx, cy, font, anchor=anchor)

    # composite
    result = Image.alpha_composite(img, overlay)

    if output_path is None:
        stem = image_path.stem
        output_path = image_path.parent / f"{stem}-annotated.png"

    result.save(str(output_path), "PNG")
    return output_path


def overlay_package(package_dir: Path, callouts_map: dict[str, list[dict]]):
    """วาง callouts บนรูปทุกตัวใน package

    callouts_map: {"01-hero.png": [{"text": "...", "x": 0.5, "y": 0.3}], ...}
    """
    gen_dir = package_dir / "generated"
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
