"""Build a plain 2×2 review grid from four separate album images.

ใช้สำหรับ QA ดูว่าภาพ 4 ใบเข้ากันไหม ก่อนส่ง Codex สร้าง combined-preview-with-callouts.png

Usage:
    python scripts/combined_preview.py \
        --images 01-hero.png 02-angle.png 03-detail.png 04-use.png \
        --output-dir generated
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image


GRID_GAP_RATIO = 8 / 1254
WHITE = (255, 255, 255)


def build_grid(images: list[Path], output_dir: Path) -> Path:
    if len(images) != 4:
        raise ValueError("ต้องมีภาพหลัก 4 ไฟล์")

    source_images = []
    for path in images:
        with Image.open(path) as source:
            img = source.convert("RGB")
            if img.width != img.height:
                side = min(img.width, img.height)
                left = (img.width - side) // 2
                top = (img.height - side) // 2
                img = img.crop((left, top, left + side, top + side))
            source_images.append(img)

    size = min(im.width for im in source_images)
    gap = max(4, round(size * GRID_GAP_RATIO))
    cell = (size - 3 * gap) // 2
    canvas_size = 2 * cell + 3 * gap
    canvas = Image.new("RGB", (canvas_size, canvas_size), WHITE)
    origins = [
        (gap, gap),
        (2 * gap + cell, gap),
        (gap, 2 * gap + cell),
        (2 * gap + cell, 2 * gap + cell),
    ]
    for source, origin in zip(source_images, origins):
        canvas.paste(source.resize((cell, cell), Image.Resampling.LANCZOS), origin)

    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / "combined-preview.png"
    canvas.save(out_path)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", nargs=4, type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    print(build_grid(args.images, args.output_dir))


if __name__ == "__main__":
    main()
