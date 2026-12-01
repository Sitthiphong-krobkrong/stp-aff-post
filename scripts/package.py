"""
สร้าง post package จากข้อมูลที่เตรียมไว้
ใช้เป็น helper สำหรับ Claude Code orchestration
"""

import json
import re
from datetime import datetime
from pathlib import Path


def create_package(
    product_name: str,
    product_data: dict,
    caption: str,
    affiliate_link: str,
    sub_id: str,
    generated_images: list[Path],
    output_dir: Path | None = None,
) -> Path:
    """สร้าง post package จากภาพ UGC 4 รูปตามลำดับอัปโหลด (รูปแรกเป็น Hero)"""
    if not isinstance(sub_id, str) or not sub_id.strip():
        raise ValueError("ต้องระบุ Sub ID ที่ใช้สร้าง Affiliate link ก่อนทำ package")
    if not isinstance(affiliate_link, str) or not affiliate_link.strip():
        raise ValueError("ต้องระบุ Affiliate link ที่สร้างพร้อม Sub ID")
    if len(generated_images) != 4 or len(set(generated_images)) != 4:
        raise ValueError("ต้องมีภาพ UGC 4 ไฟล์ที่ไม่ซ้ำกัน โดยไฟล์แรกเป็น Hero")
    if any(not image.is_file() for image in generated_images):
        raise ValueError("ต้องมีไฟล์ภาพ UGC ครบทั้ง 4 รูปก่อนสร้าง package")
    target_date = str(product_data.get("target_post_date", "")).strip()
    target_time = str(product_data.get("target_post_time", "")).strip()
    time_match = re.search(r"(?<!\d)(\d{1,2}):(\d{2})(?!\d)", target_time)
    try:
        datetime.strptime(target_date, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError("ต้องกำหนด target_post_date รูปแบบ YYYY-MM-DD ก่อนสร้าง ready-to-post package") from exc
    if not time_match:
        raise ValueError("ต้องกำหนด target_post_time (HH:MM, Asia/Bangkok) ก่อนสร้าง ready-to-post package")
    hour, minute = map(int, time_match.groups())
    if hour > 23 or minute > 59:
        raise ValueError("target_post_time ต้องเป็นเวลา 24 ชั่วโมงที่ถูกต้อง")
    slug = product_name[:40].replace(" ", "-").lower()
    package_name = f"{target_date}_{hour:02d}{minute:02d}-{slug}"
    if output_dir is None:
        output_dir = Path("output") / "ready-to-post" / package_name
    elif "ready-to-post" in output_dir.parts and output_dir.name != package_name:
        raise ValueError(f"ready-to-post folder ต้องชื่อ {package_name}")

    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "generated").mkdir(exist_ok=True)

    # product.json
    (output_dir / "product.json").write_text(
        json.dumps(product_data, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # caption.txt
    (output_dir / "caption.txt").write_text(caption, encoding="utf-8")

    # post.json — package สำเร็จ
    post = {
        "product_name": product_name,
        "caption": caption,
        "affiliate_link": affiliate_link,
        "sub_id": sub_id.strip(),
        "target_post_date": target_date,
        "target_post_time": target_time,
        "images": [str(p) for p in generated_images],
        "image_roles": ["hero", "angle_2", "angle_3", "angle_4"],
        "status": "ready_for_review",
    }
    (output_dir / "post.json").write_text(
        json.dumps(post, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    return output_dir


if __name__ == "__main__":
    import sys

    print(f"Usage: import package.create_package() from Claude Code")
    sys.exit(0)
